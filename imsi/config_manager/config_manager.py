from imsi.utils import  combine_configs,  update, parse_config_inheritance, recursive_lookup
from dataclasses import dataclass
import json
import copy
import socket
import re

class ConfigDatabase:
    """
    This is the top level class that creates an imsi database of all config info
    and gets the machine and compiler setup. 
    """
    def __init__(self, imsi_config_path):
        self.imsi_config_path = imsi_config_path
        self.database = combine_configs(imsi_config_path)

    def get_config(self, config_name):
        if not config_name in self.database.keys():
            raise NameError(f'{config_name} not found in database created from {self.imsi_config_path}')
        return self.database[config_name]

    def get_parsed_config(self, config_name, config_key):
        # Add checking for existence of config name and config_key
        config_realm_data = self.get_config(config_name)
        if config_key not in config_realm_data:
            raise NameError(f'{config_key} not found in {config_name} in the configuration ' 
                            f'database created from {self.imsi_config_path}')
        return parse_config_inheritance(config_realm_data, config_key)


@dataclass
class Experiment:
    name: str
    parameters: dict

    @classmethod
    def from_database(cls, db:ConfigDatabase, experiment_name:str):
        experiment_data = db.get_parsed_config('experiments', experiment_name)
        return cls(name=experiment_name, parameters=experiment_data)

@dataclass
class Model:
    name: str
    parameters: dict

    @classmethod
    def from_database(cls, db:ConfigDatabase, model_name:str):
        model_data = db.get_parsed_config('models', model_name)
        return cls(name=model_name, parameters=model_data)

@dataclass 
class Machine:
    '''This class contains data on the machine being used
    It is created by a MachineFactory'''

    name: str
    parameters: dict
    
    @classmethod
    def from_database(cls, db: ConfigDatabase, machine_name: str = None):
        return MachineFactory.create(db, machine_name)

class MachineFactory:
    @staticmethod
    def get_hostname():
        """
        Get the hostname of the machine.
        """
        try:
            return socket.gethostname()
        except OSError as e:
            raise ValueError(f"Could not determine the hostname: {e}")

    @staticmethod
    def get_machine_name_from_hostname(machine_configs, hostname):
        for k, v in machine_configs.items():
            result = re.search(v['nodename_regex'], hostname)
            if result:
                return k
        raise NameError(f'Could not find any IMSI-supported machine matching hostname {hostname}')

    @classmethod
    def create(cls, db: ConfigDatabase, machine_name: str = None):
        machine_configs = db.get_config('machines')
        if not machine_name:
            hostname = cls.get_hostname()
            machine_name = cls.get_machine_name_from_hostname(machine_configs, hostname)

        machine_data = db.get_parsed_config('machines', machine_name)
        return Machine(name=machine_name, parameters=machine_data)
   

#@dataclass 
#class Machine:
#    name: str
#    parameters: dict
#    
#    # Should perhaps make a MachineFactory to take care of creation
#    def get_hostname(self):
#        """
#        Get the hostname of the machine.
#        """
#        try:
#            return socket.gethostname()
#        except OSError as e:
#            raise ValueError(f"Could not determine the hostname: {e}")
#        
#    def get_machinename_from_hostname(self, machine_configs, hostname):
#        for k,v in machine_configs.items():
#            result = re.search(v['nodename_regex'], hostname) # Could this be an if in .x.keys? (that would not be an regex)
#            if result:
#                break
#        if not result:
#            raise NameError(f'Could not find any imsi-supported machine matching hostname {hostname}')
#        return k
#
#    @classmethod
#    def from_database(cls, db:ConfigDatabase, machine_name:str=None):
#        machine_configs = db.get_config('machines') # Could this coupling be reduced? Maybe injecting machine_configs?
#        if not machine_name:
#            hostname = self.get_hostname()
#            machine_name = self.get_machinename_from_hostname(machine_configs, hostname)
#         
#        machine_data = db.get_parsed_config('machines', machine_name)
#        return cls(name=machine_name, parameters=machine_data)

class Configuration:
    def __init__(self, model:Model, experiment:Experiment, machine:Machine):
        self.model = model
        self.experiment = experiment
        self.machine = machine
        # Sticky issue on how to handle this. It is a fundamental consequence
        # of having the 2 degrees of freedom of machine / experiment
        self.combined_components = update(copy.deepcopy(model.parameters['components']), 
                                          copy.deepcopy(experiment.parameters['components']))

class ConfigManager:
    def __init__(self, imsi_config_path):
        self.db = ConfigDatabase(imsi_config_path)

    def create_configuration(self, model_name, experiment_name, machine_name=None, compiler_name=None):
        experiment = Experiment.from_database(self.db, experiment_name)
        model = Model.from_database(self.db, model_name)
        machine = Machine.from_database(self.db, machine_name)
        return Configuration(model, experiment, machine)
            
    
if __name__=="__main__":
    config_manager = ConfigManager(imsi_config_path='/home/swartn/canesm/imsi-config/')
    #print(config_manager.db.database)
    configuration = config_manager.create_configuration(model_name='canesm51_p1', 
                                                        experiment_name='cmip6-historical',
                                                        machine_name='ppp6')
    #print(json.dumps(configuration.combined_components['CanAM']['namelists'], indent=3))
    #print('\n\n---\n\n')
    #print(json.dumps(configuration.model.parameters['components']['CanAM']['namelists'], indent=3))
    print(json.dumps(configuration.machine.parameters, indent=4))