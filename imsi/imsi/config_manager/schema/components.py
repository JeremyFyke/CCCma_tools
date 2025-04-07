from pydantic import BaseModel, RootModel, Field, ConfigDict, field_validator
from typing import Dict, Optional, Any
from pathlib import Path


class ComponentResources(BaseModel):
    model_config = ConfigDict(extra='allow')
    mpiprocs: int = Field(..., description='Required number of MPI processes.')
    ompthreads: int = Field(..., description='Required number of OpenMP threads.')


class Component(BaseModel):
    model_config = ConfigDict(extra='allow')
    exec: str = Field(..., description='Executable name.')
    resources: ComponentResources
    config_dir: Path = Field(..., description='Path to configuration directory.')
    # namelists are an option nested dictionaries
    namelists: Optional[Dict[str, dict]] = None
    compilation: Optional[Dict[str, dict]] = None
    input_files: Optional[Dict[str, str]] = None
    output_files: Optional[Dict[str, str]] = None
    directory_packing: Optional[Any] = None

    @classmethod
    def check_each_path(self, paths: Dict[str, str], values: Dict[str, str]) -> None:
        """Check if each path in the dictionary exists."""
        if not values.data.get('config_dir'):
            raise FileNotFoundError(
                f'Config directory {values.data.get("config_dir")} does not exist.'
            )
        for filename in paths:
            full_path = Path(
                'src', 'imsi-config', values.data.get('config_dir'), filename
            )
            if not full_path.exists():
                raise FileNotFoundError(
                    f'File {filename} expected at {full_path} does not exist.'
                )

    @field_validator('config_dir')
    def config_dir_must_exist(cls, config_dir: Path):
        """This modifies config_dir to be at the defined subconfig."""
        if not Path('src', 'imsi-config', config_dir).exists():
            raise FileNotFoundError(f'Config directory {config_dir} does not exist.')
        return config_dir

    @field_validator('namelists')
    def namelist_files_must_exist(
        cls, namelist_paths: Optional[Dict[str, Path]], values
    ):
        cls.check_each_path(namelist_paths, values) if namelist_paths else None
        return namelist_paths

    @field_validator('compilation')
    def compilation_file_must_exist(
        cls, compilation: Optional[Dict[str, Path]], values
    ):
        cls.check_each_path(compilation, values) if compilation else None
        return compilation


class Components(RootModel[Dict[str, Component]]):
    """Dictionary-like container of Components."""

    pass
