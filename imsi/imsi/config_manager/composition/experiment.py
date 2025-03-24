from pydantic import BaseModel, field_validator, ConfigDict
from typing import Dict, Optional, List


class ExperimentDefinition(BaseModel):
    model_config = ConfigDict(extra="allow")
    experiment_id: str
    subexperiment_id: str
    activity_id: str
    mip_era: str
    model_type: str
    start_time: str
    end_time: str
    parent_runid: str
    parent_branch_time: str
    inherits_from: Optional[str] = None
    supported_models: List[str]
    components: Optional[Dict] = None

    @field_validator("supported_models")
    def check_supported_models(cls, supported_models, values):
        """Ensure the selected model is in the supported_models list."""
        model_name = values.data.get("model_name")  # Get model name from input
        experiment_name = values.data.get("experiment_id")  # Use experiment_id as identifier

        if model_name and supported_models and model_name not in supported_models:
            supported_models_str = ", ".join(supported_models)
            raise ValueError(
                f"For the selected experiment '{experiment_name}', the selected model '{model_name}' "
                f"is not supported. Valid models for this experiment are: {supported_models_str}."
            )

        return supported_models


class Experiment(BaseModel):
    """Experiment configuration Pydantic model"""
    name: str
    parameters: ExperimentDefinition  # Ensure dictionary values conform to Model
