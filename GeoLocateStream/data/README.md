# IPTracer Data Directory

This directory contains the MaxMind GeoLite2 database files used by IPTracer for IP geolocation.

## Required Files

Place the following MaxMind GeoLite2 database files in this directory:

- **GeoLite2-City.mmdb** - City-level geolocation database
- **GeoLite2-ASN.mmdb** - Autonomous System Number database

## Getting the Database Files

### Option 1: Automated Download (Recommended)

1. Get a free MaxMind license key:
   - Visit https://www.maxmind.com/en/accounts/current/license-key
   - Create a free account and generate a license key

2. Set environment variable:
   ```bash
   export MAXMIND_LICENSE_KEY="your_license_key_here"
   ```

3. Run the download script:
   ```bash
   python etl/import_maxmind.py
   