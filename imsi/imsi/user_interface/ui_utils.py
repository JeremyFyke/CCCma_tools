import os
import shutil

from imsi.config_manager.config_manager import ConfigManager

def freeze_run_configuration(configuration: 'Configuration'):
    """Copies the current imsi configuration file to the configuration folder
    as a dotfile.

    By convention:
        source:       {work_dir}/imsi_configuration_{runid}.json
        destination:  {run_config_path}/.imsi_configuration_{runid}.json
    """
    wrk_dir = configuration.get_unique_key_value("work_dir")
    run_config_path = configuration.get_unique_key_value("run_config_path")
    runid = configuration.get_unique_key_value("runid")
    basename = f"imsi_configuration_{runid}.json"
    src = os.path.join(wrk_dir, basename)
    if not os.path.exists(src):
        raise FileNotFoundError(f"ERROR: missing imsi configuration file {src}")
    dst = os.path.join(run_config_path, f".{basename}")
    shutil.copy2(src, dst)


def save_setup_configuration(configuration: 'Configuration'):
    """Save the resolved imsi configuration state to files.
    A file will be written to the working directory (work_dir) and a copy
    will be made under the config directory (run_config_path) as a hidden
    file.

    By convention the basename of the file is imsi_configuration_{runid}.json
    """
    wrk_dir = configuration.get_unique_key_value("work_dir")
    run_config_path = configuration.get_unique_key_value("run_config_path")
    if not os.path.exists(run_config_path):
        os.makedirs(run_config_path, exist_ok=True)
    runid = configuration.get_unique_key_value("runid")
    config_manager = ConfigManager()

    basename = f"imsi_configuration_{runid}.json"
    filepath = os.path.join(wrk_dir, basename)
    config_manager.save_configuration(configuration, filepath=filepath)

    freeze_run_configuration(configuration)
