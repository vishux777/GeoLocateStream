#!/usr/bin/env python3
"""
MaxMind GeoLite2 Database Importer
Downloads and installs GeoLite2 databases for IPTracer

Usage:
    python import_maxmind.py [--force] [--data-dir DATA_DIR]

Environment Variables:
    MAXMIND_LICENSE_KEY: Your MaxMind license key (required)
    DATA_DIR: Custom data directory (optional)
"""

import os
import sys
import argparse
import requests
import gzip
import tarfile
import tempfile
import hashlib
import json
import logging
from pathlib import Path
from typing import Dict, Optional, Tuple
from datetime import datetime, timezone
import geoip2.database
import geoip2.errors


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/etl.log', mode='a'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


class MaxMindDownloader:
    """Downloads and manages MaxMind GeoLite2 databases"""
    
    # MaxMind download URLs
    DOWNLOAD_URLS = {
        'city': 'https://download.maxmind.com/app/geoip_download?edition_id=GeoLite2-City&license_key={license_key}&suffix=tar.gz',
        'asn': 'https://download.maxmind.com/app/geoip_download?edition_id=GeoLite2-ASN&license_key={license_key}&suffix=tar.gz'
    }
    
    # Expected filenames
    DATABASE_FILES = {
        'city': 'GeoLite2-City.mmdb',
        'asn': 'GeoLite2-ASN.mmdb'
    }
    
    def __init__(self, license_key: str, data_dir: str = 'data'):
        """
        Initialize downloader
        
        Args:
            license_key: MaxMind license key
            data_dir: Directory to store databases
        """
        self.license_key = license_key
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(exist_ok=True)
        
        # Create logs directory
        logs_dir = Path('logs')
        logs_dir.mkdir(exist_ok=True)
    
    def check_existing_databases(self) -> Dict[str, Dict]:
        """Check status of existing database files"""
        status = {}
        
        for db_type, filename in self.DATABASE_FILES.items():
            db_path = self.data_dir / filename
            
            if db_path.exists():
                try:
                    # Get file info
                    stat = db_path.stat()
                    
                    # Try to read database metadata
                    with geoip2.database.Reader(str(db_path)) as reader:
                        metadata = reader.metadata()
                        
                        status[db_type] = {
                            'exists': True,
                            'path': str(db_path),
                            'size': stat.st_size,
                            'modified': datetime.fromtimestamp(stat.st_mtime).isoformat(),
                            'build_date': metadata.build_date.isoformat(),
                            'description': metadata.description,
                            'is_valid': True
                        }
                
                except Exception as e:
                    status[db_type] = {
                        'exists': True,
                        'path': str(db_path),
                        'size': stat.st_size,
                        'modified': datetime.fromtimestamp(stat.st_mtime).isoformat(),
                        'error': str(e),
                        'is_valid': False
                    }
            else:
                status[db_type] = {
                    'exists': False,
                    'path': str(db_path)
                }
        
        return status
    
    def download_database(self, db_type: str) -> Tuple[bool, Optional[str]]:
        """
        Download a specific database
        
        Args:
            db_type: Database type ('city' or 'asn')
            
        Returns:
            Tuple of (success, error_message)
        """
        if db_type not in self.DOWNLOAD_URLS:
            return False, f"Unknown database type: {db_type}"
        
        url = self.DOWNLOAD_URLS[db_type].format(license_key=self.license_key)
        filename = self.DATABASE_FILES[db_type]
        
        logger.info(f"Downloading {db_type} database...")
        
        try:
            # Download with progress
            response = requests.get(url, stream=True, timeout=300)
            response.raise_for_status()
            
            total_size = int(response.headers.get('content-length', 0))
            
            with tempfile.NamedTemporaryFile(delete=False, suffix='.tar.gz') as temp_file:
                downloaded = 0
                
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        temp_file.write(chunk)
                        downloaded += len(chunk)
                        
                        if total_size > 0:
                            percent = (downloaded / total_size) * 100
                            logger.info(f"Download progress: {percent:.1f}%")
                
                temp_path = temp_file.name
            
            # Extract the database file
            success = self._extract_database(temp_path, db_type, filename)
            
            # Clean up temporary file
            os.unlink(temp_path)
            
            if success:
                logger.info(f"Successfully downloaded and installed {filename}")
                return True, None
            else:
                return False, f"Failed to extract {filename} from archive"
                
        except requests.exceptions.RequestException as e:
            logger.error(f"Download failed: {e}")
            return False, f"Download failed: {e}"
        except Exception as e:
            logger.error(f"Unexpected error: {e}")
            return False, f"Unexpected error: {e}"
    
    def _extract_database(self, tar_path: str, db_type: str, target_filename: str) -> bool:
        """Extract database file from tar archive"""
        try:
            with tarfile.open(tar_path, 'r:gz') as tar:
                # Find the .mmdb file in the archive
                mmdb_file = None
                for member in tar.getmembers():
                    if member.name.endswith('.mmdb'):
                        mmdb_file = member
                        break
                
                if not mmdb_file:
                    logger.error(f"No .mmdb file found in {tar_path}")
                    return False
                
                # Extract to data directory
                target_path = self.data_dir / target_filename
                
                with tar.extractfile(mmdb_file) as source:
                    with open(target_path, 'wb') as target:
                        target.write(source.read())
                
                logger.info(f"Extracted {mmdb_file.name} to {target_path}")
                return True
                
        except Exception as e:
            logger.error(f"Extraction failed: {e}")
            return False
    
    def validate_database(self, db_type: str) -> Tuple[bool, Dict]:
        """
        Validate a database file
        
        Args:
            db_type: Database type to validate
            
        Returns:
            Tuple of (is_valid, info_dict)
        """
        filename = self.DATABASE_FILES[db_type]
        db_path = self.data_dir / filename
        
        if not db_path.exists():
            return False, {'error': 'Database file not found'}
        
        try:
            with geoip2.database.Reader(str(db_path)) as reader:
                metadata = reader.metadata()
                
                info = {
                    'filename': filename,
                    'path': str(db_path),
                    'build_date': metadata.build_date.isoformat(),
                    'description': metadata.description,
                    'database_type': metadata.database_type,
                    'languages': list(metadata.languages),
                    'record_size': metadata.record_size,
                    'node_count': metadata.node_count
                }
                
                # Test with a known IP
                try:
                    if db_type == 'city':
                        test_result = reader.city('8.8.8.8')
                        info['test_lookup'] = {
                            'ip': '8.8.8.8',
                            'country': test_result.country.name,
                            'city': test_result.city.name
                        }
                    elif db_type == 'asn':
                        test_result = reader.asn('8.8.8.8')
                        info['test_lookup'] = {
                            'ip': '8.8.8.8',
                            'asn': test_result.autonomous_system_number,
                            'org': test_result.autonomous_system_organization
                        }
                except geoip2.errors.AddressNotFoundError:
                    info['test_lookup'] = {'error': 'Test IP not found'}
                
                return True, info
                
        except Exception as e:
            return False, {'error': str(e)}
    
    def download_all(self, force: bool = False) -> Dict[str, Tuple[bool, Optional[str]]]:
        """
        Download all databases
        
        Args:
            force: Force download even if files exist
            
        Returns:
            Dictionary with results for each database type
        """
        results = {}
        
        # Check existing databases first
        existing = self.check_existing_databases()
        
        for db_type in self.DATABASE_FILES:
            should_download = force or not existing[db_type]['exists'] or not existing[db_type].get('is_valid', False)
            
            if should_download:
                results[db_type] = self.download_database(db_type)
            else:
                logger.info(f"{db_type} database already exists and is valid")
                results[db_type] = (True, "Already exists")
        
        return results
    
    def get_database_info(self) -> Dict:
        """Get comprehensive information about all databases"""
        info = {
            'data_directory': str(self.data_dir),
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'databases': {}
        }
        
        for db_type in self.DATABASE_FILES:
            is_valid, db_info = self.validate_database(db_type)
            info['databases'][db_type] = {
                'valid': is_valid,
                **db_info
            }
        
        return info
    
    def save_database_info(self) -> None:
        """Save database information to JSON file"""
        info = self.get_database_info()
        info_path = self.data_dir / 'database_info.json'
        
        with open(info_path, 'w') as f:
            json.dump(info, f, indent=2)
        
        logger.info(f"Database information saved to {info_path}")


def main():
    """Main function"""
    parser = argparse.ArgumentParser(description='Download MaxMind GeoLite2 databases')
    parser.add_argument('--force', action='store_true', 
                       help='Force download even if files exist')
    parser.add_argument('--data-dir', default='data', 
                       help='Data directory path (default: data)')
    parser.add_argument('--info-only', action='store_true',
                       help='Show database info only, do not download')
    parser.add_argument('--validate-only', action='store_true',
                       help='Validate existing databases only')
    
    args = parser.parse_args()
    
    # Get license key from environment
    license_key = os.getenv('MAXMIND_LICENSE_KEY')
    if not license_key and not args.info_only and not args.validate_only:
        logger.error("MAXMIND_LICENSE_KEY environment variable not set")
        logger.error("Get your license key from: https://www.maxmind.com/en/accounts/current/license-key")
        sys.exit(1)
    
    # Initialize downloader
    downloader = MaxMindDownloader(license_key or 'dummy', args.data_dir)
    
    # Handle info-only mode
    if args.info_only or args.validate_only:
        info = downloader.get_database_info()
        print(json.dumps(info, indent=2))
        return
    
    # Check existing databases
    logger.info("Checking existing databases...")
    existing = downloader.check_existing_databases()
    
    for db_type, status in existing.items():
        if status['exists']:
            if status.get('is_valid', False):
                logger.info(f"✓ {db_type}: Valid database found")
            else:
                logger.warning(f"⚠ {db_type}: Invalid database found - {status.get('error', 'Unknown error')}")
        else:
            logger.info(f"✗ {db_type}: Database not found")
    
    # Download databases
    logger.info("Starting database download...")
    results = downloader.download_all(force=args.force)
    
    # Report results
    success_count = 0
    for db_type, (success, error) in results.items():
        if success:
            logger.info(f"✓ {db_type}: {error or 'Downloaded successfully'}")
            success_count += 1
        else:
            logger.error(f"✗ {db_type}: {error}")
    
    # Validate downloaded databases
    logger.info("Validating databases...")
    for db_type in downloader.DATABASE_FILES:
        is_valid, info = downloader.validate_database(db_type)
        if is_valid:
            logger.info(f"✓ {db_type}: Validation successful")
            logger.info(f"  Build date: {info['build_date']}")
            logger.info(f"  Description: {info['description']}")
        else:
            logger.error(f"✗ {db_type}: Validation failed - {info.get('error')}")
    
    # Save database information
    downloader.save_database_info()
    
    # Final summary
    total_databases = len(downloader.DATABASE_FILES)
    logger.info(f"\nSummary: {success_count}/{total_databases} databases processed successfully")
    
    if success_count < total_databases:
        sys.exit(1)
    else:
        logger.info("All databases are ready for use!")


if __name__ == '__main__':
    main()
