import os, glob
from pathlib import Path

from imsi.tools.ensemble.ensemble_manager import change_dir
from imsi.user_interface.ui_manager import load_run_config
from imsi.cli.core_cli import force_dirs

class WRK_DIRConflictException(Exception):
    """Used to catch invalid paths to imsi run working directories and provide
    useful feedback to user"""

    pass


def clean_run(runid_path, setup, temp, data):
    '''Cleans disk space for a run'''

    # Check to see if WRK_DIR is set. If it is, make sure the path is the same as runid_path
    # If they are not the same we bail to prevent edge cases where you can accidentally clean 
    # the wrong run
    if Path(os.getenv("WRK_DIR", runid_path)).resolve() != Path(runid_path).resolve():
        raise ValueError(
            "Your 'WRK_DIR' is currently set to a location that differs from the runid_path you used."
            "Please make sure to unset 'WRK_DIR' before using imsi clean."
        )

    # use change_dir in ensemble to change directory then change back when finished.
    with change_dir(runid_path):
        force_dirs(Path("src"))
        config = load_run_config()


    parameters = config.get_subconfig("machine")['parameters']

    # print(parameters)

    # deletes the information in the temp space
    if temp:
        temp_dir = parameters['scratch_dir']
        print(f"delete temp directory {temp_dir}")

    # deletes the data from the run
    if data:
        data_dir = parameters['storage_dir']
        print(f"delete data directory {data_dir}")
    
    # deletes the setup directory. 
    if setup:
        print(f"delete setup directory {Path(runid_path).resolve()}")

