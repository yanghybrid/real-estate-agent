import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.database.manager import DatabaseManager
from core.logger import logger
from providers.registry import registry
from agents.vision_inspector import VisionInspectorAgent

logger = logging.getLogger("real_estate_agent")

class DataOrchestratorAgent:
    """
    The agent responsible for managing the flow of information between 
    other agents and ensuring findings are persisted.
    """

    def __init__(
        self, 
        db_manager: DatabaseManager,
        vision_inspector: VisionInspectorAgent
    ):
        self.db_manager = db_manager
        self.vision_inspector = vision_inspector

    async def run_scan(self, city: str, limit: int = 10) -> Dict[str, Any]:
        """
        Orchestrates a full scan for a given city.
        """
        logger.info(f"Starting orchestration for scan in {city}")
        results = {"processed": 0, "errors": 0}

        # 1. Find GIS Provider
        gis_providers = registry.get_by_type("gis")
        if not gis_providers:
            logger.error("No GIS providers registered.")
            return {"error": "No GIS providers available"}
        
        gis_provider = list(gis_providers.values())[0]

        # 2. Fetch Parcels
        try:
            parcels = await gis_provider.fetch_parcels(city)
        except Exception as e:
            logger.error(f"Failed to fetch parcels for {city}: {e}")
            return {"error": f"GIS fetch failed: {str(e)}"}

        # 3. Process Parcels (limited by 'limit' parameter)
        for i, parcel in enumerate(parcels[:limit]):
            if i >= limit:
                break
            
            try:
                logger.info(f"Processing parcel {i+1}/{len(parcels)}: {parcel.get('apn')}")
                
                # In a real implementation, we would get the property_id from the DB 
                # after ensuring the parcel is synced to the properties table.
                # For this orchestration demo, we assume property_id exists or use APN as proxy.
                property_id = parcel.get("apn") # Placeholder logic

                # 4. Imagery Retrieval & Analysis (Simplified for Orchestration Demo)
                # We'll simulate a bounding box from the parcel data
                bbox = (parcel['longitude'] - 0.001, parcel['latitude'] - 0.001, 
                        parcel['longitude'] + 0.001, parcel['latitude'] + 0.001)
                
                # We use a dummy layer_id for the demo
                analysis_result = await self.vision_inspector.analyze_property(
                    property_id=property_id,
                    bbox=bbox,
                    layer_id="default_aerial",
                    capture_date=datetime.now()
                )

                if analysis_result:
                    results["processed"] += 1
                else:
                    results["errors"] += 1

            except Exception as e:
                logger.error(f"Error processing parcel {parcel.get('apn')}: {e}")
                results["errors"] += 1

        logger.info(f"Scan completed for {city}. Processed: {results['processed']}, Errors: {results['errors']}")
        return results
