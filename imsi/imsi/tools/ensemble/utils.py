from imsi.tools.ensemble.table_utils.table_model import TextTableVars
from imsi.cli.core_cli import setup, config, build, submit
import click
from pydantic.dataclasses import dataclass
from pydantic import BaseModel
from omegaconf import OmegaConf, DictConfig
from typing import Any, Dict, List, Tuple, Optional
from pathlib import Path
import os
import json
import subprocess
import contextlib


@contextlib.contextmanager
def change_dir(path):
    cwd = os.getcwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(cwd)


def setup_ensemble_run_dirs(run_path, table, repo=None, fetch_method=None, ver=None):
    # Change cwd into run_path
    os.chdir(run_path.resolve())  # TODO: Rethink/refactor

    for run in table:
        run = OmegaConf.create(run)

        # get the parameters that are only part of the setup command
        setup_args = get_keys_only_expected_by_command(run, setup)

        # Special treatment to override repo, fetch_method, and ver for sharing repo
        if fetch_method is not None:
            setup_args["fetch_method"] = fetch_method
        if repo is not None:
            setup_args["repo"] = repo

        # always over ride with version from function call
        setup_args["ver"] = ver

        ctx = click.Context(setup, obj={"FORCE": True, "LOG": True})
        try:
            ctx.invoke(setup, **setup_args)
        except Exception as e:
            click.echo(f"Error while processing {setup_args['runid']}: {e}")
            raise e


def save_restart_files(run_path, table):
    for run in table:
        run = OmegaConf.create(run)
        runid_path = (run_path / run.runid).resolve()
        subprocess.run("./save_restart_files.sh", cwd=runid_path)


def config_ensemble_run_dirs(run_path, table):
    with change_dir(run_path.resolve()):  # TODO: Rethink/refactor
        for run in table:
            run = OmegaConf.create(run)
            setup_args = get_keys_only_expected_by_command(run, setup)

            path_to_imsi_config = (
                run_path / run.runid / f"imsi_configuration_{run.runid}.json"
            )
            try:
                imsi_config = OmegaConf.load(path_to_imsi_config)
            except FileNotFoundError:
                click.echo(
                    f"Configuration file not found: {path_to_imsi_config}. See output for errors in setup."
                )
                return

            for full_key_path, value in get_keys_not_in_setup_args(run, setup_args):
                update_config_at_keypath(imsi_config, full_key_path, value)

            config_jsonable = OmegaConf.to_container(imsi_config)
            with open(path_to_imsi_config, "w") as f:
                json.dump(config_jsonable, f, indent=2)

            with change_dir(run_path / run.runid):  # TODO: Rethink/refactor
                ctx = click.Context(config, obj={"FORCE": True, "LOG": True})
                try:
                    ctx.invoke(config)
                except AttributeError as e:
                    click.echo(
                        f"Error while running config for {setup_args['runid']}."
                        "Check that the full keypaths are compatible with the configuration.\n"
                        "A common cause of this error is a missing level or key in the configuration."
                    )
                    return


def loop_command_on_table(command, run_path, table):
    for run in table:
        run = OmegaConf.create(run)
        runid_path = Path(run_path, run.runid)
        with change_dir(runid_path):
            ctx = click.Context(command, obj={"FORCE": True, "LOG": True})
            try:
                ctx.invoke(command)
            except Exception as e:
                click.echo(f"Error while running {command.name} for {run.runid}: {e}")
                return


def get_keys_not_in_setup_args(d, setup_args, parent_key=""):
    """
    Recursively yield key paths and values from the dictionary `d`
    where keys are not in `setup_args`.
    """
    for key, value in d.items():
        full_key = f"{parent_key}:{key}" if parent_key else key
        full_key = TextTableVars.convert_to_bracket_notation(full_key)
        if isinstance(value, (dict, DictConfig)):
            # Recursively check nested dictionaries
            yield from get_keys_not_in_setup_args(value, setup_args, full_key)
        else:
            # Yield the key path if the key is not in setup_args
            if key not in setup_args:
                yield full_key, value


def get_keys_only_expected_by_command(
    run: DictConfig, command: click.Command
) -> Dict[str, Any]:
    # get the parameters that are only part of the setup command
    expected_args = {param.name: param for param in command.params}
    command_args = {k: v for k, v in run.items() if k in expected_args}
    return OmegaConf.create(command_args)


def update_config_at_keypath(config, key_path, value):
    """
    Update the configuration dict at a nested key path.
    """
    # Uncomment this block after the config is changed to be fully resolve in imsi.
    # if OmegaConf.select(config, key_path) is None:
    #     raise ValueError(f"Key path '{key_path}' not found in the configuration.")

    OmegaConf.update(config, key_path, value)


def run_setup_and_config(ensemble_config, table):
    run_path = Path(ensemble_config.ensemble_level.run_directory).resolve()
    run_path.mkdir(parents=True, exist_ok=True)

    first_member_version = table[0].get("ver", None)
    # get version from all runs where it is present

    if ensemble_config.ensemble_level.share_repo:
        list_of_ver = [run["ver"] for run in table if "ver" in run]
        if len(set(list_of_ver)) > 1:
            raise ValueError(
                "All runs must have the same version if share_repo is True"
            )

        try:
            # call first run with clone options
            setup_ensemble_run_dirs(run_path, [table[0]], ver=first_member_version)
        except Exception as e:
            click.echo(f"Error while processing {table[0]['runid']}: {e}")
            return
        linked_repo_src = run_path / table[0]["runid"] / "src"
        setup_ensemble_run_dirs(
            run_path,
            table[1:],
            repo=str(linked_repo_src.resolve()),
            fetch_method="link",
            ver=None,
        )  # call remaining runs with link method to first cloned repo
    else:
        setup_ensemble_run_dirs(run_path, table)

    config_ensemble_run_dirs(run_path, table)


def save_restart_files_entry(ensemble_config, table):
    run_path = Path(ensemble_config.ensemble_level.run_directory).resolve()
    save_restart_files(run_path, table)


def compile_ensemble(ensemble_config, table):
    run_path = Path(ensemble_config.ensemble_level.run_directory).resolve()
    loop_command_on_table(build, run_path, table)


def submit_ensemble(ensemble_config, table):
    run_path = Path(ensemble_config.ensemble_level.run_directory).resolve()
    loop_command_on_table(submit, run_path, table)
