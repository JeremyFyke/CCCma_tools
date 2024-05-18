# Pure test to see if we can use the config_manager to do something.
# i.e. create a way to use the config manager in downstream utilities

from imsi.utils.dict_tools import flatten, recursive_lookup, replace_variables
from imsi.utils.general import get_date_string

import copy
import re

# TODO: better deal with paths/dirs. Remove assumptions and ad hoc creations.
#      - instead explicitly pass locations/paths to write files, or to copy things to

def set_shell_config(shell_config_template: dict, full_config_dict: dict) -> dict:
    """Set shell parameters based on shell_config.json and internal imsi variables
    Parameters:
        shell_config_template : dict
           A template of the shell config, from the database (contains {{}} enclosed strings to be replaced)
        
        full_config_dict : dict
            The full configuration as a single dictionary, which will be searched for key=value in order to
            do the replacements in the template above
    """
    # This should possibly be in the config_manager, as technically it is setting a config, not
    # just creating the shell interface. On the other hand, this is pretty specific to the 
    # parameters required by shell downstream. More generall the broader
    # use of templates (beyond just shell_config) could be explored. Implicitly other "shell_" functions
    # are defining a type of template (e.g. for computational_env), but `shell_config` is the
    # only template explicitly defined in the imsi upstream configuration database.

    # This provides a general way to create a shell parameters file, built up from variables
    # defined somewhere in the imsi configuration. Its reliance on unique keys could be problematic, and the parsing
    # might lead to issues. Works in basic testing, however the robustness will need to be assessed in the wild.
    # Since we will set shell_config below, we need to first clear it, because it might already contain info
    # raw mapping of imsi to shell variables defined in shell_config.json
    # i.e. raw_shell_config is a template, containing {{var}}, where <var> is to be replaced
    raw_shell_config = copy.deepcopy(shell_config_template) 
    full_config_dict = copy.deepcopy(full_config_dict) # avoid accidentally modifying upstream mutable dict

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

    # This adds selected information from each component to the list of shell parameters, include exe names and MPI sizes.
    # Having this accessing of the values inside the dict reflects substantial coupling!
    for component, component_config in full_config_dict['merged_model_experiment']['components'].items():
        if "exec" in component_config.keys():
            local_shell_config[f'{component}_EXEC'] = component_config["exec"]
        if "resources" in component_config.keys():
            # assumes both mpiprocs and ompthreads are present
            local_shell_config[f'{component}_MPIPROCS'] = component_config["resources"]["mpiprocs"]
            local_shell_config[f'{component}_OMPTHREADS'] = component_config["resources"]["ompthreads"]
        if "config" in component_config.keys():
            local_shell_config[f'{component}_CONFIG'] = component_config["config"]

    return local_shell_config 

def generate_shell_parameters(shell_config: dict):
    """
    This creates a shell_parameters file contents for the simulation, that contains
    variable definitions required by downstream shell scripting. What appears in 
    this file is defined by the "shell_config" template in the imsi json.

    Here we just generate and return a list of strings, that will be written
    to file elsewhere using a common tool.
    """                
    shell_config = copy.deepcopy(shell_config)

    shell_parameters_content = list()
    shell_parameters_content.append("# Imsi created shell environment file\n")
    datestr = get_date_string()
    #f.write(f"# Created for the compiler: {self.compiler} on machine: {self.machine} on date: {datestr}\n")
    for k,v in shell_config.items():
        shell_parameters_content.append(f'export {k}={v}\n')
    return shell_parameters_content

def generate_flattened_config(full_config_dict: dict):
    """
    This creates a far more extenives shell parameters file content for the simulation, that contains
    every variable defined in the imsi configuration.

    The idea is not to practically use this, but to demonstrate it could be possible
    to make a clean break and do anything in shell downstream of this.

    Here we just generate and return a list of strings, that will be written
    to file elsewhere using a common tool.
    """                
    flattened_config = flatten(copy.deepcopy(full_config_dict))
    flattened_config_contents = list()

    flattened_config_contents.append("# Imsi created file\n")
    datestr = get_date_string()
    #f.write(f"# Created for the compiler: {self.compiler} on machine: {self.machine} on date: {datestr}\n")
    for k,v in flattened_config.items():
        flattened_config_contents.append(f'export {k}={v}\n')
    
    return flattened_config_contents

if __name__ == "__main__":
    pass