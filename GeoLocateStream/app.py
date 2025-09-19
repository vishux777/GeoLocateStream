"""
IPTracer - IP Geolocation Tool
Made with 💗 by VK

Requirements:
1. Download GeoLite2-City.mmdb and GeoLite2-ASN.mmdb from MaxMind
2. Place them in the data/ directory
3. Set MAXMIND_LICENSE_KEY environment variable (optional for updates)

Usage: streamlit run app.py
"""

import streamlit as st
import geoip2.database
import geoip2.errors
import socket
import ipaddress
import os
import json
import time
from datetime import datetime, timedelta
from typing import Dict, Optional, Tuple, List
import requests
from pathlib import Path
import csv
import io

# Import custom utilities
from utils.ip_lookup import IPLookup
from utils.cache import LRUCache
from utils.network_probes import NetworkProbe

# Page configuration
st.set_page_config(
    page_title="IPTracer - IP Geolocation Tool",
    page_icon="🌍",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize session state
if 'search_history' not in st.session_state:
    st.session_state.search_history = []
if 'lookup_cache' not in st.session_state:
    st.session_state.lookup_cache = LRUCache(max_size=100)
if 'rate_limit' not in st.session_state:
    st.session_state.rate_limit = {'count': 0, 'last_reset': datetime.now()}
if 'local_storage_loaded' not in st.session_state:
    st.session_state.local_storage_loaded = False
if 'js_loaded' not in st.session_state:
    st.session_state.js_loaded = False
if 'loading' not in st.session_state:
    st.session_state.loading = False

# Load custom CSS
def load_css():
    """Load custom CSS styling"""
    css_path = Path("static/css/styles.css")
    if css_path.exists():
        with open(css_path) as f:
            st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

def load_js():
    """Load custom JavaScript globally"""
    if st.session_state.js_loaded:
        return
    
    js_path = Path("static/js/app.js")
    if js_path.exists():
        with open(js_path) as f:
            js_content = f.read()
            st.components.v1.html(f"<script>{js_content}</script>", height=0)
        st.session_state.js_loaded = True

# Rate limiting function
def check_rate_limit() -> bool:
    """Basic rate limiting - 30 requests per minute"""
    now = datetime.now()
    rate_data = st.session_state.rate_limit
    
    # Reset counter every minute
    if now - rate_data['last_reset'] > timedelta(minutes=1):
        rate_data['count'] = 0
        rate_data['last_reset'] = now
    
    if rate_data['count'] >= 30:
        return False
    
    rate_data['count'] += 1
    return True

# IP validation and resolution
def validate_and_resolve_input(user_input: str) -> Tuple[Optional[str], str]:
    """
    Validate input and resolve domain to IP if needed
    Returns: (ip_address, input_type)
    """
    user_input = user_input.strip()
    
    # Check if it's already an IP address
    try:
        ip_obj = ipaddress.ip_address(user_input)
        return str(ip_obj), "ip"
    except ValueError:
        pass
    
    # Try to resolve as domain name
    try:
        result = socket.getaddrinfo(user_input, None, family=socket.AF_UNSPEC)
        if result:
            ip_address = result[0][4][0]
            # Validate the resolved IP
            ipaddress.ip_address(ip_address)
            return ip_address, "domain"
    except (socket.gaierror, ValueError, OSError):
        pass
    
    return None, "invalid"

# Main lookup function
def perform_ip_lookup(ip_address: str) -> Dict:
    """Perform comprehensive IP lookup using local databases"""
    
    # Check cache first
    cached_result = st.session_state.lookup_cache.get(ip_address)
    if cached_result:
        cached_result['from_cache'] = True
        return cached_result
    
    # Initialize IP lookup utility
    ip_lookup = IPLookup()
    result = ip_lookup.lookup_ip(ip_address)
    
    # Cache the result
    if result and not result.get('error'):
        st.session_state.lookup_cache.put(ip_address, result)
    
    return result

# Map component
def display_map(lat: float, lon: float, ip_address: str, city: str, country: str):
    """Display interactive Leaflet map"""
    
    map_html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
        <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
        <link rel="stylesheet" href="../static/css/styles.css">
        <style>
            body {{ margin: 0; padding: 0; background: #0e1117; }}
            #map {{ height: 400px; width: 100%; border-radius: 10px; }}
            
            /* Custom marker animation */
            .custom-marker {{
                font-size: 28px;
                text-align: center;
                line-height: 1;
                animation: markerDrop 0.8s ease-out, pulse 3s infinite;
                filter: drop-shadow(2px 2px 6px rgba(0, 0, 0, 0.6));
                cursor: pointer;
                transition: transform 0.2s ease;
            }}
            
            .custom-marker:hover {{
                transform: scale(1.2);
            }}
            
            .custom-div-icon {{
                background: transparent !important;
                border: none !important;
                box-shadow: none !important;
            }}
            
            @keyframes markerDrop {{
                0% {{
                    opacity: 0;
                    transform: translateY(-20px) scale(0.9);
                }}
                60% {{
                    opacity: 1;
                    transform: translateY(2px) scale(1.05);
                }}
                100% {{
                    opacity: 1;
                    transform: translateY(0) scale(1);
                }}
            }}
            
            @keyframes pulse {{
                0%, 100% {{
                    transform: scale(1);
                    opacity: 1;
                }}
                50% {{
                    transform: scale(1.1);
                    opacity: 0.8;
                }}
            }}
        </style>
    </head>
    <body>
        <div id="map"></div>
        <script>
            var map = L.map('map', {{
                center: [{lat}, {lon}],
                zoom: 10,
                zoomControl: true
            }});
            
            // Dark tile layer
            L.tileLayer('https://{{s}}.basemaps.cartocdn.com/dark_all/{{z}}/{{x}}/{{y}}{{r}}.png', {{
                attribution: '© OpenStreetMap contributors, © CartoDB',
                maxZoom: 19
            }}).addTo(map);
            
            // Animated marker with custom icon
            var marker = L.marker([{lat}, {lon}], {{
                icon: L.divIcon({{
                    html: '<div class="custom-marker">📍</div>',
                    className: 'custom-div-icon',
                    iconSize: [30, 30],
                    iconAnchor: [15, 30]
                }})
            }});
            
            // Add popup with IP information
            marker.bindPopup(`
                <div style="color: #333; font-family: 'Segoe UI', sans-serif;">
                    <h4 style="margin: 0 0 10px 0;">📍 {ip_address}</h4>
                    <p style="margin: 5px 0;"><strong>Location:</strong> {city}, {country}</p>
                    <p style="margin: 5px 0;"><strong>Coordinates:</strong> {lat:.4f}, {lon:.4f}</p>
                    <a href="https://www.google.com/maps/@{lat},{lon},15z" target="_blank" 
                       style="color: #007bff; text-decoration: none;">🗺️ Open in Google Maps</a>
                </div>
            `).openPopup();
            
            // Animate marker drop
            setTimeout(function() {{
                marker.addTo(map);
            }}, 300);
        </script>
    </body>
    </html>
    """
    
    st.components.v1.html(map_html, height=400)

# Result display functions
def show_loading_skeletons():
    """Display skeleton loading placeholders"""
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("""
        <div class="result-card">
            <h3>🌍 Location Information</h3>
            <div class="skeleton-loader" style="height: 18px; margin: 8px 0;"></div>
            <div class="skeleton-loader" style="height: 18px; margin: 8px 0; width: 80%;"></div>
            <div class="skeleton-loader" style="height: 18px; margin: 8px 0; width: 60%;"></div>
            <div class="skeleton-loader" style="height: 18px; margin: 8px 0; width: 90%;"></div>
        </div>
        """, unsafe_allow_html=True)
    
    with col2:
        st.markdown("""
        <div class="result-card">
            <h3>🌐 Network Information</h3>
            <div class="skeleton-loader" style="height: 18px; margin: 8px 0;"></div>
            <div class="skeleton-loader" style="height: 18px; margin: 8px 0; width: 70%;"></div>
            <div class="skeleton-loader" style="height: 18px; margin: 8px 0; width: 85%;"></div>
            <div class="skeleton-loader" style="height: 18px; margin: 8px 0; width: 75%;"></div>
        </div>
        """, unsafe_allow_html=True)

def show_toast(message: str, toast_type: str = "success", duration: int = 3000):
    """Display toast notification"""
    import json
    message_json = json.dumps(message)
    st.components.v1.html(f"""
    <script>
    setTimeout(function() {{
        if (window.IPTracerUtils && window.IPTracerUtils.showToast) {{
            window.IPTracerUtils.showToast({message_json}, "{toast_type}", {duration});
        }}
    }}, 100);
    </script>
    """, height=0)

def display_result_cards(result: Dict):
    """Display lookup results in modern cards"""
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("""
        <div class="result-card animate-in">
            <h3>🌍 Location Information</h3>
        """, unsafe_allow_html=True)
        
        if result.get('city'):
            st.metric("City", result['city'])
        if result.get('region'):
            st.metric("Region/State", result['region'])
        if result.get('country'):
            st.metric("Country", f"{result['country']} ({result.get('country_code', 'N/A')})")
        if result.get('postal_code'):
            st.metric("Postal Code", result['postal_code'])
        
        st.markdown("</div>", unsafe_allow_html=True)
    
    with col2:
        st.markdown("""
        <div class="result-card animate-in">
            <h3>🌐 Network Information</h3>
        """, unsafe_allow_html=True)
        
        if result.get('asn'):
            st.metric("ASN", f"AS{result['asn']}")
        if result.get('org'):
            st.metric("Organization", result['org'])
        if result.get('isp'):
            st.metric("ISP", result['isp'])
        if result.get('timezone'):
            st.metric("Timezone", result['timezone'])
        
        st.markdown("</div>", unsafe_allow_html=True)
    
    # Technical details in expandable section
    with st.expander("🔧 Technical Details"):
        col3, col4 = st.columns(2)
        
        with col3:
            if result.get('latitude') and result.get('longitude'):
                st.metric("Latitude", f"{result['latitude']:.6f}")
                st.metric("Longitude", f"{result['longitude']:.6f}")
            if result.get('accuracy_radius'):
                st.metric("Accuracy Radius", f"{result['accuracy_radius']} km")
        
        with col4:
            if result.get('from_cache'):
                st.info("🚀 Result served from cache")
            st.metric("Lookup Time", f"{result.get('lookup_time', 0):.3f}s")
            if result.get('confidence'):
                st.metric("Confidence", f"{result['confidence']}%")

def display_network_probe_results(probe_results: Dict):
    """Display network probe results in organized sections"""
    
    st.markdown("### 🔗 Network Analysis")
    
    # Ping Results
    if 'ping' in probe_results and probe_results['ping']:
        ping_data = probe_results['ping']
        
        with st.expander("🏓 Ping Test Results", expanded=True):
            if ping_data.get('success'):
                col1, col2, col3, col4 = st.columns(4)
                
                with col1:
                    st.metric("Packets Sent", ping_data.get('packets_sent', 0))
                with col2:
                    st.metric("Packets Received", ping_data.get('packets_received', 0))
                with col3:
                    loss = ping_data.get('packet_loss', 0)
                    st.metric("Packet Loss", f"{loss}%", delta=f"{loss-0}%" if loss > 0 else None)
                with col4:
                    avg_time = ping_data.get('avg_time')
                    if avg_time:
                        st.metric("Avg Response Time", f"{avg_time:.1f} ms")
                
                # Additional timing details
                if ping_data.get('min_time') and ping_data.get('max_time'):
                    st.markdown(f"**Timing Details:** Min: {ping_data['min_time']:.1f}ms, Max: {ping_data['max_time']:.1f}ms")
            else:
                st.error(f"❌ Ping failed: {ping_data.get('error', 'Unknown error')}")
    
    # Traceroute Results
    if 'traceroute' in probe_results and probe_results['traceroute']:
        trace_data = probe_results['traceroute']
        
        with st.expander("🛤️ Traceroute Results", expanded=True):
            if trace_data.get('success') and trace_data.get('hops'):
                st.markdown(f"**Route to {trace_data.get('target', 'target')}:**")
                
                # Create a table for hops
                hop_data = []
                for hop in trace_data['hops'][:15]:  # Limit to first 15 hops
                    hop_info = {
                        'Hop': hop.get('hop', '?'),
                        'IP Address': hop.get('ip', '*'),
                        'Hostname': hop.get('hostname', '-'),
                        'Response Time': f"{hop['times'][0]:.1f} ms" if hop.get('times') and hop['times'] else '*'
                    }
                    hop_data.append(hop_info)
                
                if hop_data:
                    st.dataframe(hop_data, use_container_width=True)
                else:
                    st.info("No route information available")
            else:
                st.error(f"❌ Traceroute failed: {trace_data.get('error', 'Unknown error')}")
    
    # Port Scan Results
    if 'port_scan' in probe_results and probe_results['port_scan']:
        port_data = probe_results['port_scan']
        
        with st.expander("🔍 Port Scan Results", expanded=True):
            if 'error' not in port_data and port_data.get('ports'):
                # Separate open and closed ports
                open_ports = [p for p in port_data['ports'] if p.get('open')]
                closed_ports = [p for p in port_data['ports'] if not p.get('open')]
                
                col1, col2 = st.columns(2)
                
                with col1:
                    st.markdown("**🟢 Open Ports:**")
                    if open_ports:
                        for port in open_ports:
                            service = port.get('service', 'unknown')
                            response_time = port.get('response_time', 0)
                            st.markdown(f"- **{port['port']}/{service}** ({response_time:.1f}ms)")
                    else:
                        st.info("No open ports found")
                
                with col2:
                    st.markdown("**🔴 Closed/Filtered Ports:**")
                    if closed_ports:
                        closed_list = [str(p['port']) for p in closed_ports]
                        st.markdown(f"Ports: {', '.join(closed_list)}")
                    else:
                        st.info("All scanned ports are open")
            else:
                st.error(f"❌ Port scan failed: {port_data.get('error', 'Unknown error')}")

def add_to_history(ip_address: str, input_type: str):
    """Add search to history"""
    entry = {
        'ip': ip_address,
        'type': input_type,
        'timestamp': datetime.now().isoformat(),
        'display_time': datetime.now().strftime("%H:%M:%S")
    }
    
    # Add to beginning and limit history size
    st.session_state.search_history.insert(0, entry)
    st.session_state.search_history = st.session_state.search_history[:20]
    
    # Save to local storage
    save_history_to_local_storage()

def export_history_csv():
    """Export search history as CSV"""
    if not st.session_state.search_history:
        return None
    
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['IP Address', 'Type', 'Timestamp'])
    
    for entry in st.session_state.search_history:
        writer.writerow([entry['ip'], entry['type'], entry['timestamp']])
    
    return output.getvalue()

# Local Storage Functions
def load_history_from_local_storage():
    """Load search history from browser's local storage"""
    if st.session_state.local_storage_loaded:
        return
    
    js_code = """
    <script>
    function loadSearchHistory() {
        try {
            const history = localStorage.getItem('iptracer_search_history');
            if (history) {
                const parsedHistory = JSON.parse(history);
                // Send the history back to Streamlit
                window.parent.postMessage({
                    type: 'loadHistory',
                    data: parsedHistory
                }, '*');
            }
        } catch (e) {
            console.error('Error loading search history:', e);
        }
    }
    
    // Load history when page loads
    loadSearchHistory();
    </script>
    """
    
    st.components.v1.html(js_code, height=0)
    st.session_state.local_storage_loaded = True

def save_history_to_local_storage():
    """Save search history to browser's local storage"""
    history_json = json.dumps(st.session_state.search_history)
    
    js_code = f"""
    <script>
    function saveSearchHistory() {{
        try {{
            localStorage.setItem('iptracer_search_history', '{history_json}');
        }} catch (e) {{
            console.error('Error saving search history:', e);
        }}
    }}
    
    saveSearchHistory();
    </script>
    """
    
    st.components.v1.html(js_code, height=0)

def clear_local_storage():
    """Clear search history from local storage"""
    js_code = """
    <script>
    function clearSearchHistory() {
        try {
            localStorage.removeItem('iptracer_search_history');
        } catch (e) {
            console.error('Error clearing search history:', e);
        }
    }
    
    clearSearchHistory();
    </script>
    """
    
    st.components.v1.html(js_code, height=0)

# Main application
def main():
    # Load custom styling and JavaScript
    load_css()
    load_js()
    
    # Load search history from local storage
    load_history_from_local_storage()
    
    # Header
    st.markdown("""
    <div class="header">
        <h1>🌍 IPTracer</h1>
        <p>Professional IP Geolocation & Network Analysis Tool</p>
    </div>
    """, unsafe_allow_html=True)
    
    # Sidebar for settings and history
    with st.sidebar:
        st.header("⚙️ Settings")
        
        # Debug mode toggle
        debug_mode = st.toggle("Debug Mode", value=False)
        
        # Network probes toggle
        st.subheader("🔗 Network Probes")
        enable_ping = st.toggle("Enable Ping Test", value=False, help="Perform ping test on IP lookups")
        enable_traceroute = st.toggle("Enable Traceroute", value=False, help="Perform traceroute on IP lookups")
        enable_port_scan = st.toggle("Enable Port Scan", value=False, help="Scan common ports on target")
        
        if enable_ping or enable_traceroute or enable_port_scan:
            st.warning("⚠️ Network probes may take additional time to complete")
        
        # Clear cache button
        if st.button("🗑️ Clear Cache"):
            st.session_state.lookup_cache.clear()
            st.success("Cache cleared!")
        
        st.divider()
        
        # Search history
        st.header("📚 Search History")
        
        if st.session_state.search_history:
            # Export history
            csv_data = export_history_csv()
            if csv_data:
                st.download_button(
                    label="📥 Download History (CSV)",
                    data=csv_data,
                    file_name=f"ip_lookup_history_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                    mime="text/csv"
                )
            
            # Display recent searches
            for i, entry in enumerate(st.session_state.search_history[:10]):
                with st.container():
                    col1, col2 = st.columns([3, 1])
                    with col1:
                        if st.button(f"{entry['ip']}", key=f"hist_{i}", help=f"Searched at {entry['display_time']}"):
                            st.session_state.current_search = entry['ip']
                            st.rerun()
                    with col2:
                        st.caption(entry['display_time'])
            
            if st.button("🗑️ Clear History"):
                st.session_state.search_history = []
                clear_local_storage()
                st.rerun()
        else:
            st.info("No recent searches")
    
    # Main search interface
    st.markdown("### 🔍 IP Lookup")
    st.markdown('<small style="color: var(--text-secondary);">💡 Tip: Press Ctrl/Cmd + K to focus the search box</small>', unsafe_allow_html=True)
    
    # Search form
    with st.form("ip_search_form"):
        col1, col2 = st.columns([4, 1])
        
        with col1:
            search_query = st.text_input(
                "Enter IP address or domain name:",
                value=st.session_state.get('current_search', ''),
                placeholder="e.g., 8.8.8.8 or google.com",
                help="Enter an IPv4/IPv6 address or domain name to lookup"
            )
        
        with col2:
            st.markdown("<br>", unsafe_allow_html=True)
            search_button = st.form_submit_button("🔍 Lookup", type="primary", use_container_width=True)
    
    # Process search
    if search_button and search_query:
        # Check rate limit
        if not check_rate_limit():
            st.error("⚠️ Rate limit exceeded. Please wait a minute before trying again.")
            return
        
        with st.spinner("🔍 Looking up IP information..."):
            # Validate and resolve input
            ip_address, input_type = validate_and_resolve_input(search_query)
            
            if not ip_address:
                st.error("❌ Invalid IP address or domain name. Please check your input.")
                return
            
            # Check for private/reserved addresses
            try:
                ip_obj = ipaddress.ip_address(ip_address)
                if ip_obj.is_private:
                    st.warning("⚠️ This is a private IP address. Geolocation data may not be available.")
                elif ip_obj.is_loopback:
                    st.warning("⚠️ This is a loopback address (localhost).")
                elif ip_obj.is_reserved:
                    st.warning("⚠️ This is a reserved IP address.")
            except ValueError:
                pass
            
            # Show loading state
            st.session_state.loading = True
            
            # Display loading skeletons
            skeleton_container = st.empty()
            with skeleton_container.container():
                show_loading_skeletons()
            
            # Perform lookup
            start_time = time.time()
            result = perform_ip_lookup(ip_address)
            lookup_time = time.time() - start_time
            
            # Clear loading state
            st.session_state.loading = False
            skeleton_container.empty()
            
            if result and not result.get('error'):
                result['lookup_time'] = lookup_time
                
                # Perform network probes if enabled
                probe_results = {}
                if enable_ping or enable_traceroute or enable_port_scan:
                    probe = NetworkProbe()
                    
                    if enable_ping:
                        with st.spinner("🏓 Running ping test..."):
                            probe_results['ping'] = probe.ping(ip_address, count=4)
                    
                    if enable_traceroute:
                        with st.spinner("🛤️ Running traceroute..."):
                            probe_results['traceroute'] = probe.traceroute(ip_address, max_hops=15)
                    
                    if enable_port_scan:
                        with st.spinner("🔍 Scanning common ports..."):
                            common_ports = [21, 22, 23, 25, 53, 80, 110, 143, 443, 993, 995]
                            probe_results['port_scan'] = probe.port_scan(ip_address, common_ports, timeout=2)
                
                result['network_probes'] = probe_results
                
                # Add to search history
                add_to_history(ip_address, input_type)
                
                # Display results
                st.success(f"✅ Successfully looked up {ip_address}")
                
                # Show success toast
                show_toast(f"Lookup completed for {ip_address}", "success")
                
                # Copy IP button
                st.code(ip_address, language=None)
                
                # Display result cards
                display_result_cards(result)
                
                # Display network probe results
                if result.get('network_probes'):
                    display_network_probe_results(result['network_probes'])
                
                # Display map if coordinates available
                if result.get('latitude') and result.get('longitude'):
                    st.markdown("### 🗺️ Location Map")
                    display_map(
                        result['latitude'], 
                        result['longitude'],
                        ip_address,
                        result.get('city', 'Unknown'),
                        result.get('country', 'Unknown')
                    )
                
                # Debug information
                if debug_mode:
                    st.markdown("### 🐛 Debug Information")
                    st.json(result)
            
            else:
                error_msg = result.get('error', 'Unknown error occurred') if result else 'Lookup failed'
                st.error(f"❌ {error_msg}")
                
                # Show error toast
                show_toast(f"Lookup failed: {error_msg}", "error")
                
                if debug_mode and result:
                    st.json(result)
    
    # Sample searches section
    st.markdown("### 💡 Try These Examples")
    example_col1, example_col2, example_col3 = st.columns(3)
    
    with example_col1:
        if st.button("🔍 8.8.8.8", help="Google DNS"):
            st.session_state.current_search = "8.8.8.8"
            st.rerun()
    
    with example_col2:
        if st.button("🔍 1.1.1.1", help="Cloudflare DNS"):
            st.session_state.current_search = "1.1.1.1"
            st.rerun()
    
    with example_col3:
        if st.button("🔍 github.com", help="GitHub domain"):
            st.session_state.current_search = "github.com"
            st.rerun()
    
    # Privacy notice
    with st.expander("🔒 Privacy & Legal Information"):
        st.markdown("""
        **Privacy Notice:**
        - This tool performs IP geolocation using local MaxMind GeoLite2 databases
        - No data is sent to external services during lookup
        - Search history is stored locally in your session only
        - IP addresses may be logged for rate limiting purposes
        
        **Accuracy Disclaimer:**
        - IP geolocation is approximate and may not reflect actual physical location
        - VPN, proxy, and mobile connections may show inaccurate results
        - This tool is for informational purposes only
        
        **Rate Limiting:**
        - Maximum 30 lookups per minute per session
        - Caching is used to improve performance
        """)
    
    # Footer
    st.markdown("---")
    st.markdown(
        "<div style='text-align: center; color: #666; padding: 20px;'>"
        "Made with 💗 by VK"
        "</div>",
        unsafe_allow_html=True
    )

if __name__ == "__main__":
    main()
