"""Main module."""
import json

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
"""

def load_config(config_file):
    """Reads a json config file"""

    with open(config_file) as f:
    config = json.load(f)


