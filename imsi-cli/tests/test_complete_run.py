import pytest
import subprocess
import shutil
from pathlib import Path
import socket
import logging
import os


logger = logging.getLogger(__name__)

# Function to check if a host is available
def is_host_available(host: str, port: int = 22, timeout: int = 5) -> bool:
    """Check if a host is available by trying to connect to a given port."""
    try:
        socket.setdefaulttimeout(timeout)
        with socket.create_connection((host, port)):
            return True
    except (socket.timeout, socket.error):
        return False

# Pytest fixture for determining the repository URL
@pytest.fixture
def repo():
    repos = {
        "gitlab.com": "git@gitlab.com:nannau/CanESM5.git",
        "gitlab.science.gc.ca": "git@gitlab.science.gc.ca:rna001/CanESM5.git",
    }
    return repos["gitlab.science.gc.ca"] if is_host_available("gitlab.science.gc.ca") else repos["gitlab.com"]

# Pytest fixture for the test branch
@pytest.fixture
def test_branch():
    return "cli-update-clone-steps"

# Helper function to run the imsi setup command
def run_imsi_setup(repo, test_branch, fetch_method=None, runid="test-imsi-run"):
    fetch_method_str = f" --fetch_method={fetch_method}" if fetch_method else ""
    test_run = (
        f"imsi setup{fetch_method_str} --repo={repo} --ver={test_branch} "
        f"--exp=cmip6-piControl --model=canesm51_p1 --seq=maestro --runid={runid}"
    )
    subprocess.run(test_run, shell=True)

# Pytest fixture to clean up the test directories after the test
@pytest.fixture
def cleanup():
    yield
    Path(".imsi-cli.log").unlink(missing_ok=True)
    Path(Path("test-imsi-run")/".imsi-cli.log").unlink(missing_ok=True)
    Path(Path("test-imsi-run-copy")/".imsi-cli.log").unlink(missing_ok=True)
    Path(Path("test-imsi-run-wrkdir")/".imsi-cli.log").unlink(missing_ok=True)

    shutil.rmtree(Path("test-imsi-run").resolve(), ignore_errors=True)
    shutil.rmtree(Path("test-imsi-run-copy").resolve(), ignore_errors=True)
    shutil.rmtree(Path("test-imsi-run-wrkdir").resolve(), ignore_errors=True)

@pytest.fixture
def cleanup_repo():
    yield

    shutil.rmtree(Path("test_clone").resolve(), ignore_errors=True)

def test_setup_default(repo, test_branch, cleanup, cleanup_repo):
    run_imsi_setup(repo, test_branch)
    assert Path("test-imsi-run").exists()
    assert Path("test-imsi-run/src/CCCma_tools/imsi").exists()
    assert Path("test-imsi-run/src/imsi-config/imsi-src").exists()  # symlink

def test_setup_copy(repo, test_branch, cleanup, cleanup_repo):
    # Clone the repo to a temporary directory
    clone_location = Path("test_clone").resolve()
    clone_repo = f"git clone -b {test_branch} --recursive {repo} {clone_location}"
    subprocess.run(clone_repo, cwd=Path(__file__).parent.resolve(), shell=True)
    checkout_branch = f"git submodule foreach --recursive git checkout {test_branch}"
    subprocess.run(checkout_branch, cwd=clone_location, shell=True)
    assert clone_location.exists(), "directory not properly cloned!"
    
    run_imsi_setup(clone_location.resolve(), test_branch, fetch_method="copy", runid="test-imsi-run-copy")
    
    assert Path("test-imsi-run-copy").exists()
    assert Path("test-imsi-run-copy/src/CCCma_tools/imsi").exists()
    assert Path("test-imsi-run-copy/src/imsi-config/imsi-src").exists()  # symlink

def test_setup_symlink(repo, test_branch, cleanup, cleanup_repo):
    # Clone the repo to a temporary directory
    clone_location = Path("test_clone").resolve()
    clone_repo = f"git clone -b {test_branch} --recursive {repo} {clone_location}"
    subprocess.run(clone_repo, cwd=Path(__file__).parent.resolve(), shell=True)
    checkout_branch = f"git submodule foreach --recursive git checkout {test_branch}"
    subprocess.run(checkout_branch, cwd=clone_location, shell=True)
    assert clone_location.exists(), "directory not properly cloned!"
    
    run_imsi_setup(clone_location.resolve(), test_branch, fetch_method="link", runid="test-imsi-run-copy")
    
    assert Path("test-imsi-run-copy").exists()
    assert Path("test-imsi-run-copy/src/CCCma_tools/imsi").exists()
    assert Path("test-imsi-run-copy/src/imsi-config/imsi-src").exists()  # symlink

def test_setup_and_config_workdir(repo, test_branch, cleanup, cleanup_repo):
    run_imsi_setup(repo, test_branch, runid="test-imsi-run-wrkdir")
    os.environ["WRK_DIR"] = str(Path("test-imsi-run-wrkdir").resolve())
    process = subprocess.Popen("imsi config", stdout=subprocess.PIPE, stdin=subprocess.PIPE, shell=True)
    process.communicate("r\n".encode())
    # check for errors
    assert "ERROR" not in open(".imsi-cli.log").read()
    assert Path("test-imsi-run-wrkdir").exists()
    assert Path("test-imsi-run-wrkdir/src/CCCma_tools/imsi").exists()
    assert Path("test-imsi-run-wrkdir/src/imsi-config/imsi-src").exists()  # symlink


def test_imsi_list(repo, test_branch):
    run_imsi_setup(repo, test_branch)
    test_run = "imsi list -emco"
    result = subprocess.run(test_run, cwd=Path("test-imsi-run").resolve(), shell=True, stdout=subprocess.PIPE,)
    # assert result.returncode == 0
    # check the cli log for any errors
    assert "ERROR" not in open(".imsi-cli.log").read()

def test_imsi_set(setup_imsi_for_tests):
    test_run = "imsi set -h"
    result = subprocess.run(test_run, cwd=Path("test-imsi-run").resolve(), shell=True)
    assert result.returncode == 0
    # check the cli log for any errors
    assert "ERROR" not in open(Path("test-")".imsi-cli.log").read()

def test_imsi_reload(setup_imsi_for_tests):
    test_run = "imsi reload"
    process = subprocess.Popen(test_run, cwd=Path("test-imsi-run").resolve(), stdout=subprocess.PIPE, stdin=subprocess.PIPE, shell=True)
    process.communicate("r\n".encode())
    # check the cli log for any errors
    assert "ERROR" not in open(".imsi-cli.log").read()
    
