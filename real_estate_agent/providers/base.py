from pydantic import BaseModel

class ProviderMetadata(BaseModel):
    name: str
    provider_type: str
    base_url: str | None = None
