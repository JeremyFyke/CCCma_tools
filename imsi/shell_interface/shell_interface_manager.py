'''
Generates the shell interface to the modelling system.

In general this means creating a "config" directory with various files that the
model and downstream utilities ingest, such as namelists, and shell_parameters files.
'''
from imsi.config_manager import config_manager as cm
from imsi import shell_interface as si
import os

# Main manager function
def build_config_dir(db: cm.ConfigDatabase, configuration: cm.Configuration):
    '''Composition function to manange the build the config directory with appropriately parsed content'''
    # The arugements should be reevaluated.

    # Unpacking for ease of reuse below.
    # Obviously having to know what these are represent some coupling. Whether it is reducable is always a good question.
    config_dict = configuration.full_config_dict
    component_dict = config_dict['experiment']['components']
    imsi_config_path = config_dict['imsi_config_path']
    run_config_path = config_dict['run_config_path']

    # 1. Create config directory structure
    si.shell_interface_utilities.create_config_dirs(run_config_path, 
                                                    component_dict.keys()) # setup the config_dir structure

    # 2. shell_parameters files
        # Almost certainly should be done in config_manager, not here.
        # The fact that the db is used here and not elsewhere indicates this.
        # Like the db should only be used in the config not the interfaces, while the 
        # configuration itself is used in the interfaces. i.e. the Configuration is the SSOT
    shell_config = si.shell_config_parameters.set_shell_config(db.get_config('shell_config'), config_dict)
    
        # this writes the shell_parameters files
    si.shell_interface_utilities.write_shell_script(os.path.join(run_config_path,'shell_parameters'), 
                       si.shell_config_parameters.generate_shell_parameters(shell_config))        

        # example of how this could be the end point for imsi and shell utlities could take over
        # That would be a failure, but is nonetheless possible. In this case, imsi could only be used
        # to ingest data from jsons and do the basic inheritance, but not really much else.
        # If nothing else, what this provides is super consistent variable naming in the system
        # but also of course, the json organization. So even this would be an improvement on
        # what we have, but would be a bit underwhelming given the potential for embracing
        # python based utilities that can leverage the power of the data structures more effectively.
    si.shell_interface_utilities.write_shell_script(os.path.join(run_config_path,'comprehensive_shell_parameter_example'), 
                       si.shell_config_parameters.generate_flattened_config(config_dict))        

    #3. Write computational env / compilation files 
        # (to be refactored using common writing functions and to more explicitly specify paths etc)
    si.shell_interface_utilities.write_shell_script(os.path.join(run_config_path,'computational_environment'), 
                       si.shell_comp_environment.generate_computational_environment(configuration))        

    si.shell_interface_utilities.write_shell_script(os.path.join(run_config_path,'compilation_template'), 
                       si.shell_comp_environment.generate_compilation_template(configuration))    

    # 4. This does the processing of namelists and cpp files, taking in reference
    #     versions and modifying them according to changes listed in component_config

        # args passed to be re-evaluated. For example, could extract paths out of config_dict lower down (but more coupling)
    
        # process namelists/cpp files per component
    for component, component_config in component_dict.items():
        si.shell_inputs_outputs.process_model_config_files(component, component_config, 
                                                           imsi_config_path, run_config_path, 
                                                           'cpp_defs', shell_config=shell_config)
        si.shell_inputs_outputs.process_model_config_files(component, component_config, 
                                                           imsi_config_path, run_config_path, 
                                                           'namelists', shell_config=shell_config)
    
    # 5. Write shell scripts for use in pre/post ludes
        # Could split this by component and join with above for loop
    # Input files (prelude)
    si.shell_interface_utilities.write_shell_script(os.path.join(run_config_path,'imsi_get_input_files.sh'), 
                       si.shell_inputs_outputs.generate_input_script_content(component_dict, shell_config))    
    # directory packing in postlude
    si.shell_interface_utilities.write_shell_script(os.path.join(run_config_path,'imsi_directory_packing.sh'),
                       si.shell_inputs_outputs.generate_directory_packing_content(component_dict))                   
    # final saving in postlude
    si.shell_interface_utilities.write_shell_script(os.path.join(run_config_path, 'imsi_save_output_files.sh'),
                       si.shell_inputs_outputs.generate_final_file_saving_content(component_dict))
    
    # 6. Write diag_parameters
    diag_config =  config_dict["diagnostics"]
    si.shell_interface_utilities.write_shell_script(os.path.join(run_config_path, 'diag_parameters'),
                       si.shell_diag_parameters.generate_diag_parameters_content(diag_config))

if __name__ == '__main__':
    # For testing purposes
    # In the wild, would be used via the imsi CLI and associated setup flow

    # create a DB / cm 
    db = cm.JsonConfigDatabase(imsi_config_path='/home/swartn/canesm/imsi-config/')
    config_manager = cm.ConfigManager(db)
    configuration = config_manager.create_configuration(model_name='canesm51_p1',
                                                        experiment_name='cmip6-historical',
                                                        machine_name='niagara',
                                                        )
    # As dicts are mutable, doing this is not a copy, it is just a reference to the 
    # full_config_dict in the object
    config_dict = configuration.full_config_dict

    # Mock in user/run info that would have been received during setup
    # should be moved into the Configuration object, probably as a sub-object 
    # like `selections` or something.
    # Note we also need to add the diag config
    config_dict['runid'] = 'ncs001'
    config_dict['work_dir'] = '/home/swartn/imsi/imsi/config_manager'
    config_dict['run_config_path'] = os.path.join(config_dict['work_dir'], 'config2') # by convention. Could make it settable.
    config_dict['source_path'] = '/home/path'
    config_dict['imsi_config_path'] ='/home/swartn/canesm/imsi-config/'

    build_config_dir(db, configuration)

