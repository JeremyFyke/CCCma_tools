
from pydantic import BaseModel, field_validator, Field, ConfigDict
from typing import Optional, Union, List


class BatchCommands(BaseModel):
    '''Batch commands'''
    model_config = ConfigDict(extra="allow")
    scheduler: str = Field(..., description="Scheduler")
    mpi_exec: str = Field(..., description="MPI executable")
    # TODO Make required 
    # (maestro cap should be updated to use these once the site 
    # config is added and these are added for each machine)
    pes_per_node: Optional[int] = Field(..., description="Number of PEs per node")


class MachineDefinition(BaseModel):
    '''Machine configuration dataclass'''
    model_config = ConfigDict(extra="allow")
    nodename_regex: str = Field(..., description="Regular expression to match the machine name")
    supported_compilers: list = Field(..., description="List of supported compilers")
    default_compiler: str = Field(..., description="Default compiler")
    scratch_dir: str = Field(..., description="Scratch directory")
    storage_dir: str = Field(..., description="Storage directory")
    sequencers: list = Field(..., description="List of sequencers")
    default_sequencing_suffix: str = Field(..., description="Default sequencing suffix")
    batch_commands: BatchCommands
    login_nodes: Optional[Union[List[str], str]] = Field(None, description="List of login nodes or a single login node")
    modules: Optional[dict] = Field(None, description="Modules to load")
    environment_variables: Optional[dict] = Field(None, description="Environment variables")
    environment_commands: Optional[dict] = Field(None, description="Environment commands") 

    @field_validator("supported_compilers")
    def check_supported_compilers(cls, supported_compilers):
        """Ensure the default compiler is in the supported compilers list."""
        if not supported_compilers:
            raise ValueError("No supported_compilers found in machine configuration")

        return supported_compilers


class Machine(BaseModel):
    '''Machine configuration dataclass'''
    name: str = Field(..., description="Machine name")
    parameters: MachineDefinition
    # This exists because it is required by CompilerFactory
    # However, of course there are many other elements of `parameters`
    # So whether this is an OK approach, or if the actual contents of
    # parameters should be more explicitly resolved as class variables
    # is a good question (also see below).

    def assert_compiler_supported(self, compiler_name: str):
        supported_compilers = self.parameters.supported_compilers
        if compiler_name not in supported_compilers:
            supported_compilers_str = ', '.join(supported_compilers)
            raise ValueError(f"Compiler {compiler_name} not in supported_compilers ({supported_compilers_str})")

    def get_default_compiler(self) -> str:
        """Retrieve the default compiler from the machine configuration"""
        compiler_profile_name = self.parameters.model_dump()['default_compiler']
        self.assert_compiler_supported(compiler_profile_name)
        return compiler_profile_name

    def get_default_sequencer(self) -> str:
        """Retrieve the default compiler from the machine configuration"""
        sequencers = self.parameters.model_dump()['sequencers']
        return sequencers[0]
