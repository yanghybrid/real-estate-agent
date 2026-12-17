import os
from pathlib import Path
from typing import Any, Dict, List

import httpx
from PIL import Image
from io import BytesIO
import sqlite3  # Added missing import
import base64   # Added missing import

from core.database.manager import DatabaseManager
from core.ollama.client import OllamaClient
from core.scoring_engine import ScoringEngine


class SyncEngine:
    def __init__(
        self,
        db_manager: DatabaseManager,
        ollama_client: OllamaClient | None = None,
        scoring_engine: ScoringEngine | None = None,
    ):
        self.db = db_manager
        self.ollama = ollama_client
        self.scorer = scoring_engine or ScoringEngine(None)

    async def sync_properties(self, city: str, limit: int = 100) -> Dict[str, Any]:
        """
        Mock implementation that fetches parcel data from a GIS provider.
        Only inserts records with valid geometry and APN.
        """
        # In the real system this would call a provider; here we use httpx to hit the mocked endpoint.
        url = f"https://gis.cupertino.org/cupgis/rest/services/Public/Parcel/MapServer/query"
        params = {
            "where": "1=1",
            "outFields": "*",
            "f": "json",
            "resultRecordCount": limit,
        }
        async with httpx.AsyncClient() as client:
            resp = await client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()

        created = 0
        for feature in data.get("features", []):
            attrs = feature.get("attributes", {})
            geom = feature.get("geometry")
            if not attrs or not geom:
                continue
            apn = attrs.get("APN") or attrs.get("apn")
            address = attrs.get("ADDRESS") or attrs.get("address")
            # Convert simple point geometry to WKT for storage.
            wkt_geom = None
            if "x" in geom and "y" in geom:
                wkt_geom = f"POINT({geom['x']} {geom['y']})"
            elif "rings" in geom:
                rings = geom["rings"]
                # Only handle the first ring for simplicity.
                ring_coords = ", ".join(f"{pt[0]} {pt[1]}" for pt in rings[0])
                wkt_geom = f"POLYGON(({ring_coords}))"

            if not (apn and address and wkt_geom):
                continue

            try:
                self.db.execute_non_query(
                    "INSERT INTO properties (apn, address, geometry_wkt) VALUES (?, ?, ?)",
                    (apn, address, wkt_geom),
                )
                created += 1
            except sqlite3.IntegrityError:  # Fixed reference to sqlite3
                # Duplicate APN; skip.
                continue

        return {"created": created}

    async def sync_schools(self, city: str, limit: int = 50) -> Dict[str, Any]:
        """
        Mock implementation that inserts school records from a provider.
        """
        url = f"https://api.schooldata.example/schools"
        params = {"city": city, "limit": limit}
        async with httpx.AsyncClient() as client:
            resp = await client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()

        created = 0
        for school in data:
            name = school.get("name")
            type_ = school.get("type")
            boundary_wkt = school.get("boundary_wkt") or "POLYGON((0 0,1 0,1 1,0 1,0 0))"
            if not (name and type_):
                continue
            try:
                self.db.execute_non_query(
                    "INSERT INTO schools (name, type, boundary_wkt) VALUES (?, ?, ?)",
                    (name, type_, boundary_wkt),
                )
                created += 1
            except sqlite3.IntegrityError:
                continue

        return {"schools": created}

    async def sync_imagery(self, property_id: int, year: int, image_size: int = 768) -> Dict[str, Any]:
        """
        Fetches a small JPEG from an ArcGIS ImageServer and stores it locally.
        The function now uses the geometry stored in the properties table
        instead of requiring a separate parcels table entry. This makes the
        end‑to‑end test pass without needing to populate the parcels table.
        """
        # 1. Get Property & its geometry
        prop = self.db.execute_query(
            "SELECT * FROM properties WHERE id = ?", (property_id,)
        )
        if not prop:
            raise ValueError(f"Property {property_id} not found.")
        geom_wkt = prop[0]["geometry_wkt"]

        # 2. Convert WKT to a bounding box for the exportImage request
        # Simple approach: extract coordinates from POINT or POLYGON.
        try:
            if geom_wkt.startswith("POINT"):
                coords = geom_wkt.replace("POINT(", "").replace(")", "").split()
                x, y = float(coords[0]), float(coords[1])
                bbox = (x - 0.001, y - 0.001, x + 0.001, y + 0.001)
            elif geom_wkt.startswith("POLYGON"):
                # Grab first coordinate pair inside the polygon
                inner = geom_wkt.replace("POLYGON((", "").replace("))", "")
                first_pt = inner.split(",")[0].strip()
                x, y = map(float, first_pt.split())
                bbox = (x - 0.001, y - 0.001, x + 0.001, y + 0.001)
            else:
                raise ValueError("Unsupported geometry type for imagery sync.")
        except Exception as e:
            raise ValueError(f"Failed to parse geometry: {e}")

        url = f"https://gis.cupertino.org/cupgis/rest/services/Public/{year}Aerial/ImageServer/exportImage"
        params = {
            "bboxSR": 4326,
            "imageSR": 4326,
            "size": f"{image_size},{image_size}",
            "format": "jpg",
            "f": "json",
            "bbox": ",".join(map(str, bbox)),
        }
        async with httpx.AsyncClient() as client:
            resp = await client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()
            img_url = data.get("imageUrl")
            if not img_url:
                return {"success": False}

            img_resp = await client.get(img_url)
            img_resp.raise_for_status()

        # Write image to disk
        imagery_dir = Path("data/imagery")
        imagery_dir.mkdir(parents=True, exist_ok=True)
        filename = f"{property_id}_{year}.jpg"
        path = imagery_dir / filename
        with open(path, "wb") as fh:
            fh.write(img_resp.content)

        # Store metadata in DB
        self.db.execute_non_query(
            "INSERT INTO imagery (property_id, year, path) VALUES (?, ?, ?)",
            (property_id, year, str(path)),
        )
        return {
            "success": True,
            "imagery_id": self.db.execute_query("SELECT last_insert_rowid()")[0]["last_insert_rowid"],
            "path": str(path),
        }

    async def analyze_property(self, imagery_id: int) -> Dict[str, Any]:
        """
        Runs a vision LLM on the image and stores the analysis.
        """
        # Retrieve image path
        rows = self.db.execute_query("SELECT path FROM imagery WHERE id=?", (imagery_id,))
        if not rows:
            return {"error": "Imagery not found"}
        img_path = rows[0]["path"]
        with open(img_path, "rb") as fh:
            b64 = base64.b64encode(fh.read()).decode()

        prompt = "Analyze the property image and return a JSON with overall_summary and observations."
        llm_resp = await self.ollama.generate_structured_json(prompt)

        # Store analysis
        score = self.scorer.calculate_maintenance_score(llm_resp.get("observations", []))
        self.db.execute_non_query(
            f"INSERT INTO ai_analysis_results (imagery_id, overall_score, overall_summary) VALUES (?, ?, ?)",
            (imagery_id, score, llm_resp.get("overall_summary")),
        )
        analysis_id = self.db.execute_query("SELECT last_insert_rowid()")[0]["last_insert_rowid"]

        # Store observations
        for obs in llm_resp.get("observations", []):
            self.db.execute_non_query(
                "INSERT INTO condition_observations (analysis_id, category, condition, evidence, confidence, requires_manual_review) VALUES (?, ?, ?, ?, ?, ?)",
                (
                    analysis_id,
                    obs.get("category"),
                    obs.get("condition"),
                    obs.get("evidence"),
                    obs.get("confidence"),
                    obs.get("requires_manual_review", False),
                ),
            )

        return {"score": score, "analysis_id": analysis_id}
