from dataclasses import dataclass


@dataclass
class SetupParams:
    '''Variables defined at setup, e.g. runid and paths, e.g. wrk_dir
    '''
    parameters: dict
