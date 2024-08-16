import subprocess
import shutil
from pathlib import Path

import logging
logger = logging.getLogger(__name__)

def test_setup():
    # setup test
    # This needs to be changed to the correct repo address once the MR is merged.
    test_run = "imsi setup --repo=git@gitlab.com:nannau/CanESM5.git --ver=add-imsi --exp=cmip6-piControl --model=canesm51_p1 --seq=maestro --runid=test-imsi-run"
    subprocess.run(test_run, shell=True)
    # check the cli log for any errors
    assert "ERROR" not in open(".imsi-cli.log").read()
    assert Path("test-imsi-run").exists()
    assert Path("test-imsi-run/src/CCCma_tools/imsi").exists()

def test_list():
    # list test
    test_run = "imsi --work_dir=test-imsi-run list"
    subprocess.run(test_run, shell=True)
    # check the cli log for any errors
    assert "ERROR" not in open(".imsi-cli.log").read()

def test_set():
    # set test
    test_run = "imsi --work_dir=test-imsi-run set --var=var1 --value=1.0"
    subprocess.run(test_run, shell=True)
    # check the cli log for any errors
    assert "ERROR" not in open(".imsi-cli.log").read()

def test_config():
    # config test
    test_run = "imsi --work_dir=test-imsi-run  config"
    subprocess.run(test_run, shell=True)
    # check the cli log for any errors
    assert "ERROR" not in open(".imsi-cli.log").read()

def test_reload():
    # reload test
    test_run = "imsi --work_dir=test-imsi-run  reload"
    subprocess.run(test_run, shell=True)
    # check the cli log for any errors
    assert "ERROR" not in open(".imsi-cli.log").read()

def test_remove():
    # remove test
    shutil.rmtree("test-imsi-run")