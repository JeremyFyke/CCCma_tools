from pydantic import BaseModel, Field, FilePath, DirectoryPath
from omegaconf import DictConfig, ListConfig
from typing import Any, Dict, List, Tuple, Optional, Annotated, Union


class EnsembleLevelVars(BaseModel):
    """Class with config variables -- logically configure so that
    they only require one definition for a given ensemble run."""

    user: Annotated[str, Field(..., description="User ID")]
    run_directory: Optional[DirectoryPath] = "."
    config_table: Optional[FilePath] = None
    aliases: Optional[dict] = None
    share_repo: Optional[bool] = False


class MemberLevelVars(BaseModel):
    """Class provides main interaction with entry config data."""

    config_data: dict = Field(..., description="Configuration data for the ensemble")

    def check_list_size_equal(self, listed_vars: Dict[Tuple[str, ...], List[Any]]):
        sizes = [
            len(value) for value in listed_vars.values() if not isinstance(value, str)
        ]
        listed_vars_size = {
            tuple(key): len(value)
            for key, value in listed_vars.items()
            if not isinstance(value, str)
        }
        if not sizes:
            raise ValueError(
                "No lists found in config. For a single ensemble member, use 'name: [var]' in the config."
            )

        if len(set(sizes)) != 1:
            size_report = {":".join(key): val for key, val in listed_vars_size.items()}

            v = {}
            for key, value in sorted(size_report.items()):
                v.setdefault(value, []).append(key)

            raise ValueError(
                f"All lists in the configuration data must have the same size.\n"
                f"Sizes are {v}"
            )

    def _extract_lists(
        self, data: Dict[str, Any], parent_keys: List[str] = None
    ) -> Dict[Tuple[str, ...], List[Any]]:
        """Recursively extract lists from a nested dictionary."""
        if parent_keys is None:
            parent_keys = []

        listed_vars = {}
        for key, value in data.items():
            current_keys = parent_keys + [key]
            if isinstance(value, (ListConfig, list)):
                listed_vars[tuple(current_keys)] = value
            elif isinstance(value, (DictConfig, dict)):
                # Recurse into nested dictionaries
                nested_lists = self._extract_lists(value, current_keys)
                listed_vars.update(nested_lists)
        return listed_vars

    def get_listed_vars(self) -> Dict[Tuple[str, ...], List[Any]]:
        """Get all lists from the configuration data, including nested ones."""
        listed_vars = self._extract_lists(self.config_data)
        self.check_list_size_equal(listed_vars)
        return listed_vars

    @property
    def ensemble_size(self) -> int:
        """Return the size of the ensemble, assuming all lists have the same size."""
        varlist = self.get_listed_vars()
        return len(list(varlist.values())[0])


class InputConfig(BaseModel):
    ensemble_level: EnsembleLevelVars
    member_level: MemberLevelVars
