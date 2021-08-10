from fabric import Connection
from invoke.exceptions import UnexpectedExit
from invoke import Responder
import os
from typing import Dict, Union
from canesm.exceptions import wrap_canesm_remotefail, RemoteError
import canesm
from canesm.util import (RemoteFile, RemoteDBConn, ProcessBash, ProcessCPPDef, ProcessString,
                         year_from_time, month_from_time, previous_month, add_time, is_null)
from typing import Type, List
import logging
import pandas as pd


class CanESMsetup:
    """
    Class that handles the setup and running of one instance of the CanESM model on a remote machine.

    Parameters
    ----------
    ver :
        git hash or git branch that will used to pull the code
    config :
        `AMIP` or `ESM`
    runid :
        name of the run
    repo :
        repository address to clone from 
    user :
        User name on the machine where the job will be ran
    run_directory :
        Directory name where the code will be stored
    machine :
        Name of the machine where the job is run

    Examples
    --------
    >>> esm = CanESMsetup(ver='develop-canesm', config='AMIP', runid='testrun',
    ...                   user='raa000', run_directory='test_folder', machine='hare')
    >>> esm.start_time = 2000
    >>> esm.stop_time = 2100
    >>> esm.canesm_cfg['gpxsave'] = 'on'
    >>> esm.restart_files['runid_in'] = 'vsa_v4_01'
    >>> esm.restart_files['date_in'] = '1989_m12'
    >>> esm.tapeload = True
    >>> esm.setup_job()
    >>> esm.submit_job()
    """

    def __init__(self, ver: str = '', config: str = '', runid: str = '', repo: str = '',
                 user: str = '', run_directory: str = '', machine: str = ''):

        # machine and user specifications
        self.machine = machine
        self.run_directory = run_directory  # directory where the code is installed
        self.namelist_directory = os.path.join(run_directory, "config/namelists")
        self.user = user  # user name used for ssh connections
        self.gateway_conn = 'sci-eccc-in.science.gc.ca'

        # canesm run setup
        self.config = config
        self.ver = ver
        self.repo = repo
        self.runid = runid
        self.start_time = 2003
        self.stop_time = 2008
        self.tapeload = False
        self.setup_flags = None

        # namelists to pull from restarts at setup
        self.namelists_to_pull_from_restarts = {}

        # dictionaries containing file-specific setup changes
        self.canesm_cfg = {}
        self.make_job = {}
        self.namelist_mods = {}
        self.restart_files = {}
        self.basefile = {}
        self.cpp_defs = {}

        self.is_setup = False
        self.responders = [Responder(pattern=r'\*\*\* Use .* option to use .* in the local run directory. \*\*\*',
                                     response='\n'),
                           Responder(pattern=r'WARNING: directory .* exists!',
                                     response='y\n'),
                           Responder(pattern=r'WARNING: year_rtdiag_start=.* != start_year=.* or/and'
                                             r' month_rtdiag_start=.* != start_month=.* !!!',
                                     response='y\n')]

        self._runpath = None
        self._ccrnsrc = None
        self._wrk_dir = None

        self.logger = logging.getLogger('canesm-ensemble')

    @property
    def job_str(self) -> str:
        return f"{self.runid}_{self.start_year:04d}m{self.start_month:02d}_" \
               f"{self.stop_year:04d}m{self.stop_month:02d}_{self.machine}_job"

    @property
    def start_year(self) -> int:
        return year_from_time(self.start_time)

    @property
    def start_month(self) -> int:
        return month_from_time(self.start_time, default_month=1)

    @property
    def stop_year(self) -> int:
        return year_from_time(self.stop_time)

    @property
    def stop_month(self) -> int:
        return month_from_time(self.stop_time, default_month=12)

    @property
    def runpath(self) -> str:
        if self._runpath is None:
            result = self.run_command('echo $RUNPATH')
            self._runpath = result.stdout.strip()
        return self._runpath

    @property
    def ccrnsrc(self) -> str:
        if self._ccrnsrc is None:
            result = self.run_command('echo $CCRNSRC')
            self._ccrnsrc = result.stdout.strip()
        return self._ccrnsrc

    @property
    def wrk_dir(self) -> str:
        if self._wrk_dir is None:
            result = self.run_command('echo $WRK_DIR')
            self._wrk_dir = result.stdout.strip()
        return self._wrk_dir

    @property
    def events(self) -> pd.DataFrame:
        """
        return the history of events
        """

        filename = os.path.join(self.ccrnsrc, '..', self.runid + '-log.db')
        with RemoteDBConn(filename, machine=self.machine, user=self.user) as db:
            data = pd.read_sql_query('SELECT * FROM events', db)

        return data

    @property
    def queue_files(self) -> List[str]:
        """
        return a list of files from the .queue directory associated with this run
        """
        files = self.run_command('ls ~/.queue', setup_env=False, run_directory='~').stdout.strip().split('\n')

        qfiles = []
        for file in files:
            if self.runid in file:
                qfiles.append(file)
        return qfiles

    def load_file(self, file, directory: str = ''):
        """
        return the contents of a file from the remote machine

        Parameters
        ----------
        file :
            Name of the file in the queue directory
        directory :
            Name of the directory where file is located, defaults to ~/.queue

        """

        file = os.path.join(directory, file)
        try:
            with RemoteFile(file, machine=self.machine, user=self.user) as f:
                contents = f.read()
        except FileNotFoundError:
            contents = None

        return contents

    @wrap_canesm_remotefail
    def _process_file(self, file: str, settings: Dict[str, Union[str, int, float]],
                      src_dir: str = None, processor: Type[ProcessString] = ProcessBash):
        """
        Update the file with the new settings. Options specified by the dictionary key will be set with the value.

        Parameters
        ----------
        file :
            name of the file to be processed
        settings :
            A dictionary of options that will changed in the file
        src_dir :
            The directory of the file. If not provided it is assumed to be `self.run_directory`
        processor:
            The string processor used to replace parameter values
        """
        if len(settings.keys()) == 0:
            return

        if src_dir is None:
            src_dir = self.run_directory

        # make local copy of the file, edit it, and put it back on remote
        with RemoteFile(os.path.join(src_dir, file), self.machine, self.user, self.gateway_conn, mode='r') as f:
            file_contents = f.read()
        with RemoteFile(os.path.join(src_dir, file), self.machine, self.user, self.gateway_conn, mode='w') as f:
            f.write(processor(file_contents).process(settings))

    def _clone_code(self, srclnk: str = None):
        """
        Use the setup-canesm script on the remote machine to download the code from the gitlab repository
        """
        if self.ver == '' or self.config == '' or self.runid == '':
            raise ValueError('version, config and runid must be specified before running')

        setup_str = self.get_setup_canesm_exec()
        clone_str = f"{setup_str} ver={self.ver} config={self.config} runid={self.runid} repo={self.repo}"
        clone_str = self._add_flags(clone_str)
        if srclnk is not None:
            clone_str += ' srclnk=' + srclnk

        try:
            self.run_command(clone_str, setup_env=False)
        except RemoteError as e:
            # strict checking error can fail here on older versions of CanESM5 if the linked code has been changed
            if '*** STRICT CHECKING ERROR ***' in str(e):
                pass
            else:
                raise e

    def _setup_basefile(self):

        self._process_file('basefile_' + self.runid, self.basefile)

    def _setup_canesm_cfg(self, update_rtdiag: bool = True):

        self.canesm_cfg['start_time'] = f'{self.start_year}:{self.start_month}'
        self.canesm_cfg['stop_time'] = f'{self.stop_year}:{self.stop_month}'
        if update_rtdiag:
            self.canesm_cfg['start_rtdiag'] = f'{self.start_year}:{self.start_month}'
        self._process_file('canesm.cfg', self.canesm_cfg)

    def _setup_namelist(self, filename, settings):
        filepath = os.path.join(self.namelist_directory, filename)
        try:
            self._process_file(filepath, settings)
        except IOError:
            raise IOError(f'Namelist modification failed! {filepath} doesnt exist!')

    def _setup_namelists(self):
        """
            Execute desired namelist modifications
        """
        if not self.namelist_mods:
            return

        for namelist, modifications in self.namelist_mods.items():
            self._setup_namelist(namelist, modifications)

    def _sync_runpath_file(self, filename, settings):

        if not settings:
            return

        src_dir = self.runpath
        result = self.run_command('ls $RUNPATH')
        files = [f for f in result.stdout.split('\n') if filename.lower() in f.lower()]
        for file in files:
            self.logger.info(self.runid + ': updating ' + filename + ' in $RUNPATH/' + file)
            self.run_command('chmod u+w $RUNPATH/' + file)
            self._process_file(file, settings, src_dir=src_dir)
            self.run_command('chmod u-w $RUNPATH/' + file)

    def _setup_cpp_defs(self):
        """
        Process the compiler definitions.
        """
        if not self.cpp_defs:
            return

        src_dir = os.path.join(self.run_directory, 'cppdir_' + self.runid)
        for file in self.cpp_defs.keys():
            self._process_file(file, self.cpp_defs[file], src_dir=src_dir, processor=ProcessCPPDef)

    def _setup_restart_files(self):

        if is_null(self.tapeload):
            return

        if self.tapeload:
            # set the output filename to the month preceeding the start of the run
            self.restart_files['date_out'] = previous_month(year=self.start_year, month=self.start_month)
            self._process_file('tapeload_rs_' + self.runid, self.restart_files)
        else:
            self._process_file('save_restart_files_' + self.runid, self.restart_files)

    def _save_restart_files(self):
        """
        Move restart files from disc or tape to $RUNPATH
        """
        if is_null(self.tapeload):
            return

        self.logger.info(f'{self.runid} : saving restarts...')

        # if desired, add options to pull namelists from restarts
        option_str = ''
        opt_flag_dict = { "agcm" : "-a", "coupler" : "-c", "ocean" : "-n" }
        if self.namelists_to_pull_from_restarts:
            for component, component_namelists in self.namelists_to_pull_from_restarts.items():
                try:
                    opt_flag = opt_flag_dict[component]
                    for namelist in component_namelist:
                        opt_str += f' {opt_flag} {namelist}'
                except KeyError:
                    err_string = "namelist_to_pull_from_restarts expects the top level keys to be agcm/coupler/ocean!"
                    raise KeyError("err_string")

        if self.tapeload:
            call_script = 'tapeload_rs'
        else:
            call_script = 'save_restart_files'

        command = f'./{call_script}_{self.runid} {option_str} {self.job_str}'
        print(command)
        self.run_command(command)

    def _make_job_string(self):
        """
        Call the script that makes the job string
        """
        self.run_command('./make_job_' + self.runid)

    def _add_flags(self, clone_str):
        """
        Add additional parameters to the setup-canesm script call

        Parameters
        ----------
        clone_str :
            setup-canesm string that the flags will be added to
        """
        if self.setup_flags is not None:
            clone_str += ' ' + self.setup_flags
        return clone_str

    @wrap_canesm_remotefail
    def _setup_from_base(self, base_directory: str):
        """
        Use code from the `base_directory` instead of cloning from gitlab.

        Parameters
        ----------
        base_directory :
            directory where the base_job is ran from
        """

        # get the source link from the base job
        with Connection(self.machine, user=self.user, gateway=Connection(self.gateway_conn, user=self.user)) as c:
            try:
                result = c.run('ls -l ' + base_directory + '/CanESM_source_link')
                srclnk = os.path.dirname(result.stdout.split(' ')[-1].strip())  # get the link and strip 'CanESM'
            except UnexpectedExit:
                raise FileNotFoundError('base_job could not be found')

        self._clone_code(srclnk=srclnk)

    def _compile(self):
        """
        Compile the code
        """
        self.logger.info(f'{self.runid} : compiling...')
        self.run_command(f'./compile_{self.runid}')

    def _compile_shared(self, base_directory: str):
        """
        Reuse the base directory executables instead of recompiling for each run
        """
        self.logger.info(self.runid + ': copying executables instead of compiling...')

        # get information on base run
        base_ccrnsrc = self.run_command(f'cd {base_directory} && . env_setup_file && echo $CCRNSRC',
                                        setup_env=False, run_directory='~').stdout.strip()
        base_runpath = self.run_command(f'cd {base_directory} && . env_setup_file && echo $RUNPATH',
                                        setup_env=False, run_directory='~').stdout.strip()
        base_runid = self.run_command(f'cd {base_directory} && . env_setup_file && echo $runid_env',
                                        setup_env=False, run_directory='~').stdout.strip()
        base_exec_storage_dir = os.path.join(base_ccrnsrc,"executables")

        # define storage dir for this (non-base) run
        #   - note: due to linking of ccrnsrc between runs, this points to the same location as base_exec_storage_dir
        run_exec_storage_dir = os.path.join(self.ccrnsrc,"executables")

        # define details about the execs
        atmos = {'base_file_loc'   : f'{base_exec_storage_dir}', 
                 'base_file_name'  : f'mc_{base_runid}_ab',
                 'new_file_loc'    : f'{run_exec_storage_dir}',
                 'new_file_name'   : f'mc_{self.runid}_ab'}

        coupler = {'base_file_loc'   : f'{base_exec_storage_dir}', 
                   'base_file_name'  : f'mc_{base_runid}_cpl.exe',
                   'new_file_loc'    : f'{run_exec_storage_dir}',
                   'new_file_name'   : f'mc_{self.runid}_cpl.exe'}

        ocean = { 'base_file_loc' : f'{base_exec_storage_dir}', 
                  'base_file_name': f'mc_{base_runid}_nemo.exe',
                  'new_file_loc'  : f'{run_exec_storage_dir}',
                  'new_file_name' : f'mc_{self.runid}_nemo.exe'}

        # define details about the exec bundle files
        date = previous_month(year=self.start_year, month=self.start_month)
        new_exec_bundle_dir = f'mc_{self.runid}_{date}_exes'

        # determine what executables need to be duplicated
        if self.config == 'ESM':
            exes_to_copy = { 'atmos' : atmos, 'coupler' : coupler, 'ocean' : ocean }
        elif self.config == 'AMIP':
            exes_to_copy = { 'atmos' : atmos, 'coupler' : coupler }
        elif self.config == 'OMIP':
            exes_to_copy = { 'ocean' : ocean }

        # copy/link executables
        for exe_type,exe_info in exes_to_copy.items():
            find_cmd = f'find {exe_info["base_file_loc"]} -maxdepth 1 -not -xtype l -name "{exe_info["base_file_name"]}"'
            base_exes = self.run_command(find_cmd).stdout.strip().split('\n')

            # filter out empty elements in base_exes
            base_exes = list(filter(None, base_exes))
            
            # assert that we found ONE executable
            if len(base_exes) != 1:
                err_string =  f'_compile_shared didnt successfully find {exe_info["base_file_name"]}!'
                err_string += f'\nDid the compilation succeed?\n'
                raise Exception(err_string)

            print(f'Found {" ".join(base_exes)}')

            # create link to new executable, to be used in the run
            base_exe = base_exes[0].strip()
            self._copy_file(src_file = base_exe, 
                            dest_file = os.path.join(exe_info['new_file_loc'],exe_info['new_file_name']),
                            link = True) # save space via linking

        # copy saved executable bundle file - use the latest copy from the base run
        target_file_base = self.run_command(f'ls -1d mc_{base_runid}_*_exes.* | tail -1',setup_env=False, run_directory=base_runpath).stdout.strip()
        target_file = os.path.join(base_runpath, target_file_base)
        self.run_command(f'cp -r {target_file} tmp_dir && chmod u+w tmp_dir && save tmp_dir {new_exec_bundle_dir} && rm -rf tmp_dir')

    def _copy_file(self, src_file : str, dest_file: str, link : bool = True):
        if link:
            self.run_command(f'ln -s {src_file} {dest_file}')
        else:
            self.run_command(f'cp {src_file} {dest_file}')

    def _setup_readme(self):
        """
        Update the README.md file for the run with the setup parameters
        """

        readme = (
            f'# CanESM Run: {self.runid}\n'
            f'## Description\n'
            f'This run was generated using the setup-ensemble script\n\n'
            f'start time: {self.start_time}\n'
            f'stop time: {self.stop_time}\n\n'
            f'### Setup code information\n'
            f'code repository: https: // gitlab.science.gc.ca / CanESM / canesm-ensemble\n'
            f'code version: {canesm.__version__}\n\n'
            f'### Restart information\n'
            + "".join([f'{key}:{val}\n' for key, val in self.restart_files.items()])
            + f'\n### namelist changes \n'
            + "".join([f'{namelist}\t{key}:{val}\n' for namelist, mods in self.namelist_mods.items() 
                        for key, val in mods.items()])
            + f'\n### canesm.cfg changes \n'
            + "".join([f'{key}:{val}\n' for key, val in self.canesm_cfg.items()])
            + f'\n### basefile changes \n'
            + "".join([f'{key}:{val}\n' for key, val in self.basefile.items()])
            + f'\n### cpp definition changes \n'
            + "".join([f'{nkey}\t{key}:{val}\n' for nkey in self.cpp_defs
                       for key, val in self.cpp_defs[nkey].items()])
            + f'\n\n## List of Changes/Interventions\n'
        )

        file = 'README.md'
        with RemoteFile(os.path.join(self.run_directory, file),
                        self.machine, self.user, self.gateway_conn, mode='w') as f:
            f.write(readme)

    @wrap_canesm_remotefail
    def run_command(self, command: str, setup_env: bool = True, run_directory: str = None, hide: bool = False):
        """
        runs a command on the remote maching from the :py:attr:`run_directory`

        Parameters
        ----------
        command :
            command that will be ran on the remote machine
        setup_env :
            if True commands are run inside the job environment
        run_directory :
            location to run the command from. By default commands are ran from the `run_directory`
        hide : 
            if True output from remote command is supressed
        """
        if run_directory is None:
            run_directory = self.run_directory

        with Connection(self.machine, user=self.user, gateway=Connection(self.gateway_conn, user=self.user)) as c:
            with c.cd(run_directory):
                if setup_env:
                    command = '. env_setup_file && ' + command

                result = c.run(command, watchers=self.responders, hide=hide)
        return result

    def get_setup_canesm_exec(self):
        """
        Return full path to the setup-canesm executable.
        """
        # TODO: first check the user account for exec, then fall back to canesm_bin_latest
        return '/home/scrd101/canesm_bin_latest/setup-canesm'

    @wrap_canesm_remotefail
    def setup_dir_structure(self):
        """
        setup the directory structure for the job on the remote machine
        """
        with Connection(self.machine, user=self.user, gateway=Connection(self.gateway_conn, user=self.user)) as c:
            try:
                result = c.run('cd ' + self.run_directory)
            except UnexpectedExit:
                result = c.run('mkdir -p ' + self.run_directory)
            self.logger.info(result.stdout)

    def setup_job(self, base_directory: str = None, share_executables: bool = False):
        """
        This method performs five main tasks
           - clone the code into the run directory (or copy from a basejob)
           - setup the configuration files (basefile, canesm.cfg, make_job, namelists and restart files)
           - make the job string
           - compile the code
           - save restart files

        This should be called after all of the settings are configured.

        Parameters
        ----------
        base_directory : optional
            Optional run directory of the base job that the code will be shared from. 
            If not provided the code will be cloned from gitlab.
        share_executables : optional
            If set, executables will be copied from the base_directory run.
        """

        # clone the code
        self.logger.info(self.runid + ': setting up ' + self.runid + '...')
        self.setup_dir_structure()
        if base_directory is None:
            self._clone_code()
        else:
            self._setup_from_base(base_directory)

        # save the readme file
        self._setup_readme()

        # setup config files
        #   - namelists are done after restarts because we might pull namelists from restart files
        self._setup_basefile()
        self._setup_canesm_cfg(update_rtdiag=False)
        self._setup_restart_files()
        self._setup_cpp_defs()

        # make the job
        self._make_job_string()

        # compile the code
        if share_executables:
            if base_directory is None:
                self.logger.warning('base_directory is needed to share executables, compiling instead')
                self._compile()
            else:
                self._compile_shared(base_directory)
        else:
            self._compile()

        # save restart files to backend
        self._save_restart_files()

        # perform explicit namelist updates
        self._setup_namelists()

        self.is_setup = True
        self.logger.info(self.runid + ': setup succesful for ' + self.runid)

    def delete_job(self):
        """
        Delete all the files on the remote machine related to this job. This includes the working directory,
        source code and restart files.
        """
        try:
            runpath = os.path.split(self.runpath)[0]  # drop /data
            if self.runid not in runpath:  # make sure we know what we are deleting
                raise ValueError(self.runid + ' was not found in ' + runpath + ', not deleting this path')

            self.run_command('chmod -R u+w ' + runpath)
            self.run_command('rm -rf ' + runpath)
        except RemoteError as e:
            self.logger.debug(self.runid + ': ' + str(e))

        try:
            ccrnsrc = os.path.split(self.ccrnsrc)[0]  # drop /code
            if self.runid not in ccrnsrc:  # make sure we know what we are deleting
                raise ValueError(self.runid + ' was not found in ' + ccrnsrc + ', not deleting this path')

            self.run_command('rm -rf ' + ccrnsrc)
        except RemoteError as e:
            self.logger.debug(self.runid + ': ' + str(e))

        try:
            wrk_dir = self.wrk_dir
            if self.runid not in wrk_dir:  # make sure we know what we are deleting
                raise ValueError(self.runid + ' was not found in ' + wrk_dir + ', not deleting this path')

            self.run_command('rm -rf ' + wrk_dir, setup_env=False)
        except RemoteError as e:
            self.logger.debug(self.runid + ': ' + str(e))

    def extend_run(self, years: Union[int, str]):
        """
        Extend the job to a longer simulation time

        Parameters
        ----------
        years :
            Extend the run by 'YYYY_mMM' time. If an integer is provided the run will be extended by this number of
            years. For example, to extend the run by 2 years and 6 months use format years='2_m06'.
        """

        self.start_time = add_time(f'{self.stop_year}_m{self.stop_month}', '0000_m01')
        self.stop_time = add_time(f'{self.stop_year}_m{self.stop_month}', years)
        self._setup_canesm_cfg(update_rtdiag=False)
        self._make_job_string()

    def submit_job(self):
        """
        submits the job to backend.

        Raises
        ------
        ValueError
            If the model has not been setup
        """
        if not self.is_setup:
            raise ValueError('the job must be setup before submitting')

        self.run_command('rsub ' + self.machine + ' ' + self.job_str)
