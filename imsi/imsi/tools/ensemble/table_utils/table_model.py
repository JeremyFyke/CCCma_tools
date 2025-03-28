from imsi.tools.ensemble.table_utils.data_model import (
    EnsembleLevelVars,
    MemberLevelVars,
)
from imsi.tools.ensemble.table_utils.table_utils import (
    add_nested_key,
    check_identical_keys_in_dicts,
    check_runids_not_identical,
    get_keys,
    remove_explicit_none,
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
        broadcasted_members = BroadcastedConfigList(member_level=self.member_level)
        cfg_list = broadcasted_members.expand_config()
        cfg_list = [remove_explicit_none(d) for d in cfg_list]
        check_runids_not_identical(cfg_list)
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

    def read_table(self) -> DictConfig:
        """Load csv as pandas dataframe and inject heirarchy into configuration object"""
        data = pd.read_csv(
            self.ensemble_level.config_table,
            comment="#",
            sep=r"\s*,\s*",
            engine="python",
        )
        # replace missing values to be explicit None
        data = data.replace({float("nan"): None})
        data_dict = OmegaConf.create({col: data[col].tolist() for col in data.columns})
        config_dict = OmegaConf.create({})

        # replace keys with aliases
        if self.ensemble_level.aliases:
            data_dict = self.replace_aliases(data_dict, self.ensemble_level.aliases)

        for key in data_dict.keys():
            if ":" in key:
                # traverse key to add to nested dictionary
                try:
                    add_nested_key(config_dict, key, data_dict[key])
                except Exception as e:
                    raise ValueError(
                        f"Error adding key {key} to data_dict. This is likely caused by conflicting definitions of key paths provided as both a parameter and nested key."
                    )
            else:
                # Directly assign the list if it's not a nested key
                config_dict[key] = data_dict[key]

        return config_dict

    def get_table(self):
        """Combine the csv and member level config data to produce a list of configurations."""
        # create and resulve the table
        table = OmegaConf.to_container(self.read_table(), resolve=True)
        # create and resolve the member level data from entry
        member_data = OmegaConf.create(self.member_level.config_data)
        member_level_dict = OmegaConf.to_container(member_data, resolve=True)
        # update the member level data with the table data
        member_level_dict.update(table)
        member_level_dict = OmegaConf.create(member_level_dict)
        # expand to list of configurations
        broadcasted_members = BroadcastedConfigList(
            member_level=MemberLevelVars(config_data=member_level_dict)
        )
        cfg_list = broadcasted_members.expand_config()
        # remove any keys with explicit None values
        cfg_list = [remove_explicit_none(d) for d in cfg_list]
        # verify that all runids are unique
        check_runids_not_identical(cfg_list)
        return cfg_list


class TextTableVars(CSVTableVars):
    """Inherit same functionality from CSVTableVars but with different read_table method."""

    warnings.warn(
        "Text files are a legacy ensemble tool input and are being deprecated. Please provide a csv table instead.",
        DeprecationWarning,
    )

    def read_table(self):
        """Load text table as pandas dataframe and inject heirarchy into configuration object"""
        data = pd.read_csv(self.ensemble_level.config_table, sep=r"\s+", comment="#")
        data_dict = {col: data[col].tolist() for col in data.columns}
        data_dict = OmegaConf.create(data_dict)
        config_dict = OmegaConf.create({})

        # replace keys with aliases
        if self.ensemble_level.aliases:
            data_dict = self.replace_aliases(data_dict, self.ensemble_level.aliases)

        for key in data_dict.keys():
            if ":" in key:
                add_nested_key(config_dict, key, data_dict[key])
            else:
                # Directly assign the list if it's not a nested key
                config_dict[key] = data_dict[key]

        return config_dict


class BroadcastedConfigList(BaseModel):
    """Takes information from the broadcasted vars and expands into a list of configurations"""

    member_level: MemberLevelVars

    def model_post_init(self, __context):
        """Process runid in the configuration data."""

        # check that the runid key is present
        if "runid" not in self.member_level.config_data:
            raise ValueError("A runid must be specified in the configuration.")

        # coerce runid key into list if not already
        runid_list = (
            [self.member_level.config_data["runid"]]
            if isinstance(self.member_level.config_data["runid"], str)
            else self.member_level.config_data["runid"]
        )
        # if a list is provided, check that all values are unique
        if len(runid_list) != len(set(runid_list)):
            raise ValueError("All runids must be unique.")

        # if runid is a single value but ensemble size is greater than 1, generate unique runids automatically
        is_single_runid = len(runid_list) == 1 and self.member_level.ensemble_size > 1
        if is_single_runid:
            unique_runid_list = []
            warnings.warn(
                "A single runid was provided for an ensemble size > 1. Unique runids will be generated unless also specified in table."
            )
            for i in range(self.member_level.ensemble_size):
                unique_runid_list.append(
                    f"{self.member_level.config_data['runid']}-{i}"  # add ensemble index to make unique
                )
            self.member_level.config_data["runid"] = unique_runid_list

    def _set_nested_value(
        self, data: Dict[str, Any], keys: Tuple[str, ...], value: Any
    ):
        """Recursively set a value in a nested dictionary."""
        for key in keys[:-1]:
            data = data[key]
        data[keys[-1]] = value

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

        check_identical_keys_in_dicts(config_list)

        return config_list


class YAMLTableVars(BaseModel):
    member_level: MemberLevelVars
    config_table: Optional[FilePath] = None

    def add_member_level_keys(self, dict_list: List[Dict[str, Any]]):
        """recursively compare keys in the first member of dict_list,
        and those in member_level config data and add the missing
        member_level config data to the rest of the members"""
        member_level_keys = get_keys(self.member_level.config_data)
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
                if key not in get_keys(d) and not is_list:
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
        check_identical_keys_in_dicts(cfg_list)
        check_runids_not_identical(cfg_list)
        cfg_list = self.add_member_level_keys(cfg_list)
        return cfg_list
