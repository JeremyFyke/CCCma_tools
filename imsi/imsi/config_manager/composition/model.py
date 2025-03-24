from pydantic import BaseModel, ConfigDict, Field, field_validator
from typing import Dict, List, Optional, Any
from pathlib import Path


class ComponentResources(BaseModel):
    model_config = ConfigDict(extra="allow")
    mpiprocs: int = Field(..., description="Required number of MPI processes.")
    ompthreads: int = Field(..., description="Required number of OpenMP threads.")


class Component(BaseModel):
    model_config = ConfigDict(extra="allow")
    exec: str = Field(..., description="Executable name.")
    resources: ComponentResources
    config_dir: Path = Field(..., description="Path to configuration directory.")
    # namelists are an option nested dictionaries
    namelists: Optional[Dict[str, dict]] = None
    cpp_defs: Optional[Dict[str, dict]] = None
    input_files: Optional[Dict[str, str]] = None
    output_files: Optional[Dict[str, str]] = None
    directory_packing: Optional[Any] = None

    @field_validator("config_dir")
    def config_dir_must_exist(cls, config_dir: Path):
        """This modifies config_dir to be at the defined subconfig."""
        config_dir = Path("src", "imsi-config", config_dir)
        if not config_dir.exists():
            raise FileNotFoundError(f"Config directory {config_dir} does not exist.")
        return config_dir

    @field_validator("namelists")
    def namelist_files_must_exist(cls, namelist_paths: Optional[Dict[str, Path]], values):
        config_dir = values.data.get("config_dir")
        if namelist_paths:
            for filename in namelist_paths:
                full_path = Path(config_dir, filename)
                if not full_path.exists():
                    raise FileNotFoundError(f"File {filename} expected at {full_path} does not exist.")
        return namelist_paths
    
    @field_validator("cpp_defs")
    def cpp_file_must_exist(cls, cpp_paths: Optional[Dict[str, Path]], values):
        config_dir = values.data.get("config_dir")
        if cpp_paths:
            for filename in cpp_paths:
                full_path = Path(config_dir, filename)
                if not full_path.exists():
                    raise FileNotFoundError(f"File {filename} expected at {full_path} does not exist.")


class ModelDefinition(BaseModel):
    model_config = ConfigDict(extra="allow")
    source_id: str
    variant_id: str
    short_name: str
    description: str
    postproc_profile: str
    inherits_from: Optional[List[str]] = None
    scientifically_validated: Optional[bool] = None
    repository_tag: Optional[str] = None
    uxxx: Optional[str] = None
    prefix: Optional[str] = None
    model_filename_prefix: Optional[str] = None
    model_rs_filename_prefix: Optional[str] = None
    components: Dict[str, Component] = Field(..., min_items=1, description="At least one component is required.")


class Model(BaseModel):
    '''Model configuration Pydantic model'''
    name: str
    parameters: ModelDefinition  # Ensure dictionary values conform to ModelDefinition
