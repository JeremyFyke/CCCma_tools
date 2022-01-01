"""Main module."""
import json
import collections.abc
import os
import pprint
import glob
import fnmatch
import shutil
import re
import datetime
from collections import OrderedDict
import shutil
import subprocess
import sqlite3
import pickle
import sys
from datetime import datetime

# Below are local modules
from imsi import git_tools
from imsi import nml_tools

"""
TODO:

- Deal with restarts more like in the traditional CanESM5 way.

- Simplify the run script in CanESM. In the imsi submission job, tack on additional known tasks, such as packing and saving.

- Options and selections
   - Add functionality to print specific configs from the CLI. Introduce functionality to show and select/apply options (see list and set).
   - Add functionality to modify things after initial setup (see: set & update)
   - Need diagnostic and sequencing options.
   - Handling local specifications of files, e.g. restarts and also locally defined forcing files

- Structural / core coding issues
   - How set use "internal" imsi variables in configuration?
      - e.g. setting "cn_exp" in namelist to "$runid".

      for k in imsi_main.flatten(vars(sim), sep='/').keys():
        ...:     if 'shell' in k:
        ...:         print(k)

   - Maybe try to come up with a way to "apply" a defined shell function to some kind of imsi list
      - e.g. - packing of files into directories.
             - "save" of input_files

   - Within the CanESM framework, a central issue is defining some kind of global time parameters
    that are used consistently throughout components. 

- Supported experiments / tests
   - test abrupt-4xCO2 experiment
   - Configure historical and amip experiments
   - check compiler flags for bit identity

- Testing
   - non existant but required
   - possibly use json schema to verify that a models imsi config files are valid (https://json-schema.org/)
   - ** SCHEMA can also be used for documentation of the fields. This is VITAL**
   - Try to derive other tests at the unit level as far as possible.

- Consistency:
   - Make subcomponent names in canesm imsi config structure match those used in the imsi jsons (i.e. use CanAM not atm)
   - Make sure experiments define only experiment necessary fields, whearas more general fields ie. mpi are defined at the model level.
   - In general try to make sure there is a universal method and approach of inheritance / updating
      - specifically make machine config act more like compiler config
      - Make the shell parameters file less arbitrary

- machine / run / scheduling commands
   - Generalize the submission scripting and specification of resources (partly done for slurm and pbs but can be improved)
   - Move model run command to model from machine config. In machine config include some other info like cpuspernode.
      - Note this is difficult because there is a cross dependency between model and machine


Introduce utils to achieve some tasks, possibly including tools to:
   - Be able to adjust counters (?) for namelist inputs
   - Retrieve input files (see: get_input_paths and also processing of input_files)
   - list queues (see: qstat)

CLEANUP / smaller items:

- rearrange ultility functions into modules and out of main here

- Updating of cpp keys including NEMO fcm files

- allow compiler flags to be set by component
   - Doesn't just using the existing FFLAG options allow this?

"""
class Configuration:
    """
    This is the top level class that creates an imsi database of all config info
    and gets the machine setup.
    """
    def __init__(self, imsi_config_path, selected_machine=None, selected_compiler=None):
        self.imsi_config_path = imsi_config_path
        self.database = combine_configs(imsi_config_path)

        self._config = {"selections":{}, "options": {}}

        self.set_machine_config(selected_machine)
        self.set_compiler_config(selected_compiler)
        self.set_user_config()

    def set_machine_config(self, selected_machine):
        """
        Set the machine based on user input, or
        determine the machine from the hostname.
        """
        machine_configs = self.database['machines']
        selected_machine_config = {}

        if selected_machine:
            if selected_machine not in machine_configs.keys():
                raise NameError(f'Could not find any imsi-supportd machine matching name {selected_machine}')
        else:
            host = os.environ['HOSTNAME']
            if not host:
                raise ValueError('Could not determine the hostname')

            for k,v in machine_configs.items():
                result = re.search(v['nodename_regex'], host) # Could this be an if in .x.keys? (that would not be an regex)
                if result:
                    selected_machine = k
                    break
            if not selected_machine:
                raise NameError(f'Could not find any imsi-supported machine matching hostname {host}')

        # It might be worth extending the above to make a warning if "selected_machine" is different
        # from the actual machine that you are on. (was impossible before but is possible now)
        selected_machine_config = parse_config_inheritance(machine_configs, selected_machine)
        self.selections["machine"] = selected_machine

        # Configure some scheduler related defaults. Could/should be in its own json.
        # Also, likely this should all be in scheduler_tools.py
        scheduler = selected_machine_config["batch_commands"]["scheduler"]
        if scheduler == "pbs":
            selected_machine_config["batch_commands"]["directive_prefix"] = "#PBS"
            selected_machine_config["batch_commands"]["submission_command"] = "qsub"
        elif scheduler == "slurm":
            selected_machine_config["batch_commands"]["directive_prefix"] = "#SBATCH"
            selected_machine_config["batch_commands"]["submission_command"] = "sbatch"
        else:
            raise ValueError(f"Scheduler {scheduler} for machine {self.machine} is not supported. Only slurm and pbs are supported at this time.")

        # Apply the final config
        self._config["machines"] = OrderedDict({self.machine: selected_machine_config})

    # This is the getter for machine config.
    @property
    def machine(self):
        return self.selections["machine"]

    @property
    def machine_config(self):
        return self._config["machines"][self.machine]

    @property
    def selections(self):
        return self._config["selections"]

    @property
    def options(self):
        return self._config["options"]

    def set_compiler_config(self, selected_compiler):
        """
        Set compiler options, allowing machine specific additions or overwrites.
        """
        # This first step finds the right compiler config, and applies top-level
        # machine specific overwrites.
        if selected_compiler:
            if selected_compiler in self.machine_config['compilers']:
                self.selections["compiler"] = selected_compiler
            else:
                raise NameError(f'Could not find any imsi-supportd compiler matching name {selected_compiler} for machine {self.machine}')
        else:
            # Use the first one in the list as the default
            self.selections["compiler"] = self.machine_config['compilers'][0]

        compiler_configs = self.database['compilers']
        compiler_config = compiler_configs[self.compiler]
        machine_specifics = compiler_config['machine_specific']
        if self.machine in machine_specifics.keys():
            machine_specific_overrides = parse_config_inheritance(machine_specifics, self.machine)
            # Note this overrides lists, not appends them!
            compiler_config = update(compiler_config, machine_specific_overrides)
        del compiler_config['machine_specific']

      # This whole level is searching for the "APPEND" key at the flags level for a given
      # compiler option. Where append is found, the flags under the key are attempted to be
      # added to the default compiler flags with this same key, failing which we attempt to
      # add them to the default flags.

        # It is likely that this could be cleaned up, and some of the logic moved into a function
        # for repeated use, esp. the isinstance parts.
        for language, lang_config in compiler_config.items():
            if isinstance(lang_config, collections.abc.MutableMapping):
                for options, values in lang_config.items():
                    if isinstance(values, collections.abc.MutableMapping):
                        option_keys = values.keys()
                        if "APPEND" in option_keys:
                            for k,v in values['APPEND'].items():
                                if k in option_keys:
                                    values[k] += v
                                elif "DEFAULT" in option_keys:
                                    values['DEFAULT'] += v
                                else:
                                    print(f"set_compiler_config: Nowhere found to append {k}")
                            del values['APPEND']

        #self.compiler_config = compiler_config
        self._config["compilers"] = OrderedDict({self.compiler: compiler_config})

    @property
    def compiler(self):
        return self.selections["compiler"]

    @property
    def compiler_config(self):
        return self._config["compilers"][self.compiler]

    def write_computational_environment(self):
        """Writes out a file that can be sourced in a shell
           to set the computational environment for compiling and running the model.
        """
        # There is an issue with the below, in that the unordered dict can put
        # e.g. module purge after the module load sections.

        with open(f'computational_environment', 'w') as f:
            f.write("# Imsi created model environment file for compiling and running\n")
            datestr = get_date_string()
            f.write(f"# Created for {self.machine} on date: {datestr}")
            f.write("\n\n# Module definitions\n")
            # The below code combines the module actions under "all" with those under the specific
            # compiler being used and writes these out to the file.
            # It is important NOT to change the order of the keys below, as module command
            # order is important. There currently is an issue with this order changing.
            if self.compiler in self.machine_config['modules']:
                module_config_compiler = self.machine_config['modules'][self.compiler]
            else:
                module_config_compiler = {}
            module_config =  self.machine_config['modules']['all']
            if module_config:
                # Combine the lists of keys, strictly preserving the order of the
                # all keys list. Normally I would use a set() if order was not important.
                compiler_keys = list(module_config_compiler.keys())
                all_keys = list(module_config.keys())
                for k in all_keys:
                    if k in compiler_keys:
                        compiler_keys.remove(k)

                module_cmd_keys = all_keys + compiler_keys

                # Here we append the strings together.
                # Note that this is purely additive. We might consider changing the machine
                # config to have an "append" feature, for appending or overwriting, as is done
                # for the compiler_config using OrderedDicts.
                for modcmd in module_cmd_keys:
                    argstr = ""
                    if modcmd in module_config_compiler.keys():
                        argstr += " ".join(module_config_compiler[modcmd])
                    if modcmd in module_config.keys():
                        argstr += " " +" ".join(module_config[modcmd])

                    f.write(f'module {modcmd} {argstr} \n')


            f.write("\n\n # Environment variables\n")
            env_variable_config =  self.machine_config['environment_variables']['all']
            for k,v in env_variable_config.items():
                f.write(f'export {k}={v}\n')

            f.write("\n\n # Environment commands\n")
            env_command_config =  self.machine_config['environment_commands']['all']
            for k,v in env_command_config.items():
                f.write(f'{k} {v}\n')

    def write_compilation_template(self):
        """Writes out the compilation_template file
        """
        compiler_config =  self.compiler_config
        with open(f'compilation_template', 'w') as f: #_{self.machine}_{self.compiler}
            f.write("# Imsi created model environment file for compilation\n")
            datestr = get_date_string()
            f.write(f"# Created for the compiler: {self.compiler} on machine: {self.machine} on date: {datestr}")
            f.write("\n\n#Compiler flag options\n")
            for language, lang_config in compiler_config.items():
                f.write(f'\n\n#{language} options\n')
                # Basically what is happening here is we are collapsing the structure
                # below a given language (e.g. fortran). Then if a key (e.g. FFLAGS)
                # appears at the top-level, it overwrites the values for that key under "all", however
                # if it appears below an "APPEND" key, it is appended to the values under "all".
                # There might be a slicker way (reduce?), but this produces the desired behaviour.
                if isinstance(lang_config, collections.abc.MutableMapping):
                    flat_lang_config = flatten(lang_config)
                    for k,v in flat_lang_config.items():
                        knoappend = k.replace('APPEND_','')
                        if isinstance(v, list):
                            argstr=' '.join(v)
                        else:
                            argstr=v
                        f.write(f'{knoappend}={argstr}\n')

    def set_user_config(self):
        """
        Look in $HOME for a .imsi directory, and
        read settings out of a imsi-user-config.json    
        Largely placeholder functionality but could well be useful
        """
        imsi_user_config_path = os.path.join(os.environ['HOME'], '.imsi/imsi-user-config.json') 
        if os.path.exists(imsi_user_config_path):
            print('Found ~/.imsi')
            user_config = load_json(imsi_user_config_path)
            self.user_config = user_config

class Simulation(Configuration):
    """
    This class inherits from a given Configuration, and adds to it details about a given experiment
    and model to define a unique simulation.
    """
    def __init__(self, imsi_config_path, run_config, selected_experiment, selected_model=None,
                 selected_machine=None, selected_compiler=None, options=None):

        super().__init__(imsi_config_path, selected_machine, selected_compiler)
        self._config["run_config"] = run_config
        self.set_compset(selected_experiment, selected_model=selected_model)
        print(self.options)

    @property
    def run_config(self):
        return self._config["run_config"]

    # This pickles the object and it can be directly reloaded as is.
    # This snapshots the objects absolute state, and is not intended to be modified
    # by users. However, the object state could be altered through the json files below.
    def write_state(self):
        with open(f'.imsi_simulation_state.pkl', 'wb') as statefile:
            pickle.dump(self, statefile, pickle.HIGHEST_PROTOCOL)

    # This saves the objects internal dictionary, that fully defines it, to a json file.
    # This enables users to inspect and possibly modify the file.
    def write_configuration(self):
        with open(f'imsi_configuration_{self.run_config["runid"]}.json', 'w') as statefile:
            json.dump(self._config, statefile, sort_keys=False, indent=2)

    # This reads a json file for an imsi configuration into the object config dictionary,
    # that fully defines all properties of the object. This exists to enable users to query
    # options.
    def load_configuration(self):
        runid=self.run_config["runid"]
        imsi_state_config_file = os.path.join("./", f'imsi_configuration_{runid}.json')
        if not os.path.exists(imsi_state_config_file):
            raise ValueError(f"\n **ERROR**: No file {imsi_state_config_file}. Are you in a top-level established imsi simulation directory?")
        else:
            config = load_json(imsi_state_config_file)
        return config

    def set_compset(self, selected_experiment, selected_model=None):
        """
        A compset represents a blend together of an experiment and a model
        configuration. The experiment configuration takes precedent.
        """
        #>>>> HERE BE DRAGONS
        # Although a compset IS fundamentally what the ultimate configuration
        # represents, it does not exist upstream in the json configuration. It's existence can be problematic
        # because its name is not known in the tree reference a priori (hence, no prgramtic
        # searching/assigning based on it). It might be
        # better to do away with compsets, and instead just for example update the
        # experiment of model. Or perhaps it is OK to have the concept of a compset, but
        # do away with the unique name from the experiment-model pair.
        #<<<<
        # First parse inheritance on the selected experiment.
        experiment = parse_config_inheritance(self.database['experiments'], selected_experiment)
        self._config["experiments"] = {selected_experiment : experiment}
        self.selections["experiment"] = selected_experiment 
        # Figure out what model to use, or if the specified model is supported.
        if selected_model:
            if selected_model in experiment['supported_models']:
                experiment['selected_model'] = selected_model
            else:
                raise NameError(f'Model {selected_model} not in the supported list of models for {selected_experiment}')
        elif len(experiment['supported_models']) > 0:
            # If no model was specified, default to the first model in the supported list
            experiment['selected_model'] = experiment['supported_models'][0]
            selected_model = experiment['selected_model']
        else:
            raise ValueError('No model specified')   

        # Now load the selected model config
        model = parse_config_inheritance(self.database['models'], selected_model)
        self._config["models"] = {selected_model : model}
        self.selections["model"] = selected_model   
        # Blend the model and experment configurations, with the experiment taking precedence
        # Note the blending is only done on the common "components" dictionary.
        components = update(model['components'], experiment['components'])
        experiment['components'] = components
        del model['components'] 
        self.selections["compset"] = f'{selected_model}_{selected_experiment}'
        self._config["compset_config"] = {self.compset : experiment}
        del self._config["experiments"] 

    def summary(self, detail=0):
        print(f"Imsi simulation summary for {self.run_config['runid']}:")   
        print(json.dumps(self.selections, sort_keys=False, indent=2))
        print(json.dumps(self.options, sort_keys=False, indent=2))  
        if detail==1:
            print(json.dumps(self.run_config, sort_keys=False, indent=2))    
        if detail>1:
            print(json.dumps(self._config, sort_keys=False, indent=2))

    @property
    def experiment(self):
        return self.selections["experiment"]
    #@property
    #def experiment_config(self):
    #   return self._config["experiments"][self.experiment]

    @property
    def model(self):
        return self.selections["model"]

    @property
    def model_config(self):
        return self._config["models"][self.model]

    @property
    def compset(self):
        return self.selections["compset"]

    @property
    def compset_config(self):
        return self._config["compset_config"][self.compset]

    def setup(self, verbose=False):
        """
        Does the setup of a simulations config directory

        """
        run_config_dir = os.path.join(self.run_config['work_dir'], "config")

        if os.path.exists(run_config_dir):
            print(f"**WARNING**: config dir exists, overwritting at {run_config_dir}")
            shutil.rmtree(run_config_dir)

        os.mkdir(run_config_dir)
        os.chdir(run_config_dir)

        # Output the computational_environment file
        self.write_computational_environment()

        # Output the compilation template file
        self.write_compilation_template()

        # Output shell parameters
        self.write_shell_parameters()

        # Write a initial time parameters file
        self.write_time_parameters()

        # Write file with model run commands from machine config
        # This is called within a more generic model run script
        # copied directly below.
        self.write_run_cmd_file()

        # Possibly this should be inside a config for the whole coupled model?
        shutil.copyfile(os.path.join(self.imsi_config_path, 'models', self.model_config['model_run_script']),
                        self.model_config['model_run_script'])

        # Extract and update required files on a component by component basis
        for component, component_config in self.compset_config['components'].items():    
            os.chdir(run_config_dir)
            if verbose:
                print(f'Configuring {component}')
            os.mkdir(component)
            os.chdir(component)
            if component_config:
                component_config_path = os.path.join(self.imsi_config_path, 'models', component_config['config_dir'])
                os.mkdir('compilation')
                for k,v in component_config['cpp_defs'].items():
                    if v:
                        # Using update preserves comments in lines not altered.
                        cpp_update(os.path.join(component_config_path, k), os.path.join('compilation', os.path.basename(k)), v)
                    else:
                        # Just straight copy them
                        shutil.copyfile(os.path.join(component_config_path, k), os.path.join('compilation', os.path.basename(k)))

                os.mkdir('namelists')
                for k,v in component_config['namelists'].items():
                    if v:
                        if verbose:
                            print(f"Updating namelist: {k}")
                     
                        # Reads, update and write out namelist
                        #nml = nml_tools.nml_read(os.path.join(component_config_path, k))
                        #nml = update(nml, v)
                        #nml_tools.nml_write(os.path.join('namelists', os.path.basename(k)), nml)
                        # Using update preserves comments in lines not altered.
                        nml_tools.nml_update(os.path.join(component_config_path, k), os.path.join('namelists', os.path.basename(k)), v)
                    else:
                      # Just straight copy them
                      shutil.copyfile(os.path.join(component_config_path, k), os.path.join('namelists', os.path.basename(k)))

        # THE WRITING BELOW IS NOT DRY. COULD BE CONDENSED. 
        # This creates a shell script to get this namelist/exe and input files. It could be its own function.
        os.chdir(run_config_dir)
        with open(f'imsi_get_input_files.sh', 'a') as input_f:
            input_f.write(f"# Imsi created input file for run: {self.run_config['runid']} of experiment: {self.experiment} and component {component}\n") 
            # These are static files (i.e. exes and namelists, which live in the bin and config dirs)
            # Obtain listed executables and namelists for each component from the bin / config dirs
            # Note here were are looping to create the info, but for inputs etc we previously created
            # stand alone shell scripts. Could be done here too.
            input_f.write("# Obtain executables and namelists \n")   
            for component, component_config in self.compset_config['components'].items():
                if component_config:
                    input_f.write(f'# Obtaining {component} inputs \n')
                    # namelists
                    component_namelist_dir = os.path.join(self.run_config['work_dir'], "config", component, "namelists")
                    for namelist in component_config['namelists'].keys():
                        component_namelist_path = os.path.join(component_namelist_dir, namelist)
                        input_f.write(f"cp {component_namelist_path} . \n") 
                    # EXEs
                    component_exe_path = os.path.join(self.run_config['work_dir'], "bin", component_config["exec"])
                    input_f.write(f"cp {component_exe_path} . \n") 

                    # The are dynamic files specified in the "input files of each component"
                    input_f.write("\n# Obtain files listed in component 'input_files' config \n")
            
                    if 'input_files' in component_config.keys():
                        for k,v in component_config['input_files'].items():
                            if not v:
                                raise ValueError(f"\n\n ** No input file is specified for the required input {k} by component {component}. \n\n")    
                            input_f.write(f"access {k} {v} \n")
                            #fullpath = get_input_paths(v, databases=[self.machine_config["input_file_database"]])
                            #os.symlink(fullpath, os.path.join("inputs", k))

        # List of files to pack into directories (is this really compliant with the philosophy?)
        os.chdir(run_config_dir)
        with open(f'imsi_directory_packing.sh', 'a') as f:
            f.write(f"# Imsi created directory packing list for run: {self.run_config['runid']} of experiment: {self.experiment}  and component {component}\n")

            for component, component_config in self.compset_config['components'].items():
                if component_config:

                    if 'directory_packing' in component_config.keys():
                        f.write(f'# Directory packing for: {component} \n')
                        for k,v in component_config['directory_packing'].items():
                            f.write(f'csf_mv_files_to_dir "{v}" "{k}" \n')

        # List of files to save from TMPDIR to a more permanent location (is this really compliant with the philosophy?)
        os.chdir(run_config_dir)
        with open(f'imsi_save_output_files.sh', 'a') as f:
            f.write(f"# Imsi created output files for run: {self.run_config['runid']} of experiment: {self.experiment}  and component {component}\n")
            for component, component_config in self.compset_config['components'].items():
                if component_config:
                    if 'output_files' in component_config.keys():
                        for k,v in component_config['output_files'].items():
                            f.write(f'save {k} {v} \n')

        os.chdir(self.run_config['work_dir'])
        self.write_state()
        self.write_configuration()
        self.write_submission_file()

    def write_shell_parameters(self):
        """
        This creates a shell_parameters file for the simulation, that contains
        variable definitions required by downstream shell scripting.

        This should be as limited as possible, since hopefully there is minimal
        downstream shell scripting. However, it is required during development
        with mixed shell-python scripting.
        """
        # Contrived to make compile_canesm.sh work. Should be replaced with a way to define these elements in a json.
        if not self.run_config:
            run_config ={}
        self.shell_config=OrderedDict({
            "RUNID" :  self.run_config['runid'],
            "WRK_DIR" : self.run_config['work_dir'],
            "EXEC_STORAGE_DIR" : os.path.join(self.run_config['work_dir'], "bin"), # Need to think how to generically handle scratch and permanent storage
            "CANESM_SRC_ROOT" : self.run_config['source_path'],
            "OUTPUT_DIR" : os.path.join(self.run_config['work_dir'], 'output'),
            "DATAPATH_DB" : self.machine_config['input_file_database']
        })

        for component, component_config in self.compset_config['components'].items():
            if "exec" in component_config.keys():
                self.shell_config[f'{component}_EXEC'] = component_config["exec"]
            if "resources" in component_config.keys():
                # assumes both mpiprocs and ompthreads are present
                self.shell_config[f'{component}_MPIPROCS'] = component_config["resources"]["mpiprocs"]
                self.shell_config[f'{component}_OMPTHREADS'] = component_config["resources"]["ompthreads"]
            if "config" in component_config.keys():
                self.shell_config[f'{component}_CONFIG'] = component_config["config"]

        shell_config =  self.shell_config
        with open(f'shell_parameters', 'w') as f: #_{self.machine}_{self.compiler}
            f.write("# Imsi created shell environment file\n")
            datestr = get_date_string()
            f.write(f"# Created for the compiler: {self.compiler} on machine: {self.machine} on date: {datestr}\n")

            for k,v in shell_config.items():
                f.write(f'export {k}={v}\n')


    def write_time_parameters(self):
        """
        This creates a .simulation.time.state file for the simulation, that contains
        time variable definitions required by downstream shell scripting.
        """
        # Contrived to make compile_canesm.sh work. Should be deprecated.
        with open(f'.simulation.time.state', 'w') as f: #_{self.machine}_{self.compiler}
            f.write("# Imsi created shell timing file\n")
            f.write(f"START_YEAR={self.compset_config['start_year']}\n")
            f.write(f"END_YEAR={self.compset_config['end_year']}\n")
            f.write(f"CURRENT_YEAR={self.compset_config['start_year']}\n")
            f.write(f"IMSI_RESUBMIT=FALSE\n")

    def write_run_cmd_file(self):
        """Only for testing. Should potentially be put directly into the run file?
        """
        with open(f'imsi-model-run.sh', 'w') as f:
            f.write("#!/bin/bash\n")
            for cmd in self.machine_config["run_commands"]:
                f.write(f"{cmd}\n")

    def write_submission_file(self):
        """
        Writes a basic submission file (current pbs or slurm),
        with resubmission logic, relying on config/.simulation.time.state
        time tracking.  
        This is effectively a bootstraped imsi/shell sequencer. 
        Would maybe be replaced by scripting in a  real sequencer like maestro.
        However, some of the same principles / setup would apply
        """

        directive_prefix = self.machine_config["batch_commands"]["directive_prefix"]
        submission_command = self.machine_config["batch_commands"]["submission_command"]

        with open(f'imsi-submission-{self.run_config["runid"]}.sh', 'w') as f:
            f.write("#!/bin/bash\n")
            for directive in self.machine_config["batch_commands"]["directives"]:
               f.write(f"{directive_prefix} {directive}\n") 
            f.write("# Imsi created shell environment file\n")
            datestr = get_date_string()
            f.write(f"# Created for the compiler: {self.compiler} on machine: {self.machine} for scheduler \
                     {self.machine_config['batch_commands']['scheduler']} on date: {datestr}\n\n")  
            # source required input information regarding env vars, settings and timers.
            f.write(f"source {self.run_config['work_dir']}/config/shell_parameters\n")
            f.write(f"source {self.run_config['work_dir']}/config/computational_environment\n")
            f.write(f"source {self.run_config['work_dir']}/config/.simulation.time.state\n")    
            # Create and go to the run scratch directory
            f.write("# Create a scratch directory\n")
            f.write(f"IMSI_SCRATCH={self.machine_config['scratch_dir']}/{self.run_config['runid']}_scratch_${{CURRENT_YEAR}}_$$\n")
            f.write("mkdir -p $IMSI_SCRATCH\n")
            f.write("cd $IMSI_SCRATCH\n")
            f.write("\n")   
            # Obtain inputs, as dictated per input_files
            #f.write(f'# Obtaining inputs \n')
            #f.write("export YEAR=$CURRENT_YEAR\n") # should not be necessary - make consistent use of time info everywhere!!!!
            #f.write(f"source {self.run_config['work_dir']}/config/imsi_get_input_files.sh\n\n") 
            # Run the logic script provided by for the model
            f.write(f"source {self.run_config['work_dir']}/config/{self.model_config['model_run_script']}\n\n") 
            # Go back to the run directory
            f.write(f"cd {self.run_config['work_dir']}\n")  
            # Source timing file to determine restartability. The run script above would have altered this.
            f.write(f"source {self.run_config['work_dir']}/config/.simulation.time.state\n")    
            # Resubmit if necessary
            f.write('if [ "${IMSI_RESUBMIT}" == "TRUE" ] ; then\n')
            f.write(f"   {submission_command} {self.run_config['work_dir']}/imsi-submission-{self.run_config['runid']}.sh\n")
            f.write('fi\n')

    def build(self):
        """
        Builds all component executables by calling an upstream script from the
        repository. 
        Then also deals with some input files, but this is basically unneeded
        """
        os.chdir(self.run_config['work_dir'])
        shutil.copy(os.path.join(self.imsi_config_path,"imsi-tmp-compile.sh"), "imsi-tmp-compile.sh")
        compile_task = subprocess.Popen(["./imsi-tmp-compile.sh"])
        compile_task.wait()
        #streamdata = compile_task.communicate()[0]
        rc = compile_task.returncode    
        if rc != 0:
            raise ValueError("Error: Compiling failed with imsi-tmp-compile")

        # The below brings in input files first the list of dynamic files to acces
        # and second static files, such as executables and namelists from the config directory
        # It's not clear creating the run-dir is good, since it duplicates some things in the
        # config dir, and could lead to divergence. But, the files must be optioned at some point.
        # Perhaps consider a "create_run_dir" function that is called within the sequencing?    
        if os.path.exists(self.run_config['run_dir']):
           print(f"**WARNING run directory exists, replacing at {self.run_config['run_dir']}")
           shutil.rmtree(self.run_config['run_dir'])    
        os.mkdir(self.run_config['run_dir'])    
        #input_file_path = os.path.join(self.run_config['work_dir'], "config", "input_files")
        #shutil.copy(input_file_path, self.run_config['run_dir'])
        #packing_file_path = os.path.join(self.run_config['work_dir'], "config", "directory_packing_list")
        #shutil.copy(packing_file_path, self.run_config['run_dir']) 
        # These are the run commands for the model. Should be constructed programatically from coarser inputs
        #shutil.copy(os.path.join(self.run_config['work_dir'], "config", "imsi-model-run.sh"), self.run_config['run_dir'])  
        for component, component_config in self.compset_config['components'].items():
            print(f'Building {component} inputs')
            # Probably best to turn this into a "verify_input_files" function, that would also check
            # actual input files. Then move the actual copying from here to in the submission script
            # and just shell it. Alternatively there could be python based imsi utilities that could
            # be called from shell, e.g. imsi utils get_namelists
            # What exactly is "gettable" should ideally be defined in a json.
            if component_config:
                #component_input_path = os.path.join(self.run_config['work_dir'], "config", component, "inputs")
                #shutil.copytree(component_input_path, self.run_config['run_dir'], dirs_exist_ok=True)

                component_namelist_path = os.path.join(self.run_config['work_dir'], "config", component, "namelists")
                shutil.copytree(component_namelist_path, self.run_config['run_dir'], dirs_exist_ok=True)
                component_exe_path = os.path.join(self.run_config['work_dir'], "bin", component_config["exec"])
                shutil.copy(component_exe_path, self.run_config['run_dir'])
                shutil.copy(os.path.join(self.run_config['work_dir'], "config", "computational_environment"),
                            self.run_config['run_dir'])
                shutil.copy(os.path.join(self.run_config['work_dir'], "config", "shell_parameters"),
                            self.run_config['run_dir'])
                shutil.copy(os.path.join(self.run_config['work_dir'], "config", self.model_config['model_run_script']),
                        self.run_config['run_dir'])

    def run(self):
        """
        Submits the runs batch job to the queue. Could be configured to interface with
        different sequencers in the future as needed.
        """
        os.chdir(self.run_config['work_dir'])
        cmd = self.machine_config["batch_commands"]["submission_command"]
        subprocess.run([cmd, f"imsi-submission-{self.run_config['runid']}.sh"])

    def apply_options(self, selected_options):
        """
        Take a set of options or 'patches' and apply them to the simulation configuration.
        Input:
        selected_options : dict
           k-v pairs of option name and selection
        """
        all_options = self.database['model_options']
        # Check first the option is valid
        for option, selection in selected_options.items():
            if option in all_options.keys():
                if selection in all_options[option]['options'].keys():
                    target_config = all_options[option]['config']
                    target_values = all_options[option]['options'][selection]
                    # Add to list of applied options
                    self.options[option] = selection
                    # Set the options in the simulations internal state
                    this_config = getattr(self, target_config)
                    update(this_config, target_values)
                    print(f"Updated {option} with {selection}")
                else:
                    raise ValueError(f"\n**ERROR**: there is no valid selection {selection} under the option named {option}. " +
                                     f"Available selections are {list(all_options[option]['options'].keys())}")
            else:
                raise ValueError(f"\n**ERROR**: there is no option named {option}. Available options are {list(all_options.keys())}")

        # Apply all these options in the configuration on disk
        self.setup()

class Ensemble(Configuration):
    """
    This is a placeholder class to collect up multiple simulations into an ensemble.
    The order of class inheritance might need to be refactored at this time.    
    Ideally this would borrow functionality heavily from the current ensemble tool.
    """
    pass

def load_simulation():
    """Load the pickle file created at setup time, and which completely defines a simulation object"""

    if not os.path.exists(".imsi_simulation_state.pkl"):
        raise ValueError("\n\n **ERROR**: No file .imsi_simulation_state.pkl. Are you in a top level established imsi simulation directory?")

    return pickle.load(open(".imsi_simulation_state.pkl", "rb", -1))

def summarize_run(detail):
    """ Print basic output about a simulation"""
    sim = load_simulation()
    sim.summary(detail=detail)

def build_run():
    """Call the compilation function"""
    sim = load_simulation()
    sim.build()

def submit_run():
    """Instantiate the simulation object and submit job to queue"""
    sim = load_simulation()
    sim.run()

def config_run():
    sim = load_simulation()
    if os.path.exists('config'):
        shutil.rmtree('./config')
        os.mkdir('config')
    sim.setup()

def update_run():
    """
    This will re-setup the simulation, re-extracting everthing out of
    the cloned repository to create the config directory.   
    I.e. if one made changes in the repo after setup, and
    wanted to apply them, they would call this update function.
    """
    sim = load_simulation()
    sim_update = Simulation(sim.imsi_config_path, sim.run_config, sim.experiment, sim.model)
    sim_update.setup()
    print(f"\nIMSI simulation update complete.\n")

def set_selections(parm_file, selections, options):
    """Parse key=value pairs of selection given on the command line
       Try to apply these to the imsi selections for the sim.
    """
    # get existing simulation config
    sim = load_simulation() 
    # parse file / parameter updates
    updated_selections = sim.selections 
    if parm_file:
        file_values = load_json(parm_file)
        # This is updating the ._config dict in place
        updated_selections = update(updated_selections, file_values)
    if selections:
        values = parse_vars(selections)
        # This is updating the ._config dict in place
        updated_selections = update(updated_selections, values)  
    #Create a new simulation that we imbue with these properties
    sim_update = Simulation(sim.imsi_config_path, sim.run_config, sim.experiment, selected_model=sim.model,
                            selected_machine=sim.machine, selected_compiler=sim.compiler, options=None) 
    # consider whether this should be a separate apply or update step.
    sim_update.setup()  
    if options:
        values = parse_vars(options)
        sim.apply_options(values)    
# These are helper functions that could possibly be moved into a utils module
# or they could be class based methods.

def load_json(config_file):
    """Reads a json config file"""
    with open(config_file) as f:
        # Note order can be important so use ordered dicts
        config = json.load(f, object_pairs_hook=OrderedDict)
    return config

def update(d,u, verbose=False):
    """
    Recursively update a dictionary, d, with an update, u.  
    If an item appears in only one dictionary, it is included in the result.    
    Inputs:
      d : dict to update
      u : dict of updates
    Returns
      d : updated dict
    """
    #Based on:
    #https://stackoverflow.com/questions/3232943/update-value-of-a-nested-dictionary-of-varying-depth
    #Note this is the workhorse of all imsi inheritance behaviour.  
    for k, v in u.items():
        if verbose:
            print(f"Updating {k}={v}")
        if isinstance(v, collections.abc.Mapping):
            d[k] = update(d.get(k, OrderedDict()), v)
        else:
            d[k] = v
    return d

def parse_config_inheritance(configs, selected_config, config_hierachy=None):
    """
    Parse a configuration recursively inheriting attributes from all "parents". 
    Inputs:
       configs: dict
          dictionary of all possible configurations, typically from an imsi_database.
       selected_config: str
          The configuration to choose
       config_hierachy: dict
          Typically not user specified, but used in the recursive function call to
          layer configurations in the correct order of inheritance.
    """
    # Curiously, assigning config_hierachy to an empty default
    # leads to persistent values leaking across function calls.
    if config_hierachy is None:
        config_hierachy = [] 
    config = configs[selected_config]
    config_hierachy.append(config)
    if config['inherits_from']:
        parent_config = config['inherits_from']
        if parent_config in configs.keys():
            config = parse_config_inheritance(configs=configs, selected_config=parent_config, config_hierachy=config_hierachy)
        else:
            raise NameError(f'{parent_config} not found. Check inheritance in {selected_config}')
    else:
        if len(config_hierachy)>1:
            config = {}
            config_hierachy.reverse()
            for child in config_hierachy:
                config = update(config, child)
    return config


def combine_configs(rootpath):
    """combine all json files found recursively under rootpath into one dictionary.
       This effectively provides a dictionary-database to use.  
       Inputs:
          rootpath : str
             The path to recursively search for input files ending in .json.
             Normally this is the path to the imsi-config directory.
       Outputs:
          config: dict
             A dictionary of the contents of the json or combined json files found under rootpath.
    """
    files = []
    config = {}
    for root, dir, filenames in os.walk(rootpath):
        for f in fnmatch.filter(filenames, '*.json'):
            files.append(os.path.join(root, f))
            temp_dict = load_json(os.path.join(root, f))
            config = update(config, temp_dict)
    return config


def flatten(d, parent_key='', sep='_'):
    items = []
    for k, v in d.items():
        new_key = parent_key + sep + k if parent_key else k
        if isinstance(v, collections.abc.MutableMapping):
            items.extend(flatten(v, new_key, sep=sep).items())
        else:
            items.append((new_key, v))
    return dict(items)

def delete_or_abort(path):
    """Asks a user for input to abort or delete and replace an existing directory.
    """
    choice = input(f'{path} already exists: Abort (a) or replace (r)?')
    if choice == "a":
        print( "Exiting")
        exit()
    elif choice == "r":
        print(f"Deleting {path}")
        shutil.rmtree(path)
    else:
        print("Invalid input! Choices are 'a' or 'r'")
        delete_or_abort(path)

def setup_run(runid, repo, ver, exp, model, fetch_method):
    ''' 
    Create a run directory, clone in the source code, and checkout version ver  
    Inputs:
    -------
    runid : str
        The name of the simulation, also used to create the directory.
    repo : str
        The path or url to the git repository to be cloned.
    ver : str
        The git treeish to checkout, typically a commit, tag or branch name
    srclink: boolean
         If False, clone the repository from address repo, or if True
         create a softlink to address repo  
    Outputs:
    --------
    Returns nothing, but creates the directory named for runid and recursively
    clones the code from repo and afterwards checks out ver.
    '''
    #    ** This function should possibly be in the simulation class, possibly an option
    #       of the setup function  **   
    # Here we create a directory for the run and use this for everything.
    # Moving forward, there will need to be more configurable set of paths
    # or options for where to put things. These might be in the user config
    # or machine config, or elsewhere.
    # In terms of dealing with cloning or not, having different paths might help to
    # separate the source from the working directory.   
    if os.path.exists(runid):
        print(f'\n\n**WARNING**: The directory {runid} already exists.')
        delete_or_abort(runid)
    os.mkdir(runid)
    os.chdir(runid) 
    # Write the setup log:
    with open(".imsi-setup.log", "a") as f:
        datestr = get_date_string()
        f.write(f"IMSI setup for {runid} on {datestr}\n\n")
        f.write(' '.join(sys.argv))
        f.write("\n---\n\n") 
    cwd = os.getcwd()   
    # Clone, soft link or copy the source code
    # ** name 'canesm' is hard used for sourcedir, but could/should be relaxed? (source?)
    #    imsi should not really be specific to canesm**
    if fetch_method == 'clone':
        print(f'Cloning {ver} from {repo} for {runid}')
        git_tools.recursive_clone(repo, "canesm", ver)
    elif fetch_method == 'link':
        print(f'Soft linking source from {repo} for {runid}')
        os.symlink(repo, "canesm")
    elif fetch_method == 'copy':
        print(f'Copying source from {repo} for {runid}')
        shutil.copytree(repo, "./canesm", symlinks=True, ignore_dangling_symlinks=True)  
    src_dir = os.path.join(cwd, "canesm")
    imsi_config_path = os.path.join(src_dir, 'imsi-config') # needs to be generalized.
    if not os.path.exists(imsi_config_path):
        raise ValueError("\n\n **ERROR**: 'imsi-config' directory not found at the top repo level, but is required. Is this a valid imsi configured code base?")


    os.chdir(cwd)

    run_config = {
       "runid" : runid,
       "work_dir" : cwd,
       "run_dir"  : os.path.join(cwd, "run"), # should be set "better" i.e. from a config
       "source_path" : src_dir,
       "source_repo" :  repo,
       "source_version" : ver,
   }

    sim = Simulation(imsi_config_path, run_config, exp, model)
    sim.setup()
    print(f"\nIMSI setup complete. You can now: \n\n\t\t cd {runid} \n")


# This should really be in some tools module
def get_input_paths(filename, databases, file_version=None):
    """
    This is a function to resolve a required input name to a full path to the file. 
    Inputs:
       input_filename : str
          The filename to search for
       databases : list
          A list of databases to search, in order of appearence.
    Returns:
       input_file_path : str
          The full path to the relvant file 
    In this particular case, we are going to interact with an sqlite database, building on what
    existed in CCCma. However, this could be done in other ways, with a search, with a csv or
    json database, etc. The existing datapath / access model needs to be reviewed.  
    Note that where multiple files exist with the same name, but different versions, only the one
    with the highest version number is returned. The concept of file versions separate from filenames
    is an odd one, but is a legacy at CCCma.
    """ 
    # Search for filename in databases
    for database in databases:
        con = sqlite3.connect(database)
        cur = con.cursor()
        if file_version:
            con.execute("SELECT fullpath FROM datapath WHERE filename = :file AND ver = :ver", {"file": filename, "ver": file_version})
        else:
            file_version=".*"
            cur.execute("SELECT fullpath FROM datapath WHERE filename = :file ORDER BY ver DESC LIMIT 1", {"file": filename}) 
        result = cur.fetchall()
        con.close()  
        # We found the result so stop searching
        if result:
            break 
    # We have searched all provided databases and not found a result
    if not result:
        raise ValueError(f"No file found in {databases} matching filename: {filename} and version {file_version}")   
    return result[0][0]

def cpp_update(cpp_input_file, cpp_output_file, cpp_changes, verbose=False):
    """
    An interface function to update cpp keys.

    Inputs:
       cpp_input_file : str
          path to the cpp file to load in
       cpp_output_file : str
          path to the updated cpp file to write
       cpp_changes : dict
          key = value pairs to change in the file, where
          key appears in the default cpp file, and value is the value to replace it with

    This is a basic python implementation of the `mod_nl` routine. Ideally the work would be done by a standard
    fortran namelist parser, such as f90nml. However, no existing parsers work correctly on NEMO namelists.
    """
    # Note not yet tested on NEMO .fcm files
    with open(cpp_input_file, 'r') as infile:
        filedata = infile.read()

    with open(cpp_output_file, 'w') as outfile:
        for line in filedata.split('\n'):
            lineout = line
            if ('replace' in cpp_changes.keys()):
                for k, v in cpp_changes['replace'].items():
                    if verbose:
                        print(f'in CPP replacing {k} {v}')

                    # likely too general for fcm files, since
                    # multiple keys appear on one line.
                    lineout = re.sub(rf'.*{k}.*', f'{v}', line)

            outfile.write(f'{lineout}\n')
        if ('add' in cpp_changes.keys()):
            for k, v in cpp_changes['add'].items():
                lineout = k
                outfile.write(f'{lineout}\n')


def list_choices(repo, experiments, models, platforms, compilers, options):
    """List of supported elements in an imsi database, for example names of supported
       experiments, models, machines, compilers.
    """
    con = None

    # Users can provide a path to a imsi config anywhere on disk to parse
    # Or, we can try and load a local imsi state if it exists.
    if not repo:
        if os.path.exists(".imsi_simulation_state.pkl"):
            con = load_simulation()
    else:
        if os.path.exists(repo):
            con = Configuration(repo)
    if not con:
        raise ValueError("Imsi list: You must specify a valid path to an imsi config directory (repo) or be within an imsi configured directory.")

    print(f"Options relating to imsi-config at {con.imsi_config_path}")
    print('\n')
    if experiments:
        print("Supported experiments:", ' '.join(con.database['experiments'].keys()), "\n")
    if models:
        print("Supported models:", ' '.join(con.database['models'].keys()), "\n")
    if platforms:
        print("Supported machines:",' '.join(con.database['machines'].keys()), "\n")
    if compilers:
        print("Supported compilers:", ' '.join(con.database['compilers'].keys()), "\n")
    if options:
        if options == 'no_opt':
            print("Available options:", options)
            if con.database['model_options']:
                for k in con.database['model_options'].keys():
                    print(k,":")
                    for sk in con.database['model_options'][k]['options']:
                        print('\t', sk)
        else:
            if con.database['model_options']:
                if options in con.database['model_options'].keys():
                    print(con.database['model_options'][options]['config'], ":")
                    print(json.dumps(con.database['model_options'][options]['options'], sort_keys=False, indent=2))


def get_date_string():
    """Return a datestring of now time"""

    now = datetime.now() # current date and time
    return now.strftime("%Y-%m-%d %H:%M")


def parse_var(s):
    """
    Parse a key, value pair, separated by '='
    That's the reverse of ShellArgs.    
    On the command line (argparse) a declaration will typically look like:
        foo=hello
    or
        foo="hello world"
    Courtesy https://stackoverflow.com/questions/27146262/create-variable-key-value-pairs-with-argparse-python
    """
    items = s.split('=')
    key = items[0].strip() # we remove blanks around keys, as is logical
    if len(items) > 1:
        # rejoin the rest:
        value = '='.join(items[1:])
    return (key, value)


def parse_vars(items):
    """
    Parse a series of key-value pairs and return a dictionary
    Courtesy https://stackoverflow.com/questions/27146262/create-variable-key-value-pairs-with-argparse-python

    """
    d = {}

    if items:
        for item in items:
            key, value = parse_var(item)
            d[key] = value
    return d