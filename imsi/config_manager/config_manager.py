from imsi.utils import  combine_configs, parse_config_inheritance, recursive_lookup
from dataclasses import dataclass
import json

@dataclass
class Experiment:
    name: str
    parameters: dict

    @classmethod
    def from_database(cls, db, experiment_name):
        experiment_data = db.get_config('experiments', experiment_name)
        return cls(name=experiment_name, parameters=experiment_data)

@dataclass
class Model:
    name: str
    parameters: dict

    @classmethod
    def from_database(cls, db, model_name):
        model_data = db.get_config('models', model_name)
        return cls(name=model_name, parameters=model_data)

@dataclass 
class Machine:
    name: str
    parameters: dict

    @classmethod
    def from_database(cls, db, machine_name):
        machine_data = db.get_config('machines', machine_name)
        return cls(name=machine_name, parameters=machine_data)

class ConfigDatabase:
    """
    This is the top level class that creates an imsi database of all config info
    and gets the machine and compiler setup. 
    """
    def __init__(self, imsi_config_path):
        self.imsi_config_path = imsi_config_path
        self.database = combine_configs(imsi_config_path)

    def get_config(self, config_name, config_key):
        return self.database[config_name][config_key]

class Configuration:
    def __init__(self, model, experiment, machine):
        self.model = model
        self.experiment = experiment
        self.machine = machine


class ConfigManager:
    def __init__(self, imsi_config_path):
        self.db = ConfigDatabase(imsi_config_path)

    def create_configuration(self, model_name, experiment_name, machine_name='niagara'):
        experiment = Experiment.from_database(self.db, experiment_name)
        model = Model.from_database(self.db, model_name)
        machine = Machine.from_database(self.db, machine_name)
        return Configuration(model, experiment, machine)
            
    
if __name__=="__main__":
    config_manager = ConfigManager('/home/swartn/canesm/imsi-config/')
    #print(config_manager.db.database)
    configuration = config_manager.create_configuration('canesm51_p1', 'cmip6-piControl')
    print(json.dumps(configuration.machine.parameters, indent=3))
