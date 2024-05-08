from config_manager import Configuration, JsonConfigDatabase, ConfigManager
from imsi.utils import get_date_string, replace_variables
import os
import json
import imsi
import shutil
from imsi import nml_tools

# TODO: better deal with paths/dirs. Remove assumptions and ad hoc creations.
#      - instead explicitly pass locations/paths to write files, or to copy things to
#      - use a common file writer utlity function and pass it list

def write_to_file(file_path: str, lines: list, mode='a'):
    '''Write list of lines to a file'''
    with open(file_path, mode) as f:
        f.write('\n'.join(lines))

def create_config_dirs(run_config_dir: str, components: list):
    '''Create the run config dir and subdirectories for each component. '''
    if os.path.exists(run_config_dir):
        print(f"**WARNING**: config dir exists, overwritting at {run_config_dir}")
        shutil.rmtree(run_config_dir)

    os.mkdir(run_config_dir)
    os.chdir(run_config_dir)
    for component in components:
        os.mkdir(os.path.join(run_config_dir, component))

def process_cppdefs_4_config(component_dict, imsi_config_path, run_config_dir):
    ''' Extract and update required cpp files on a component by component basis
        and place them in the run config directory.

        The original files are specified in the imsi "config_dir" specified for each
        component. Changes are made per file based on what is in the imsi model/experiment config.
    '''
    for component, component_config in component_dict.items():    
        os.chdir(os.path.join(run_config_dir,component))
        print(f'Configuring {component}')
        if component_config:
            component_config_path = os.path.join(imsi_config_path, 'models', component_config['config_dir'])
            os.mkdir('compilation')
            for k,v in component_config['cpp_defs'].items():
                if v:
                    # Using update preserves comments in lines not altered.
                    imsi.cpp_update(os.path.join(component_config_path, k), os.path.join('compilation', os.path.basename(k)), v)
                else:
                    # Just straight copy them
                    shutil.copyfile(os.path.join(component_config_path, k), os.path.join('compilation', os.path.basename(k)))    

def process_namelists_4_config(component_dict: dict, shell_config: dict, run_config_dir: str, imsi_config_path: str):
    '''Extract (from repo config) and process namelist files to make replacements and place them in the run config
      dir under {component}/namelists.
      
      The original files are specified in the imsi "config_dir" specified for each
      component. Changes are made per file based on what is in the imsi model/experiment config.
    '''
    for component, component_config in component_dict.items():
        if component_config:
            os.chdir(os.path.join(run_config_dir,component))
            os.mkdir('namelists')
            #os.chdir('namelists')
            component_config_path = os.path.join(imsi_config_path, 'models', component_config['config_dir'])

            for k,v in component_config['namelists'].items():
                if v:
                    #if verbose:
                    print(f"Updating namelist: {k}")

                    # Replace anything with {{X}} with Y, where X=Y from shell_config. e.g. runid goes into NEMO namelist
                    # There is definitely a better way to do this. Requires variables exist in shell_config.
                    vv = replace_variables(v, shell_config) 
                    # Reads, update and write out namelist
                    nml_tools.nml_update(os.path.join(component_config_path, k), os.path.join('namelists', os.path.basename(k)), vv)
                else:
                  # Just straight copy them
                    print(os.getcwd())
                    shutil.copyfile(os.path.join(component_config_path, k), os.path.join('namelists', os.path.basename(k)))
        
def write_get_input_files(component_dict: dict, exec_storage_dir: str, wrk_dir: str):
    # *** This  is a perfect xample of a scripting utility that should be separated from configuration***
    # THE WRITING BELOW IS NOT DRY. COULD BE CONDENSED. 
    # This creates a shell script to get this namelist/exe and input files. It could be its own function.
    with open(f'imsi_get_input_files.sh', 'a') as input_f:
        input_f.write(f"# Imsi created input file \n") 
        # These are static files (i.e. exes and namelists, which live in the bin and config dirs)
        # Obtain listed executables and namelists for each component from the bin / config dirs
        # Note here were are looping to create the info, but for inputs etc we previously created
        # stand alone shell scripts. Could be done here too.
        input_f.write("# Obtain executables and namelists \n")   
        for component, component_config in component_dict.items():
            if component_config:
                input_f.write(f'# Obtaining {component} inputs \n')
                
                # namelists
                # There is a configuration by convention assumption here that config directory
                # with a namelists subdirectory exists under wrk_dir
                component_namelist_dir = os.path.join(wrk_dir, "config", component, "namelists")
                for namelist in component_config['namelists'].keys():
                    component_namelist_path = os.path.join(component_namelist_dir, namelist)
                    input_f.write(f"cp {component_namelist_path} . \n") 
                
                # EXEs
                component_exe_path = os.path.join(exec_storage_dir, component_config["exec"])
                input_f.write(f"cp {component_exe_path} . \n") 
                
                # These are dynamic files specified in the "input files of each component"
                input_f.write("\n# Obtain files listed in component 'input_files' config \n")
        
                if 'input_files' in component_config.keys():
                    for k,v in component_config['input_files'].items():
                        if not v:
                            raise ValueError(f"\n\n ** No input file is specified for the required input {k} by component {component}. \n\n")    
                        input_f.write(f"access {k} {v} \n")

def write_directory_packing(component_dict, packing_file='imsi_directory_packing.sh'):
    '''Write a directory packing file based on resolved component dict '''
    # List of lines that will appear in the file
    packing_content_list = ["# Imsi created directory packing list"]
    # Loop over components and write all packing commands
    for component, component_config in component_dict.items():
        if component_config and 'directory_packing' in component_config:
            packing_content_list.append(f'# Directory packing for: {component}')
            for k, v in component_config['directory_packing'].items():
                packing_content_list.append(f'csf_mv_files_to_dir "{v}" "{k}"')
    write_to_file(packing_file, packing_content_list, mode='w')


def write_final_file_saving(component_dict, saving_file='imsi_save_output_files.sh'):
    '''Write a file with all required saved commands for final outputs based on resolved component dict '''
    # List of lines that will appear in the file
    saving_content_list = ["# Imsi created output files"]
    # Loop over components and write all save commands
    for component, component_config in component_dict.items():
        if component_config and 'output_files' in component_config:
            saving_content_list.append(f'# Saving files/dirs from: {component}')
            for k,v in component_config['output_files'].items():
                saving_content_list.append(f'save {k} {v}')
    write_to_file(saving_file, saving_content_list, mode='w')

if __name__ == "__main__":
    # Create a test configuration and use it to write the computational environment file
    # Note, IRL, this will be done once by the setup
    db = JsonConfigDatabase(imsi_config_path='/home/swartn/canesm/imsi-config/')
    config_manager = ConfigManager(db)
    configuration = config_manager.create_configuration(model_name='canesm51_p1',
                                                        experiment_name='cmip6-historical',
                                                        machine_name='niagara',
                                                        )
    print(configuration.machine.name, configuration.experiment.name)
    config_dict = configuration.full_config_dict
    config_dict['runid'] = 'ncs001'
    config_dict['work_dir'] = '/home/swartn/imsi/imsi/config_manager'
    config_dict['source_path'] = '/home/path'
    from utility_write_shell_config import set_shell_config
    shell_config = set_shell_config(db.get_config('shell_config'), config_dict)
    component_dict = config_dict['experiment']['components']

    # TODO: Improve the args passed to these functions.
    # At least they are broken down into functions, as opposed to the previous monolith though!
    write_final_file_saving(component_dict, saving_file='imsi_save_output_files.sh')
    write_directory_packing(component_dict, packing_file='imsi_directory_packing.sh')
    write_get_input_files(component_dict, shell_config['EXEC_STORAGE_DIR'], shell_config['WRK_DIR'])
    create_config_dirs(os.path.join(shell_config['WRK_DIR'], 'config'), component_dict.keys())
    process_cppdefs_4_config(component_dict, imsi_config_path='/home/swartn/canesm/imsi-config/', 
                             run_config_dir=os.path.join(shell_config['WRK_DIR'], 'config'))
    process_namelists_4_config(component_dict, shell_config, os.path.join(shell_config['WRK_DIR'], 'config'),
                               imsi_config_path='/home/swartn/canesm/imsi-config/')