import pytest
import tempfile
from pathlib import Path
from click.testing import CliRunner
from imsi.cli.entry import cli

import os

@pytest.fixture
def runner():
    return CliRunner()

@pytest.mark.parametrize("command", ["--help", "-h"])
def test_cli_initialization(runner, command):
    result = runner.invoke(cli, [command])
    assert result.exit_code == 0

@pytest.mark.parametrize("command_name", [
    "setup", "ensemble", "chunk-manager"
])
def test_cli_subcommands_added(runner, command_name):
    # Ensure each sub-command is present and can be invoked without errors
    result = runner.invoke(cli, [command_name, '--help'])
    assert result.exit_code == 0
    assert f"Usage: cli {command_name}" in result.output

@pytest.mark.parametrize("command_name", [
    "config", "build", "submit", "reload", "set", "list",
])
def test_cli_subcommands_requiring_repo(runner, command_name):
    with tempfile.TemporaryDirectory(prefix="pytest_", dir=".") as tmp_dir:
        with runner.isolated_filesystem(tmp_dir) as tmp_dir:
            Path(tmp_dir, "src").mkdir()
            result = runner.invoke(cli, [command_name, '--help'])

            assert result.exit_code == 0
            assert f"Usage: cli {command_name}" in result.output

# test that error is raised with wrong WRK_DIR
def test_cli_wrk_dir(runner):
    with tempfile.TemporaryDirectory(prefix="pytest_", dir=".") as tmp_dir:
        with runner.isolated_filesystem(tmp_dir) as tmp_dir:
            os.environ["WRK_DIR"] = tmp_dir
            result = runner.invoke(cli, ['setup', '--help'])
            assert result.exit_code == 1
            assert result.exception

# test that warning is raised if both WRK_DIR and src directory found
def test_cli_both_directories(runner):
    with tempfile.TemporaryDirectory(prefix="pytest_", dir=".") as tmp_dir:
        with runner.isolated_filesystem(tmp_dir) as tmp_dir:
            os.environ["WRK_DIR"] = tmp_dir
            # spoof a setup directory by making src
            Path(tmp_dir, "src").mkdir()
            with pytest.warns(UserWarning):
                result = runner.invoke(cli, ['setup', '--help'])
            del os.environ["WRK_DIR"]

# test that error is raised in src or WRK_DIR not set
def test_cli_no_directories(runner):
    with tempfile.TemporaryDirectory(prefix="pytest_", dir=".") as tmp_dir:
        with runner.isolated_filesystem(tmp_dir) as tmp_dir:
            result = runner.invoke(cli, ['config'])
            assert result.exit_code == 1
            assert result.exception