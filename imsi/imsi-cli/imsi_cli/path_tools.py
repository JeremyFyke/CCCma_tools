from imsi_cli import imsi_logger
import pathlib
import re
import shutil
from typing import Union
import os
import subprocess

logger = imsi_logger.setup_logger(__name__)


def recursive_clone(repo_address, local_name, ver):
    """
    Clone a git repository recursively, and consistently
    checkout a specified version across all submodules.

    Inputs:
        repo_address : str
            The address to clone from, typically a url.
        local_name : str
            The name to use for the on disk code
        ver : str
            The reference to checkout
    """
    cwd = os.getcwd()
    subprocess.run(["git", "clone", "--recursive", repo_address, local_name])
    os.chdir(local_name)
    subprocess.run(["git", "checkout", "--recurse-submodules", ver])
    subprocess.run(
        ["git", "submodule", "update", "--recursive", "--init", "--checkout"]
    )
    os.chdir(cwd)


def check_runid(runid: str) -> None:
    "Checks length of runid and that it contains only lowercase alphanumeric characters or hyphens"
    runid_length = len(runid)
    if runid_length > 20:
        raise ValueError(
            f"Your runid ---> {runid} <--- is too long! "
            "Runids must be 20 or fewer characters to avoid conflicting with filename restrictions"
        )

    if not re.match(r"^[a-z0-9-]+$", runid):
        raise ValueError(
            f"Your runid ---> {runid} <--- contains unsupported characters! "
            'You must use a runid containing only lowercase alphanumeric characters "a-z0-9", or hyphens "-"'
            "Also, remember to make it short (<20chars) and unique to you"
            "Examples: runid=ncs-tst-ctrl-01"
        )


def check_imsi_path_config(path: pathlib.Path) -> None:
    if not path.exists():
        raise FileNotFoundError(f"{path} does not exist!")


def delete_or_abort(path: str) -> None:
    "Asks a user for input to abort or delete and replace an existing directory."
    path = pathlib.Path(path)
    if path.exists():
        choice = input(f"{path} already exists: Abort (a) or replace (r)? ")
        if choice == "a":
            print("Exiting")
            exit()
        elif choice == "r":
            logger.info(f"Deleting {path}")
            shutil.rmtree(path)
        else:
            print("Invalid input! Choices are 'a' or 'r'")
            delete_or_abort(path)


def link_repo(repo_address: Union[str, os.PathLike], local_name: Union[str, os.PathLike], ver: str) -> None:
    """
    Create a symbolic link for a repository directory.
    
    Args:
        repo_address (Union[str, os.PathLike]): The address of the repository.
        local_name (Union[str, os.PathLike]): The local directory name.
        ver (str): The version to link (not used in this function but kept for consistency).
    """
    logger.info(f"Linking {ver} from {repo_address} to {local_name}")
    try:
        os.symlink(repo_address, local_name)
    except OSError as e:
        logger.error(f"Failed to create symlink: {e}")

def copy_repo(repo_address: Union[str, os.PathLike], local_name: Union[str, os.PathLike], ver: str) -> None:
    """
    Copy a specific version of a repository into a local directory.
    
    Args:
        repo_address (Union[str, os.PathLike]): The address of the repository.
        local_name (Union[str, os.PathLike]): The local directory name.
        ver (str): The version to checkout.
    """
    logger.info(f"Copying {ver} from {repo_address} into {local_name}")
    try:
        shutil.copytree(repo_address, local_name, symlinks=True, ignore_dangling_symlinks=True)
    except shutil.Error as e:
        logger.error(f"Failed to copy repository: {e}")
