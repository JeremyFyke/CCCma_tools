from imsi_cli import imsi_logger
from git import Repo

logger = imsi_logger.setup_logger(__name__)

def recursive_clone(repo_address: str, local_name: str, ver: str) -> None:
    """
    Clone a git repository recursively, and consistently
    checkout a specified version across all submodules.

    Inputs:
        repo_address : The address to clone from, typically a URL.
        local_name : The name to use for the on-disk code.
        ver : The reference to checkout.
    """
    logger.info(f"🚀 Cloning {ver} from {repo_address} to {local_name}")
    repo = Repo.clone_from(repo_address, local_name, recursive=True)
    repo.git.checkout(ver)
    repo.submodule_update(recursive=True, init=True)

    for submodule in repo.submodules:
        submodule_repo = submodule.module()
        submodule_repo.git.checkout(ver)
        submodule_repo.submodule_update(recursive=True, init=True)
