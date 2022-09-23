import canesm
import logging
import time
import yaml
import os
import re
import xml.etree.ElementTree as ET

from canesm.canesm_setup import CanESMsetup
from canesm.canesm_database import CanESMensembleDB
from canesm.job_submitter import CanESMsubmitter
from canesm.util import divide_list, log_directory
from canesm.util import convert_date, add_time
from canesm.util import read_table, table_path
from canesm.util import RemoteFile
from canesm.util import update
from canesm.exceptions import RemoteError
from fabric import Connection
from typing import List, Union
from threading import Thread
from xml.dom import minidom

"""
    TODO:
        - refactor out the remote assumption. Remote setup is desirable, but its also
            a major maintenace headache. Considering that the tool is generally ran
            where the tool is setting up the runs, it isn't really needed.
        - refactor $HOME path assumptions. The initial design of this tool assumes
            paths are _generally_ from the $HOME directory on the remote platform,
            which has lead to some annoying maintenance headaches (i.e. when figuring out
            the path to the base-run when linking source code to another member).
            Additionally, this inevitably had lead to _some_ paths having $HOME in it,
            and others not. Absolute paths are superior and more portable
        - assess abstracting the sequencer specific considerations into their own
            class or something. Below we only use the 'sequencer' attribute to
            decide if we need create the maestro 'xflow_overview' file, but it
            could be used to decide the job submission command (within CanESMSetup).
            However, we do hope to do a major refactor of this at some point (maybe
            in moving to imsi/cylc) so it might not be worth doing it with this
            version which _only_ supports maestro
"""

class CanESMensemble:
    """
    A class that generates :py:class:`canesm.CanESMsetup` instances for each the ensemble members.

    Attributes
    ----------
    ver
        git hash or git branch that will used to pull the code
    config
        `AMIP` or `ESM`
    runid
        name of the run
    repo
        the canesm repository address to clone from
    user
        User name on the machine where the job will be ran
    run_directory
        Directory name where the code will be stored
    machine
        Name of the machine where the job is run, either `hare` or `brooks`
    ensemble_size : int
        Number of ensemble members that will be generated
    share_member_code : bool
        If True each new member of the ensemble will link to the code of the first
        member instead of cloning from the git repository.
    share_executables : bool
        If True each new member of the ensemble will use the executable from the
        first ensemble member.
    start_time : int, List[int]
        Year at which the simulation is began. If a list is provided it should have
        a length of :py:attr:`ensemble_size`
    stop_time : int, List[int]
        Year at which the simulation is ended. If a list is provided it should have
        a length of :py:attr:`ensemble_size`
    tapeload : bool, List[bool]
        If the restart files are stored on tape this option should be set to True
    restart_dates : int, str, List[int, str]
        Date used to load the restart files. If int, the 12th month is assumed.
    restart_files : str, List[str]
        Name of the run used for the restarts

    Examples
    --------

    >>> esm = CanESMensemble(ver='develop-canesm', config='AMIP', runid='testrun',
    ...                      user='raa000', run_directory='test_folder', machine='hare')
    >>> esm.ensemble_size = 3
    >>> esm.restart_files = 'vsa_v4_01'
    >>> esm.restart_dates = 1990
    >>> esm.start_time = 2000
    >>> esm.stop_time = 2100
    >>> esm.tapeload = True
    >>> esm.setup_ensemble()
    """

    def __init__(self, ver: str, config: str, runid: str, repo: str,
                 user: str, run_directory: Union[str, List[str]], machine: str,
                 gateway_conn: str = 'sci-eccc-in.science.gc.ca',
                 sequencer: str = 'maestro'):

        # ensemble options
        self.ensemble_size = 1
        self.restart_files = None
        self.restart_dates = None
        self.pp_rdm_num_pert = None

        # canesm run setup
        self.config = config
        self.ver = ver
        self.runid = runid
        self.repo = repo
        self.start_time = None
        self.stop_time = None
        self.tapeload = False
        self.first_job_number = 0
        self.setup_flags = None

        # machine and user specifications
        self.machine = machine              # where the ensemble will be running
        self.run_directory = run_directory  # directory where the code is cloned
        self.user = user                    # user name used for ssh connections
        self.gateway_conn = gateway_conn

        # sequencer definition
        #   Note that this is currently only used to decide if we create the
        #   maestro xflow_overview file
        self.sequencer = sequencer

        # namelists to pull from restarts at setup
        self.namelists_to_pull_from_restarts = {}

        # dictionaries containing file-specific setup changes
        self.canesm_cfg = {}
        self.namelist_mods = {}
        self.cpp_defs = {}
        self.restart_options = {}

        # settings for generating runids if only a base runid is given
        self.runid_delimiter = '-'              # character to place between base id and integer suffix
        self.runid_integer_suffix_padding = 0   # minimum number of characters to include in the integer suffix

        # loading from a base job
        self.share_member_code = True
        self.share_executables = True

        self.submit_ensemble = False

        self._db_is_setup = False
        self.db = None
        self.submitter = None
        self._jobs = None

        self.config_file = None

        self.max_threads = 1
        self.log_file = os.path.join(log_directory(), self.job_runid(0) + '.log')

        self.logger = logging.getLogger('canesm-ensemble')
        fh = logging.FileHandler(self.log_file)
        formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        formatter.datefmt = '%Y-%m-%d %H:%M:%S'
        fh.setFormatter(formatter)
        self.logger.addHandler(fh)
        self.logger.setLevel(logging.INFO)

    def __repr__(self):
        ret = f'Ensemble object containing {self.ensemble_size} members:\n\t'
        ret += '\n\t'.join(self.runids)
        ret += f'\nuser: {self.user}\nrunid: {self.runid}\nmachine: {self.machine}'
        return ret

    @classmethod
    def from_config_file(cls, config_file):
        """
        Setup a CanESMensemble class using a YAML or JSON configuration file.

        Parameters
        ----------
        config_file
            path to file that will be used for setup

        Returns
        -------
            The ensemble class
        """
        opt = yaml.load(open(config_file, 'r'), Loader=yaml.SafeLoader)

        # set defaults if not provided
        if not 'repo' in opt.keys():
            opt['repo'] = 'git@gitlab.science.gc.ca:CanESM/CanESM5.git'

        # setup options from table if available
        if 'config_table' in opt.keys():
            runs = read_table(table_path(opt['config_table'], config_file))
            opt['ensemble_size'] = len(runs['runid'])
            for key in runs.keys():
                if key in opt.keys():
                    if type(opt[key]) is dict:
                        logging.warning(key + ' values in table file will override those in the yaml file')
                        opt[key] = update(opt[key], runs[key])
                    else:
                        logging.warning(key + ' values in table file will override those in the yaml file')
                        opt[key] = runs[key]
                else:
                    opt[key] = runs[key]

        ens = cls(ver=opt['ver'], config=opt['config'], runid=opt['runid'], repo=opt['repo'],
                  user=opt['user'], run_directory=opt['run_directory'], machine=opt['machine'])

        for var in opt.keys():
            setattr(ens, var, opt[var])

        # check if restart_every_x_years option is used and set dates accordingly
        if 'restart_dates' in opt.keys():
            if 'restart_every_x_years' in opt.keys():
                ens.restart_dates = [add_time(convert_date(opt['restart_dates']), i * opt['restart_every_x_years'])
                                     for i in range(opt['ensemble_size'])]
            else:
                ens.restart_dates = opt['restart_dates']

        if 'pp_rdm_num_pert' in opt.keys():
            if opt['pp_rdm_num_pert'] == 'from job number':
                ens.pp_rdm_num_pert = [i * 10 for i in range(0, ens.ensemble_size)]

        ens.broadcast_variables()
        ens.setup_database()
        ens.config_file = config_file
        return ens

    @property
    def jobs(self) -> List[CanESMsetup]:
        """
        get job information for all ensemble members without submitting the jobs
        """
        if self._jobs is None:
            self._jobs = [self._setup_job(jobidx, setup_on_remote=False) for jobidx in range(self.ensemble_size)]
        return self._jobs

    @property
    def runids(self) -> List[str]:
        return [self.job_runid(idx) for idx in range(self.ensemble_size)]

    def job_runid(self, job_num: int) -> str:
        """
        Get the runid of the job based on the job index.

        Parameters
        ----------
        job_num:
            Integer between 0 and ensemble_size

        Return
        ------
            Name of the job
        """
        if type(self.runid) is list:
            # a list of runids has been provided
            rid = self.runid[job_num]
        else:
            # a _base_ runid has been given, generate a job specific runid
            #   by attaching job number to the end of it
            base_runid = self.runid
            integer_to_append_to_base = job_num + self.first_job_number
            rid = f'{base_runid}{self.runid_delimiter}{integer_to_append_to_base:0{self.runid_integer_suffix_padding}}'
        return rid

    def broadcast_variables(self):
        """
        Broadcast any variables to be the same length as the ensemble size

        Note: namelists_to_pull_from_restarts is assumed to be the same for
              all members and doesn't quite follow the convention that lists
              in the yaml file refer to member-by-member variation
        """

        # broadcast the class attributes
        for var in ['run_directory', 'tapeload', 'setup_flags', 'start_time', 'stop_time',
                    'restart_files', 'restart_dates', 'namelists_to_pull_from_restarts', 'pp_rdm_num_pert']:
            if type(self.__getattribute__(var)) is list:
                if len(self.__getattribute__(var)) != self.ensemble_size:
                    raise ValueError(f'{var} is not the same length as ensemble size')
            else:
                self.__setattr__(var, [self.__getattribute__(var)] * self.ensemble_size)

        # broadcast the dictionary entries for various file modifications that use single level dictionaries
        for var in [self.canesm_cfg, self.restart_options]:
            for key in var.keys():
                if type(var[key]) is list:
                    if len(var[key]) != self.ensemble_size:
                        raise ValueError(f'{key} is not the same length as ensemble size')
                else:
                    var[key] = [var[key]] * self.ensemble_size

        # broadcast variables that exist in two level dictionaries
        for var in [ self.namelist_mods ]:
            for nested_dict in var.keys():
                for key, values in var[nested_dict].items():
                    if type(values) is list:
                        if len(values) != self.ensemble_size:
                            raise ValueError(f'The given list of {key} in {nested_dict} is not the same lenght as the ensemble size')
                    else:
                        var[nested_dict][key] = [ values ] * self.ensemble_size

    def _setup_job(self, job_num: int, setup_on_remote: bool = True) -> CanESMsetup:
        """

        Parameters
        ----------
        job_num:
            index of the job that will be setup (from 0 to self.ensemble_size)
        setup_on_remote: optional
            If True sets up the job on remote. If False, all job options are set, but no
            changes are made on remote. (Default is True)

        Returns
        -------
            CanESMsetup
        """
        runid = self.job_runid(job_num)
        job_folder = os.path.join(self.run_directory[job_num], runid)

        job = CanESMsetup(ver=self.ver, config=self.config, runid=runid, repo=self.repo,
                          user=self.user, run_directory=job_folder, machine=self.machine)

        job.gateway_conn = self.gateway_conn
        job.tapeload = self.tapeload[job_num]
        job.setup_flags = self.setup_flags[job_num]
        job.start_time = self.start_time[job_num]
        job.stop_time = self.stop_time[job_num]
        job.namelists_to_pull_from_restarts = self.namelists_to_pull_from_restarts[job_num]

        job.canesm_cfg = {key: self.canesm_cfg[key][job_num] for key in self.canesm_cfg.keys()}
        job.restart_files = {key: self.restart_options[key][job_num] for key in self.restart_options}
        job.namelist_mods = {namelist: { var : values[job_num] for var, values in namelist_mods.items() }
                                for namelist, namelist_mods in self.namelist_mods.items() }
        job.cpp_defs = self.cpp_defs

        job.canesm_cfg['parent_runid'] = self.restart_files[job_num]
        job.canesm_cfg['parent_branch_time'] = convert_date(self.restart_dates[job_num])

        if self.pp_rdm_num_pert[job_num] is not None:
            if 'PHYS_PARM' in job.namelist_mods.keys():
                job.namelist_mods['PHYS_PARM']['pp_rdm_num_pert'] = self.pp_rdm_num_pert[job_num]
            else:
                job.namelist_mods['PHYS_PARM'] = { 'pp_rdm_num_pert' : self.pp_rdm_num_pert[job_num] }

        if setup_on_remote:
            base_directory = None
            base_member = False
            if self.share_member_code:
                if (job_num > 0):
                    base_directory = os.path.join(self.run_directory[0], self.job_runid(0))
                    base_member = False
                else:
                    base_member = True

            job.setup_job(share_executables=self.share_executables, share_source_code=self.share_member_code,
                            base_directory=base_directory, base_member=base_member)
        return job

    def verify_setup(self):
        """
        Check that the ensemble has a valid setup

        Note: namelists_to_pull_from_restarts is assumed to be the same for
              all members and doesn't quite follow the convention that lists
              in the yaml file refer to member-by-member variation

        Assumptions
        -----------
            - that this function is called after the variables have been broadcast across the ensemble

        Returns
        -------
            True if something differs between the ensemble members, False otherwise
        """

        # we assume that if the first member is set, the other should be as well
        for var in [self.restart_dates[0], self.restart_files[0], self.start_time[0], self.stop_time[0]]:
            if var is None:
                raise ValueError('restarts_dates, restart_files, start_time and stop_time must be set')

        # this is assumed to be the same across members
        if self.namelists_to_pull_from_restarts:
            acceptable_component_keys = [ 'agcm', 'coupler', 'ocean' ]
            for component, component_namelists in self.namelists_to_pull_from_restarts[0].items():
                if component not in acceptable_component_keys:
                    err_string = f'namelists_to_pull_from_restarts only accepts namelists for one of the following components: '
                    err_string += f' {" ".join(acceptable_component_keys)}'
                    raise ValueError(err_string)
                if not component_namelists:
                    err_string = 'namelists_to_pull_from_restarts requires a non-empty list for each given component key!'
                    raise ValueError(err_string)
                if not type(component_namelists) is list:
                    err_string = 'namelists_to_pull_from_restarts expects a list of namelists to pull from the given components'
                    err_string += ' restart!'
                    raise ValueError(err_string)

        if self.share_executables and not self.share_member_code:
            self.logger.warning('If executables are going to be shared the `share_member_code` option should be `True`')

        if 'PHYS_PARM' in self.namelist_mods.keys() and 'pp_rdm_num_pert' in self.namelist_mods['PHYS_PARM'].keys():
            raise ValueError('pp_rdm_num_pert is a bit special and should not be set as part of namelist_mods. '
                             'Use pp_rdm_num_pert: value instead.')

        if len(set(self.restart_options.keys()) & {'runid_in_a', 'runid_in_c', 'runid_in'}) > 0:
            raise ValueError('runid_in is a bit special and should not be set as part of restart_options. '
                             'Use restart_files: value instead.')

        if len(set(self.restart_options.keys()) & {'date_in_a', 'date_in_c', 'date_in'}) > 0:
            raise ValueError('date_in is a bit special and should not be set as part of restart_options. '
                             'Use restart_dates: value instead.')

        if self.ensemble_size == 1:
            return True

        # for ensembles, make sure there is SOME variation between them
        for var in [self.pp_rdm_num_pert, self.restart_dates, self.restart_files, self.start_time, self.stop_time]:
            if type(var) is list:
                if len(set(var)) > 1:
                    return True

        for var in [self.canesm_cfg]:
            for key in var.keys():
                if len(set(var[key])) > 1:
                    return True

        for namelist, modifications in self.namelist_mods.items():
            for var, values in modifications.items():
                if len(set(values)) > 1:
                    return True

        raise ValueError('All ensemble members appear to be identical')

    def setup_database(self):
        """
        Setup the database name and class
        """
        if self._db_is_setup:
            return

        try:
            db_file = os.path.join(self.run_directory, self.job_runid(0) + '.db')
        except TypeError:
            db_file = os.path.join(self.run_directory[0], self.job_runid(0) + '.db')
        self.db = CanESMensembleDB(db_file, self.machine, self.user, self.gateway_conn)
        self.submitter = CanESMsubmitter(self.db, delay=0)

    def setup_ensemble(self):
        """
        setup the ensemble members on the remote machine
        """

        self.broadcast_variables()
        self.verify_setup()
        self.setup_database()

        # make the directory on remote and setup the database
        with Connection(self.machine, self.user, gateway=Connection(self.gateway_conn, self.user)) as c:
            for directory in set(self.run_directory):
                c.run('mkdir -p ' + directory)
        self.db.setup(self.jobs)

        # determine what jobs need to be setup
        issetup = self.db.get(column='setup', keys=self.runids)
        if type(issetup) is int:
            issetup = [issetup]

        self.logger.info('setting up the ensemble')
        for idx in [i for i in range(0, self.ensemble_size) if issetup[i]]:
            self.logger.info(f'{self.runids[idx]} is already setup, setup for this job will be skipped')

        # do the first job to get the code setup for linking
        if not issetup[0]:
            self._setup_job(0)
            self.db.set(column='setup', keys=self.runids[0], values=1)
            if self.submit_ensemble:
                self.submitter.submit(self.runids[0])

        # break the job setup into chunks to avoid overloading the ssh connection
        # TODO: it would be better to use a Queue here so all the jobs in the chunk didn't have to wait for the slowest
        for job_nums in divide_list([i for i in range(1, self.ensemble_size) if not issetup[i]], self.max_threads):
            threads = [Thread(target=self._setup_job, args=(job_num,)) for job_num in job_nums]

            for thread in threads:
                thread.start()
                time.sleep(5)  # avoid making too many ssh connection at once

            for thread in threads:
                thread.join()

            # sqlite database insertion is not threadsafe so keep this out of _setup_job
            for job_num in job_nums:
                runid = self.runids[job_num]
                self.db.set(column='setup', keys=runid, values=1)
                if self.submit_ensemble:
                    self.submitter.submit(runid)

        if self.sequencer == "maestro":
            self.produce_maestro_xflow_overview_file()

        if self.config_file:
            self.copy_config_to_remote()

    def produce_maestro_xflow_overview_file(self, suite_dir : str = "$HOME/.suites/canesm",
                                                  template_file : str = "sequencer/defaults/ensemble_overview.xml"):
        """
            For the ensemble generate an xflow overview file that can be used to monitor the ensemble within
            xflow_overview.

            Parameters
            ----------
            suite_dir :
                The assumed location for the user canesm suites directory (which should contain links to their runs)
                Note that if the SEQ_EXP_HOME for the run is actually named with the runid, we would
                be able to point directly to it. However, to keep WRK_DIR clean/organized, we added a
                "sequencer" directory instead. This can be reconsidered later
            template_file:
                The template xml file used to generate the ensemble specific one

            Note:
                - why the hell is run_directory a list?
        """
        # define pertinent paths on the remote machine
        overview_file_name = f"maestro_overview_{self.user}_{self.config}_ens.xml"
        tmp_overview_file_name = f"tmp_{overview_file_name}"
        abs_path_to_overview_file = os.path.join(self.run_directory[0], overview_file_name)

        # if suite_dir has any environment variables in it, expand it using the remote machine's value
        if re.match(r".*\$.*", suite_dir):
            split_path = suite_dir.split("/") 
            for path_chunk in split_path:
                if re.match(r"^\$.*", path_chunk):
                    with Connection(self.machine, self.user, gateway=Connection(self.gateway_conn, self.user)) as c:
                        result = c.run(f'echo {path_chunk}')
                    expanded_var = result.stdout.strip()
                    suite_dir = re.sub(f"\{path_chunk}",expanded_var,suite_dir)

        # build xml file contents
        root_element = ET.Element("GroupList")
        group_element = ET.Element("Group")
        group_element.set("name", f"{self.user} {self.config} {self.ver} ensemble")
        for runid in self.runids:
            exp_element = ET.Element('Exp')
            exp_element.text = os.path.join(suite_dir, runid)
            group_element.append(exp_element)
        root_element.append(group_element)

        # write to local file and then place on remote machine
        pretty_xml_string = minidom.parseString(ET.tostring(root_element)).toprettyxml(indent="    ")
        with open(tmp_overview_file_name, "w") as f:
            f.write(pretty_xml_string)
        with Connection(self.machine, self.user, gateway=Connection(self.gateway_conn, self.user)) as c:
            c.put(tmp_overview_file_name, abs_path_to_overview_file)
        os.remove(tmp_overview_file_name)

        # output useful message advising user of functionality
        print("xflow overview file produced - once submitted, to monitor ensemble with xflow_overview")
        print(" navigate to the where the ensemble was setup and run:")
        print(f"     xflow_overview -suites {overview_file_name}")
        print("*requires X window")

    def extend_ensemble(self, years: Union[int, str]):
        """
        Extend each ensemble member

        Parameters
        ----------
        years :
            Extend the ensemble runs by 'YYYY_mMM' time. Every member will be extended
        """

        for job in self.jobs:
            job.extend_run(years)
            self.db.set(column='submitted', keys=job.runid, values=0)
            if self.submit_ensemble:
                self.submitter.submit(job.runid)

    def delete_ensemble(self):
        """
        Delete the ensemble from the remote machines.
        Note this will only delete files on the backend, ie. hare or brooks and not ppp1 or ppp2
        """
        for job in self.jobs[::-1]:  # go from last to first to avoid deleting "env_setup_file" until the end
            job.delete_job()

        with Connection(self.machine, self.user, gateway=Connection(self.gateway_conn, self.user)) as c:
            for directory in set(self.run_directory):
                c.run('rm -rf ' + directory)

    def copy_config_to_remote(self):
        """
        Make a copy of the yaml configuration and table files on the remote machine
        """
        # move copies of the setup and log files over to the remote machine for safe keeping
        opt = yaml.load(open(self.config_file, 'r'), Loader=yaml.SafeLoader)
        with Connection(self.machine, user=self.user, gateway=Connection(self.gateway_conn, user=self.user)) as c:
            for idx, directory in enumerate(set(self.run_directory)):
                if idx == 0:
                    remote_yaml = os.path.join(directory,
                                               str(os.path.basename(self.config_file).split('.')[0]) + '-copy.yaml')
                    c.put(os.path.realpath(self.config_file), remote_yaml)
                    with RemoteFile(remote_yaml, self.machine, self.user, self.gateway_conn, mode='a+') as f:
                        f.write(f'\n# setup by canesm-ensemble {canesm.__version__}')
                    c.run('chmod u=rw,g=r,o=r ' + remote_yaml)
                    if 'config_table' in opt.keys():
                        table = table_path(opt['config_table'], self.config_file)
                        remote_table = os.path.join(directory, str(os.path.basename(table).split('.')[0]) + '-copy.txt')
                        c.put(table, remote_table)
                        c.run('chmod u=rw,g=r,o=r ' + remote_table)
                else:
                    c.run(f'ln {remote_yaml} {os.path.join(directory, os.path.basename(remote_yaml))}')
                    if 'config_table' in opt.keys():
                        c.run(f'ln {remote_table} {os.path.join(directory, os.path.basename(remote_table))}')
