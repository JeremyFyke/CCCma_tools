from imsi.tools.ensemble.table_utils.data_model import (
    EnsembleLevelVars,
    MemberLevelVars,
)

from pydantic import BaseModel, FilePath
from omegaconf import DictConfig, ListConfig, OmegaConf
from typing import Any, Dict, List, Tuple, Optional
import copy
import pandas as pd
import warnings


class YAMLVars(BaseModel):
    member_level: MemberLevelVars

    def get_table(self):
        mb = BroadcastedConfigList(member_level=self.member_level)
        cfg_list = mb.expand_config()
        cfg_list = [BroadcastedConfigList.remove_explicit_none(d) for d in cfg_list]
        return cfg_list


class CSVTableVars(BaseModel):
    """Class with supporting functions to read and process an ensemble text file."""

    ensemble_level: EnsembleLevelVars
    member_level: MemberLevelVars

    def replace_aliases(self, data_dict, aliases):
        """Replace keys with aliases."""
        for key, alias in aliases.items():
            if key in data_dict:
                data_dict[alias] = data_dict.pop(key)
        return data_dict

    @classmethod
    def convert_to_bracket_notation(self, key_string: str) -> str:
        keys = key_string.split(":")
        keylist = [f"[{key}]" for key in keys[1:]]
        return keys[0] + "".join(keylist)

    def read_table(self):
        data = pd.read_csv(
            self.ensemble_level.config_table,
            comment="#",
            sep="\s*,\s*",
            engine="python",
        )
        data = data.replace({float("nan"): None})
        data_dict = {col: data[col].tolist() for col in data.columns}
        data_dict = OmegaConf.create(data_dict)
        config_dict = OmegaConf.create({})

        # replace keys with aliases
        if self.ensemble_level.aliases:
            data_dict = self.replace_aliases(data_dict, self.ensemble_level.aliases)

        for key in data_dict.keys():
            if ":" in key:
                try:
                    key_path_full = self.convert_to_bracket_notation(key)
                    OmegaConf.update(
                        config_dict,
                        key_path_full,
                        data_dict[key],
                        force_add=True,
                        merge=True,
                    )
                except Exception as e:
                    raise ValueError(
                        f"Error adding key {key} to data_dict. This is likely caused by conflicting definitions of key paths provided as both a parameter and nested key."
                    )
            else:
                # Directly assign the list if it's not a nested key
                config_dict[key] = data_dict[key]

        return config_dict

    def get_table(self):
        csv_table_dict = OmegaConf.to_container(self.read_table(), resolve=True)
        member_data = OmegaConf.create(self.member_level.config_data)
        member_level_dict = OmegaConf.to_container(member_data, resolve=True)
        member_level_dict.update(csv_table_dict)
        member_level_dict = OmegaConf.create(member_level_dict)
        bv = BroadcastedConfigList(
            member_level=MemberLevelVars(config_data=member_level_dict)
        )
        cfg_list = bv.expand_config()
        cfg_list = [BroadcastedConfigList.remove_explicit_none(d) for d in cfg_list]
        return cfg_list


class TextTableVars(CSVTableVars):
    """Inherit same functionality from CSVTableVars but with different read_table method."""

    warnings.warn(
        "Text files are a legacy ensemble tool input and are being deprecated. Please provide a csv table instead.",
        DeprecationWarning,
    )

    def read_table(self):
        data = pd.read_csv(self.ensemble_level.config_table, sep=r"\s+", comment="#")
        data_dict = {col: data[col].tolist() for col in data.columns}
        data_dict = OmegaConf.create(data_dict)
        config_dict = OmegaConf.create({})

        # replace keys with aliases
        if self.ensemble_level.aliases:
            data_dict = self.replace_aliases(data_dict, self.ensemble_level.aliases)

        for key in data_dict.keys():
            if ":" in key:
                try:
                    key_path_full = self.convert_to_bracket_notation(key)
                    OmegaConf.update(
                        config_dict,
                        key_path_full,
                        data_dict[key],
                        force_add=True,
                        merge=True,
                    )
                except Exception as e:
                    raise ValueError(
                        f"Error adding key {key} to data_dict. This is likely caused by conflicting definitions of key paths provided as both a parameter and nested key."
                    )
            else:
                # Directly assign the list if it's not a nested key
                config_dict[key] = data_dict[key]

        return config_dict


class BroadcastedConfigList(BaseModel):
    """Takes information from the broadcasted vars and expands into a list of configurations"""

    member_level: MemberLevelVars

    def model_post_init(self, __context):
        """Process runid in the configuration data."""

        # check that the runid is present
        if "runid" not in self.member_level.config_data:
            raise ValueError("A runid must be specified in the configuration.")

        runid_list = (
            [self.member_level.config_data["runid"]]
            if isinstance(self.member_level.config_data["runid"], str)
            else self.member_level.config_data["runid"]
        )
        if len(runid_list) != len(set(runid_list)):
            raise ValueError("All runids must be unique.")

        is_single_runid = len(runid_list) == 1 and self.member_level.ensemble_size > 1
        if is_single_runid:
            unique_runid_list = []
            warnings.warn(
                "A single runid was provided for an ensemble size > 1. Unique runids will be generated unless also specified in table."
            )
            for i in range(self.member_level.ensemble_size):
                unique_runid_list.append(
                    f"{self.member_level.config_data['runid']}-{i}"
                )
            self.member_level.config_data["runid"] = unique_runid_list

    def _set_nested_value(
        self, data: Dict[str, Any], keys: Tuple[str, ...], value: Any
    ):
        """Recursively set a value in a nested dictionary."""
        for key in keys[:-1]:
            data = data[key]
        data[keys[-1]] = value

    @classmethod
    def get_keys(self, d, prefix=""):
        """Recursively extract all keys from a DictConfig or dictionary, including nested ones."""
        keys = set()
        for k, v in d.items():
            full_key = f"{prefix}:{k}" if prefix else k
            keys.add(full_key)
            if isinstance(v, (DictConfig, dict)):
                keys.update(self.get_keys(v, full_key))
        return keys

    @classmethod
    def check_identical_keys_in_dicts(self, dict_list):
        """Check if all dictionaries have identical keys and nested keys."""
        # Get the keys from the first dictionary
        expected_keys = self.get_keys(dict_list[0])

        # Compare keys from each subsequent dictionary
        for i, d in enumerate(dict_list[1:], start=1):
            if self.get_keys(d) != expected_keys:
                warnings.warn(
                    f"Keys {d} in config {i} do not match keys in config 0 meaning not all ensemble members are varying the same parameters. This may be intentional, in which case this warning is safe to ignore."
                )

    def expand_config(self) -> List[Dict[str, Any]]:
        """Expand the configuration to produce a list of configurations, one for each ensemble member."""
        ensemble_size = self.member_level.ensemble_size
        listed_vars = self.member_level.get_listed_vars()
        config_list = []

        for i in range(ensemble_size):
            broadcasted_vars = copy.deepcopy(self.member_level.config_data)
            for keys, value in listed_vars.items():
                self._set_nested_value(broadcasted_vars, keys, value[i])
            config_list.append(broadcasted_vars)

        self.check_identical_keys_in_dicts(config_list)

        return config_list

    @classmethod
    def remove_explicit_none(self, d):
        """Remove keys with explicit None values recursively from config_list"""
        for k, v in list(d.items()):
            if v is None:
                d.pop(k)
            if isinstance(v, (dict, DictConfig)):
                self.remove_explicit_none(v)
        return d


class YAMLTableVars(BaseModel):
    member_level: MemberLevelVars
    config_table: Optional[FilePath] = None

    def check_runids_not_identical(self, dict_list):
        """Check that all values of runid are unique."""
        runid_list = [d["runid"] for d in dict_list]
        if len(runid_list) != len(set(runid_list)):
            raise ValueError("All runids must be unique.")

    def add_member_level_keys(self, dict_list: List[Dict[str, Any]]):
        """recursively compare keys in the first member of dict_list,
        and those in member_level config data and add the missing
        member_level config data to the rest of the members"""
        member_level_keys = BroadcastedConfigList.get_keys(
            self.member_level.config_data
        )
        for d in dict_list:
            if not isinstance(d, DictConfig):
                d = OmegaConf.create(d)
            for key in member_level_keys:
                is_list = isinstance(
                    self.member_level.config_data[key], (list, ListConfig)
                )
                if is_list:
                    warnings.warn(
                        f"List found in member_level config '{key}' and will be ignored."
                    )
                if key not in BroadcastedConfigList.get_keys(d) and not is_list:
                    OmegaConf.update(
                        d, key, self.member_level.config_data[key], force_add=True
                    )

        return dict_list

    def get_table(
        self,
    ):
        if self.config_table is not None:
            cfg_list = OmegaConf.load(self.config_table)
        else:
            raise ValueError("No config table provided.")
        BroadcastedConfigList.check_identical_keys_in_dicts(cfg_list)
        self.check_runids_not_identical(cfg_list)
        cfg_list = self.add_member_level_keys(cfg_list)
        return cfg_list
