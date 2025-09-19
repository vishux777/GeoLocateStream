# 🌍 IPTracer - IP Geolocation & Network Analysis Tool

A modern, feature-rich IP geolocation tool built with Streamlit, offering comprehensive network analysis with an elegant dark theme interface.

## ✨ Features

- **🎯 Accurate IP Geolocation**: Uses local MaxMind GeoLite2 databases for fast, reliable lookups
- **🌐 Domain Resolution**: Supports both IP addresses and domain names
- **🗺️ Interactive Maps**: Beautiful Leaflet maps with animated markers and detailed popups
- **📊 Network Intelligence**: ASN information, ISP details, and network prefixes
- **🎨 Modern Dark UI**: Glass-morphism design with smooth animations
- **📱 Responsive Design**: Works perfectly on desktop and mobile devices
- **⚡ Performance**: Built-in caching and rate limiting for optimal speed
- **📈 Search History**: Track and revisit your lookups with session persistence
- **🔒 Privacy-Focused**: All lookups performed locally, no data sent to external services
- **📥 Export Capabilities**: Download search history and results in CSV format

## 🚀 Quick Start

### Prerequisites

- Python 3.8 or higher
- MaxMind GeoLite2 license key (free)

### Installation

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd iptracer
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Get MaxMind databases**
   
   Get your free license key from [MaxMind](https://www.maxmind.com/en/accounts/current/license-key):
   
   ```bash
   export MAXMIND_LICENSE_KEY="your_license_key_here"
   python etl/import_maxmind.py
   ```
   
   Or download manually and place in `data/` directory:
   - `GeoLite2-City.mmdb`
   - `GeoLite2-ASN.mmdb`

4. **Run the application**
   ```bash
   streamlit run app.py
   ```

5. **Open your browser**
   Navigate to `http://localhost:5000`

## 📂 Project Structure

