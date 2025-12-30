import streamlit as st
import pandas as pd
import numpy as np
import folium
from folium.plugins import HeatMap
from streamlit_folium import st_folium
import plotly.express as px
import time
import warnings
from datetime import datetime, timedelta

# --- 1. CONFIGURATION ---
warnings.filterwarnings('ignore')
st.set_page_config(page_title="EnviroScan AI", page_icon="🌍", layout="wide")

# --- CUSTOM CSS ---
st.markdown("""
    <style>
    .main .block-container { padding-top: 2rem; padding-bottom: 2rem; }
    .stMetric { background-color: #f8f9fa; border: 1px solid #e9ecef; border-radius: 8px; padding: 15px; box-shadow: 0 2px 4px rgba(0,0,0,0.05); }
    .alert-box { padding: 15px; border-radius: 8px; margin-bottom: 10px; font-weight: bold; }
    .alert-red { background-color: #ffebee; color: #c62828; border: 1px solid #ffcdd2; }
    .alert-green { background-color: #e8f5e9; color: #2e7d32; border: 1px solid #c8e6c9; }
    h1, h2, h3 { color: #2c3e50; }
    </style>
""", unsafe_allow_html=True)

# --- 2. ROBUST SESSION STATE INITIALIZATION ---
# This prevents variables from disappearing during re-runs (fixing the glitch)
if 'lat' not in st.session_state: st.session_state['lat'] = 28.6139
if 'lon' not in st.session_state: st.session_state['lon'] = 77.2090
if 'data' not in st.session_state: st.session_state['data'] = None
if 'report_ready' not in st.session_state: st.session_state['report_ready'] = False

# --- 3. MOCK DATA GENERATOR ---
def get_mock_data(lat, lon):
    """Generates realistic pollution data for the demo"""
    return {
        'PM2_5': 210.5, 'PM10': 350.2, 
        'NO2': 85.0, 'SO2': 45.0, 'O3': 60.0, 'CO': 3.5,
        'Temperature': 34.0, 'Humidity': 40, 'Wind_Speed': 2.5,
        'Dist_Road': 150.0, 'Dist_Industry': 1200.0, 'Dist_Dump': 8000.0,
        'Source_Prediction': 'Vehicular Traffic',
        'Confidence': 92.5,
        'Timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }

def generate_downloadable_report(data):
    """Creates a DataFrame for the CSV download"""
    # Simulate a week of data based on the current reading
    dates = [datetime.now() - timedelta(days=x) for x in range(7)]
    report_data = []
    
    for d in dates:
        # Add slight random variation for realism
        var = np.random.uniform(0.9, 1.1)
        report_data.append({
            "Date": d.strftime("%Y-%m-%d"),
            "Location": f"{st.session_state['lat']:.4f}, {st.session_state['lon']:.4f}",
            "PM2.5": round(data['PM2_5'] * var, 1),
            "PM10": round(data['PM10'] * var, 1),
            "Source": data['Source_Prediction'],
            "Risk_Level": "High" if (data['PM2_5'] * var) > 100 else "Moderate"
        })
    return pd.DataFrame(report_data)

def create_advanced_map(lat, lon, data=None):
    """Creates a map with togglable layers (Standard, Heatmap, Source)"""
    m = folium.Map([lat, lon], zoom_start=13, control_scale=True)
    
    # Layer 1: Base Target (Always visible)
    folium.Marker(
        [lat, lon],
        popup="Selected Target",
        icon=folium.Icon(color='blue', icon='info-sign')
    ).add_to(m)
    
    # Add Advanced Layers only if we have analysis data
    if data:
        # Layer 2: Heatmap Overlay
        heat_layer = folium.FeatureGroup(name="Pollution Heatmap", show=True)
        heat_data = []
        for _ in range(200): # Denser cloud
            d_lat = np.random.normal(0, 0.02)
            d_lon = np.random.normal(0, 0.02)
            intensity = max(0, 1 - (abs(d_lat)+abs(d_lon))*10)
            heat_data.append([lat + d_lat, lon + d_lon, intensity])
        
        HeatMap(heat_data, radius=15, blur=20, 
                gradient={0.4: 'cyan', 0.65: 'lime', 1: 'red'}).add_to(heat_layer)
        heat_layer.add_to(m)

        # Layer 3: Source Markers
        source_layer = folium.FeatureGroup(name="Predicted Sources", show=True)
        folium.Marker(
            [lat + 0.002, lon + 0.002],
            popup=f"<b>Primary Source:</b> {data['Source_Prediction']}",
            icon=folium.Icon(color='red', icon='warning-sign')
        ).add_to(source_layer)
        source_layer.add_to(m)

    # Add Layer Control to toggle visuals
    folium.LayerControl().add_to(m)
    return m

# --- 4. MAIN APPLICATION ---
def main():
    st.title("🌍 EnviroScan AI: Pollution Source Identifier")

    # --- TOP SECTION: MAP & CONTROLS ---
    col_map, col_controls = st.columns([3, 1])

    with col_map:
        # 1. CREATE MAP (With dynamic layers if data exists)
        m = create_advanced_map(st.session_state['lat'], st.session_state['lon'], st.session_state['data'])
        
        # 2. RENDER MAP
        # returned_objects=[] prevents fetching unnecessary data that causes glitches
        map_output = st_folium(m, height=450, use_container_width=True, returned_objects=["last_clicked"])

        # 3. STATE UPDATE (Glitch Free)
        # We only update if the click is NEW and different from current
        if map_output.get("last_clicked"):
            new_lat = map_output["last_clicked"]["lat"]
            new_lon = map_output["last_clicked"]["lng"]
            
            # Check if coordinates actually changed to prevent infinite re-runs
            if abs(new_lat - st.session_state['lat']) > 0.0001 or abs(new_lon - st.session_state['lon']) > 0.0001:
                st.session_state['lat'] = new_lat
                st.session_state['lon'] = new_lon
                st.session_state['data'] = None # Clear old analysis
                st.session_state['report_ready'] = False
                st.rerun()

    with col_controls:
        st.subheader("📍 Target")
        st.metric("Latitude", f"{st.session_state['lat']:.4f}")
        st.metric("Longitude", f"{st.session_state['lon']:.4f}")
        
        st.info("👆 Click map to move target")
        
        # ANALYZE BUTTON
        if st.button("🚀 Analyze Region", type="primary", use_container_width=True):
            with st.spinner("🛰️ Processing Satellite Data..."):
                time.sleep(1.0) 
                st.session_state['data'] = get_mock_data(st.session_state['lat'], st.session_state['lon'])
                st.session_state['report_ready'] = True
                st.rerun()

        # DOWNLOAD REPORT BUTTON (New Feature)
        if st.session_state['report_ready'] and st.session_state['data']:
            st.divider()
            st.write("📄 **Export Data**")
            df_report = generate_downloadable_report(st.session_state['data'])
            csv = df_report.to_csv(index=False).encode('utf-8')
            
            st.download_button(
                label="📥 Download Report",
                data=csv,
                file_name="pollution_report.csv",
                mime="text/csv",
                use_container_width=True
            )

    # --- BOTTOM SECTION: DASHBOARD ---
    if st.session_state['data']:
        data = st.session_state['data']
        
        st.divider()
        
        # 1. ALERTS
        st.subheader("📢 Real-Time Risk Assessment")
        if data['PM2_5'] > 150:
            st.markdown(f"""
                <div class="alert-box alert-red">
                    🚨 <b>CRITICAL ALERT:</b> PM2.5 Levels are Hazardous ({data['PM2_5']} µg/m³). 
                    Detected at {data['Timestamp']}.
                </div>
            """, unsafe_allow_html=True)
        else:
            st.markdown('<div class="alert-box alert-green">✅ STATUS: Air Quality is Safe.</div>', unsafe_allow_html=True)

        # 2. PREDICTION
        c1, c2 = st.columns([3, 1])
        with c1:
            st.subheader("🏭 Source Identification")
            st.info(f"The AI model has identified **{data['Source_Prediction']}** as the primary driver of pollution.")
        with c2:
            st.metric("Model Confidence", f"{data['Confidence']}%")

        st.divider()

        # 3. VISUALIZATIONS
        st.subheader("📊 Pollution Analytics")
        v1, v2 = st.columns(2)
        
        with v1:
            # Pie Chart
            source_mix = {'Vehicular': 60, 'Industrial': 15, 'Construction': 15, 'Biomass': 10}
            fig_pie = px.pie(values=list(source_mix.values()), names=list(source_mix.keys()), 
                             title="Source Contribution", hole=0.4, color_discrete_sequence=px.colors.sequential.RdBu)
            st.plotly_chart(fig_pie, use_container_width=True)
            
        with v2:
            # Bar Chart
            pol_metrics = {'PM2.5': data['PM2_5'], 'PM10': data['PM10'], 'NO2': data['NO2'], 'SO2': data['SO2']}
            df_bar = pd.DataFrame(list(pol_metrics.items()), columns=['Pollutant', 'Value'])
            fig_bar = px.bar(df_bar, x='Pollutant', y='Value', color='Value', 
                             title="Pollutant Concentrations (µg/m³)", color_continuous_scale='Reds')
            st.plotly_chart(fig_bar, use_container_width=True)

        # 4. DATA LOGS
        st.subheader("📝 Environmental Data Log")
        d1, d2, d3 = st.columns(3)
        
        with d1:
            st.markdown("**☁️ Air Quality**")
            st.dataframe(pd.DataFrame([
                {"Metric": "PM2.5", "Value": data['PM2_5']},
                {"Metric": "PM10", "Value": data['PM10']},
                {"Metric": "NO2", "Value": data['NO2']},
            ]), hide_index=True, use_container_width=True)
            
        with d2:
            st.markdown("**🌡️ Weather**")
            st.dataframe(pd.DataFrame([
                {"Metric": "Temp", "Value": f"{data['Temperature']} °C"},
                {"Metric": "Humidity", "Value": f"{data['Humidity']} %"},
                {"Metric": "Wind", "Value": f"{data['Wind_Speed']} m/s"},
            ]), hide_index=True, use_container_width=True)
            
        with d3:
            st.markdown("**🗺️ Geography**")
            st.dataframe(pd.DataFrame([
                {"Feature": "Main Road", "Dist": f"{data['Dist_Road']} m"},
                {"Feature": "Industry", "Dist": f"{data['Dist_Industry']} m"},
                {"Feature": "Landfill", "Dist": f"{data['Dist_Dump']} m"},
            ]), hide_index=True, use_container_width=True)

if __name__ == "__main__":
    main()