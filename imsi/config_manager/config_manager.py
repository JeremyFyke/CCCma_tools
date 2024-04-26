from imsi.utils import  combine_configs, parse_config_inheritance, recursive_lookup


@dataclass
class Experiment:
    name: str
    parameters: dict

    @classmethod
    def from_database(cls, db, experiment_name):
        experiment_data = db.get_experiment(experiment_name)
        return cls(name=experiment_name, parameters=experiment_data)

@dataclass
class Model:
    name: str
    parameters: dict

    @classmethod
    def from_database(cls, db, model_name):
        model_data = db.get_model(model_name)
        return cls(name=model_name, parameters=model_data)
    
class ConfigDatabase:
    """
    This is the top level class that creates an imsi database of all config info
    and gets the machine and compiler setup. 
    """
    def __init__(self, imsi_config_path):
        self.imsi_config_path = imsi_config_path
        self.database = combine_configs(imsi_config_path)

class ConfigManager:
    def __init__(self, imsi_config_path):
        self.db = ConfigDatabase(imsi_config_path)

    def create_configuration(self, experiment_name, model_name):
        experiment = Experiment.from_database(self.db, experiment_name)
        model = Model.from_database(self.db, model_name)
        return {
            'experiment': experiment,
            'model': model,
            # Add other components as needed
        }    
    
if __name__=="__main__":
    config_manager = ConfigurationManager(imsi_config_path)
    configuration = config_manager.create_configuration(experiment_name, model_name)