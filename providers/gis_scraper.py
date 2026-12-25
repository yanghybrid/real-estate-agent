from providers.gis_cupertino import CupertinoGISProvider


class GISCraper(CupertinoGISProvider):
    """Legacy entry point for the ArcGIS provider."""

    def __init__(self, metadata, config=None):
        super().__init__(metadata)
        self.config = config
