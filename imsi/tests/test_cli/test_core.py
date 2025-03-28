import pytest
from click.testing import CliRunner
from imsi.cli.entry import cli
from pathlib import Path
import subprocess
import shutil

# get hostname
import socket
hostname = socket.gethostname()


@pytest.fixture
def config_params(request):
    pars = {
        "repo": request.config.getoption("--target-repo"),
        "branch": request.config.getoption("--target-branch"),
    }
    return pars


@pytest.fixture
def runner():
    return CliRunner()


def clone_repo(target_repo, target_branch, tmp_dir):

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


def run_test(runner, fetch_method, tmp_dir, target_repo, target_branch=None):

    copy_link_cmd = [
        "-f",
        "setup",
        "--runid=test-run",
        f"--repo={target_repo}",
        f"--fetch_method={fetch_method}",
        "--model=canesm51_p1",
    ]
    clone_cmd = [
        "-f",
        "setup",
        "--runid=test-run",
        f"--repo={target_repo}",
        f"--fetch_method={fetch_method}",
        "--model=canesm51_p1",
        f"--ver={target_branch}"
    ]
    result = runner.invoke(
        cli,
        copy_link_cmd if fetch_method in ["copy", "link"] else clone_cmd,
    )
    test_run_dir = Path(tmp_dir) / "test-run"
    assert result.exit_code == 0, result.output
    assert test_run_dir.exists(), "Run directory not found"
    assert (
        test_run_dir / ".imsi-setup.log"
    ).exists(), "Log file not found in run directory"
    assert (test_run_dir / "src").exists(), "Source code not found in run directory"


def test_setup_tree_clone(config_params, runner):
    target_repo = config_params["repo"]
    target_branch = config_params["branch"]

    with runner.isolated_filesystem() as tmp_dir:
        try:
            run_test(runner, "clone", tmp_dir, target_repo, target_branch)
        except Exception as e:
            raise e


@pytest.mark.parametrize("fetch_method", ["copy", "link"])
def test_setup_tree_copy_link(config_params, runner, fetch_method):
    target_repo = config_params["repo"]
    target_branch = config_params["branch"]

    with runner.isolated_filesystem() as tmp_dir:
        clone_repo(target_repo=target_repo, target_branch=target_branch, tmp_dir=tmp_dir)
        try:
            run_test(
                runner=runner,
                fetch_method=fetch_method,
                tmp_dir=tmp_dir,
                target_repo=Path("CanESM5").resolve()
            )
        except Exception as e:
            raise e


def test_setup_invalid_arguments(config_params, runner):
    with runner.isolated_filesystem(".") as tmp_dir:
        result = runner.invoke(cli, ["-f", "setup", "--runid=test_run"])
        assert (
            "Your runid" in result.output
        ), "Configuration error not correctly being raised"
    shutil.rmtree(tmp_dir)
