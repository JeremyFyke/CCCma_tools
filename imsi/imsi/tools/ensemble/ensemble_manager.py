from imsi.tools.ensemble.table_utils.table_utils import convert_to_bracket_notation
from imsi.cli.core_cli import setup, config, build, submit, save_restarts, status
from imsi.user_interface.setup_manager import InvalidSetupConfig

import os
import json
import contextlib

import click
from omegaconf import OmegaConf, DictConfig
from typing import Any, Generator
from pathlib import Path


@contextlib.contextmanager
def change_dir(path: Path) -> Generator:
    """Temporarily changes the working context to the given path."""
    cwd = os.getcwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(cwd)


def loop_click_command_on_table(command: callable, run_path: Path, tables) -> None:
    """Calls a click cli command for each member in the table."""
    for member in tables:
        member = OmegaConf.create(member)
        runid_path = Path(run_path, member.runid)
        with change_dir(runid_path):
            ctx = click.Context(command, obj={"FORCE": True, "LOG": True})
            try:
                ctx.invoke(command)
            except Exception as e:
                click.echo(
                    f"Error while running {command.name} for {member.runid}: {e}"
                )
                raise e


def save_restarts_ensemble(ensemble_config: DictConfig, tables: list) -> None:
    """Save restarts for each member in the ensemble."""
    run_path = Path(ensemble_config.ensemble_level.run_directory).resolve()
    loop_click_command_on_table(save_restarts, run_path, tables)


def compile_ensemble(ensemble_config: DictConfig, tables: list) -> None:
    """Compile each member in the ensemble."""
    run_path = Path(ensemble_config.ensemble_level.run_directory).resolve()
    loop_click_command_on_table(build, run_path, tables)


def submit_ensemble(ensemble_config: DictConfig, tables: list) -> None:
    """Submit each member in the ensemble."""
    run_path = Path(ensemble_config.ensemble_level.run_directory).resolve()
    loop_click_command_on_table(submit, run_path, tables)


def status_ensemble(ensemble_config: DictConfig, tables: list) -> None:
    run_path = Path(ensemble_config.ensemble_level.run_directory).resolve()
    loop_click_command_on_table(status, run_path, tables)


def setup_ensemble_members(run_path: Path, tables: list) -> None:
    """Run setup command for each run in the ensemble.
    Extracts the setup arguments from the table and runs the setup command.
    """
    with change_dir(run_path.resolve()):  # TODO: Rethink/refactor
        for member in tables:
            member = OmegaConf.create(member)
            setup_args = get_command_args(member, setup)
            ctx = click.Context(setup, obj={"FORCE": True, "LOG": True})
            try:
                ctx.invoke(setup, **setup_args)
            except InvalidSetupConfig as e:
                raise InvalidSetupConfig(
                    f"Error while running setup for {setup_args['runid']}: {e}"
                )


def check_versions_not_unique(tables: list) -> None:
    """If share_repo is True, all runs must have the same version."""
    versions = {member["ver"] for member in tables if "ver" in member}
    if len(versions) > 1:
        raise ValueError("All runs must have the same version if share_repo is True")


def override_table_values_for_shared_repo(run_path: Path, tables: list) -> None:
    """Override these setup args table values for shared repo."""
    for member in tables[1:]:
        member.update(
            {
                "fetch_method": "link",
                "repo": str(run_path / tables[0]["runid"] / "src"),
                "ver": None,
            }
        )


def run_setup_and_config(ensemble_config: DictConfig, tables: list) -> None:
    """Setup the ensemble run directories and run the config command."""
    run_path = Path(ensemble_config.ensemble_level.run_directory).resolve()
    run_path.mkdir(parents=True, exist_ok=True)

    if ensemble_config.ensemble_level.share_repo:
        check_versions_not_unique(tables)
        # start with first table as template
        setup_ensemble_members(run_path, [tables[0]])
        # link, set src, and ver None for remaining runs
        override_table_values_for_shared_repo(run_path, tables)
        # proceed with the rest of the runs
        setup_ensemble_members(run_path, tables[1:])
    else:
        setup_ensemble_members(run_path, tables)

    config_ensemble_members(run_path, tables)


def update_json_config_at_keypath(
    run_path: Path, member: DictConfig, setup_args: DictConfig
) -> None:
    """Update member resolved json file"""
    path_to_imsi_config = Path(
        run_path, member.runid, f"imsi_configuration_{member.runid}.json"
    )
    imsi_config = OmegaConf.load(path_to_imsi_config)

    # isolate keys that aren't in setup to update
    for full_key_path, value in get_keys_not_in_setup_args(member, setup_args):
        update_config_at_keypath(imsi_config, full_key_path, value)

    config_jsonable = OmegaConf.to_container(imsi_config)
    with open(path_to_imsi_config, "w") as f:
        json.dump(config_jsonable, f, indent=2)


def config_ensemble_members(run_path: Path, tables: list) -> None:
    """Loop through table members and run the config command."""
    with change_dir(run_path.resolve()):  # TODO: Rethink/refactor
        for member in tables:
            member = OmegaConf.create(member)
            setup_args = get_command_args(member, setup)
            update_json_config_at_keypath(run_path, member, setup_args)

            with change_dir(run_path / member.runid):  # TODO: Rethink/refactor
                ctx = click.Context(config, obj={"FORCE": True, "LOG": True})
                try:
                    ctx.invoke(config)
                except AttributeError as e:
                    click.echo(
                        f"Error while running config for {setup_args['runid']}."
                        "Check that the full keypaths are compatible with the configuration.\n"
                        "A common cause of this error is a missing level or key in the configuration."
                    )
                    raise e


def get_keys_not_in_setup_args(
    member: DictConfig, setup_args: DictConfig, parent_key: str = ""
) -> Generator[tuple[str, Any], None, None]:
    """
    Recursively yield key paths and values from member dictionaries
    where keys are not in `setup_args`.
    """

    for key, value in member.items():
        full_key = f"{parent_key}:{key}" if parent_key else key
        full_key = convert_to_bracket_notation(full_key)
        if isinstance(value, (dict, DictConfig)):
            # Recursively check nested dictionaries
            yield from get_keys_not_in_setup_args(value, setup_args, full_key)
        else:
            # Yield the key path if the key is not in setup_args
            if full_key not in setup_args:
                yield full_key, value


def get_command_args(run: DictConfig, command: click.Command) -> DictConfig[str, Any]:
    """Get the command arguments from the table for the given command."""
    expected_args = {param.name: param for param in command.params}
    command_args = {k: v for k, v in run.items() if k in expected_args}
    return OmegaConf.create(command_args)


def update_config_at_keypath(config: DictConfig, key_path: str, value: Any) -> None:
    """Update the configuration dict at a nested key path."""
    # Uncomment this block after the config is changed to be fully resolve in imsi.
    # if OmegaConf.select(config, key_path) is None:
    #     raise ValueError(f"Key path '{key_path}' not found in the configuration.")

    OmegaConf.update(config, key_path, value)
