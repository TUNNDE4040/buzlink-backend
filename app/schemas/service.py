from pydantic import BaseModel, ConfigDict, Field, field_validator


class ServiceCreate(BaseModel):
    category: str = Field(pattern="^(electrician|plumber)$")
    title: str = Field(min_length=3, max_length=255)
    description: str = Field(min_length=10)
    location: str

    @field_validator("location")
    @classmethod
    def lagos_only(cls, v: str) -> str:
        if "lagos" not in v.lower():
            raise ValueError("Location must be in Lagos")
        return v


class ServiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    provider_id: int
    category: str
    title: str
    description: str
    location: str
