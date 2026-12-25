import asyncio
import hashlib
import sqlite3
from pathlib import Path
from statistics import mean
from tempfile import NamedTemporaryFile
from typing import Any

import httpx
from shapely import build_area
from shapely.errors import ShapelyError
from shapely.geometry import LinearRing, MultiLineString, Point, shape

from agents.vision_agent import VisionAgent
from core.database.manager import DatabaseManager
from core.image_utils import ImageUtils
from core.logger import logger
from core.ollama.client import OllamaClient
from core.scoring_engine import ScoringEngine
from providers.registry import registry
from real_estate_agent.worker.schemas import AnalysisResult


def parcel_wkt(raw):
    """Convert ArcGIS JSON or GeoJSON to WKT without inventing parcel bounds."""
    if isinstance(raw, str):
        from shapely import from_wkt

        raw = from_wkt(raw, on_invalid="ignore")
        return (
            raw.wkt if raw is not None and raw.is_valid and not raw.is_empty else None
        )
    if not isinstance(raw, dict):
        return None
    if raw.get("rings"):
        # Build nested holes and disjoint shells regardless of ring order.
        geometry = build_area(MultiLineString([LinearRing(r) for r in raw["rings"]]))
    elif raw.get("x") is not None and raw.get("y") is not None:
        geometry = Point(raw["x"], raw["y"])
    elif isinstance(raw.get("type"), str):
        geometry = shape(raw)
    else:
        return None
    return geometry.wkt if geometry.is_valid and not geometry.is_empty else None


def _save_image(path, data):
    with NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        try:
            temp.write(data)
            temp.close()
            Path(temp.name).replace(path)
        finally:
            Path(temp.name).unlink(missing_ok=True)


class SyncEngine:
    """
    Orchestrates the synchronization of data from external providers into the local database.
    """

    def __init__(
        self,
        db_manager: DatabaseManager,
        ollama_client: OllamaClient | None = None,
        scoring_engine: ScoringEngine | None = None,
    ):
        self.db = db_manager
        self.ollama_client = ollama_client
        self.scoring_engine = scoring_engine or ScoringEngine(
            None
        )  # Fallback if not provided

    async def sync_properties(self, city: str, limit: int = 100) -> dict[str, Any]:
        """
        Fetches parcels from GIS providers and persists them to the database.
        """
        logger.info(f"Starting property sync for {city} (limit: {limit})")

        # 1. Find a suitable GIS provider
        gis_providers = registry.get_by_type("gis")
        if not gis_providers:
            raise RuntimeError("No GIS providers registered.")

        provider = next(iter(gis_providers.values()))
        logger.info(f"Using provider: {provider.name}")

        # 2. Fetch data from provider
        parcels_data = await provider.fetch_parcels(city, limit=limit)
        if isinstance(parcels_data, dict):
            parcels_data = parcels_data["features"]
        logger.info(f"Fetched {len(parcels_data)} parcels from {provider.name}")

        stats = {"created": 0, "skipped": 0, "errors": 0}

        # 3. Persist to database
        for data in parcels_data:
            try:
                attrs = data.get("attributes") or data
                apn = attrs.get("apn") or attrs.get("APN")
                if not apn:
                    raise ValueError("Missing APN")
                jurisdiction = data.get("jurisdiction") or city
                address = attrs.get("address") or attrs.get("ADDRESS")
                lat = data.get("latitude")
                lon = data.get("longitude")
                raw_geom = data.get("_raw_geometry") or data.get("geometry")

                existing = self.db.execute_query(
                    "SELECT id FROM properties WHERE apn = ? AND jurisdiction = ?",
                    (apn, jurisdiction),
                )

                if existing:
                    stats["skipped"] += 1
                    property_id = existing[0]["id"]
                else:
                    property_id = self.db.execute_non_query(
                        """
                        INSERT INTO properties (apn, jurisdiction, address, latitude, longitude)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (apn, jurisdiction, address, lat, lon),
                    )
                    stats["created"] += 1

                if raw_geom:
                    try:
                        wkt_geom = parcel_wkt(raw_geom)
                    except (
                        ValueError,
                        TypeError,
                        IndexError,
                        KeyError,
                        ShapelyError,
                    ) as e:
                        logger.exception(f"Could not parse geometry for APN {apn}: {e}")
                        wkt_geom = None

                    if wkt_geom:
                        existing_parcel = self.db.execute_query(
                            "SELECT id, geometry FROM parcels WHERE property_id = ?",
                            (property_id,),
                        )
                        if existing_parcel and not existing_parcel[0]["geometry"]:
                            self.db.execute_non_query(
                                "UPDATE parcels SET geometry = ? WHERE id = ?",
                                (wkt_geom, existing_parcel[0]["id"]),
                            )
                        elif not existing_parcel:
                            self.db.execute_non_query(
                                "INSERT INTO parcels (property_id, geometry) VALUES (?, ?)",
                                (property_id, wkt_geom),
                            )

            except (ValueError, TypeError, KeyError, sqlite3.Error) as e:
                logger.exception(f"Failed to sync parcel {data.get('apn')}: {e}")
                stats["errors"] += 1

        logger.info(f"Sync complete. Stats: {stats}")
        return stats

    async def sync_schools(self, city: str, limit: int = 50) -> dict[str, Any]:
        """
        Fetches school and boundary data and persists it to the database.
        """
        logger.info(f"Starting school sync for {city} (limit: {limit})")

        school_providers = registry.get_by_type("school")
        if not school_providers:
            raise RuntimeError("No school providers registered.")

        provider = next(iter(school_providers.values()))
        logger.info(f"Using provider: {provider.name}")

        schools_data = await provider.fetch_schools(city, limit=limit)
        logger.info(f"Fetched {len(schools_data)} school records from {provider.name}")

        stats = {"districts": 0, "schools": 0, "boundaries": 0, "errors": 0}

        for entry in schools_data:
            try:
                district_info = entry["district"]
                school_info = entry["school"]
                boundary_wkt = entry.get("boundary_wkt")

                district = self.db.execute_query(
                    "SELECT id FROM school_districts WHERE name = ?",
                    (district_info["name"],),
                )
                if district:
                    district_id = district[0]["id"]
                else:
                    self.db.execute_non_query(
                        "INSERT INTO school_districts (name, type) VALUES (?, ?)",
                        (district_info["name"], district_info["type"]),
                    )
                    res = self.db.execute_query(
                        "SELECT id FROM school_districts WHERE name = ?",
                        (district_info["name"],),
                    )
                    district_id = res[0]["id"]
                    stats["districts"] += 1

                existing_school = self.db.execute_query(
                    "SELECT id FROM schools WHERE name = ? AND district_id = ?",
                    (school_info["name"], district_id),
                )

                if existing_school:
                    school_id = existing_school[0]["id"]
                else:
                    school_id = self.db.execute_non_query(
                        """
                        INSERT INTO schools (district_id, name, school_type, grade_range, address, latitude, longitude, rating, rating_source)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            district_id,
                            school_info["name"],
                            school_info["type"],
                            school_info["grade_range"],
                            school_info["address"],
                            school_info["latitude"],
                            school_info["longitude"],
                            school_info.get("rating"),
                            school_info.get("rating_source"),
                        ),
                    )
                    stats["schools"] += 1

                if boundary_wkt:
                    existing_boundary = self.db.execute_query(
                        "SELECT id FROM school_attendance_boundaries WHERE school_id = ?",
                        (school_id,),
                    )
                    if not existing_boundary:
                        self.db.execute_non_query(
                            "INSERT INTO school_attendance_boundaries (school_id, geometry) VALUES (?, ?)",
                            (school_id, boundary_wkt),
                        )
                        stats["boundaries"] += 1

            except (ValueError, TypeError, KeyError, sqlite3.Error) as e:
                logger.exception(f"Failed to sync school record: {e}")
                stats["errors"] += 1

        logger.info(f"School sync complete. Stats: {stats}")
        return stats

    async def sync_imagery(
        self, property_id: int, year: int, image_size: int = 768
    ) -> dict[str, Any]:
        """
        Fetches imagery for a specific property and stores it locally.
        """
        logger.info(f"Starting imagery sync for property {property_id} (year: {year})")

        # 1. Get Property & Parcel Geometry
        prop = self.db.execute_query(
            "SELECT * FROM properties WHERE id = ?", (property_id,)
        )
        if not prop:
            raise ValueError(f"Property {property_id} not found.")

        parcel = self.db.execute_query(
            "SELECT geometry FROM parcels WHERE property_id = ?", (property_id,)
        )
        if not parcel or not parcel[0]["geometry"]:
            raise ValueError(f"No parcel geometry for property {property_id}.")

        wkt_geom = parcel[0]["geometry"]

        # 2. Find Imagery Provider
        img_providers = registry.get_by_type("imagery")
        if not img_providers:
            raise RuntimeError("No imagery providers registered.")
        sources = [
            p
            for p in img_providers.values()
            if getattr(p, "year", None) in (year, None)
        ]
        if not sources:
            raise ValueError(f"No imagery service for {year}")
        bbox = ImageUtils.get_buffered_bbox(wkt_geom)
        for provider in sources:
            try:
                image_data = await provider.fetch_image(
                    bbox, (image_size, image_size), year
                )
            except httpx.HTTPError as exc:
                logger.warning(f"Imagery request failed: {exc}")
                continue
            if image_data and ImageUtils.validate_image_content(image_data):
                break
        else:
            return {"success": False, "reason": "invalid_image"}

        # 4. Save locally
        img_dir = Path("data/imagery")
        img_dir.mkdir(parents=True, exist_ok=True)

        filename = f"prop_{property_id}_{year}.jpg"
        file_path = img_dir / filename

        await asyncio.to_thread(_save_image, file_path, image_data)

        # 5. Record in DB
        checksum = hashlib.sha256(image_data).hexdigest()

        self.db.execute_non_query(
            "INSERT OR IGNORE INTO imagery_providers(name,type,base_url) VALUES(?,?,?)",
            (provider.name, "imagery", provider.metadata.base_url),
        )
        prov_res = self.db.execute_query(
            "SELECT id FROM imagery_providers WHERE name = ?", (provider.name,)
        )
        provider_id = prov_res[0]["id"] if prov_res else None

        imagery_id = self.db.execute_non_query(
            """
            INSERT INTO property_imagery (property_id, provider_id, year, image_path, checksum)
            VALUES (?, ?, ?, ?, ?)
            """,
            (property_id, provider_id, year, str(file_path), checksum),
        )

        logger.info(
            f"Successfully synced imagery for property {property_id} -> {file_path}"
        )
        return {"success": True, "imagery_id": imagery_id, "path": str(file_path)}

    async def analyze_property(self, imagery_id: int) -> dict[str, Any]:
        """
        Performs AI vision analysis on a specific piece of property imagery.
        """
        if not self.ollama_client:
            raise RuntimeError("Ollama client not configured for analysis.")

        # 1. Retrieve Imagery Metadata
        imagery = self.db.execute_query(
            "SELECT * FROM property_imagery WHERE id = ?", (imagery_id,)
        )
        if not imagery:
            raise ValueError(f"Imagery record {imagery_id} not found.")

        img_record = imagery[0]
        image_path = img_record["image_path"]
        property_id = img_record["property_id"]

        # 2. Run Vision Agent
        logger.info(
            f"Starting AI analysis for property {property_id} using image {image_path}"
        )
        agent = VisionAgent(self.ollama_client)
        base64_img = ImageUtils.image_to_base64(image_path)
        analysis_result = AnalysisResult.model_validate(
            await agent.run(base64_img)
        ).model_dump()

        # 3. Persist Analysis Results
        overall_score = self._calculate_heuristic_score(analysis_result)

        analysis_id = self.db.execute_non_query(
            """
            INSERT INTO ai_analysis_results (imagery_id, overall_score, confidence, model_name)
            VALUES (?, ?, ?, ?)
            """,
            (
                imagery_id,
                overall_score,
                mean(obs["confidence"] for obs in analysis_result["observations"]),
                agent.client.model_name,
            ),
        )

        # 4. Persist Individual Observations
        observations = analysis_result.get("observations", [])
        for obs in observations:
            self.db.execute_non_query(
                """
                INSERT INTO condition_observations (analysis_id, category, condition, evidence_description, visibility_status, confidence)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    analysis_id,
                    obs.get("category"),
                    obs.get("condition"),
                    obs.get("evidence"),
                    "visible",  # Defaulting for now
                    obs.get("confidence"),
                ),
            )

        logger.info(
            f"AI analysis complete for property {property_id}. Score: {overall_score}"
        )
        return {"analysis_id": analysis_id, "score": overall_score}

    async def run_full_analysis_pipeline(
        self, property_id: int, years: list[int]
    ) -> list[dict[str, Any]]:
        """
        Automated pipeline for Phase 9: Syncs imagery for multiple years and analyzes each.
        """
        logger.info(
            f"Starting full analysis pipeline for property {property_id} over years {years}"
        )
        results = []

        for year in years:
            try:
                # 1. Sync Imagery
                img_res = await self.sync_imagery(property_id, year)
                if not img_res["success"]:
                    logger.warning(f"Skipping analysis for {year}: {img_res['reason']}")
                    results.append(
                        {"year": year, "status": "failed", "error": img_res["reason"]}
                    )
                    continue

                # 2. Analyze Image
                analysis_res = await self.analyze_property(img_res["imagery_id"])
                results.append(
                    {"year": year, "status": "success", "score": analysis_res["score"]}
                )
            except (
                ValueError,
                RuntimeError,
                OSError,
                httpx.HTTPError,
                sqlite3.Error,
                ShapelyError,
            ) as e:
                logger.exception(f"Pipeline failed for year {year}: {e}")
                results.append({"year": year, "status": "failed", "error": str(e)})

        return results

    def _calculate_heuristic_score(self, analysis_result: dict[str, Any]) -> float:
        """
        Calculates a deterministic score (0-100) based on AI observations.
        Uses the dedicated ScoringEngine for consistency.
        """
        return self.scoring_engine.calculate_maintenance_score(
            analysis_result["observations"]
        )
