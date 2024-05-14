from imsi.utils.dict_tools import flatten
from imsi.shell_interface.shell_interface_utilities import get_date_string

def generate_diag_parameters_content(diag_config):
    """
    This creates content for the diag_parameters file for the simulation, that contains
    variable definitions required by downstream shell scripting.
    Currently this is just a pure propagation of variables from the diagnostic
    config. Ultimately, the interaction of imsi with diagnostics needs to be refined.
    """
    diag_parameters_content = list() # to populate with strings and return

    # We are making the hard assumption that there are not duplicated keys.
    # If there are, earlier ones will be overwritten with later ones.
    flat_diag_config = flatten(diag_config, sep='>')
    flat_diag_config_onekey = {}
    for k, v in flat_diag_config.items():
        key = k.split('>')[-1]
        flat_diag_config_onekey[key] = v
    
    diag_parameters_content.append("# Imsi created diag environment file\n")
    datestr = get_date_string()
    diag_parameters_content.append(f"# Created on date: {datestr}\n")
    for k, v in flat_diag_config_onekey.items():
        if isinstance(v, list): # normally best to avoid this to allow duck typing. Need to think more.
            var_string = f'"{" ".join(v)}"' # This joins lists, but does nothing to existing strings. It will not work correctly 
                                            # for a dict (but should not get one) or for an int, etc.
        else:
            var_string = v
        diag_parameters_content.append(f'export {k}={var_string}\n')
    return diag_parameters_content