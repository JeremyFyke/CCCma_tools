# Pure test to see if we can use the config_manager to do something.
# i.e. create a way to use the config manager in downstream utilities

from config_manager import Configuration, JsonConfigDatabase, ConfigManager
from imsi.utils import get_date_string, flatten
import copy
import collections

def write_computational_environment(configuration: Configuration):
    """Writes out a file that can be sourced in a shell
       to set the computational environment for compiling and running the model.
    """
    machine_config = copy.deepcopy(configuration.machine.parameters)
    compiler_name = configuration.compiler.name

    # There is an issue with the below, in that the unordered dict can put
    # e.g. module purge after the module load sections.
    with open(f'computational_environment', 'w') as f:
        f.write("# Imsi created model environment file for compiling and running\n")
        datestr = get_date_string()
        f.write(f"# Created for {configuration.machine.name} on date: {datestr}")
        f.write("\n\n# Module definitions\n")
        # The below code combines the module actions under "all" with those under the specific
        # compiler being used and writes these out to the file.
        # It is important NOT to change the order of the keys below, as module command
        # order is important. There currently is an issue with this order changing.
        if compiler_name in machine_config['modules']:
            module_config_compiler = machine_config['modules'][compiler_name]
        else:
            module_config_compiler = {}

        module_config =  machine_config['modules']['all']
        if module_config:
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
        env_variable_config =  machine_config['environment_variables']['all']
        for k,v in env_variable_config.items():
            f.write(f'export {k}={v}\n')

        f.write("\n\n # Environment commands\n")
        env_command_config =  machine_config['environment_commands']['all']
        for k,v in env_command_config.items():
            f.write(f'{k} {v}\n')


def write_compilation_template(configuration: Configuration):
    """Writes out the compilation_template file based on a Configuraiton instance
    """
    machine_name = configuration.machine.name
    compiler_name = configuration.compiler.name
    compiler_config =  copy.deepcopy(configuration.compiler.parameters)

    with open(f'compilation_template', 'w') as f: #_{self.machine}_{self.compiler}
        f.write("# Imsi created model environment file for compilation\n")
        datestr = get_date_string()
        f.write(f"# Created for the compiler: {compiler_name} on machine: {machine_name} on date: {datestr}")
        f.write("\n\n#Compiler flag options\n")
        for language, lang_config in compiler_config.items():
            f.write(f'\n\n#{language} options\n')
            # Basically what is happening here is we are collapsing the structure
            # below a given language (e.g. fortran). Then if a key (e.g. FFLAGS)
            # appears at the top-level, it overwrites the values for that key under "all", however
            # if it appears below an "APPEND" key, it is appended to the values under "all".
            # There might be a slicker way (reduce?), but this produces the desired behaviour.
            if isinstance(lang_config, collections.abc.MutableMapping):
                flat_lang_config = flatten(lang_config)
                for k,v in flat_lang_config.items():
                    knoappend = k.replace('APPEND_','')
                    if isinstance(v, list):
                        argstr=' '.join(v)
                    else:
                        argstr=v
                    f.write(f'{knoappend}={argstr}\n')

if __name__ == "__main__":
    # Create a test configuration and use it to write the computational environment file
    db = JsonConfigDatabase(imsi_config_path='/home/swartn/canesm/imsi-config/')
    config_manager = ConfigManager(db)
    configuration = config_manager.create_configuration(model_name='canesm51_p1',
                                                        experiment_name='cmip6-historical',
                                                        machine_name='niagara',
                                                        #compiler_name='dog'
                                                        )
    write_computational_environment(configuration)
    write_compilation_template(configuration)