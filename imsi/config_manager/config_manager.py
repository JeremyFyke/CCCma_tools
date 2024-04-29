from abc import ABC, abstractmethod
import collections
from typing import Dict
from dataclasses import dataclass
import copy
import json
import re
import socket
from imsi.utils import combine_configs, parse_config_inheritance, update

@dataclass
class Experiment:
    '''Model experiment configuration dataclass
    '''
    name: str
    parameters: dict

@dataclass
class Model:
    '''Model configuration dataclass
    '''
    name: str
    parameters: dict

@dataclass
class Machine:
    name: str
    parameters: dict

    def get_default_compiler(self) -> str:
        """Retrieve the default compiler from the machine configuration"""
        compilers = self.parameters.get('compilers', [])
        if not compilers:
            raise ValueError("No compilers found in machine configuration")
        return compilers[0]

@dataclass
class Compiler:
    '''Compiler configuration dataclass
    '''
    name: str
    parameters: dict

class ConfigDatabase(ABC):
    '''Defines an abstract interface for a config DB
       This might be useful if in the future different DBs could be used.
       For instance there could be an sqlite or xml based db instead of json, 
       which is why the ConfigDatabase abstraction is in place, allowing future
       flexibility (Open for expansion, closed for change principle)

       The interface defines two "get" methods which return a dictionary of the 
       config      
    '''
    @abstractmethod
    def get_config(self, config_name: str) -> Dict:
        '''This would return all entries under a configuration category, for example
        if config_name="machines", it would return a dict containing the configurations
        for all machines in the library (which machine names as keys)'''
        pass

    @abstractmethod
    def get_parsed_config(self, config_name: str, config_key: str) -> Dict:
        '''Returns a specific named entry from a specific configuration category.
        For example if config_name="machines", and config_key="ppp6", it would \
        return a dict containing the machine configuration for ppp6'''
        pass

class JsonConfigDatabase(ConfigDatabase):
    '''A specific implementation of a ConfigDatabase, which reads the inputs from a hierachy
       of json files. 
    '''
    def __init__(self, imsi_config_path):
        self.imsi_config_path = imsi_config_path
        self.database = self._load_config()

    def _load_config(self) -> Dict:
        return combine_configs(self.imsi_config_path)

    def get_config(self, config_name: str) -> Dict:
        if config_name not in self.database:
            raise NameError(f'{config_name} not found in database created from {self.imsi_config_path}')
        return self.database[config_name]

    def get_parsed_config(self, config_name: str, config_key: str) -> Dict:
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

class CompilerFactory:
    @staticmethod
    def create_from_database(db: ConfigDatabase, machine, compiler_name: str = None):
        compiler_name = compiler_name or CompilerFactory.get_default_compiler(machine)
        compiler_configs = db.get_config('compilers')
        if compiler_name not in compiler_configs.keys():
            valid_compilers = ','.join(compiler_configs.keys())
            raise NameError(f'Compiler {compiler_name} not in compiler list ({valid_compilers})')
        compiler_config = copy.deepcopy(compiler_configs[compiler_name])
        compiler_config = CompilerFactory.apply_machine_specific_compiler_opts(compiler_config, machine.name)
        compiler_config = CompilerFactory.process_compiler_appends(compiler_config)
        return Compiler(name=compiler_name, parameters=compiler_config)

    @staticmethod
    def get_default_compiler(machine: Machine) -> str:
        """Retrieve the default compiler from the machine configuration"""
        return machine.get_default_compiler()
    
    @staticmethod
    def apply_machine_specific_compiler_opts(compiler_config: dict, machine_name: str) -> dict:
        if 'machine_specific' in compiler_config:
            machine_specifics = compiler_config['machine_specific']
            if machine_name in machine_specifics:
                machine_specific_overrides = copy.deepcopy(machine_specifics[machine_name])
                compiler_config = update(compiler_config, machine_specific_overrides)
                del compiler_config['machine_specific']
        return compiler_config

   

    @staticmethod
    def process_compiler_appends(compiler_config: dict) -> dict:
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
        return compiler_config

#    @staticmethod
#    def process_compiler_appends(compiler_config: dict) -> dict:
#        """Process compiler-specific append options"""
#        for language, lang_config in compiler_config.items():
#            if isinstance(lang_config, dict):
#                for options, values in lang_config.items():
#                    if isinstance(values, dict) and "APPEND" in values:
#                        append_options = values.pop("APPEND", {})
#                        for option, flags in append_options.items():
#                            if option in values:
#                                values[option] += flags
#                            elif "DEFAULT" in values:
#                                values["DEFAULT"] += flags
#                            else:
#                                print(f"Nowhere found to append {option}")
#        return compiler_config

class Configuration:
    '''This is a class used to compose all the elements of a configuration'''
    def __init__(self, model: Model, experiment: Experiment, machine: Machine, compiler: Compiler):
        self.model = model
        self.experiment = experiment
        self.machine = machine
        self.compiler = compiler
        self.combined_components = update(copy.deepcopy(model.parameters['components']),
                                          copy.deepcopy(experiment.parameters['components']))

class ConfigManager:
    '''This class is used to establish configuration objects, as well as save/load them for later use'''
    # Injecting the DB is good, but it might be useful to initialize it inline.
    def __init__(self, db: ConfigDatabase):
        self.db = db
        self.CONFIG_FILE_PATH = 'configuration.json'

    def create_configuration(self, model_name, experiment_name, machine_name=None, compiler_name=None):
        experiment = self.create_experiment(experiment_name)
        model = self.create_model(model_name)
        machine = self.create_machine(machine_name)
        compiler = self.create_compiler(machine, compiler_name)
        #compiler = Compiler(name='fake', parameters={})
        return Configuration(model, experiment, machine, compiler)

    def create_experiment(self, experiment_name: str) -> Experiment:
        experiment_data = self.db.get_parsed_config('experiments', experiment_name)
        return Experiment(name=experiment_name, parameters=experiment_data)

    def create_model(self, model_name: str) -> Model:
        model_data = self.db.get_parsed_config('models', model_name)
        return Model(name=model_name, parameters=model_data)

    def create_machine(self, machine_name: str = None) -> Machine:
        return MachineFactory.create_from_database(self.db, machine_name)
    
    def create_compiler(self, machine: Machine, compiler_name: str = None) -> Compiler:
        return CompilerFactory.create_from_database(self.db, machine, compiler_name)

    def save_configuration(self, configuration: Configuration):
        """Save the configuration to a file"""
        config_dict = {
            "model": configuration.model.__dict__,
            "experiment": configuration.experiment.__dict__,
            "machine": configuration.machine.__dict__,
            "compiler": configuration.compiler.__dict__
        }
        with open(self.CONFIG_FILE_PATH, 'w') as file:
            json.dump(config_dict, file)

    def load_configuration(self) -> Configuration:
        """Load the configuration from a file"""
        try:
            with open(self.CONFIG_FILE_PATH, 'r') as file:
                config_data = json.load(file)
                # Reconstruct Model object
                model = Model(**config_data['model'])
                # Reconstruct Experiment object
                experiment = Experiment(**config_data['experiment'])
                # Reconstruct Machine object
                machine = Machine(**config_data['machine'])
                # Reconstruct Compiler object
                compiler = Compiler(**config_data['compiler'])
                # Create Configuration object
                return Configuration(model, experiment, machine, compiler)
        except FileNotFoundError:
            return None


if __name__ == "__main__":
    db = JsonConfigDatabase(imsi_config_path='/home/swartn/canesm/imsi-config/')
    config_manager = ConfigManager(db)
    configuration = config_manager.create_configuration(model_name='canesm51_p1',
                                                        experiment_name='cmip6-historical',
                                                        machine_name='robert',
                                                        #compiler_name='dog'
                                                        )
    config_manager.save_configuration(configuration)
    print(json.dumps(configuration.compiler.parameters, indent=2))
    configuration2 = config_manager.load_configuration()
    assert configuration.experiment.parameters == configuration2.experiment.parameters

