import asyncio
import os

import folium
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from core.aerial import create_engine
from core.database.manager import DatabaseManager
from providers.base import ProviderMetadata
from providers.gis_cupertino import CupertinoGISProvider
from providers.registry import registry
from providers.school_provider import SchoolProvider

# Page Configuration
st.set_page_config(page_title="Real Estate AI Agent", layout="wide")


# Initialize Database and Engine
@st.cache_resource
def get_resources():
    db_path = "data/database/real_estate.db"
    db_manager = DatabaseManager(db_path)
    registry.register(
        CupertinoGISProvider(
            ProviderMetadata(
                name="CupertinoGIS",
                provider_type="gis",
                base_url="https://gis.cupertino.org/cupgis/rest/services/Public/Parcels/MapServer",
            )
        )
    )
    registry.register(
        SchoolProvider(ProviderMetadata(name="CupertinoSchool", provider_type="school"))
    )
    return db_manager, create_engine(db_manager)


db, engine = get_resources()

# Sidebar Navigation
st.sidebar.title("🏠 Real Estate AI")
page = st.sidebar.radio(
    "Navigate",
    [
        "Overview",
        "Interactive Map",
        "Property Search",
        "Property Detail",
        "Scan Management",
    ],
)

# --- OVERVIEW PAGE ---
if page == "Overview":
    st.title("System Overview")

    col1, col2, col3, col4 = st.columns(4)

    props_count = db.execute_query("SELECT COUNT(*) as count FROM properties")[0][
        "count"
    ]
    parcels_count = db.execute_query("SELECT COUNT(*) as count FROM parcels")[0][
        "count"
    ]
    schools_count = db.execute_query("SELECT COUNT(*) as count FROM schools")[0][
        "count"
    ]
    analyses_count = db.execute_query(
        "SELECT COUNT(*) as count FROM ai_analysis_results"
    )[0]["count"]

    col1.metric("Total Properties", props_count)
    col2.metric("Parcels Mapped", parcels_count)
    col3.metric("Schools Found", schools_count)
    col4.metric("AI Analyses", analyses_count)

    st.subheader("Recent Activity")
    recent_logs = db.execute_query(
        "SELECT event_type, message, timestamp FROM application_events ORDER BY timestamp DESC LIMIT 10"
    )
    if recent_logs:
        df_logs = pd.DataFrame(recent_logs)
        st.table(df_logs)
    else:
        st.info("No recent activity logged.")

# --- MAP PAGE ---
elif page == "Interactive Map":
    st.title("Property Location Map")

    properties = db.execute_query(
        "SELECT id, latitude, longitude, address, apn FROM properties WHERE latitude IS NOT NULL"
    )

    if not properties:
        st.warning("No properties with coordinates found in the database.")
    else:
        # Create Folium Map
        m = folium.Map(location=[37.328, -122.01], zoom_start=13)

        for p in properties:
            # Determine color based on score (simplified for map performance)
            color = "blue"
            score_query = db.execute_query(
                "SELECT overall_score FROM ai_analysis_results a JOIN property_imagery i ON a.imagery_id = i.id WHERE i.property_id = ? ORDER BY i.year DESC,a.id DESC LIMIT 1",
                (p["id"],),
            )
            if score_query:
                score = score_query[0]["overall_score"]
                if score > 60:
                    color = "red"
                elif score > 30:
                    color = "orange"
                else:
                    color = "green"

            folium.Marker(
                location=[p["latitude"], p["longitude"]],
                popup=f"{p['address']} (APN: {p['apn']})",
                tooltip=p["address"],
                icon=folium.Icon(color=color, icon="home"),
            ).add_to(m)

        st_folium(m, width=1200, height=600)

# --- SEARCH PAGE ---
elif page == "Property Search":
    st.title("Property Search & Filtering")

    col1, col2 = st.columns([1, 3])
    with col1:
        city_filter = st.text_input("City", value="Cupertino")
        min_score = st.slider("Min Maintenance Score", 0, 100, 0)

    query = """
        SELECT p.id, p.address, p.apn, p.jurisdiction, a.overall_score 
        FROM properties p
        LEFT JOIN ai_analysis_results a ON a.id = (
            SELECT r.id FROM ai_analysis_results r JOIN property_imagery i ON r.imagery_id=i.id
            WHERE i.property_id=p.id ORDER BY i.year DESC,r.id DESC LIMIT 1
        )
        WHERE p.jurisdiction LIKE ? ORDER BY a.overall_score DESC,p.id
    """
    params = (f"%{city_filter}%",)
    df = pd.DataFrame([dict(row) for row in db.execute_query(query, params)])

    if not df.empty:
        # Apply score filter in pandas for speed
        if min_score > 0:
            df = df[df["overall_score"].fillna(0) >= min_score]

        st.dataframe(df, use_container_width=True)
    else:
        st.info("No properties match your criteria.")

# --- PROPERTY DETAIL PAGE ---
elif page == "Property Detail":
    st.title("Property Deep-Dive")

    prop_id = st.number_input("Enter Property ID", min_value=1, step=1)

    if prop_id:
        prop = db.execute_query("SELECT * FROM properties WHERE id = ?", (prop_id,))
        if not prop:
            st.error("Property not found.")
        else:
            p = prop[0]
            col1, col2 = st.columns([1, 2])

            with col1:
                st.write(f"**Address:** {p['address']}")
                st.write(f"**APN:** {p['apn']}")
                st.write(f"**Jurisdiction:** {p['jurisdiction']}")
                st.write(f"**Coordinates:** {p['latitude']}, {p['longitude']}")

            with col2:
                # Get latest analysis score
                score_res = db.execute_query(
                    """
                    SELECT a.overall_score, a.confidence 
                    FROM ai_analysis_results a 
                    JOIN property_imagery i ON a.imagery_id = i.id 
                    WHERE i.property_id = ? 
                    ORDER BY i.year DESC,a.id DESC LIMIT 1
                """,
                    (prop_id,),
                )

                if score_res:
                    s = score_res[0]["overall_score"]
                    c = score_res[0]["confidence"]
                    st.metric(
                        "Maintenance Score",
                        f"{s}/100",
                        delta=f"{c * 100:.0f}% Confidence",
                    )
                else:
                    st.warning("No AI analysis available for this property.")

            st.divider()

            # --- HISTORICAL IMAGERY VIEWER (Phase 9) ---
            st.subheader("📸 Historical Aerial Imagery")
            images = db.execute_query(
                "SELECT id, year, image_path FROM property_imagery WHERE property_id = ? ORDER BY year DESC",
                (prop_id,),
            )

            if not images:
                st.info("No imagery found for this property.")
            else:
                selected_img_year = st.selectbox(
                    "Select Year to View",
                    options=[i["year"] for i in images],
                    format_func=lambda x: f"Year {x}",
                )

                # Find the path for the selected year
                target_img = next(
                    (i for i in images if i["year"] == selected_img_year), None
                )
                if target_img and os.path.exists(target_img["image_path"]):
                    st.image(
                        target_img["image_path"],
                        use_container_width=True,
                        caption=f"Aerial View - {selected_img_year}",
                    )
                else:
                    st.error("Image file not found on disk.")

            st.divider()

            # --- AI OBSERVATIONS ---
            st.subheader("🔍 AI Maintenance Observations")
            obs_query = """
                SELECT o.* FROM condition_observations o
                JOIN ai_analysis_results a ON o.analysis_id = a.id
                JOIN property_imagery i ON a.imagery_id = i.id
                WHERE i.property_id = ?
            """
            observations = db.execute_query(obs_query, (prop_id,))

            if observations:
                for obs in observations:
                    with st.expander(f"{obs['category']} - {obs['condition']}"):
                        st.write(f"**Evidence:** {obs['evidence_description']}")
                        st.write(f"**Confidence:** {obs['confidence']}")
            else:
                st.info("No specific observations recorded.")

# --- SCAN MANAGEMENT PAGE ---
elif page == "Scan Management":
    st.title("Scan & Sync Management")

    st.subheader("Recent Scan Jobs")
    jobs = db.execute_query("SELECT * FROM scan_jobs ORDER BY started_at DESC LIMIT 10")
    if jobs:
        st.dataframe([dict(job) for job in jobs])
    else:
        st.info("No scan jobs found.")

    st.subheader("Manual Data Synchronization")
    col1, col2 = st.columns(2)

    with col1:
        if st.button("Sync Properties (Cupertino)"):
            with st.spinner("Fetching GIS data..."):
                stats = asyncio.run(engine.sync_properties("Cupertino", limit=50))
                st.success(
                    f"Done! Created: {stats['created']}, Skipped: {stats['skipped']}"
                )

    with col2:
        if not os.path.isfile(os.getenv("REA_SCHOOLS_FILE", "")):
            st.info("Configure REA_SCHOOLS_FILE to enable school synchronization.")
        elif st.button("Sync Schools"):
            with st.spinner("Fetching school data..."):
                stats = asyncio.run(engine.sync_schools("Cupertino", limit=20))
                st.success(f"Done! Schools: {stats['schools']}")

    st.divider()
    st.subheader("System Status")
    st.write(f"**Database Path:** `{db.db_path}`")
    st.write("**Ollama Endpoint:** `http://localhost:11434`")
