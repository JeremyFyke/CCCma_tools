from typing import Dict, Optional, List

from pydantic import Field, BaseModel, field_validator, ConfigDict

from imsi.config_manager.schema.types import DateCoerce


class Experiment(BaseModel):
    """Experiment configuration Pydantic model"""
    model_config = ConfigDict(extra="allow")
    name: str
    experiment_id: str
    subexperiment_id: str
    activity_id: str
    mip_era: str
    model_type: str
    start_time: DateCoerce = Field(..., description="Start time of the experiment", pattern=r"^\d{4}$")
    end_time: DateCoerce = Field(..., description="End time of the experiment", pattern=r"^\d{4}$")
    parent_runid: str
    parent_branch_time: str
    inherits_from: Optional[str] = None
    supported_models: List[str]
    components: Optional[Dict] = None

    @field_validator("supported_models")
    @classmethod
    def check_supported_models(cls, supported_models, info):
        """Ensure the selected model is in the supported_models list."""

        # info.context allows external parameters to be passed to the validator (e.g. model_name)
        # This is useful for validating the model_name against the supported_models list
        if info.context:
            model_name = info.context.get("model_name")
            experiment_name = info.context.get("experiment_id")

            if model_name not in supported_models:
                raise ValueError(
                    f"For the selected experiment '{experiment_name}', the selected model '{model_name}' "
                    f"is not supported. Valid models for this experiment are: {supported_models}."
                )

        return supported_models
