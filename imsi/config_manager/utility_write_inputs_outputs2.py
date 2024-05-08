import os
from typing import List
from config_manager import JsonConfigDatabase, ConfigManager
import shutil
from imsi.utils import replace_variables
from imsi import nml_tools

def write_shell_script(file_path: str, script_content: List[str], mode='a'):
    """Write shell script content to a file."""
    with open(file_path, mode) as f:
        f.write('\n'.join(script_content))

def create_config_dirs(run_config_dir: str, components: List[str]):
    """Create the run config dir and subdirectories for each component."""
    if os.path.exists(run_config_dir):
        print(f"**WARNING**: config dir exists, overwriting at {run_config_dir}")
        shutil.rmtree(run_config_dir)

    os.makedirs(run_config_dir)
    for component in components:
        os.makedirs(os.path.join(run_config_dir, component))

def process_component_configs(component_dict: dict, imsi_config_path: str, run_config_dir: str, shell_config: dict):
    """Process namelist/cppdef files into the run_config_dir and write shell files for use as model pre/post ludes
       (for getting input files, directory packing and saving outputs)
    """
    
    create_config_dirs(run_config_dir, component_dict.keys()) # setup the config_dir structure

    # process namelists/cpp files per component
    for component, component_config in component_dict.items():
        process_files_for_config(component, component_config, imsi_config_path, run_config_dir, 'cpp_defs')
        process_files_for_config(component, component_config, imsi_config_path, run_config_dir, 'namelists')

    # Write shell scripts for use in pre/post ludes
    write_shell_script(os.path.join(run_config_dir,'imsi_get_input_files.sh'), 
                       generate_input_script_content(component_dict, shell_config))    
    write_shell_script(os.path.join(run_config_dir,'imsi_directory_packing.sh'),
                       generate_directory_packing_content(component_dict))                   
    write_shell_script(os.path.join(run_config_dir, 'imsi_save_output_files.sh'),
                       generate_final_file_saving_content(component_dict))

def process_files_for_config(component: str, component_config: dict, imsi_config_path: str, run_config_dir: str, file_type: str):
    """Process namelist and cpp files for all components

    The original files are specified in the imsi "config_dir" specified for each
    component. Changes are made per file based on what is in the imsi model/experiment config.
    The results are written into the component subdirectories under run_config_dir
    """

    if not component_config:
        return

    os.chdir(os.path.join(run_config_dir, component))
    os.makedirs(file_type, exist_ok=True)
    component_config_path = os.path.join(imsi_config_path, 'models', component_config['config_dir'])

    for file_name, file_content in component_config[file_type].items():
        file_path = os.path.join(component_config_path, file_name)
        target_file_path = os.path.join(file_type, os.path.basename(file_name))

        if file_content:
            print(f"Updating {file_type}: {file_name}")

            # Perform file processing based on file type (e.g., cpp, namelist)
            # This logic can be extended for other file types as needed

            if file_type == 'cpp_defs':
                # Using update preserves comments in lines not altered.
                imsi.cpp_update(file_path, target_file_path, file_content)
            elif file_type == 'namelists':
               # Replace anything with {{X}} with Y, where X=Y from shell_config. e.g. runid goes into NEMO namelist
               # There is definitely a better way to do this. Requires variables exist in shell_config.
                vv = replace_variables(file_content, shell_config) 
                nml_tools.nml_update(file_path, target_file_path, vv)
            else:
                # Perform other processing or straight copy
                shutil.copyfile(file_path, target_file_path)
        else:
            shutil.copyfile(file_path, target_file_path)

def generate_input_script_content(component_dict: dict, shell_config: dict) -> List[str]:
    """Generate content for the input files script (to be called at runtime with access' etc)"""
    script_content = ["# Imsi created input file", "# Obtain executables and namelists"]

    for component, component_config in component_dict.items():
        if component_config:
            script_content.append(f'# Obtaining {component} inputs')

            # Obtain namelists
            component_namelist_dir = os.path.join(shell_config['WRK_DIR'], 'config', component, 'namelists')
            for namelist in component_config['namelists'].keys():
                component_namelist_path = os.path.join(component_namelist_dir, namelist)
                script_content.append(f"cp {component_namelist_path} .")

            # Obtain executables
            component_exe_path = os.path.join(shell_config['EXEC_STORAGE_DIR'], component_config["exec"])
            script_content.append(f"cp {component_exe_path} .")

            # Obtain files listed in component 'input_files' config
            if 'input_files' in component_config:
                for k, v in component_config['input_files'].items():
                    if not v:
                        raise ValueError(f"\n\n ** No input file is specified for the required input {k} by component {component}. \n\n")    
                    script_content.append(f"access {k} {v}")

    return script_content

def generate_directory_packing_content(component_dict: dict) -> List[str]:
    """Generate directory packing commands based on content in an imsi "components" config, to be called post model run"""
    packing_content = ["# Imsi created directory packing list"]

    for component, component_config in component_dict.items():
        if component_config and 'directory_packing' in component_config:
            packing_content.append(f'# Directory packing for: {component}')
            for source_dir, target_dir in component_config['directory_packing'].items():
                packing_content.append(f'csf_mv_files_to_dir "{source_dir}" "{target_dir}"')

    return packing_content
    
def generate_final_file_saving_content(component_dict: dict) -> List[str]:
    """Generate all required saved commands for final outputs based on an imsi "components" config (dict) to be called
    post model run and post directory packing"""
    saving_content = ["# Imsi created output files"]

    for component, component_config in component_dict.items():
        if component_config and 'output_files' in component_config:
            saving_content.append(f'# Saving files/dirs from: {component}')
            for file_name, target_dir in component_config['output_files'].items():
                saving_content.append(f'save {file_name} {target_dir}')

    return saving_content

if __name__ == "__main__":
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

    run_config_dir=os.path.join(shell_config['WRK_DIR'], 'config2')
    process_component_configs(component_dict, imsi_config_path='/home/swartn/canesm/imsi-config/', 
                              run_config_dir=run_config_dir, 
                              shell_config=shell_config)
