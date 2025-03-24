from dataclasses import dataclass



@dataclass
class Utilities:
    '''For configuring "external" utilities
       e.g. providing a dict of utlity scripts to extract from the repo
    '''
    parameters: dict
