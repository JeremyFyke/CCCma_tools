"""
git_tools
=========

This is a module to collect common version control operations.

It might be worth checking out e.g. https://gitpython.readthedocs.io/en/stable/

However, for now to reduce dependencies, and given the basic operations needed,
I'm just implementing a few functions here.

NCS, 10/2021
"""
import os
import shlex
import subprocess
from collections import OrderedDict

# NOTE: many git commands issued via subprocess are kept as full strings
# so that they are more easily searchable, but then split using shlex so
# that we don't have to use shell=True.

class GitException(Exception):
    """Exceptions from running git commands"""
    # generic
    def __init__(self, message, *args):
        super().__init__(message, *args)
        self.message = message
    def __str__(self):
        return str(self.message)

def is_git_repo(path):
    # simple check -- no subprocess  TODO replace
    if path is None:
        path = os.path.getcwd()
    git_dir = os.path.join(path, '.git')
    if os.path.exists(git_dir):
        return True
    else:
        return False

def recursive_clone(repo_address, local_name, ver, path=None):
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
        path : str, None
            Path of where to clone the repo, path/local_name. If None, cwd used.
    """
    if path is None:
        path = os.getcwd()
    local_name_path = os.path.join(path, local_name)

    # for clone: passing local_name instead of '.' with cwd set,
    # thus local_folder_path is not created in this function
    subprocess.run(["git", "clone", "--recursive", repo_address, local_name], cwd=path)
    subprocess.run(["git", "checkout", "--recurse-submodules", ver], cwd=local_name_path)
    subprocess.run(["git", "submodule", "update", "--recursive", "--init", "--checkout"], cwd=local_name_path)

def is_repo_clean(path=None):
    if path is None:
        path = os.getcwd()
    cmd_git_has_changes = "git status --porcelain=v1"           # strict version
    try:
        proc = subprocess.run(shlex.split(cmd_git_has_changes), capture_output=True, cwd=path)
    except subprocess.CalledProcessError as e:
        raise GitException(e.stderr.decode())
    return (False if proc.stdout else True, proc.stdout.decode().strip())

if __name__ == '__main__':
    SystemExit('Version control module not directly callable')