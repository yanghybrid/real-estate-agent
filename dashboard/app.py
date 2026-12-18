import httpx
import asyncio
import streamlit as st
import pandas as pd
import folium
from streamlit_folium import st_folium
from core.database.manager import DatabaseManager
from core.aerial import MODEL, SERVICES, create_engine, pending, rankings
from providers.registry import registry
from providers.gis_cupertino import CupertinoGISProvider
from providers.school_provider import SchoolProvider
from providers.base import ProviderMetadata
import os

# Page Configuration
st.set_page_config(page_title="Real Estate AI Agent", layout="wide")

# Initialize Database and Engine
@st.cache_resource
def get_resources():
    db_path = "data/database/real_estate.db"
    db_manager = DatabaseManager(db_path)
    sync_engine = create_engine(db_manager)
    registry.register(CupertinoGISProvider(ProviderMetadata(
        name="CupertinoGIS", provider_type="gis",
        base_url="https://gis.cupertino.org/cupgis/rest/services/Public/Parcels/MapServer",
    )))
    registry.register(SchoolProvider(ProviderMetadata(name="CupertinoSchool", provider_type="school")))
    return db_manager, sync_engine

db, engine = get_resources()

# Sidebar Navigation
st.sidebar.title("🏠 Real Estate AI")
page = st.sidebar.radio("Navigate", ["Maintenance Ranking", "Overview", "Interactive Map", "Property Search", "Property Detail", "Scan Management"])

from core.addresses import candidates, enrich, links, refresh

if st.sidebar.button("Refresh Cupertino addresses"):
    try:
        with st.spinner("Matching official address points by APN…"):
            st.sidebar.success(str(refresh(db)))
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        st.sidebar.error(f"Address lookup failed. Existing matches kept. {exc}")

lookup = candidates(db)


def address_filters(rows):
    left, right = st.columns([2, 1])
    street = left.text_input("Street name", placeholder="e.g. Wheaton").strip()
    match = right.selectbox("Address match", ["All", "Unique", "Multiple", "Unmatched", "Not checked"])
    return enrich(rows, lookup, street, match)


def address_panel(pid):
    choices = lookup.get(pid, [])
    if not choices:
        st.info("No official address match. Use Refresh Cupertino addresses in the sidebar.")
        return
    if len(choices) > 1:
        st.warning("Multiple addresses for this APN. Verify the correct address before use.")
    for choice in choices:
        urls = links(choice)
        st.link_button(choice["address"], urls.pop("Maps"))
        cols = st.columns(len(urls))
        for col, (label, url) in zip(cols, urls.items()):
            col.link_button(label, url)


def show_table(rows, filename):
    frame = pd.DataFrame(rows).drop(columns=["image_path", "analysis_id"], errors="ignore")
    cols = ["property_id", "apn", "address", "match", "score", "year", "Maps", "Street View", "Zillow", "Redfin"]
    frame = frame.reindex(columns=[c for c in cols if c in frame] + [c for c in frame if c not in cols])
    frame.index = range(1, len(frame) + 1)
    frame.index.name = "Rank"
    st.caption(f"{len(frame)} parcels · Multiple addresses require review. Zillow and Redfin use site-specific Google searches.")
    st.dataframe(frame, column_config={
        **{c: st.column_config.LinkColumn(c, display_text=c) for c in ("Maps", "Street View", "Zillow", "Redfin")},
        "score": st.column_config.NumberColumn("Score / 100", format="%.2f"),
    })
    st.download_button("Download CSV", frame.to_csv().encode("utf-8-sig"), filename, "text/csv")


# --- OVERVIEW PAGE ---
if page == "Maintenance Ranking":
    st.title("Maintenance Ranking")
    st.caption(f"Cupertino aerial imagery · {MODEL} · Higher scores mean more visible maintenance concerns. "
               "AI may misidentify pools or damage. Missing evidence can lower scores. Verify each photo.")
    year_col, size_col, action_col = st.columns([1, 1, 2])
    year = year_col.selectbox("Imagery year", list(SERVICES))
    count = size_col.number_input("Batch size", min_value=1, max_value=100, value=5)
    ids = pending(db, year, count)
    action_col.write("")
    if action_col.button(f"Analyze next {len(ids)} properties", disabled=not ids, type="primary"):
        progress = st.progress(0)
        for index, pid in enumerate(ids):
            progress.progress(index / len(ids), text=f"Downloading and analyzing property {pid}…")
            result, = asyncio.run(engine.run_full_analysis_pipeline(pid, [year]))
            if result["status"] == "failed":
                st.error(f"Property {pid}: {result['error']}. Batch stopped. Completed results are saved.")
                break
            progress.progress((index + 1) / len(ids))
        else:
            st.success("Batch complete. Results saved locally.")
    rows = address_filters(rankings(db, year))
    scored = [row for row in rows if row["score"] is not None]
    metrics = st.columns(3)
    metrics[0].metric("Ranked", len(scored))
    metrics[1].metric("Inconclusive", len(rows) - len(scored))
    metrics[2].metric("Remaining", len(pending(db, year, None)))
    if not rows:
        st.info("No results. Check the filters or run a batch for this year.")
    else:
        if scored:
            show_table(scored, f"maintenance-{year}.csv")
        st.subheader("Review evidence")
        by_id = {row["property_id"]: row for row in rows}
        selected = st.selectbox("Property", list(by_id),
                                format_func=lambda pid: f"#{pid} · APN {by_id[pid]['apn']}")
        row = by_id[selected]
        address_panel(selected)
        photo, details = st.columns(2)
        if os.path.isfile(row["image_path"]):
            photo.image(row["image_path"], caption=f"City of Cupertino · {year} · surrounding lots may be visible")
        else:
            photo.warning("Photo unavailable. Run the next batch to restore it.")
        if row["score"] is None:
            details.warning("Insufficient visible evidence. Manual review required.")
        else:
            details.metric("Maintenance score", f"{row['score']:.2f} / 100")
        for obs in db.execute_query("SELECT * FROM condition_observations WHERE analysis_id=? ORDER BY id",
                                    (row["analysis_id"],)):
            details.markdown(f"**{obs['category']} · {obs['condition']}** — {obs['confidence']:.0%} confidence")
            details.write(obs["evidence_description"])
            if obs["visibility_status"] == "review":
                details.caption("Manual review recommended")

elif page == "Overview":

    st.title("System Overview")
    
    col1, col2, col3, col4 = st.columns(4)
    
    props_count = db.execute_query("SELECT COUNT(*) as count FROM properties")[0]["count"]
    parcels_count = db.execute_query("SELECT COUNT(*) as count FROM parcels")[0]["count"]
    schools_count = db.execute_query("SELECT COUNT(*) as count FROM schools")[0]["count"]
    analyses_count = db.execute_query("SELECT COUNT(*) as count FROM ai_analysis_results")[0]["count"]

    col1.metric("Total Properties", props_count)
    col2.metric("Parcels Mapped", parcels_count)
    col3.metric("Schools Found", schools_count)
    col4.metric("AI Analyses", analyses_count)

    st.subheader("Recent Activity")
    recent_logs = db.execute_query("SELECT event_type, message, timestamp FROM application_events ORDER BY timestamp DESC LIMIT 10")
    if recent_logs:
        df_logs = pd.DataFrame(recent_logs)
        st.table(df_logs)
    else:
        st.info("No recent activity logged.")

# --- MAP PAGE ---
elif page == "Interactive Map":
    st.title("Property Location Map")
    
    properties = db.execute_query("SELECT id, latitude, longitude, address, apn FROM properties WHERE latitude IS NOT NULL")
    
    if not properties:
        st.warning("No properties with coordinates found in the database.")
    else:
        # Create Folium Map
        m = folium.Map(location=[37.328, -122.01], zoom_start=13)
        
        for p in properties:
            # Determine color based on score (simplified for map performance)
            color = "blue"
            score_query = db.execute_query("SELECT overall_score FROM ai_analysis_results a JOIN property_imagery i ON a.imagery_id = i.id WHERE i.property_id = ? ORDER BY i.year DESC, a.id DESC LIMIT 1", (p["id"],))
            if score_query and score_query[0]["overall_score"] is not None:
                score = score_query[0]["overall_score"]
                if score > 60: color = "red"
                elif score > 30: color = "orange"
                else: color = "green"

            folium.Marker(
                location=[p["latitude"], p["longitude"]],
                popup=f"{p['address']} (APN: {p['apn']})",
                tooltip=p["address"],
                icon=folium.Icon(color=color, icon="home")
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
        SELECT p.id AS property_id, p.address, p.apn, a.overall_score AS score, i.year
        FROM properties p
        LEFT JOIN ai_analysis_results a ON a.id=(
            SELECT r.id FROM property_imagery im JOIN ai_analysis_results r ON im.id=r.imagery_id
            WHERE im.property_id=p.id ORDER BY im.year DESC, r.id DESC LIMIT 1)
        LEFT JOIN property_imagery i ON i.id=a.imagery_id
        WHERE p.jurisdiction LIKE ? ORDER BY score DESC, p.id
    """
    rows = address_filters(db.execute_query(query, (f"%{city_filter}%",)))
    rows = [r for r in rows if (r["score"] or 0) >= min_score]
    if rows:
        show_table(rows, "properties.csv")
        selected = st.selectbox("Review property ID", [r["property_id"] for r in rows])
        address_panel(selected)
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
                address_panel(prop_id)
                st.write(f"**APN:** {p['apn']}")
                st.write(f"**Jurisdiction:** {p['jurisdiction']}")
                st.write(f"**Coordinates:** {p['latitude']}, {p['longitude']}")

            with col2:
                # Get latest analysis score
                score_res = db.execute_query("""
                    SELECT a.overall_score, a.confidence 
                    FROM ai_analysis_results a 
                    JOIN property_imagery i ON a.imagery_id = i.id 
                    WHERE i.property_id = ? 
                    ORDER BY i.year DESC, a.id DESC LIMIT 1
                """, (prop_id,))
                
                if score_res and score_res[0]["overall_score"] is not None:
                    s = score_res[0]["overall_score"]
                    c = score_res[0]["confidence"]
                    st.metric("Latest imagery score", f"{s}/100", delta=f"{c*100:.0f}% Confidence")
                else:
                    st.warning("No AI analysis available for this property.")

            st.divider()
            
            # --- HISTORICAL IMAGERY VIEWER (Phase 9) ---
            st.subheader("📸 Historical Aerial Imagery")
            images = db.execute_query("SELECT id, year, image_path FROM property_imagery WHERE property_id = ? ORDER BY year DESC", (prop_id,))
            
            if not images:
                st.info("No imagery found for this property.")
            else:
                selected_img_year = st.selectbox("Select Year to View", options=[i["year"] for i in images], format_func=lambda x: f"Year {x}")
                
                # Find the path for the selected year
                target_img = next((i for i in images if i["year"] == selected_img_year), None)
                if target_img and os.path.exists(target_img["image_path"]):
                    st.image(target_img["image_path"], use_container_width=True, caption=f"Aerial View - {selected_img_year}")
                else:
                    st.error("Image file not found on disk.")

            st.divider()

            # --- AI OBSERVATIONS ---
            st.subheader("🔍 AI Maintenance Observations")
            obs_query = """
                SELECT o.* FROM condition_observations o
                JOIN ai_analysis_results a ON o.analysis_id = a.id
                JOIN property_imagery i ON a.imagery_id = i.id
                WHERE i.property_id = ? AND i.id = ? AND a.id = (SELECT MAX(id) FROM ai_analysis_results WHERE imagery_id=i.id)
            """
            observations = db.execute_query(obs_query, (prop_id, target_img["id"])) if images else []
            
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
                st.success(f"Done! Created: {stats['created']}, Skipped: {stats['skipped']}")

    with col2:
        if st.button("Sync Schools"):
            with st.spinner("Fetching school data..."):
                stats = asyncio.run(engine.sync_schools("Cupertino", limit=20))
                st.success(f"Done! Schools: {stats['schools']}")

    st.divider()
    st.subheader("System Status")
    st.write(f"**Database Path:** `{db.db_path}`")
    st.write(f"**Ollama Endpoint:** `http://localhost:11434`")
