from imsi.utils.dict_tools import flatten, replace_curlies_in_dict
from imsi.utils.general import get_date_string
from imsi.time_manager.time_manager import SimulationTime
import copy

def generate_timers_config(full_config_dict: dict) -> dict:
    """Generate lists of timer variables for various jobs, to be written out and used
    downstream. Specifically returns start and stop lists for the model outer loop (job submission),
    model internal loop (within jobs), and the postproc loop. 


    Parameters:
        full_config_dict (dict ) : the configuration instance as a dict
    
        Return:
         timer_lists : dict with key=timer_name (e.g. run_start_time) and value=list of times
    """
    # There are two big issues here to be resolved
    # 1. There is repetition of creating SimulationTime instance, with shell_config_parameters
    # 2. This occurs because this should be set upstream in config_manager, but how precisely to
    # populate templates has not really been properly figured out yet.

    # The details of these timers might need to change (e.g. for different sequencers or even flows), 
    # and others could easily be added by referring to the time_manager "_generate_job_start_end_date_lists" 
    # function. In fact, those calls might really belong here.

    full_config_dict = copy.deepcopy(full_config_dict) # avoid accidentally modifying upstream mutable dict

    sequencing_config = full_config_dict.get('sequencing')
    sequencing_config = replace_curlies_in_dict(sequencing_config, full_config_dict)

    # Use the time_manager module to get detailed timers for insertion into shell_parameters
    sim_timers = SimulationTime.from_kwargs(**sequencing_config['parameters']['run_dates'])
    tvars  = sim_timers._format_time_vars()
    
