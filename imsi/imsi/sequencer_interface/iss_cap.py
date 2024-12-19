"""
Imsi shell sequencer (ISS)
===========================

The ISS is a simple, highly portable shell batch sequencer for running model simulations,
and built directly adjacent to the main imsi source. 

The ISS provides a simple time-looping mechanism to handle job resubmission, and supports
submission of downstream dependencies. The iss leverages knowledge from :mod:`imsi.scheduler_tools`
to support submissions to different batch schedulers. 
"""
# Should add an overall description of how ISS works. e.g. has a .simulation.time.state file,
# relies on job scripts to alter the resubmit, creates a listing dir in wrk_dir, etc, etc.

import sys
import os
from imsi.sequencer_interface.sequencers import Sequencer
from imsi.scheduler_interface.schedulers import create_scheduler, Scheduler
from imsi.config_manager.config_manager import Configuration, MachineFactory
import imsi.tools.simple_sequencer.sss as sss

class ImsiSimpleShellSequencerInterface(Sequencer):
    """
    The imsi shell sequencer cap
    """
    def setup(self,configuration: Configuration):
        # Update to include explicit paths to write files at.
        work_dir = configuration.get_unique_key_value('work_dir')
        if not os.path.isdir(work_dir):
            raise FileExistsError(f'The run working directory at {work_dir} does not exist')
        os.chdir(work_dir)

        listings_dir = os.path.join(work_dir, 'listings')
        if not os.path.isdir(listings_dir):
            os.mkdir(listings_dir)

        sequencer_dir = configuration.get_unique_key_value('sequencer_dir')
        if not os.path.isdir(sequencer_dir):
            os.mkdir(sequencer_dir)

    def config(self, configuration: Configuration):
        """
        Write files needed for the imsi shell sequencer, including
        the `.simulation.time.state` file, and the submission files
        for the model and diagnostics.
        """
        sequencer_dir = configuration.get_unique_key_value('sequencer_dir')
        if not os.path.isdir(sequencer_dir):
            os.mkdir(sequencer_dir)
        os.chdir(sequencer_dir)

        # Creates scheduler and SSS sequencer/job objects
        scheduler = create_scheduler(configuration.get_unique_key_value('scheduler'))
        shell_sequencer = create_shell_sequencer(configuration, scheduler)
        model_job = create_model_job(shell_sequencer, configuration)
        shell_sequencer.add_job(model_job)
        diag_job = create_diag_job(shell_sequencer, configuration)
        shell_sequencer.add_job(diag_job)
        # Configure the files on disk
        shell_sequencer.configure()

        # Save this sequencer object for later resuse
        shell_sequencer.save_to_json(os.path.join(sequencer_dir, '.iss.json'))
 
    def submit(self, configuration: Configuration):
        """Submits the job to the queue.
        Also checks that this command is being run from the location (machine)
        that was used for configuration.
        """
        sequencer_dir = configuration.get_unique_key_value('sequencer_dir')
        shell_sequencer = sss.SimpleShellSequencer.load_from_json(os.path.join(sequencer_dir, '.iss.json'))

        machine_name = configuration.get_subconfig('setup_params').get('parameters').get('machine_name', None)
        current_hostname = MachineFactory.get_hostname()

        # exploit - reconstruct the machines config so that we can exploit the functions
        # in MachineFactory
        machine_config = {machine_name: configuration.get_subconfig('machine')['parameters']}

        base_message = f"  run configured for: {machine_name}\n  submitting from: {current_hostname} "

        try:
            current_matched_machine = MachineFactory.find_matching_machine(machine_config)
            print(f"{base_message} ({current_matched_machine})\n")
        except NameError:
            sys.exit(f'imsi error: Not on the machine configured. Make sure you run imsi submit for iss on the requested machine:\n{base_message}\n')

        sequencer_dir = configuration.get_unique_key_value('sequencer_dir')
        shell_sequencer = sss.SimpleShellSequencer.load_from_json(os.path.join(sequencer_dir, '.iss.json'))
        shell_sequencer.run()

def create_shell_sequencer(configuration: Configuration, scheduler: Scheduler):
    '''Create a SimpleShellSequencer instance from a Configuration and Scheduler'''
    
    # Deal with cases where an ssh before submission is required. Don't love the try except,
    # but it is not defined for all machines. Could reconsider how this is done.
    try:
        submit_prefix=configuration.get_unique_key_value('submit_prefix') 
    except:
        submit_prefix=''
    extended_submission_command = submit_prefix + scheduler.submission_command

    return  sss.SimpleShellSequencer(
                runid=configuration.get_unique_key_value('runid'), 
                run_config_dir=configuration.get_unique_key_value('run_config_path'),  
                sequencer_config_dir=configuration.get_unique_key_value('sequencer_dir'),        
                sequencing_scratch_dir=configuration.get_unique_key_value('scratch_dir'),
                work_dir=configuration.get_unique_key_value('work_dir'),
                scheduler=scheduler,            
                scheduler_submission_command=extended_submission_command,              
            )

def create_model_job(shell_sequencer: sss.SimpleShellSequencer, configuration: Configuration):
    """
    Writes a model batch submission file for a given configuration and shell_sequencer.
    Decodes imsi configuration to meet the SSS interface. 
    """

    # Basically just define the exchange of parameters across the interface
    # In a sense, this is thrashing the data. We could just meet the interface of generate_simple_shell_sequencing_content
    # directly without these classes. Perhaps they are useful, but to be reconsider if is is helpful or just uncecessary.

    return sss.SSSjob(
        submission_script_fullpath=os.path.join(shell_sequencer.sequencer_config_dir, 
                                                f'imsi-submission-{shell_sequencer.runid}.sh'),
        job_identifier=f"canesm_{shell_sequencer.runid}",
        user_script_to_source=f"{configuration.get_unique_key_value('model_run_script')}",
        directives=configuration.machine.parameters['batch_commands'].get('directives',''),#.get_unique_key_value('directives'), # super poorly labelled/handled
        listing_prefix=os.path.join(shell_sequencer.work_dir, 'listings', f"imsi_run_canesm_{shell_sequencer.runid}"),
        dependencies=[f"{shell_sequencer.sequencer_config_dir}/imsi-postproc-{shell_sequencer.runid}.sh"],
        sequencing_dates_file=f"{os.path.join(configuration.get_unique_key_value('run_config_path'), 'model_submission_job_start-stop_dates')}",
        tracking_file=f"{shell_sequencer.sequencer_config_dir}/.simulation.time.state",
        time_counter='model-submission',
        clean_scratch=True
    )

def create_diag_job(shell_sequencer: sss.SimpleShellSequencer, configuration: Configuration):
    """
    Writes a model batch submission file for a given configuration and shell_sequencer.
    Decodes imsi configuration to meet the SSS interface. 
    """
    # Basically just define the exchange of parameters across the interface
    # In a sense, this is thrashing the data. We could just meet the interface of generate_simple_shell_sequencing_content
    # directly without these classes. Perhaps they are useful, but to be reconsider if is is helpful or just uncecessary.
    return sss.SSSjob(
        submission_script_fullpath=os.path.join(shell_sequencer.sequencer_config_dir, 
                                                f'imsi-postproc-{shell_sequencer.runid}.sh'),
        job_identifier=f"post-processing_{shell_sequencer.runid}",
        user_script_to_source=f"{configuration.get_unique_key_value('diagnostic_run_script')}",
        directives=configuration.machine.parameters['batch_commands'].get('diag_directives',''),# configuration.get_unique_key_value('directives'), # Was relying on default directives before. Need diag directives.
        listing_prefix=os.path.join(shell_sequencer.work_dir, 'listings', f"imsi_diag_canesm_{shell_sequencer.runid}"),
        dependencies=None,
        sequencing_dates_file=f"{os.path.join(configuration.get_unique_key_value('run_config_path'), 'postproc_submission_job_start-stop_dates')}",
        tracking_file=f"{shell_sequencer.sequencer_config_dir}/.simulation.time.state",
        time_counter='post-processing',
        clean_scratch=True
    )
