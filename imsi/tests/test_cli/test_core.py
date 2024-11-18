import pytest
from click.testing import CliRunner
from imsi.cli.entry import cli
import tempfile
from pathlib import Path
import subprocess


@pytest.fixture
def runner():
    return CliRunner()
 
def clone_repo(tmp_dir):
    subprocess.run(
        [
            "git",
            "clone",
            "--recursive",
            "git@gitlab.science.gc.ca:CanESM/CanESM5",
        ],
        check=True,
        cwd=Path(tmp_dir).resolve(),
    )

    subprocess.run(
        ["git", "checkout", "--recurse-submodules", "imsi-integration"],
        check=True,
        cwd=Path(tmp_dir, "CanESM5").resolve()
    )

    subprocess.run(
        ["git", "submodule", "update", "--recursive", "--checkout"],
        check=True,
        cwd=Path(tmp_dir, "CanESM5").resolve()
    )

    subprocess.run(
        ["git", "submodule", "foreach", "--recursive", "git", "checkout", "--recurse-submodules", "imsi-integration"],
        check=True,
        cwd=Path(tmp_dir, "CanESM5").resolve()
    )


def run_test(runner, tmp_dir, fetch_method, repo_path=None):
    repo_arg = f"--repo={repo_path}" if repo_path else "--repo=git@gitlab.science.gc.ca:CanESM/CanESM5"

    copy_link_cmd = ["-f", "setup", "--runid=test-run", repo_arg, f"--fetch_method={fetch_method}", "--model=canesm51_p1"]
    clone_cmd = ["-f", "setup", "--runid=test-run", repo_arg, f"--fetch_method={fetch_method}", "--model=canesm51_p1", "--ver=imsi-integration"]
    result = runner.invoke(
        cli,
        copy_link_cmd if fetch_method in ["copy", "link"] else clone_cmd,
    )

    test_run_dir = Path(tmp_dir, "test-run")
    assert test_run_dir.exists(), "Run directory not found"
    assert (test_run_dir / ".imsi-setup.log").exists(), "Log file not found in run directory"
    assert (test_run_dir / "src").exists(), "Source code not found in run directory"


def test_setup_tree_clone(runner):
    with tempfile.TemporaryDirectory(prefix="pytest_", dir=".") as tmp_dir:
        with runner.isolated_filesystem(tmp_dir) as tmp_dir:
            run_test(runner, tmp_dir, "clone")


def test_setup_tree_copy(runner):
    with tempfile.TemporaryDirectory(prefix="pytest_", dir=".") as tmp_dir:
        with runner.isolated_filesystem(tmp_dir) as tmp_dir:
            clone_repo(tmp_dir)
            run_test(runner, tmp_dir, "copy", Path(tmp_dir, "CanESM5").resolve())


def test_setup_tree_link(runner):
    with tempfile.TemporaryDirectory(prefix="pytest_", dir=".") as tmp_dir:
        with runner.isolated_filesystem(tmp_dir) as tmp_dir:
            clone_repo(tmp_dir)
            run_test(runner, tmp_dir, "link", Path(tmp_dir, "CanESM5").resolve())

def test_setup_invalid_arguments(runner):
    with tempfile.TemporaryDirectory(prefix="pytest_", dir=".") as tmp_dir:
        with runner.isolated_filesystem(tmp_dir) as tmp_dir:
            result = runner.invoke(cli, ["-f", "setup", "--runid=test_run"])
            assert "Your runid" in result.output, "Configuration error not correctly being raised"