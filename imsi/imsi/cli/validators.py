from pydantic import BaseModel, field_validator, Field, model_validator
from typing import Optional
import re
from pathlib import Path

GIT_URL_PATTERN = re.compile(r'^(https:\/\/|git@)[\w\.-]+(:|\/)[\w\/-]+(\.git)?$')
RUNID_PATTERN = re.compile(r'^[a-z0-9-]+$')


class InvalidSetupConfig(Exception):
    pass

class SetupOptions(BaseModel):
    """Validate setup inputs early in single location. """
    runid: str = Field(..., max_length=21)
    repo: str
    ver: Optional[str]
    exp: str
    model: Optional[str]
    fetch_method: str
    seq: Optional[str]
    machine: Optional[str]
    flow: Optional[str]

    @field_validator('runid')
    def validate_runid(cls, value):
        if RUNID_PATTERN.match(value):
            return value

        raise InvalidSetupConfig(
            f"Your runid ---> {value} <--- contains unsupported characters! "
            "You must use a runid containing only lowercase alphanumeric characters 'a-z0-9', or hyphens '-'"
            "Also, remember to make it short (<20chars) and unique to you"
            "Examples: runid=ncs-tst-ctrl-01")

    @field_validator('repo')
    def validate_git_or_path(cls, value):
        if not value:
            return value

        if not Path(value).exists() and not GIT_URL_PATTERN.match(value):
            raise InvalidSetupConfig(f"Check that the repository or path exists : {value}")
        else:
            return value
    
    @field_validator('fetch_method')
    def validate_fetch_method(cls, value):
        valid_fetch = ["clone", "link", "copy"]
        if value not in valid_fetch:
            raise InvalidSetupConfig(f"'{value}' is not a valid fetch method. Must in {valid_fetch}.")
        return value
    
    @model_validator(mode='after')
    def error_if_version_unused(self):
        if self.fetch_method == "clone" and self.ver is None:
            raise InvalidSetupConfig(
                f"\n\n**ERROR**: When --fetch_method is clone, --ver must be specified."
            )
        return self
    
    @model_validator(mode='after')
    def error_if_version_used(self):
        if self.fetch_method in ["copy", "link"] and self.ver is not None:
            raise InvalidSetupConfig(
                f"\n\n**ERROR**: When --fetch_method is copy or link, --ver cannot be specified."
            )
        return self
