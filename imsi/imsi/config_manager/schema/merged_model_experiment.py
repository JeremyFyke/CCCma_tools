from pydantic import BaseModel, ConfigDict

class MergedModelExperiment(BaseModel):
    '''Sequencing configuration dataclass
    '''
    model_config = ConfigDict(extra="allow")
