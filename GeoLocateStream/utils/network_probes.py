"""
Network Probe Utilities
Implements ping and traceroute functionality for IPTracer
"""

import subprocess
import sys
import platform
import time
import socket
import struct
import threading
from typing import Dict, List, Optional, Tuple
from datetime import datetime
import re
import ipaddress


class NetworkProbe:
    """Network probe utility class for ping and traceroute operations"""
    
    def __init__(self):
        self.platform = platform.system().lower()
        self.is_windows = self.platform == 'windows'
        self.is_linux = self.platform == 'linux'
        self.is_mac = self.platform == 'darwin'
    
    def ping(self, target: str, count: int = 4, timeout: int = 5) -> Dict:
        """
        Perform ping test to target
        
        Args:
            target: IP address or hostname to ping
            count: Number of ping packets to send
            timeout: Timeout in seconds
            
        Returns:
            Dictionary with ping results
        """
        try:
            # Validate target
            if not self._validate_target(target):
                return {'error': 'Invalid target address'}
            
            # Build ping command based on platform
            if self.is_windows:
                cmd = ['ping', '-n', str(count), '-w', str(timeout * 1000), target]
            else:
                cmd = ['ping', '-c', str(count), '-W', str(timeout), target]
            
            # Execute ping
            start_time = time.time()
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout * count + 10
            )
            end_time = time.time()
            
            # Parse output
            parsed_result = self._parse_ping_output(
                result.stdout, 
                result.stderr, 
                result.returncode,
                end_time - start_time
            )
            
            return parsed_result
            
        except subprocess.TimeoutExpired:
            return {
                'error': 'Ping command timed out',
                'target': target,
                'timestamp': datetime.now().isoformat()
            }
        except Exception as e:
            return {
                'error': f'Ping failed: {str(e)}',
                'target': target,
                'timestamp': datetime.now().isoformat()
            }
    
    def traceroute(self, target: str, max_hops: int = 30, timeout: int = 5) -> Dict:
        """
        Perform traceroute to target
        
        Args:
            target: IP address or hostname
            max_hops: Maximum number of hops
            timeout: Timeout per hop in seconds
            
        Returns:
            Dictionary with traceroute results
        """
        try:
            # Validate target
            if not self._validate_target(target):
                return {'error': 'Invalid target address'}
            
            # Build traceroute command based on platform
            if self.is_windows:
                cmd = ['tracert', '-h', str(max_hops), '-w', str(timeout * 1000), target]
            else:
                cmd = ['traceroute', '-m', str(max_hops), '-w', str(timeout), target]
            
            # Execute traceroute
            start_time = time.time()
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout * max_hops + 30
            )
            end_time = time.time()
            
            # Parse output
            parsed_result = self._parse_traceroute_output(
                result.stdout,
                result.stderr,
                result.returncode,
                end_time - start_time
            )
            
            return parsed_result
            
        except subprocess.TimeoutExpired:
            return {
                'error': 'Traceroute command timed out',
                'target': target,
                'timestamp': datetime.now().isoformat()
            }
        except Exception as e:
            return {
                'error': f'Traceroute failed: {str(e)}',
                'target': target,
                'timestamp': datetime.now().isoformat()
            }
    
    def _validate_target(self, target: str) -> bool:
        """Validate if target is a valid IP or hostname"""
        try:
            # Try as IP address
            ipaddress.ip_address(target)
            return True
        except ValueError:
            # Try as hostname
            try:
                socket.gethostbyname(target)
                return True
            except socket.gaierror:
                return False
    
    def _parse_ping_output(self, stdout: str, stderr: str, returncode: int, duration: float) -> Dict:
        """Parse ping command output"""
        result = {
            'target': '',
            'packets_sent': 0,
            'packets_received': 0,
            'packet_loss': 0.0,
            'min_time': None,
            'max_time': None,
            'avg_time': None,
            'duration': duration,
            'timestamp': datetime.now().isoformat(),
            'raw_output': stdout,
            'error_output': stderr,
            'success': returncode == 0
        }
        
        if not result['success']:
            result['error'] = stderr or 'Ping command failed'
            return result
        
        try:
            # Extract target from output
            if self.is_windows:
                target_match = re.search(r'Pinging (.+?) \[?([^\]]+)\]?', stdout)
                if target_match:
                    result['target'] = target_match.group(1)
                    result['resolved_ip'] = target_match.group(2)
                
                # Parse Windows ping statistics
                stats_match = re.search(
                    r'Packets: Sent = (\d+), Received = (\d+), Lost = (\d+) \((\d+)% loss\)',
                    stdout
                )
                if stats_match:
                    result['packets_sent'] = int(stats_match.group(1))
                    result['packets_received'] = int(stats_match.group(2))
                    result['packet_loss'] = float(stats_match.group(4))
                
                # Parse timing if available
                time_match = re.search(
                    r'Minimum = (\d+)ms, Maximum = (\d+)ms, Average = (\d+)ms',
                    stdout
                )
                if time_match:
                    result['min_time'] = float(time_match.group(1))
                    result['max_time'] = float(time_match.group(2))
                    result['avg_time'] = float(time_match.group(3))
            
            else:
                # Unix-like systems
                target_match = re.search(r'PING (.+?) \(([^)]+)\)', stdout)
                if target_match:
                    result['target'] = target_match.group(1)
                    result['resolved_ip'] = target_match.group(2)
                
                # Parse packet statistics
                stats_match = re.search(
                    r'(\d+) packets transmitted, (\d+) (?:packets )?received.*?(\d+(?:\.\d+)?)% packet loss',
                    stdout
                )
                if stats_match:
                    result['packets_sent'] = int(stats_match.group(1))
                    result['packets_received'] = int(stats_match.group(2))
                    result['packet_loss'] = float(stats_match.group(3))
                
                # Parse timing statistics
                time_match = re.search(
                    r'min/avg/max/\w+ = ([^/]+)/([^/]+)/([^/]+)/[^\s]+',
                    stdout
                )
                if time_match:
                    result['min_time'] = float(time_match.group(1))
                    result['avg_time'] = float(time_match.group(2))
                    result['max_time'] = float(time_match.group(3))
            
        except Exception as e:
            result['parse_error'] = str(e)
        
        return result
    
    def _parse_traceroute_output(self, stdout: str, stderr: str, returncode: int, duration: float) -> Dict:
        """Parse traceroute command output"""
        result = {
            'target': '',
            'hops': [],
            'duration': duration,
            'timestamp': datetime.now().isoformat(),
            'raw_output': stdout,
            'error_output': stderr,
            'success': returncode == 0
        }
        
        if not result['success']:
            result['error'] = stderr or 'Traceroute command failed'
            return result
        
        try:
            lines = stdout.split('\n')
            
            # Extract target
            if lines:
                if self.is_windows:
                    target_match = re.search(r'Tracing route to (.+?) \[([^\]]+)\]', lines[0])
                else:
                    target_match = re.search(r'traceroute to (.+?) \(([^)]+)\)', lines[0])
                
                if target_match:
                    result['target'] = target_match.group(1)
                    result['resolved_ip'] = target_match.group(2)
            
            # Parse hops
            for line in lines[1:]:
                if not line.strip():
                    continue
                
                hop = self._parse_hop_line(line)
                if hop:
                    result['hops'].append(hop)
            
        except Exception as e:
            result['parse_error'] = str(e)
        
        return result
    
    def _parse_hop_line(self, line: str) -> Optional[Dict]:
        """Parse a single hop line from traceroute output"""
        try:
            if self.is_windows:
                # Windows tracert format: "  3    10 ms     8 ms     9 ms  192.168.1.1"
                match = re.match(r'\s*(\d+)\s+(.+)', line.strip())
                if not match:
                    return None
                
                hop_num = int(match.group(1))
                hop_data = match.group(2).strip()
                
                # Check for timeout
                if '*' in hop_data:
                    return {
                        'hop': hop_num,
                        'ip': None,
                        'hostname': None,
                        'times': [],
                        'timeout': True
                    }
                
                # Parse times and IP
                times = re.findall(r'(\d+(?:\.\d+)?)\s*ms', hop_data)
                ip_match = re.search(r'(\d+\.\d+\.\d+\.\d+)', hop_data)
                
                return {
                    'hop': hop_num,
                    'ip': ip_match.group(1) if ip_match else None,
                    'hostname': None,
                    'times': [float(t) for t in times],
                    'timeout': False
                }
            
            else:
                # Unix traceroute format: " 3  gateway (192.168.1.1)  8.123 ms  7.456 ms  9.234 ms"
                match = re.match(r'\s*(\d+)\s+(.+)', line.strip())
                if not match:
                    return None
                
                hop_num = int(match.group(1))
                hop_data = match.group(2).strip()
                
                # Check for timeout
                if '*' in hop_data:
                    return {
                        'hop': hop_num,
                        'ip': None,
                        'hostname': None,
                        'times': [],
                        'timeout': True
                    }
                
                # Parse hostname and IP
                host_match = re.search(r'([^\s(]+)(?:\s+\(([^)]+)\))?', hop_data)
                times = re.findall(r'(\d+(?:\.\d+)?)\s*ms', hop_data)
                
                hostname = None
                ip = None
                
                if host_match:
                    first_part = host_match.group(1)
                    second_part = host_match.group(2)
                    
                    # Determine if first part is IP or hostname
                    try:
                        ipaddress.ip_address(first_part)
                        ip = first_part
                        hostname = second_part
                    except ValueError:
                        hostname = first_part
                        ip = second_part
                
                return {
                    'hop': hop_num,
                    'ip': ip,
                    'hostname': hostname,
                    'times': [float(t) for t in times],
                    'timeout': False
                }
        
        except Exception:
            return None
    
    def port_scan(self, target: str, ports: List[int], timeout: int = 3) -> Dict:
        """
        Simple port connectivity test
        
        Args:
            target: IP address or hostname
            ports: List of ports to test
            timeout: Connection timeout
            
        Returns:
            Dictionary with port scan results
        """
        try:
            # Resolve target to IP
            try:
                target_ip = socket.gethostbyname(target)
            except socket.gaierror:
                return {'error': f'Cannot resolve {target}'}
            
            results = {
                'target': target,
                'target_ip': target_ip,
                'ports': [],
                'timestamp': datetime.now().isoformat()
            }
            
            for port in ports:
                start_time = time.time()
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(timeout)
                
                try:
                    result = sock.connect_ex((target_ip, port))
                    response_time = (time.time() - start_time) * 1000
                    
                    port_result = {
                        'port': port,
                        'open': result == 0,
                        'response_time': response_time
                    }
                    
                    # Try to get service name
                    try:
                        port_result['service'] = socket.getservbyport(port)
                    except OSError:
                        port_result['service'] = 'unknown'
                    
                    results['ports'].append(port_result)
                    
                except Exception as e:
                    results['ports'].append({
                        'port': port,
                        'open': False,
                        'error': str(e),
                        'response_time': None
                    })
                finally:
                    sock.close()
            
            return results
            
        except Exception as e:
            return {
                'error': f'Port scan failed: {str(e)}',
                'target': target,
                'timestamp': datetime.now().isoformat()
            }


# Utility functions for common probe operations
def quick_ping(target: str, count: int = 4) -> bool:
    """Quick ping test returning boolean result"""
    probe = NetworkProbe()
    result = probe.ping(target, count)
    return result.get('success', False) and result.get('packet_loss', 100) < 100


def get_network_path(target: str) -> List[str]:
    """Get simplified network path to target"""
    probe = NetworkProbe()
    result = probe.traceroute(target, max_hops=15)
    
    if not result.get('success'):
        return []
    
    path = []
    for hop in result.get('hops', []):
        if hop.get('ip'):
            path.append(hop['ip'])
        elif hop.get('hostname'):
            path.append(hop['hostname'])
        else:
            path.append('*')
    
    return path


def test_common_ports(target: str) -> Dict[int, bool]:
    """Test common ports on target"""
    common_ports = [21, 22, 23, 25, 53, 80, 110, 143, 443, 993, 995]
    probe = NetworkProbe()
    result = probe.port_scan(target, common_ports, timeout=2)
    
    if 'error' in result:
        return {}
    
    return {
        port_info['port']: port_info['open'] 
        for port_info in result.get('ports', [])
    }