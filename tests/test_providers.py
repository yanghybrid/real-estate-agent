import asyncio
import pytest
from providers.registry import registry
from providers.base import ProviderMetadata
from providers.gis_cupertino import CupertinoGISProvider

def test_provider_registration():
    """Sync test for provider registration and retrieval."""
    registry.clear()
    metadata = ProviderMetadata(
        name="CupertinoGIS",
        provider_type="gis",
        base_url="https://gis.cupertino.org/cupgis/rest/services/Public"
    )
    provider = CupertinoGISProvider(metadata)
    registry.register(provider)
    
    assert registry.get("CupertinoGIS") == provider
    assert "CupertinoGIS" in registry.list_all()

def test_provider_type_filtering():
    """Sync test for filtering providers by type."""
    registry.clear()
    metadata = ProviderMetadata(name="G1", provider_type="gis")
    # We use the actual class to ensure it's a valid BaseProvider
    provider = CupertinoGISProvider(metadata)
    registry.register(provider)
    
    gis_providers = registry.get_by_type("gis")
    assert len(gis_providers) == 1
    assert "G1" in gis_providers

def test_mock_provider_logic():
    """
    Sync test for provider methods using asyncio.run to bypass 
    the requirement for the pytest-asyncio plugin.
    """
    registry.clear()
    metadata = ProviderMetadata(name="CupertinoGIS", provider_type="gis")
    provider = CupertinoGISProvider(metadata)
    
    # Test validate_connection
    is_valid = asyncio.run(provider.validate_connection())
    assert is_valid is True
    
    # Test get_status
    status = asyncio.run(provider.get_status())
    assert status["status"] == "online"
    assert status["provider"] == "CupertinoGIS"

    # Test fetch_parcels
    parcels = asyncio.run(provider.fetch_parcels("Cupertino"))
    assert len(parcels) == 2
    assert parcels[0]["apn"] == "123-456-789"
    assert parcels[1]["address"] == "456 Oak Ave"
