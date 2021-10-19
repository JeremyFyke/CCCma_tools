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
import f90nml

# Below are local modules
import git_tools
import sqlite3


"""
# Configuration

- A unique "compset" is defined by
   - A "source_id"
   - A "variant_id" on that "source_id" (fXpY)
   - An "experiment_id" definition from a particular "activity_id" (i.e. project) 
   - The required parameters and inputs to run ACTIVITY-ID_EXPERIMENT-ID with SOURCE-ID_VARIANT-ID
   - Hence the unique compset is defined as:

       source-id_variant-id_activity-id_experiment-id

- Assert:
   - source_id's can run many experiments. 
   - A given experiment (from activity) can be run by many different source_id's
   - Different activity_id's might have the experiments with the same names but different definitions.
   - Projects categorize by experiments then source
   - Modelling centres categorize by source then experiments?
   - At least for configuration out of a given repo, the relevant question is, what experiments can THIS model run?
   - That said, a given repository can support multiple source_ids / variants, so this does need to be accounted for explicitly.

- Practical thought experiments for implementation
   - How does this work for CanESM5 vs CanESM5-CanOE vs CanESM2 or CanESM6 or CMAM
   - How is CMIP5 vs CMIP6 vs a CCCma bespoke MIP supported?

- The fundamental question is how to organize the structure of the compset / experiments configuration.
- Where source the source_id/variant specification be? What should it include? When is something a new source_id / should we be specifying source_id?
- Should the project (CMIP6) be above or below the source_id
- How do NEMO CONFIGs play into this? What is the equivalent for CanAM? (e.g. CMAM?). How about p2 or canesm5-canoe? 


"""
class Configuration:
   """
   This is the top level class that creates an imsi database of all config info
   and gets the machine setup.
   """
   def __init__(self, imsi_config_path):
      self.imsi_config_path = imsi_config_path
      self.database = combine_configs(imsi_config_path) 
      self.set_machine_config()
      self.compiler_name = self.machine_config[self.machine_name]['compilers'][0] # default to the first one for now. Figure out how to optionally set later.
      self.set_compiler_config()
      self.set_user_config()

   def set_machine_config(self):
      """Determine the machine from the hostname

      """ 
      host = os.environ['HOSTNAME']
      if not host:
         raise ValueError('Could not determine the hostname')

      machine_configs = self.database['machines']
      selected_machine_config = {}
      for k,v in machine_configs.items():
          result = re.search(v['nodename_regex'], host)
          if result:
             selected_machine_config = parse_config_inheritance(machine_configs, k)
             break
      if not selected_machine_config:
         raise NameError(f'Could not find any imsi-supportd machine matching hostname {host}')
      self.machine_name = k
      self.machine_config = OrderedDict({k: selected_machine_config})
      #return {k : selected_machine_config}

   def set_compiler_config(self):
      """
      Set compiler options, allowing machine specific additions or overwrites.
      """
      # This first step finds the right compiler config, and applies top-level
      # machine specific overwrites.
      compiler_configs = self.database['compilers']
      compiler_config = compiler_configs[self.compiler_name]
      machine_specifics = compiler_config['machine_specific']
      if self.machine_name in machine_specifics.keys():
         machine_specific_overrides = parse_config_inheritance(machine_specifics, self.machine_name)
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
         print(language)
         if isinstance(lang_config, collections.MutableMapping):
            for options, values in lang_config.items():
               if isinstance(values, collections.MutableMapping):
                  option_keys = values.keys()
                  if "APPEND" in option_keys:
                     print('APPENDING KEYS')
                     for k,v in values['APPEND'].items():
                        print(k)
                        if k in option_keys:
                           values[k] += v
                        elif "DEFAULT" in option_keys:
                           values['DEFAULT'] += v
                        else:
                           print(f"set_compiler_config: Nowhere found to append {k}")
                     del values['APPEND']

      self.compiler_config = compiler_config


   def write_computational_environment(self):
      """Writes out a file that can be sourced in a shell
         to set the computational environment for compiling and running the model.
      """
      # There is an issue with the below, in that the unordered dict can put
      # e.g. module purge after the module load sections.

      with open(f'computational_environment', 'w') as f: #_{self.machine_name}
         f.write("# Imsi created model environment file for compiling and running\n")
         f.write(f"# Created for {self.machine_name} on date") 
         f.write("\n\n# Module definitions\n")

         # The below code combines the module actions under "all" with those under the specific 
         # compiler being used and writes these out to the file.

         # It is important NOT to change the order of the keys below, as module command
         # order is important. There currently is an issue with this order changing.

         if self.compiler_name in self.machine_config[self.machine_name]['modules']:
            module_config_compiler = self.machine_config[self.machine_name]['modules'][self.compiler_name]
         else:
            module_config_compiler = {}

         module_config =  self.machine_config[self.machine_name]['modules']['all']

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
         env_variable_config =  self.machine_config[self.machine_name]['environment_variables']['all']
         for k,v in env_variable_config.items():
            f.write(f'export {k}={v}\n')

   def write_compilation_template(self):
      """Writes out the compilation_template file
      """
      compiler_config =  self.compiler_config
      with open(f'compilation_template', 'w') as f: #_{self.machine_name}_{self.compiler_name}
         f.write("# Imsi created model environment file for compilation\n")
         f.write(f"# Created for the compiler: {self.compiler_name} on machine: {self.machine_name} on date") 
         f.write("\n\n#Compiler flag options\n")
         for language, lang_config in compiler_config.items():
            f.write(f'\n\n#{language} options\n')
            # Basically what is happening here is we are collapsing the structure
            # below a given language (e.g. fortran). Then if a key (e.g. FFLAGS)
            # appears at the top-level, it overwrites the values for that key under "all", however
            # if it appears below an "APPEND" key, it is appended to the values under "all".
            # There might be a slicker way, but this produces the desired behaviour.
            if isinstance(lang_config, collections.MutableMapping):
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
   def __init__(self, imsi_config_path, run_config, selected_experiment, selected_model=None):
      super().__init__(imsi_config_path)
      self.run_config = run_config
      self.set_compset(selected_experiment, selected_model=selected_model)

   def set_compset(self, selected_experiment, selected_model=None):
      print('SET_COMPSET:', selected_experiment)

      # First parse inheritance on the selected experiment.
      experiment = parse_config_inheritance(self.database['experiments'], selected_experiment)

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

      # Blend the model and experment configurations, with the experiment taking precedence
      # Note the blending is only done on the common "components" dictionary.
      components = update(model['components'], experiment['components'])
      experiment['components'] = components
      del model['components']
      self.experiment = experiment
      self.model = model

   def show(self):
         print(json.dumps(self.machine, sort_keys=False, indent=2))
         print(json.dumps(self.model, sort_keys=False, indent=2))
         print(json.dumps(self.experiment, sort_keys=False, indent=2))

   def setup(self):
      """
      Does the setup of a simulations config directory

      Should be merged with the setup_run function in the cli
      """
      cwd = os.getcwd()

      # Output the computational_environment file
      self.write_computational_environment()

      # Output the compilation template file
      self.write_compilation_template()

      # Output shell parameters (should be deprecated ASAP)
      self.write_shell_parameters()

      # Extract and update required files on a component by component basis
      for component, component_config in self.experiment['components'].items():
          print(f'Configuring {component}')
          os.mkdir(component)
          os.chdir(component)
          if component_config:
             component_config_path = os.path.join(self.imsi_config_path, 'models', component_config['config_dir'])
             os.mkdir('compilation')
             for k,v in component_config['cpp_defs'].items():
                shutil.copyfile(os.path.join(component_config_path, k), os.path.join('compilation', os.path.basename(k)))
             os.mkdir('namelists')   
             for k,v in component_config['namelists'].items():
               shutil.copyfile(os.path.join(component_config_path, k), os.path.join('namelists', os.path.basename(k)))
             #   # Use f90nml to make namelist patches. If there are not patches to apply, it applies an empty
             #   # patch, which is effectively a copy.
             #   f90nml.patch(os.path.join(component_config_path, k), v,
             #                os.path.join('namelists', os.path.basename(k))

             os.mkdir('inputs')
             if 'input_files' in component_config.keys():
               for k,v in component_config['input_files'].items():
                  if not v:
                     raise ValueError(f"\n\n ** No input file is specified for the required input {k} by component {component}. \n\n")
                  fullpath = get_input_paths(v, databases=[self.machine_config[self.machine_name]["input_file_database"]])
                  print(k)
                  os.symlink(fullpath, os.path.join("inputs", k))
          os.chdir(cwd)

      self.build()
   
   def write_shell_parameters(self):
      """
      This creates a shell_parameters file for the simulation, that contains
      variable definitions required by downstream shell scripting. 

      This should be as limited as possible, since hopefully there is minimal
      downstream shell scripting. However, it is required during development
      with mixed shell-python scripting.      
      """
      # Contrived to make compile_canesm.sh work. Should be deprecated.
      if not self.run_config:
         run_config ={}
      self.shell_config=OrderedDict({
         "RUNID" :  self.run_config['runid'],
         "WRK_DIR" : self.run_config['work_dir'],
         "EXEC_STORAGE_DIR" : os.path.join(self.run_config['work_dir'], "bin"), # Need to think how to generically handle scratch and permanent storage
         "CANESM_SRC_ROOT" : self.run_config['source_path']
      })

      for component, component_config in self.experiment['components'].items():
         print(component, component_config)
         if "exec" in component_config.keys():
            self.shell_config[f'{component}_EXEC'] = component_config["exec"]
         if "config" in component_config.keys():
            self.shell_config[f'{component}_CONFIG'] = component_config["config"]

      shell_config =  self.shell_config
      with open(f'shell_parameters', 'w') as f: #_{self.machine_name}_{self.compiler_name}
         f.write("# Imsi created shell environment file\n")
         f.write(f"# Created for the compiler: {self.compiler_name} on machine: {self.machine_name} on date\n") 

         for k,v in shell_config.items():
            f.write(f'{k}={v}\n')


   def build(self):
      """
      A largely placeholder compilation function
      """
      for component, component_config in self.experiment['components'].items():
         print(f'Building {component}')
      os.chdir(self.run_config['work_dir'])
      os.symlink(os.path.join(self.imsi_config_path,"imsi-tmp-compile.sh"), "imsi-tmp-compile.sh")
      #build_result = subprocess.run(["imsi-tmp-compile.sh"])


class Ensemble(Configuration):
   """
   This is a placeholder class to collect up multiple simulations into an ensemble.
   The order of class inheritance might need to be refactored at this time.
   """
   pass
          
# These are helper functions that could possibly be moved into a utils module
# or they could be class based methods.
   
def load_json(config_file):
    """Reads a json config file"""
    print('Loading', config_file)
    with open(config_file) as f:
        # Note order can be important so use ordered dicts
        config = json.load(f, object_pairs_hook=OrderedDict)
    return config

def update(d,u):
   """    
   Recursively update a dictionary, d, with an update, u.

   If an item appears in only one dictionary, it is included in the result.

   Inputs:
     d : dict to update
     u : dict of updates
   Returns
     d : updated dict  

   Based on:
   https://stackoverflow.com/questions/3232943/update-value-of-a-nested-dictionary-of-varying-depth
   """
   for k, v in u.items():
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
      print(selected_config, parent_config)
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
           print(f)
   return config   


def flatten(d, parent_key='', sep='_'):
    items = []
    for k, v in d.items():
        new_key = parent_key + sep + k if parent_key else k
        if isinstance(v, collections.MutableMapping):
            items.extend(flatten(v, new_key, sep=sep).items())
        else:
            items.append((new_key, v))
    return dict(items)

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

    # There is a baked in assumption that everything starts with cloning the source
    # code. It should be considered to add an option to use an existing repository.
    # This will likely require significant thought, as the fresh cloning / independent
    # source assumption is baked into several places (notably in source compilation). 
    # Changing this relates to the comment below. 

    # Here we create a directory for the run and use this for everything.
    # Moving forward, there will need to be more configurable set of paths
    # or options for where to put things. These might be in the user config
    # or machine config, or elsewhere.
    # In terms of dealing with cloning or not, having different paths might help to 
    # separate the source from the working directory.

    if os.path.exists(runid):  
        raise NameError(f'The directory {runid} already exists')
    os.mkdir(runid)
    os.chdir(runid)
    cwd = os.getcwd()

    # Clone, soft link or copy the source code
    if fetch_method == 'clone':
       git_tools.recursive_clone(repo, "canesm", ver)
    elif fetch_method == 'link':
       os.symlink(repo, "canesm")
    elif fetch_method == 'copy':
       shutil.copytree(repo, "./canesm", symlinks=True, ignore_dangling_symlinks=True)

    os.chdir("canesm")
    src_dir = os.getcwd()
    
    os.chdir(cwd)

    os.mkdir('run')
    os.mkdir('config')
    os.chdir('config')
    imsi_config_path = os.path.join(cwd, "canesm", 'CONFIG/imsi-config')

    run_config = {
       "runid" : runid,
       "work_dir" : cwd,
       "source_path" : src_dir,
       "source_repo" :  repo,
       "source_version" : ver,
   }

    sim = Simulation(imsi_config_path, run_config, exp, model)
    sim.setup()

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

def nml_update(nml_input_file, nml_output_file, nml_changes): 
   """
   An interface function to update namelist parameters.

   Inputs:
      nml_input_file : str
         path to the namelist file to load in
      nml_output_file : str
         path to the updated namelist file to write
      nml_changes : dict
         A nested dict containing. At the top level the keys are the names of the namelists in nml_input_file, 
         the values are dicts containing key = value pairs to change in the namelist. 

   This is a basic python implementation of the `mod_nl` routine. Ideally the work would be done by a standard
   fortran namelist parser, such as f90nml. However, no existing parsers work correctly on NEMO namelists.
   """
   with open(nml_input_file, 'r') as infile:
      filedata = infile.read()

   with open(nml_output_file, 'w') as outfile:
      for line in filedata.split('\n'):
         lineout = line
         for nam, namdict in nml_changes.items():
            for k, v in namdict.items():
               lineout = re.sub(rf'.*{k}.*=.*', f'{k} = {v}', line)
         outfile.write(f'{lineout}\n')
       


def nml_write(nml_output_file, nml): 
   """
   An interface function to write namelists from a dict.

   Inputs:
      nml_output_file : str
         path to the namelist file to write
      nml : dict
         A nested dict containing. At the top level the keys are the names of the namelists, 
         the values are dicts containing key = value pairs of the namelist. 

   Ideally the work would be done by a standard fortran namelist parser, such as f90nml. 
   However, no existing parsers work correctly on NEMO namelists.
   """
   with open(nml_output_file, 'w') as outfile:
      for nam, namdict in nml.items():
         outfile.write(f'&{nam}')
         for k, v in namdict.items():
            outfile.write(f'{k} = {v}')
         outfile.write(f'/')

def nml_read(nml_input_file): 
   """
   An interface function to read namelists into a dict.

   Inputs:
      nml_input_file : str
         path to the namelist file to read

   Ideally the work would be done by a standard fortran namelist parser, such as f90nml. 
   However, no existing parsers work correctly on NEMO namelists.
   """
   with open(nml_input_file, 'r') as infile:
      filedata = infile.read()

   nml = OrderedDict()
   for line in filedata.split('\n'):
      if line.startswith('&'):
          key = re.sub(r'!.*', '', line).replace('&','').strip()
          nml[key] = {}
          continue
          print(key)
      if line.startswith('/'):
         key = 'ERROR'
         continue      
      if line.strip().startswith('!'):
         continue
      if line:
         key_value_comment = line.split('!',1)
         key_value = key_value_comment[0]
         if len(key_value_comment)>1:
            comment = key_value_comment[1]
         else:
            comment = ''
         k = re.sub(r'=.*', '', key_value).strip()
         v = re.sub(r'.*=', '', key_value).strip()
         nml[key][k] = v.strip()
         print(f'{k} = {v} !{comment}')
   return nml









