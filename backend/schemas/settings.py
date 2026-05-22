from pydantic import BaseModel


class SettingsResponse(BaseModel):
    model_config = {"extra": "allow"}
