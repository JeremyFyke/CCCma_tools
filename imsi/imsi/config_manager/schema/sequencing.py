from pydantic import BaseModel, ConfigDict


class Sequencing(BaseModel):
    '''Sequencing configuration dataclass
    '''
    model_config = ConfigDict(extra="allow")
