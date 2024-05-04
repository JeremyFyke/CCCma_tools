# Pure test to see if we can use the config_manager to do something.
# i.e. create a way to use the config manager in downstream utilities

from config_manager import Configuration, JsonConfigDatabase, ConfigManager
from imsi.utils import get_date_string, flatten, recursive_lookup, replace_variables
import copy
import collections
import re
import json

def set_shell_config(shell_config_template: dict, full_config_dict: dict) -> dict:
    """Set shell parameters based on shell_config.json and internal imsi variables
    Parameters:
        shell_config_template : dict
           A template of the shell config, from the database (contains {{}} enclosed strings to be replaced)
        
        full_config_dict : dict
            The full configuration as a single dictionary, which will be searched for key=value in order to
            do the replacements in the template above
    """
    # This provides a general way to create a shell parameters file, built up from variables
    # defined somewhere in the imsi configuration. Its reliance on unique keys could be problematic, and the parsing
    # might lead to issues. Works in basic testing, however the robustness will need to be assessed in the wild.
    # Since we will set shell_config below, we need to first clear it, because it might already contain info
    # raw mapping of imsi to shell variables defined in shell_config.json
    # i.e. raw_shell_config is a template, containing {{var}}, where <var> is to be replaced
    raw_shell_config = copy.deepcopy(shell_config_template) 
    
    local_shell_config = {} # tmp structure to collect replacements
    # For each line of the template, look for {{variable}} to be replaced.
    for k, v in raw_shell_config.items():
        # Find all strings enclosed in double braces {{}}.
        used_keys = re.findall(r'\{\{(.+?)\}\}', v)
        if not used_keys:
            # i.e. no variables to be replaced, so just keep the original key=value from the template
            local_shell_config[k] = v
        else:
            # There are one or more {{variable}} found to be replaced. Loop over each of these, and then
            # look through the rest of the config to try and find a matching key==variable and do the replacement.
            
            format_dict = {} # dictionary, where for each key (variable) we assign the unique imsi config value
            for key in used_keys:
                # This is searching the whole imsi config for a match for key (variable)
                result = set(list(recursive_lookup(key, full_config_dict)))
                if len(result) !=1:
                    # No results or no unique results
                    # No unique results is a major challenge. But resolving this would require specifying more information
                    # than just {{variable}}. For example, something like "input_files" which appears in the configs for
                    # each model would not be unique. So far, we only need to search for uniquely defined values.
                    raise ValueError(f"Could not find a unique imsi definition of {v}")
                else:
                    format_dict[key] = result.pop() # assign the uniquely found value from the config in the placeholder dict
                  
            local_shell_config[k] = replace_variables(raw_shell_config[k], format_dict) # Carry out the actual replacements on the template COPY!
    
    return local_shell_config 

if __name__ == "__main__":
    # Create a test configuration and use it to write the computational environment file
    db = JsonConfigDatabase(imsi_config_path='/home/swartn/canesm/imsi-config/')
    config_manager = ConfigManager(db)
    configuration = config_manager.create_configuration(model_name='canesm51_p1',
                                                        experiment_name='cmip6-historical',
                                                        machine_name='niagara',
                                                        )
    print(configuration.machine.name, configuration.experiment.name)
    config_dict = configuration.full_config_dict
    config_dict['runid'] = 'ncs001'
    config_dict['work_dir'] = '/home/path'
    config_dict['source_path'] = '/home/path'
    shell_config = set_shell_config(db.get_config('shell_config'), config_dict)
    print(json.dumps(shell_config, indent=2))