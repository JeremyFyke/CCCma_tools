"""
sequencers
===========

Provide a generic sequencer class, as an interface for dedicated sequencer sub-classes. This allows imsi to interface with multiple underlying
sequencers.
"""
import shutil
import os
from imsi import git_tools
import subprocess
from imsi.utils import get_date_string

#from imsi import iss # big enough to put in its own module.

def assign_sequencer(seq_name, sim):
    """
    Create and return a sequencer object
    """
    supported_sequencers = {
        'iss' : imsi_sequencer_iss(sim),
        'maestro' : imsi_sequencer_maestro(sim)
    }

    if seq_name in supported_sequencers:
        return supported_sequencers[seq_name]
    else:
        raise ValueError(f"Specified sequencer {seq_name} not supported in imsi. Supported sequencers are: " +
                          ", ".join(supported_sequencers.keys()))

class imsi_sequencer():
    """
    A class that absracts properties for interacting  with different sequencers.

    In principle this class should provide the interface to imsi data, and any
    common required functions. Sub-classes for specific sequencers should then
    make use of the data, and provide all of the own specifically required methods.

    The sequencer specific implementation should expose back, through this interface,
    things such as the run command, etc.
    """
    def __init__(self, sim):
        self.sim = sim # Provides access to all imsi contained data
    
    def setup(self):
        """
        Any steps needed to setup the sequencer, including
        cloning source and creating any directories
        """
        raise NotImplementedError("sequencer config method must be defined")

    def config(self):
        """
        Steps needed to configure sequencer files based on updated imsi
        input. Examples might include editing resource files.
        """
        raise NotImplementedError("sequencer config method must be defined")

    def submit(self):
        """
        Steps needed to configure sequencer files based on updated imsi
        input. Examples might include editing resource files.
        """
        raise NotImplementedError("sequencer submit method must be defined")

class imsi_sequencer_maestro(imsi_sequencer):
    """
    The maestro sequencer cap
    """
    def __init__(self, simulation):
        super().__init__(simulation)
        self.sequencer = 'maestro'

    def setup(self, maestro_repo="git@gitlab.science.gc.ca:rcs001/canesm_maestro_suite.git", maestro_ver="suite-restructure"):
        """
        Any steps needed to setup the sequencer, including
        cloning source and creating any directories
        """
        # Here clone the required maestro repo. Source and location to be made flexible.
        git_tools.clone(maestro_repo, 'maestro-suite', ver=maestro_ver, recursive=False)

        # Make maestro dirs
        for dir in ['hub', 'logs', 'sequencing', 'stats', 'listings']:
            os.mkdir(dir)

        # copy or link required files from the maestro dir
        os.symlink(os.path.join('maestro-suite', 'modules'), './modules')
        os.symlink(os.path.join('maestro-suite', 'resources'), './resources')
        shutil.copyfile(os.path.join('maestro-suite', 'experiment.cfg'), 'experiment.cfg')
        
        # Some configuration
        subprocess.run(["makelinks", "-f"])

    def config(self):
        """
        Steps needed to configure sequencer files based on updated imsi
        input. Examples might include editing resource files.
        """
        pass
        # Should add here required configuration transfer from imsi to maestro
        # This would include things such as setting resources, timers, runid, etc.
        # Basically, anything configurable in maestro.
        #raise NotImplementedError("sequencer config method must be defined")

    def submit(self):
        """
        Steps needed to configure sequencer files based on updated imsi
        input. Examples might include editing resource files.
        """
        raise NotImplementedError("sequencer submit method must be defined")

class imsi_sequencer_iss(imsi_sequencer):
    """
    The imsi shell sequencer cap
    """
    def __init__(self, simulation):
        super().__init__(simulation)
        self.sequencer = 'iss'    

    def setup(self):
        pass

    def config(self):
        """
        Write files needed for the imsi shell sequencer
        """
        # Update to include explicit paths to write files at.
        os.chdir(os.path.join(self.sim.run_config['work_dir'], 'config'))
        self.__write_time_parameters()
        # Write file with model run commands from machine config
        # This is called within a more generic model run script
        # copied directly below.
        self.__write_run_cmd_file()

        # Possibly this should be inside a config for the whole coupled model?
        # In other words, files to extract should be listed in a json, not hardcoded.
        shutil.copyfile(os.path.join(self.sim.imsi_config_path, 'models', self.sim.model_config['model_run_script']),
                        self.sim.model_config['model_run_script'])
        
        shutil.copyfile(os.path.join(self.sim.imsi_config_path, 'diagnostics', self.sim.model_config['diagnostic_run_script']),
                        self.sim.model_config['diagnostic_run_script'])

        os.chdir(self.sim.run_config['work_dir'])
        self.__write_submission_file()
        self.__write_diag_submission_file()

    def submit(self):
        self.__run()

    def __write_time_parameters(self):
        """
        This creates a .simulation.time.state file for the simulation, that contains
        time variable definitions required by downstream shell scripting.
        """
        # Contrived to make compile_canesm.sh work. Should be deprecated.
        with open(f'.simulation.time.state', 'w') as f: #_{self.machine}_{self.compiler}
            f.write("# Imsi created shell timing file\n")
            f.write(f"export START_YEAR={self.sim.compset_config['start_year']}\n")
            f.write(f"export END_YEAR={self.sim.compset_config['end_year']}\n")
            f.write(f"export CURRENT_YEAR={self.sim.compset_config['start_year']}\n")
            f.write(f"export DIAG_YEAR={self.sim.compset_config['start_year']}\n")
            #f.write(f"IMSI_RESUBMIT=FALSE\n")

    def __write_path_configration(self):
        def write_mk_and_link(path, f):
            f.write(f"mkdir -p {path}\n")
            f.write("mkdir -p ${WRK_DIR}/hub ; cd ${WRK_DIR}/hub\n")
            f.write(f"ln -s {path} .\n")

        with open(f'path_configuration.sh', 'w') as f: 
            f.write("# Imsi created path config file\n")
            datestr = get_date_string()
            f.write(f"# Created for machine: {self.sim.machine} on date: {datestr}\n")
            write_mk_and_link("$EXEC_STORAGE_DIR", f)
            write_mk_and_link("$RUNPATH", f)


    def __write_run_cmd_file(self):
        """Only for testing. Should potentially be put directly into the run file?
        """
        with open(f'imsi-model-run.sh', 'w') as f:
            f.write("#!/bin/bash\n")
            for cmd in self.sim.machine_config["run_commands"]:
                f.write(f"{cmd}\n")

    def __write_submission_file(self):
        """
        Writes a basic shell submission file (current pbs or slurm),
        with resubmission logic, relying on config/.simulation.time.state
        time tracking.  
        This is effectively a bootstraped imsi/shell sequencer. 
        """
        user_script_to_source = f"{self.sim.run_config['work_dir']}/config/{self.sim.model_config['model_run_script']}"
        directives = self.sim.machine_config["batch_commands"]["directives"]
        diag_dependency = f"{self.sim.run_config['work_dir']}/imsi-diagnostics-{self.sim.run_config['runid']}.sh"
        self.sim.scheduler.write_simulation_sequencing_file(script_name=f'imsi-submission-{self.sim.run_config["runid"]}.sh',
                                                        job_identifier='run-canesm', user_script_to_source=user_script_to_source,
                                                        directives=directives, dependencies=[diag_dependency], cycle_flag="IMSI_RESUBMIT")

    def __write_diag_submission_file(self):
        """
        Writes a basic shell submission file for diagnostics.
        """
        user_script_to_source = f"{self.sim.run_config['work_dir']}/config/{self.sim.model_config['diagnostic_run_script']}"        
        self.sim.scheduler.write_simulation_sequencing_file(script_name=f'imsi-diagnostics-{self.sim.run_config["runid"]}.sh',
                                                        job_identifier='diag-canesm', user_script_to_source=user_script_to_source,
                                                        cycle_flag="DIAG_RESUBMIT")

    def __run(self):
        """
        Submits the runs batch job to the queue. Could be configured to interface with
        different sequencers in the future as needed.
        """
        os.chdir(self.sim.run_config['work_dir'])
        cmd = self.sim.scheduler.submission_command
        subprocess.run([cmd, f"imsi-submission-{self.sim.run_config['runid']}.sh"])