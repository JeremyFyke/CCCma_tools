import pytest
from click.testing import CliRunner
from imsi.cli.entry import cli
from pathlib import Path
import subprocess
import shutil

# get hostname
import socket
hostname = socket.gethostname()

# set appropriate target repo based on host
if "ppp" in hostname:
    target_repo = "git@gitlab.science.gc.ca:CanESM/CanESM5.git"
elif "hpcr" in hostname:
    raise NotImplementedError("Tests will not successfully run on hpcr.")
else:
    target_repo = "https://gitlab.com/cccma/imsi/"

target_branch = "imsi_v0.4.0_release"  # change to imsi-integration when ready


@pytest.fixture
def runner():
    return CliRunner()


def clone_repo(tmp_dir):
    subprocess.run(
        [
            "git",
            "clone",
            "--recursive",
            target_repo,
        ],
        check=True,
        cwd=Path(tmp_dir).resolve(),
    )

    subprocess.run(
        ["git", "checkout", "--recurse-submodules", target_branch],
        check=True,
        cwd=Path(tmp_dir, "CanESM5").resolve(),
    )

    subprocess.run(
        ["git", "submodule", "update", "--recursive", "--checkout"],
        check=True,
        cwd=Path(tmp_dir, "CanESM5").resolve(),
    )

    subprocess.run(
        [
            "git",
            "submodule",
            "foreach",
            "--recursive",
            "git",
            "checkout",
            "--recurse-submodules",
            target_branch
        ],
        check=True,
        cwd=Path(tmp_dir, "CanESM5").resolve(),
    )


def run_test(runner, fetch_method, repo_path=None):

    repo_arg = (
        f"--repo={repo_path}"
        if repo_path
        else f"--repo={target_repo}"
    )

    copy_link_cmd = [
        "-f",
        "setup",
        "--runid=test-run",
        repo_arg,
        f"--fetch_method={fetch_method}",
        "--model=canesm51_p1",
    ]
    clone_cmd = [
        "-f",
        "setup",
        "--runid=test-run",
        repo_arg,
        f"--fetch_method={fetch_method}",
        "--model=canesm51_p1",
        f"--ver={target_branch}"
    ]
    result = runner.invoke(
        cli,
        copy_link_cmd if fetch_method in ["copy", "link"] else clone_cmd,
    )
    test_run_dir = Path.cwd() / "test-run"
    assert result.exit_code == 0, result.output
    assert test_run_dir.exists(), "Run directory not found"
    assert (
        test_run_dir / ".imsi-setup.log"
    ).exists(), "Log file not found in run directory"
    assert (test_run_dir / "src").exists(), "Source code not found in run directory"


def test_setup_tree_clone(runner):
    with runner.isolated_filesystem(".") as tmp_dir:
        try:
            run_test(runner, "clone")
        except Exception as e:
            shutil.rmtree(tmp_dir)
            raise e
    shutil.rmtree(tmp_dir)


@pytest.mark.parametrize("fetch_method", ["copy", "link"])
def test_setup_tree_copy_link(runner, fetch_method):
    with runner.isolated_filesystem(".") as tmp_dir:
        try:
            clone_repo(".")
            run_test(runner, fetch_method, Path("CanESM5").resolve())
        except Exception as e:
            shutil.rmtree(tmp_dir)
            raise e
    shutil.rmtree(tmp_dir)


def test_setup_invalid_arguments(runner):
    with runner.isolated_filesystem(".") as tmp_dir:
        result = runner.invoke(cli, ["-f", "setup", "--runid=test_run"])
        assert (
            "Your runid" in result.output
        ), "Configuration error not correctly being raised"
    shutil.rmtree(tmp_dir)
