from typing import Any
from omegaconf import DictConfig, OmegaConf
import warnings


def convert_to_bracket_notation(key_string: str) -> str:
    """Convert a key string to bracket notation compatible with omegaconf keypaths"""
    keys = key_string.split(":")
    keylist = [f"[{key}]" for key in keys[1:]]
    return keys[0] + "".join(keylist)


def add_nested_key(config_dict: DictConfig, key: str, value: Any):
    """
    Traverse key with ':' to add it to a nested dictionary structure.
    """
    try:
        key_path_full = convert_to_bracket_notation(key)
        OmegaConf.update(
            config_dict,
            key_path_full,
            value,
            force_add=True,
            merge=True,
        )
    except Exception as e:
        raise ValueError(
            f"Error adding key {key} to config_dict. This may be caused by conflicting definitions of key paths provided as both a parameter and nested key."
        ) from e


def get_keys(member: DictConfig, prefix="") -> set:
    """Recursively extract all keys from a DictConfig or dictionary, including nested ones."""
    keys = set()
    for key, value in member.items():
        full_key = f"{prefix}:{key}" if prefix else key
        keys.add(full_key)
        if isinstance(value, (DictConfig, dict)):
            keys.update(get_keys(value, full_key))
    return keys


def check_identical_keys_in_dicts(dict_list: list):
    """Check if all dictionaries have identical keys and nested keys."""
    # Get the keys from the first dictionary
    expected_keys = get_keys(dict_list[0])

    # Compare keys from each subsequent dictionary
    for i, member in enumerate(dict_list[1:], start=1):
        if get_keys(member) != expected_keys:
            warnings.warn(
                f"Keys {member} in config {i} do not match keys in config 0 meaning not all ensemble members are varying the same parameters. This may be intentional, in which case this warning is safe to ignore."
            )


def check_runids_not_identical(cfg_list: list):
    """Check that all values of runid are unique."""
    runid_list = [d["runid"] for d in cfg_list]
    if len(runid_list) != len(set(runid_list)):
        raise ValueError("All runids must be unique.")


def remove_explicit_none(member):
    """Remove keys with explicit None values recursively from config_list"""
    for k, v in list(member.items()):
        if v is None:
            member.pop(k)
        if isinstance(v, (dict, DictConfig)):
            remove_explicit_none(v)
    return member
