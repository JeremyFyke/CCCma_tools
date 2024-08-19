import subprocess
import shutil
from pathlib import Path
import socket

import logging
logger = logging.getLogger(__name__)


def is_host_available(host: str, port: int = 22, timeout: int = 5) -> bool:
    """Check if a host is available by trying to connect to a given port."""
    try:
        socket.setdefaulttimeout(timeout)
        with socket.create_connection((host, port)):
            return True
    except (socket.timeout, socket.error):
        return False


def test_setup_default():
    repos = {
        "gitlab.com": "git@gitlab.com:nannau/CanESM5.git",
        "gitlab.science.gc.ca": "git@gitlab.science.gc.ca:CanESM/CanESM5.git",
    }
    # Determine the appropriate repo based on host availability, default to gitlab.com
    repo = (
        repos["gitlab.science.gc.ca"]
        if is_host_available("gitlab.science.gc.ca")
        else repos["gitlab.com"]
    )
    test_run = f"imsi setup --repo={repo} --ver=develop_canesm --exp=cmip6-piControl --model=canesm51_p1 --seq=maestro --runid=test-imsi-run"
    subprocess.run(test_run, shell=True)
    # check the cli log for any errors
    assert Path("test-imsi-run").exists()
    assert Path("test-imsi-run/src/CCCma_tools/imsi").exists()
    assert Path("test-imsi-run/src/imsi-config/imsi-src").exists() # symlink

def test_setup_copy():
    repos = {
        "gitlab.com": "git@gitlab.com:nannau/CanESM5.git",
        "gitlab.science.gc.ca": "git@gitlab.science.gc.ca:CanESM/CanESM5.git",
    }
    # Determine the appropriate repo based on host availability, default to gitlab.com
    repo = (
        repos["gitlab.science.gc.ca"]
        if is_host_available("gitlab.science.gc.ca")
        else repos["gitlab.com"]
    )
    # clone the repo to a temporary directory
    clone_repo = f"git clone --recursive {repo} test-imsi-run-canems-src"
    test_run = f"imsi setup  --fetch_method=copy --repo=test-imsi-run-canems-src --ver=develop_canesm --exp=cmip6-piControl --model=canesm51_p1 --seq=maestro --runid=test-imsi-run-copy"
    subprocess.run(clone_repo, shell=True)
    subprocess.run(test_run, shell=True)

    assert Path("test-imsi-run-copy").exists()
    assert Path("test-imsi-run-copy/src/CCCma_tools/imsi").exists()
    assert Path("test-imsi-run-copy/src/imsi-config/imsi-src").exists() # symlink

# def test_list():
#     # list test
#     test_run = "imsi --work_dir=test-imsi-run list"
#     subprocess.run(test_run, shell=True)
#     # check the cli log for any errors
#     assert "ERROR" not in open(".imsi-cli.log").read()

# def test_set():
#     # set test
#     test_run = "imsi --work_dir=test-imsi-run set --var=var1 --value=1.0"
#     subprocess.run(test_run, shell=True)
#     # check the cli log for any errors
#     assert "ERROR" not in open(".imsi-cli.log").read()

# def test_config():
#     # config test
#     test_run = "imsi --work_dir=test-imsi-run  config"
#     subprocess.run(test_run, shell=True)
#     # check the cli log for any errors
#     assert "ERROR" not in open(".imsi-cli.log").read()

# def test_reload():
#     # reload test
#     test_run = "imsi --work_dir=test-imsi-run  reload"
#     subprocess.run(test_run, shell=True)
#     # check the cli log for any errors
#     assert "ERROR" not in open(".imsi-cli.log").read()

# def test_remove():
#     # remove test
#     shutil.rmtree("test-imsi-run")
