# IPTracer ETL Scripts

This directory contains scripts and documentation for managing the MaxMind GeoLite2 databases used by IPTracer.

## Overview

IPTracer uses MaxMind's GeoLite2 databases for IP geolocation. These databases need to be downloaded and periodically updated to maintain accuracy.

## Required Databases

- **GeoLite2-City.mmdb**: Contains city-level geolocation data
- **GeoLite2-ASN.mmdb**: Contains Autonomous System Number information

## Setup Instructions

### 1. Get a MaxMind License Key

1. Visit [MaxMind's website](https://www.maxmind.com/en/accounts/current/license-key)
2. Create a free account
3. Generate a license key for GeoLite2 databases
4. Set the environment variable: `MAXMIND_LICENSE_KEY=your_license_key_here`

### 2. Manual Download

If you prefer to download manually:

1. Log into your MaxMind account
2. Download the following databases:
   - GeoLite2 City (MMDB format)
   - GeoLite2 ASN (MMDB format)
3. Extract the `.mmdb` files
4. Place them in the `data/` directory:
   - `data/GeoLite2-City.mmdb`
   - `data/GeoLite2-ASN.mmdb`

### 3. Automated Download

Use the provided script to download and update databases:

```bash
python etl/import_maxmind.py
