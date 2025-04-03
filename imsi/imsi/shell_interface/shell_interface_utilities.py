'''
General utility functions for creating the "shell interface" (config directory) and associated files.
'''
from typing import List
import os
import shutil

from imsi.utils.git_tools import init_repo
from imsi.utils.general import delete_or_abort

def create_config_dirs(run_config_path: str, components: List[str], track=True, force=False):
    """Create the run config dir and subdirectories for each component."""
    # probably should add a "-f" kind of option to force the overwrite,
    # but otherwise ask if they are sure

    if force and track:
        print(f"WARNING: force=True is not allowed with track=True, ignoring force")
        force = False

    def _create(init=True):
        os.makedirs(run_config_path, exist_ok=True)
        for component in components:
                os.makedirs(os.path.join(run_config_path, component), exist_ok=True)
        if init:
            branch = os.path.basename(os.path.dirname(run_config_path))  # convention
            init_repo(path=run_config_path, branch=branch)

    if os.path.exists(run_config_path):
        if force:
            print(f"**WARNING**: config dir exists, overwriting at {run_config_path}")
            shutil.rmtree(run_config_path)
        else:
            if track:
                # behaviour should be so that all of the imsi-generated files of
                # the folder are overwritten, but any added by user are
                # preserved. this will essentially happen since the setup
                # through imsi will just target it's own files.
                # TODO however, if components change then there will be
                # imsi-generated files that may be left in the /config folder
                # that should be removed. consider targetting removing the
                # *original* filelist for deletion before creating
                # (hence keeping this logic block)
                pass
            else:
                delete_or_abort(run_config_path)
    _create(init=track)


if __name__ == "__main__":
    # Only for original dev testing. See shell_interface_manager for more up to date tests.
    pass