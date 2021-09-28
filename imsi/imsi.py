"""Main module."""
import json
import collections.abc
import os
import pprint
import glob
import fnmatch
import shutil
import re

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

def load_json(config_file):
    """Reads a json config file"""
    print('Loading', config_file)
    with open(config_file) as f:
        config = json.load(f)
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
         d[k] = update(d.get(k, {}), v)
      else:
         d[k] = v
   return d

def load_config(config_file, config_hierachy=None):
   """
   Load a configuration json, recursively inheriting attributes from all "parents"

   """
   # Curiously, assigning config_hierachy to an empty default
   # leads to persistent values leaking across function calls.
   if config_hierachy is None:
      config_hierachy = []

   config = load_json(config_file)
   config_hierachy.append(config)       
   if config['info']['inherits_from']:
      config_dir = os.path.dirname(config_file)
      config_file_parent = os.path.join(config_dir, config['info']['inherits_from'] + '.json')
      if os.path.exists(config_file_parent):
          config = load_config(config_file=config_file_parent, config_hierachy=config_hierachy)
      else:
         raise SystemExit(f'File {config_file_parent} not found. Check inheritance in {config_file}')
   else:
      if len(config_hierachy)>1:
         config = {}
         config_hierachy.reverse()
         for child in config_hierachy:
            config = update(config, child)
   return config

def find_config_files(rootpath, filename, expected_number=1):
   files = []
   for root, dir, filenames in os.walk(rootpath):
       for f in fnmatch.filter(filenames, filename):
           files.append(os.path.join(root, f))
  
   nfiles = len(files)
   if nfiles == expected_number:
      return files
   elif nfiles == 0:
      raise NameError(f'No file named {filename} found at {rootpath}')
   elif nfiles > expected_number:
      raise ValueError(f'{nfiles} found matching {filename}, when only {expected_number} expected')   

def setup_run_config_dir(runid='imsi-test-run'):
   rundir = 'imsi-' + runid
   if os.path.exists(rundir):
      raise NameError(f'{rundir} already exists. Aborting. Using a unique runid.')
   else:   
      os.mkdir()
      os.chdir()

   os.mkdir('config')
   os.chdir('config')
   
def config_component(component, config):
   """"""

def set_machine(srcpath):
   """Determine the machine from the hostname"""
   machine_files = find_config_files(srcpath, 'machines.json', 1)
   print(machine_files)
   machine_config = load_json(config_file=machine_files[0])

   host = os.environ['HOSTNAME']
   if not host:
      raise ValueError('Could not determine the hostname')

   selected_machine_config = {}
   for k,v in machine_config['machines'].items():
       result = re.search(v['nodename_regex'], host)
       if result:
          selected_machine_config =  machine_config['machines'][k]
          break
   if not selected_machine_config:
      raise NameError(f'Could not find any imsi-supportd machine matching hostname {host}')
   return selected_machine_config
   


def config_run(srcpath, selected_model, experiment):
    
    # Find and load the files for the experiment
    experiment_files = find_config_files(srcpath, experiment + '*.json')
    experiment_config = load_config(config_file=experiment_files[0])

    # Figure out what model to use - could possibly be manually updated by the user later (??)
    if selected_model:
       if selected_model in experiment_config['info']['models']:
          experiment_config['info']['selected_model'] = selected_model
       else:
          raise NameError(f'Model {model} not in the supported list of models for {experiment_files[0]}')   
    elif len(experiment_config['info']['models']) > 0:
          # If no model was specified, default to the first model in the supported list
          experiment_config['info']['selected_model'] = experiment_config['info']['models'][0] 
          selected_model = experiment_config['info']['selected_model']
    else:
       raise ValueError('No model specified')      

    # Now that we know the model, remove list of all models.

    # Find and load model config
    model_files =  find_config_files(srcpath, selected_model + '*.json')
    model_config = load_config(config_file=model_files[0])

    # Blend the model and experment configurations, with the experiment taking precedence
    config = update(model_config, experiment_config)

   # Write out the config for posterity
    with open(f'imsi-config-{selected_model}_{experiment}.json', 'w') as outfile:
       json.dump(config, outfile, sort_keys=False, indent=2)
    print(json.dumps(config, sort_keys=False, indent=2))
    cwd = os.getcwd()

    # Extract and update required files on a component by component basis
    for component, component_config in experiment_config['components'].items():
       print(f'Configuring {component}')
       os.mkdir(component)
       os.chdir(component)
       if component_config:
          component_config_path = os.path.join(srcpath, component_config['config_dir'])
          for k,v in component_config['cpp_defs'].items():
             shutil.copyfile(os.path.join(component_config_path, k), os.path.basename(k))
          for k,v in component_config['namelists'].items():
             shutil.copyfile(os.path.join(component_config_path, k), os.path.basename(k))
       os.chdir(cwd)

   
