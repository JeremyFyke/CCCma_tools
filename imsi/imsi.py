"""Main module."""
import json
import collections.abc
import os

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

def new_func():
    config_hierachy = []

model_config = load_config(config_file="/home/ncs001/canesm/CONFIG/models/canesm50_p1.json")
print(model_config)

experiment_config = load_config(config_file="/home/ncs001/canesm/CONFIG/experiments/cmip6/cmip6-historical_canesm50-p2.json")
print(experiment_config)

