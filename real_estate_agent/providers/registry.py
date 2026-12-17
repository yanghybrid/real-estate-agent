from typing import Dict, Optional, Any

class ProviderRegistry:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance.providers = {}
        return cls._instance

    def register(self, provider):
        self.providers[provider.metadata.name] = provider

    def get(self, name: str) -> Optional[Any]:
        return self.providers.get(name)

    def get_by_type(self, provider_type: str) -> Dict[str, Any]:
        return {k: v for k, v in self.providers.items() if v.metadata.provider_type == provider_type}

    def list_all(self):
        return list(self.providers.keys())

    def clear(self):
        self.providers.clear()
