import streamlit as st
import pandas as pd
from core.database.manager import DatabaseManager
from core.logger import logger

# Page configuration
st.set_page_config(
    page_title="Real Estate AI Agent Dashboard",
    layout="wide"
)

def main():
    st.sidebar.title("Navigation")
    page = st.sidebar.radio("Go to", ["Overview", "Interactive Map", "Property Search", "Scan Management", "Settings"])

    # Initialize Database Manager 
    # In a real app, this would be loaded from the AppConfig
    try:
        db_manager = DatabaseManager("data/database/real_estate.db")
    except Exception as e:
        st.error(f"Failed to connect to database: {e}")
        return

    if page == "Overview":
        show_overview(db_manager)
    elif page == "Interactive Map":
        show_map(db_manager)
    elif page == "Property Search":
        show_search(db_manager)
    elif page == "Scan Management":
        show_scan_management(db_manager)
    elif page == "Settings":
        show_settings()

    # Handle property detail view via session state
    if "selected_property_id" in st.session_state:
        show_property_details(db_manager, st.session_state.selected_property_id)
        if st.button("Back to Dashboard"):
            del st.session_state.selected_property_id
            st.rerun()

def show_overview(db_manager: DatabaseManager):
    st.title("Dashboard Overview")
    
    # Metrics Row
    col1, col2, col3, col4 = st.columns(4)
    
    # Placeholder metrics - in production these will be real SQL queries via db_manager
    with col1:
        st.metric("Total Properties", "0")
    with col2:
        st.metric("Properties Analyzed", "0")
    with col3:
        st.metric("Properties Pending", "0")
    with col4:
        st.metric("Candidate Properties", "0")

    st.divider()

    # Detailed Metrics Row
    col5, col6, col7 = st.columns(3)
    with col5:
        st.subheader("Scanning Progress")
        st.write("No active scans.")
    with col6:
        st.subheader("Provider Status")
        st.success("All providers online")
    with col7:
        st.subheader("AI Model Status")
        st.info("Ollama: Connected (gemma4:26b)")

import folium
from streamlit_folium import st_folium

def show_map(db_manager: DatabaseManager):
    st.title("Interactive Map")
    
    # Fetch properties for the map
    properties = db_manager.execute_query("SELECT id, address, latitude, longitude FROM properties")
    
    if not properties:
        st.warning("No properties found in the database to display on the map.")
        return

    # Initialize map centered around a default location (Cupertino area)
    m = folium.Map(location=[37.31, -122.01], zoom_start=13)

    for prop in properties:
        if prop['latitude'] and prop['longitude']:
            folium.Marker(
                [prop['latitude'], prop['longitude']],
                popup=f"ID: {prop['id']} - {prop['address']}",
                tooltip=prop['address']
            ).add_to(m)

    st_folium(m, width=1200, height=600)

def show_search(db_manager: DatabaseManager):
    st.title("Property Search")
    
    search_query = st.text_input("Search by address or APN")
    
    # Build query
    query = "SELECT id, apn, address, latitude, longitude FROM properties WHERE 1=1"
    params = []
    
    if search_query:
        query += " AND (address LIKE ? OR apn LIKE ?)"
        search_param = f"%{search_query}%"
        params.extend([search_param, search_param])
        
    properties = db_manager.execute_query(query, tuple(params))
    
    if properties:
        df = pd.DataFrame(properties)
        st.dataframe(df, use_container_width=True)

        # Report Generation: Export to CSV
        csv = df.to_csv(index=False).encode('utf-8')
        st.download_button(
            label="Download results as CSV",
            data=csv,
            file_name='property_search_results.csv',
            mime='text/csv',
        )
        
        st.divider()
        selected_id = st.selectbox("Select a property to view details", options=df['id'].tolist(), format_func=lambda x: df[df['id'] == x]['address'].values[0])
        if st.button("View Details"):
            st.session_state.selected_property_id = selected_id
            st.rerun()
    else:
        st.write("No properties found matching your search.")

def show_scan_management(db_manager: DatabaseManager):
    st.title("Scan Management")
    
    # List recent jobs
    st.subheader("Recent Scan Jobs")
    jobs = db_manager.execute_query("SELECT * FROM scan_jobs ORDER BY started_at DESC LIMIT 10")
    
    if not jobs:
        st.info("No scan jobs found.")
    else:
        df_jobs = pd.DataFrame(jobs)
        # Reorder columns for better readability if they exist
        cols = [c for c in ["id", "status", "mode", "started_at", "finished_at"] if c in df_jobs.columns]
        st.dataframe(df_jobs[cols], use_container_width=True)

    st.divider()
    st.subheader("Start New Scan")
    with st.form("new_scan"):
        mode = st.selectbox("Scan Mode", ["property", "street"])
        city = st.text_input("City (e.g., Cupertino)")
        submit = st.form_submit_button("Start Scan")
        if submit:
            if not city:
                st.error("Please enter a city.")
            else:
                # In a real app, this would trigger the scheduler via an API or direct call
                st.success(f"Scan job for {city} ({mode}) started! (Simulated)")

def show_property_details(db_manager: DatabaseManager, property_id: int):
    st.title("Property Details")
    
    prop = db_manager.execute_query("SELECT * FROM properties WHERE id = ?", (property_id,))
    if not prop:
        st.error("Property not found.")
        return
    
    p = prop[0]
    col1, col2 = st.columns(2)
    with col1:
        st.write(f"**Address:** {p['address']}")
        st.write(f"**APN:** {p['apn']}")
        st.write(f"**Jurisdiction:** {p['jurisdiction']}")
    with col2:
        st.write(f"**Latitude:** {p['latitude']}")
        st.write(f"**Longitude:** {p['longitude']}")
        st.write(f"**Type:** {p['property_type']}")

    st.divider()
    st.subheader("AI Analysis")
    # Placeholder for analysis results
    analyses = db_manager.execute_query("""
        SELECT a.* FROM ai_analysis_results a 
        JOIN property_imagery i ON a.imagery_id = i.id 
        WHERE i.property_id = ?
    """, (property_id,))
    
    if analyses:
        for analysis in analyses:
            st.write(f"**Score:** {analysis['overall_score']} | **Confidence:** {analysis['confidence']} | **Model:** {analysis['model_name']}")
    else:
        st.info("No AI analysis available for this property.")

def show_settings():
    st.title("Settings")
    st.info("Configuration settings coming soon.")

if __name__ == "__main__":
    main()
