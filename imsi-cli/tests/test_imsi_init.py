import shutil
import tempfile
from git import Repo
import pytest
from imsi_cli.path_tools import recursive_clone
from pathlib import Path

@pytest.fixture(scope="function")
def temp_dir():
    dirpath = tempfile.mkdtemp()
    yield Path(dirpath)
    shutil.rmtree(dirpath)

@pytest.mark.parametrize("repo_address, ver", [
    ("https://gitlab.com/cccma/canesm.git", "develop_canesm"), 
    ("https://github.com/git/git", "master"),  # Example repository URL
])
def test_recursive_clone(temp_dir, repo_address, ver):
    local_name = temp_dir / "repo"
    recursive_clone(repo_address, str(local_name), ver)

    # Check that the repository was cloned
    assert local_name.exists()
    repo = Repo(str(local_name))
    assert repo.head.commit.hexsha == repo.commit(ver).hexsha
