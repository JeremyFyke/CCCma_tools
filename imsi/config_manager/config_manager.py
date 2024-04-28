from dataclasses import dataclass
import copy
import json
import re
import socket
from imsi.utils import combine_configs, parse_config_inheritance, update

@dataclass
class Experiment:
    name: str
    parameters: dict

@dataclass
class Model:
    name: str
    parameters: dict

@dataclass
class Machine:
    name: str
    parameters: dict

class ConfigDatabase:
    def __init__(self, imsi_config_path):
        self.imsi_config_path = imsi_config_path
        self.database = combine_configs(imsi_config_path)

    def get_config(self, config_name):
        if config_name not in self.database:
            raise NameError(f'{config_name} not found in database created from {self.imsi_config_path}')
        return self.database[config_name]

    def get_parsed_config(self, config_name, config_key):
        config_realm_data = self.get_config(config_name)
        if config_key not in config_realm_data:
            raise NameError(f'{config_key} not found in {config_name} in the configuration '
                            f'database created from {self.imsi_config_path}')
        return parse_config_inheritance(config_realm_data, config_key)

class MachineFactory:
    @staticmethod
    def create_from_database(db: ConfigDatabase, machine_name: str = None):
        machine_name = machine_name or MachineFactory.get_machine_name_from_hostname(db)
        machine_data = db.get_parsed_config('machines', machine_name)
        return Machine(name=machine_name, parameters=machine_data)

    @staticmethod
    def get_machine_name_from_hostname(db: ConfigDatabase) -> str:
        machine_configs = db.get_config('machines')
        return MachineFactory.find_matching_machine(machine_configs)

    @staticmethod
    def find_matching_machine(machine_configs: dict) -> str:
        hostname = MachineFactory.get_hostname()
        for machine_name, config in machine_configs.items():
            if re.search(config['nodename_regex'], hostname):
                return machine_name
        raise NameError(f'Could not find any IMSI-supported machine matching hostname {hostname}')

    @staticmethod
    def get_hostname() -> str:
        try:
            return socket.gethostname()
        except OSError as e:
            raise ValueError(f"Could not determine the hostname: {e}")

class Configuration:
    def __init__(self, model: Model, experiment: Experiment, machine: Machine):
        self.model = model
        self.experiment = experiment
        self.machine = machine
        self.combined_components = update(copy.deepcopy(model.parameters['components']),
                                          copy.deepcopy(experiment.parameters['components']))

class ConfigManager:
    def __init__(self, imsi_config_path):
        self.db = ConfigDatabase(imsi_config_path)

    def create_configuration(self, model_name, experiment_name, machine_name=None, compiler_name=None):
        experiment = self.create_experiment(experiment_name)
        model = self.create_model(model_name)
        machine = self.create_machine(machine_name)
        return Configuration(model, experiment, machine)

    def create_experiment(self, experiment_name: str) -> Experiment:
        experiment_data = self.db.get_parsed_config('experiments', experiment_name)
        return Experiment(name=experiment_name, parameters=experiment_data)

    def create_model(self, model_name: str) -> Model:
        model_data = self.db.get_parsed_config('models', model_name)
        return Model(name=model_name, parameters=model_data)

    def create_machine(self, machine_name: str = None) -> Machine:
        return MachineFactory.create_from_database(self.db, machine_name)

if __name__ == "__main__":
    config_manager = ConfigManager(imsi_config_path='/home/swartn/canesm/imsi-config/')
    configuration = config_manager.create_configuration(model_name='canesm51_p1',
                                                        experiment_name='cmip6-historical',
                                                        machine_name='ppp6')
    print(json.dumps(configuration.machine.parameters, indent=4))
