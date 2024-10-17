from imsi.user_interface import ui_manager as uim
from pydantic.dataclasses import dataclass
from pydantic import BaseModel
from omegaconf import OmegaConf, DictConfig
from typing import Any, Dict, List, Tuple, Optional
from pathlib import Path
import os
from imsi.ensemble.table_model import TextTableVars
import json 
import subprocess


class SetupArgs(BaseModel):
    # Not sure this is actually necessary
    # I added so that we could have the option of performing data validation
    # but really this should be happening in imsi ui manager
    runid: str
    repo: str 
    ver: str
    exp: str
    model: str
    fetch_method: str
    seq: Optional[str] = None
    machine: Optional[str] = None
    flow: Optional[str] = None


def call_ensemble_tool(imsi_function, ensemble_config, table):
    for run in table:
        run = OmegaConf.create(run)
        print(run)
        setup_args = SetupArgs(**run)
        imsi_function(ensemble_config, setup_args)

def setup_ensemble_run_dirs(run_path, table, repo=None, fetch_method=None):
    # Change cwd into run_path
    os.chdir(run_path.resolve())
    for run in table:
        run = OmegaConf.create(run)
        setup_args = SetupArgs(**run)
        uim.setup_run(
            setup_args.runid,
            setup_args.repo if repo is None else repo,
            setup_args.ver,
            setup_args.exp,
            setup_args.model,
            setup_args.fetch_method if fetch_method is None else fetch_method,
            force=True,
            seq=setup_args.seq,
            machine=setup_args.machine,
            flow=setup_args.flow,
        )

def save_restart_files(run_path, table):
    for run in table:
        run = OmegaConf.create(run)
        setup_args = SetupArgs(**run)
        runid_path = (run_path / setup_args.runid).resolve()
        subprocess.run("./save_restart_files.sh", cwd=runid_path, shell=True)

def config_ensemble_run_dirs(run_path, table):
    os.chdir(run_path.resolve())  # TIU
    for run in table:
        run = OmegaConf.create(run)
        setup_args = SetupArgs(**run)
        path_to_imsi_config = (
            run_path / setup_args.runid / f"imsi_configuration_{setup_args.runid}.json"
        )
        imsi_config = OmegaConf.load(path_to_imsi_config)

        for full_key_path, value in get_keys_not_in_setup_args(run, setup_args.model_dump()):
            update_config_at_keypath(imsi_config, full_key_path, value)

        config_jsonable = OmegaConf.to_container(imsi_config)
        with open(path_to_imsi_config, "w") as f:
            json.dump(config_jsonable, f, indent=2)
        os.chdir(run_path / setup_args.runid)  # TIU
        uim.update_config_from_json(force=True)
        os.chdir(run_path)  # TIU

def run_function(function, run_path, table):
    for run in table:
        run = OmegaConf.create(run)
        setup_args = SetupArgs(**run)
        os.chdir(run_path / setup_args.runid) # TIU
        function()
        os.chdir(run_path)  # TIU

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


def update_config_at_keypath(config, key_path, value):
    """
    Update the configuration dict at a nested key path.
    """
    # Uncomment this block after the config is changed to be fully resolve in imsi. 
    # if OmegaConf.select(config, key_path) is None:
    #     raise ValueError(f"Key path '{key_path}' not found in the configuration.")

    OmegaConf.update(config, key_path, value)


def ensemble_steps(ensemble_config, table):
    run_path = Path(ensemble_config.ensemble_level.run_directory).resolve()
    run_path.mkdir(parents=True, exist_ok=True)

    if ensemble_config.ensemble_level.share_repo:
        if len(set(run["ver"] for run in table)) > 1:
            raise ValueError("All runs must have the same version if share_repo is True")

        setup_ensemble_run_dirs(run_path, [table[0]])
        linked_repo_src = run_path / table[0]["runid"] / "src"
        setup_ensemble_run_dirs(
            run_path, table[1:], repo=str(linked_repo_src.resolve()), fetch_method="link"
        )
    else:
        setup_ensemble_run_dirs(run_path, table)

    config_ensemble_run_dirs(run_path, table)

def save_restart_files_entry(ensemble_config, table):
    run_path = Path(ensemble_config.ensemble_level.run_directory).resolve()
    save_restart_files(run_path, table)

def compile_ensemble(ensemble_config, table):
    run_path = Path(ensemble_config.ensemble_level.run_directory).resolve()
    run_function(uim.compile_model_execs, run_path, table)

def submit_ensemble(ensemble_config, table):
    run_path = Path(ensemble_config.ensemble_level.run_directory).resolve()
    run_function(uim.submit_run, run_path, table)
