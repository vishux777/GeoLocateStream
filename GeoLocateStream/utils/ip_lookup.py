"""
IP Lookup Utilities
Handles IP geolocation using local MaxMind databases
"""

import geoip2.database
import geoip2.errors
import ipaddress
import os
import time
import pytricia
from pathlib import Path
from typing import Dict, Optional, Union, List, Tuple
import json
import socket
import struct


class IPLookup:
    """Main IP lookup class using MaxMind GeoLite2 databases"""
    
    def __init__(self, data_dir: str = "data"):
        self.data_dir = Path(data_dir)
        self.city_db_path = self.data_dir / "GeoLite2-City.mmdb"
        self.asn_db_path = self.data_dir / "GeoLite2-ASN.mmdb"
        
        # Initialize databases
        self.city_reader = None
        self.asn_reader = None
        
        # Initialize prefix tree for custom lookups
        self.ipv4_tree = None
        self.ipv6_tree = None
        
        self._init_databases()
        self._init_prefix_trees()
    
    def _init_databases(self):
        """Initialize MaxMind database readers"""
        try:
            if self.city_db_path.exists():
                self.city_reader = geoip2.database.Reader(str(self.city_db_path))
            else:
                print(f"Warning: City database not found at {self.city_db_path}")
                
            if self.asn_db_path.exists():
                self.asn_reader = geoip2.database.Reader(str(self.asn_db_path))
            else:
                print(f"Warning: ASN database not found at {self.asn_db_path}")
                
        except Exception as e:
            print(f"Error initializing databases: {e}")
    
    def _init_prefix_trees(self):
        """Initialize pytricia prefix trees for custom prefix lookups"""
        try:
            self.ipv4_tree = pytricia.PyTricia(32)
            self.ipv6_tree = pytricia.PyTricia(128)
            
            # Load custom prefixes if available
            self._load_custom_prefixes()
            
        except ImportError:
            print("Warning: pytricia not available, prefix matching disabled")
            self.ipv4_tree = None
            self.ipv6_tree = None
        except Exception as e:
            print(f"Error initializing prefix trees: {e}")
    
    def _load_custom_prefixes(self):
        """Load custom prefix data for enhanced lookups"""
        custom_prefixes_file = self.data_dir / "custom_prefixes.json"
        
        if not custom_prefixes_file.exists():
            return
        
        try:
            with open(custom_prefixes_file, 'r') as f:
                prefixes_data = json.load(f)
            
            for prefix_info in prefixes_data:
                prefix = prefix_info.get('prefix')
                if not prefix:
                    continue
                
                try:
                    network = ipaddress.ip_network(prefix, strict=False)
                    tree = self.ipv4_tree if network.version == 4 else self.ipv6_tree
                    
                    if tree:
                        tree[prefix] = prefix_info
                        
                except ValueError:
                    continue
                    
        except Exception as e:
            print(f"Error loading custom prefixes: {e}")
    
    def lookup_ip(self, ip_address: str) -> Dict:
        """
        Perform comprehensive IP lookup
        
        Args:
            ip_address: IP address to lookup
            
        Returns:
            Dictionary with lookup results
        """
        start_time = time.time()
        
        try:
            # Validate IP address
            ip_obj = ipaddress.ip_address(ip_address)
            
            result = {
                'ip': ip_address,
                'version': ip_obj.version,
                'is_private': ip_obj.is_private,
                'is_loopback': ip_obj.is_loopback,
                'is_multicast': ip_obj.is_multicast,
                'is_reserved': ip_obj.is_reserved,
                'lookup_time': 0,
                'sources': []
            }
            
            # Check for special addresses
            if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_reserved:
                result['warning'] = 'Special use address - geolocation may not be available'
            
            # Perform MaxMind City lookup
            city_data = self._lookup_city(ip_address)
            if city_data:
                result.update(city_data)
                result['sources'].append('maxmind_city')
            
            # Perform MaxMind ASN lookup
            asn_data = self._lookup_asn(ip_address)
            if asn_data:
                result.update(asn_data)
                result['sources'].append('maxmind_asn')
            
            # Perform prefix tree lookup for additional data
            prefix_data = self._lookup_prefix(ip_address)
            if prefix_data:
                result.update(prefix_data)
                result['sources'].append('prefix_tree')
            
            # Calculate confidence score
            result['confidence'] = self._calculate_confidence(result)
            
            result['lookup_time'] = time.time() - start_time
            
            return result
            
        except ValueError as e:
            return {
                'error': f'Invalid IP address: {e}',
                'lookup_time': time.time() - start_time
            }
        except Exception as e:
            return {
                'error': f'Lookup failed: {e}',
                'lookup_time': time.time() - start_time
            }
    
    def _lookup_city(self, ip_address: str) -> Optional[Dict]:
        """Lookup using MaxMind City database"""
        if not self.city_reader:
            return None
        
        try:
            response = self.city_reader.city(ip_address)
            
            return {
                'city': response.city.name,
                'region': response.subdivisions.most_specific.name,
                'region_code': response.subdivisions.most_specific.iso_code,
                'country': response.country.name,
                'country_code': response.country.iso_code,
                'continent': response.continent.name,
                'continent_code': response.continent.code,
                'latitude': float(response.location.latitude) if response.location.latitude else None,
                'longitude': float(response.location.longitude) if response.location.longitude else None,
                'accuracy_radius': response.location.accuracy_radius,
                'timezone': response.location.time_zone,
                'postal_code': response.postal.code,
                'metro_code': response.location.metro_code,
            }
            
        except geoip2.errors.AddressNotFoundError:
            return None
        except Exception as e:
            print(f"City lookup error: {e}")
            return None
    
    def _lookup_asn(self, ip_address: str) -> Optional[Dict]:
        """Lookup using MaxMind ASN database"""
        if not self.asn_reader:
            return None
        
        try:
            response = self.asn_reader.asn(ip_address)
            
            return {
                'asn': response.autonomous_system_number,
                'org': response.autonomous_system_organization,
                'isp': response.autonomous_system_organization,  # Often the same
                'network': str(response.network) if hasattr(response, 'network') else None
            }
            
        except geoip2.errors.AddressNotFoundError:
            return None
        except Exception as e:
            print(f"ASN lookup error: {e}")
            return None
    
    def _lookup_prefix(self, ip_address: str) -> Optional[Dict]:
        """Lookup using prefix tree for additional data"""
        if not self.ipv4_tree and not self.ipv6_tree:
            return None
        
        try:
            ip_obj = ipaddress.ip_address(ip_address)
            tree = self.ipv4_tree if ip_obj.version == 4 else self.ipv6_tree
            
            if not tree:
                return None
            
            # Find most specific prefix
            prefix_data = None
            try:
                if ip_address in tree:
                    prefix_data = tree[ip_address]
            except KeyError:
                pass
            
            if prefix_data:
                return {
                    'prefix': prefix_data.get('prefix'),
                    'prefix_description': prefix_data.get('description'),
                    'rir': prefix_data.get('rir'),
                    'allocation_date': prefix_data.get('date'),
                    'route_origin': prefix_data.get('origin_asn')
                }
            
            return None
            
        except Exception as e:
            print(f"Prefix lookup error: {e}")
            return None
    
    def _calculate_confidence(self, result: Dict) -> int:
        """Calculate confidence score based on available data"""
        score = 0
        
        # Base score for having IP
        score += 20
        
        # Geographic data
        if result.get('latitude') and result.get('longitude'):
            score += 30
        
        if result.get('city'):
            score += 15
        
        if result.get('country'):
            score += 10
        
        # Network data
        if result.get('asn'):
            score += 15
        
        if result.get('org'):
            score += 10
        
        # Accuracy considerations
        accuracy_radius = result.get('accuracy_radius')
        if accuracy_radius:
            if accuracy_radius < 50:
                score += 5
            elif accuracy_radius > 1000:
                score -= 10
        
        # Private/special addresses have lower confidence
        if result.get('is_private') or result.get('is_reserved'):
            score -= 30
        
        return max(0, min(100, score))
    
    def batch_lookup(self, ip_addresses: List[str]) -> Dict[str, Dict]:
        """Perform batch lookup of multiple IP addresses"""
        results = {}
        
        for ip in ip_addresses:
            results[ip] = self.lookup_ip(ip)
        
        return results
    
    def get_database_info(self) -> Dict:
        """Get information about loaded databases"""
        info = {
            'city_db_available': self.city_reader is not None,
            'asn_db_available': self.asn_reader is not None,
            'prefix_trees_available': self.ipv4_tree is not None,
            'data_directory': str(self.data_dir)
        }
        
        if self.city_reader:
            try:
                metadata = self.city_reader.metadata()
                info['city_db_build_date'] = metadata.build_date.isoformat()
                info['city_db_description'] = metadata.description
            except:
                pass
        
        if self.asn_reader:
            try:
                metadata = self.asn_reader.metadata()
                info['asn_db_build_date'] = metadata.build_date.isoformat()
                info['asn_db_description'] = metadata.description
            except:
                pass
        
        return info
    
    def close(self):
        """Close database connections"""
        if self.city_reader:
            self.city_reader.close()
        
        if self.asn_reader:
            self.asn_reader.close()
    
    def __del__(self):
        """Cleanup on deletion"""
        self.close()


# Utility functions for IP validation and processing
def is_valid_ip(ip_str: str) -> Tuple[bool, int]:
    """
    Check if string is a valid IP address
    
    Returns:
        Tuple of (is_valid, version)
    """
    try:
        ip_obj = ipaddress.ip_address(ip_str)
        return True, ip_obj.version
    except ValueError:
        return False, 0


def resolve_domain_to_ip(domain: str) -> Optional[str]:
    """
    Resolve domain name to IP address
    
    Args:
        domain: Domain name to resolve
        
    Returns:
        IP address string or None if resolution fails
    """
    try:
        # Get address info for domain
        result = socket.getaddrinfo(domain, None, family=socket.AF_UNSPEC)
        
        if result:
            # Return the first IP address found
            return result[0][4][0]
        
        return None
        
    except (socket.gaierror, OSError):
        return None


def ip_to_int(ip_str: str) -> Optional[int]:
    """Convert IP address string to integer representation"""
    try:
        ip_obj = ipaddress.ip_address(ip_str)
        return int(ip_obj)
    except ValueError:
        return None


def int_to_ip(ip_int: int, version: int = 4) -> Optional[str]:
    """Convert integer to IP address string"""
    try:
        if version == 4:
            return str(ipaddress.IPv4Address(ip_int))
        elif version == 6:
            return str(ipaddress.IPv6Address(ip_int))
        else:
            return None
    except (ValueError, ipaddress.AddressValueError):
        return None


def get_network_info(ip_str: str, prefix_length: int) -> Dict:
    """Get network information for IP address and prefix"""
    try:
        network = ipaddress.ip_network(f"{ip_str}/{prefix_length}", strict=False)
        
        return {
            'network': str(network),
            'network_address': str(network.network_address),
            'broadcast_address': str(network.broadcast_address) if network.version == 4 else None,
            'prefix_length': network.prefixlen,
            'num_addresses': network.num_addresses,
            'is_private': network.is_private,
            'is_multicast': network.is_multicast,
            'is_reserved': network.is_reserved
        }
        
    except ValueError as e:
        return {'error': str(e)}
