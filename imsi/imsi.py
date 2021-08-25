"""Main module."""
import json

def load_config(config_file):
    """Reads a json config file"""

    with open(config_file) as f:
    config = json.load(f)


