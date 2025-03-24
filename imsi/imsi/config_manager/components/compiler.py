from dataclasses import dataclass


@dataclass
class Compiler:
    '''Compiler configuration dataclass
    '''
    name: str
    parameters: dict
