"""
Cache utilities for IP lookup results
Implements LRU (Least Recently Used) cache with TTL support
"""

import time
from collections import OrderedDict
from typing import Any, Optional, Dict
import threading
from datetime import datetime, timedelta


class LRUCache:
    """Thread-safe LRU Cache with optional TTL (Time To Live)"""
    
    def __init__(self, max_size: int = 100, ttl_seconds: Optional[int] = None):
        """
        Initialize LRU Cache
        
        Args:
            max_size: Maximum number of items to store
            ttl_seconds: Time to live for cached items (None for no expiry)
        """
        self.max_size = max_size
        self.ttl_seconds = ttl_seconds
        self.cache = OrderedDict()
        self._lock = threading.RLock()
        self._access_times = {}  # Track access times for TTL
        
    def get(self, key: str) -> Optional[Any]:
        """
        Get item from cache
        
        Args:
            key: Cache key
            
        Returns:
            Cached value or None if not found/expired
        """
        with self._lock:
            if key not in self.cache:
                return None
            
            # Check TTL if configured
            if self.ttl_seconds is not None:
                access_time = self._access_times.get(key)
                if access_time and time.time() - access_time > self.ttl_seconds:
                    # Item has expired
                    del self.cache[key]
                    del self._access_times[key]
                    return None
            
            # Move to end (most recently used)
            value = self.cache.pop(key)
            self.cache[key] = value
            self._access_times[key] = time.time()
            
            return value
    
    def put(self, key: str, value: Any) -> None:
        """
        Put item in cache
        
        Args:
            key: Cache key
            value: Value to cache
        """
        with self._lock:
            # Remove if already exists
            if key in self.cache:
                del self.cache[key]
            
            # Remove oldest items if at capacity
            while len(self.cache) >= self.max_size:
                oldest_key = next(iter(self.cache))
                del self.cache[oldest_key]
                if oldest_key in self._access_times:
                    del self._access_times[oldest_key]
            
            # Add new item
            self.cache[key] = value
            self._access_times[key] = time.time()
    
    def clear(self) -> None:
        """Clear all cached items"""
        with self._lock:
            self.cache.clear()
            self._access_times.clear()
    
    def size(self) -> int:
        """Get current cache size"""
        with self._lock:
            return len(self.cache)
    
    def keys(self) -> list:
        """Get list of cache keys"""
        with self._lock:
            return list(self.cache.keys())
    
    def cleanup_expired(self) -> int:
        """
        Remove expired items from cache
        
        Returns:
            Number of items removed
        """
        if self.ttl_seconds is None:
            return 0
        
        with self._lock:
            current_time = time.time()
            expired_keys = []
            
            for key, access_time in self._access_times.items():
                if current_time - access_time > self.ttl_seconds:
                    expired_keys.append(key)
            
            for key in expired_keys:
                if key in self.cache:
                    del self.cache[key]
                if key in self._access_times:
                    del self._access_times[key]
            
            return len(expired_keys)
    
    def get_stats(self) -> Dict:
        """Get cache statistics"""
        with self._lock:
            stats = {
                'size': len(self.cache),
                'max_size': self.max_size,
                'ttl_seconds': self.ttl_seconds,
                'items': list(self.cache.keys())
            }
            
            if self.ttl_seconds is not None:
                current_time = time.time()
                expired_count = 0
                
                for access_time in self._access_times.values():
                    if current_time - access_time > self.ttl_seconds:
                        expired_count += 1
                
                stats['expired_items'] = expired_count
            
            return stats


class TimedCache:
    """Simple time-based cache with automatic cleanup"""
    
    def __init__(self, default_ttl: int = 3600):  # 1 hour default
        """
        Initialize timed cache
        
        Args:
            default_ttl: Default TTL in seconds
        """
        self.default_ttl = default_ttl
        self._cache = {}
        self._expiry_times = {}
        self._lock = threading.RLock()
    
    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        """
        Set cache item with TTL
        
        Args:
            key: Cache key
            value: Value to cache
            ttl: Time to live in seconds (uses default if None)
        """
        if ttl is None:
            ttl = self.default_ttl
        
        with self._lock:
            self._cache[key] = value
            self._expiry_times[key] = time.time() + ttl
    
    def get(self, key: str) -> Optional[Any]:
        """
        Get cache item
        
        Args:
            key: Cache key
            
        Returns:
            Cached value or None if not found/expired
        """
        with self._lock:
            if key not in self._cache:
                return None
            
            # Check if expired
            if time.time() > self._expiry_times.get(key, 0):
                del self._cache[key]
                del self._expiry_times[key]
                return None
            
            return self._cache[key]
    
    def delete(self, key: str) -> bool:
        """
        Delete cache item
        
        Args:
            key: Cache key
            
        Returns:
            True if item was deleted, False if not found
        """
        with self._lock:
            if key in self._cache:
                del self._cache[key]
                if key in self._expiry_times:
                    del self._expiry_times[key]
                return True
            return False
    
    def clear(self) -> None:
        """Clear all cache items"""
        with self._lock:
            self._cache.clear()
            self._expiry_times.clear()
    
    def cleanup(self) -> int:
        """
        Remove expired items
        
        Returns:
            Number of items removed
        """
        with self._lock:
            current_time = time.time()
            expired_keys = [
                key for key, expiry in self._expiry_times.items()
                if current_time > expiry
            ]
            
            for key in expired_keys:
                if key in self._cache:
                    del self._cache[key]
                if key in self._expiry_times:
                    del self._expiry_times[key]
            
            return len(expired_keys)
    
    def size(self) -> int:
        """Get current cache size"""
        with self._lock:
            return len(self._cache)


class CacheManager:
    """Manages multiple caches with different configurations"""
    
    def __init__(self):
        self.caches = {}
        self._lock = threading.RLock()
    
    def create_lru_cache(self, name: str, max_size: int = 100, 
                        ttl_seconds: Optional[int] = None) -> LRUCache:
        """Create and register an LRU cache"""
        with self._lock:
            cache = LRUCache(max_size=max_size, ttl_seconds=ttl_seconds)
            self.caches[name] = cache
            return cache
    
    def create_timed_cache(self, name: str, default_ttl: int = 3600) -> TimedCache:
        """Create and register a timed cache"""
        with self._lock:
            cache = TimedCache(default_ttl=default_ttl)
            self.caches[name] = cache
            return cache
    
    def get_cache(self, name: str) -> Optional[Any]:
        """Get cache by name"""
        with self._lock:
            return self.caches.get(name)
    
    def clear_all(self) -> None:
        """Clear all registered caches"""
        with self._lock:
            for cache in self.caches.values():
                cache.clear()
    
    def cleanup_all(self) -> Dict[str, int]:
        """Cleanup all caches and return statistics"""
        cleanup_stats = {}
        
        with self._lock:
            for name, cache in self.caches.items():
                if hasattr(cache, 'cleanup_expired'):
                    cleanup_stats[name] = cache.cleanup_expired()
                elif hasattr(cache, 'cleanup'):
                    cleanup_stats[name] = cache.cleanup()
                else:
                    cleanup_stats[name] = 0
        
        return cleanup_stats
    
    def get_all_stats(self) -> Dict[str, Dict]:
        """Get statistics for all caches"""
        all_stats = {}
        
        with self._lock:
            for name, cache in self.caches.items():
                if hasattr(cache, 'get_stats'):
                    all_stats[name] = cache.get_stats()
                else:
                    # Basic stats for caches without get_stats method
                    all_stats[name] = {
                        'size': cache.size() if hasattr(cache, 'size') else 'unknown',
                        'type': type(cache).__name__
                    }
        
        return all_stats


# Global cache manager instance
cache_manager = CacheManager()

# Pre-configured caches for common use cases
ip_lookup_cache = cache_manager.create_lru_cache('ip_lookup', max_size=200, ttl_seconds=3600)
domain_cache = cache_manager.create_timed_cache('domain_resolution', default_ttl=1800)
session_cache = cache_manager.create_lru_cache('session_data', max_size=50, ttl_seconds=7200)


def get_or_set_cache(cache: LRUCache, key: str, value_func, *args, **kwargs):
    """
    Helper function to get from cache or set if not found
    
    Args:
        cache: Cache instance
        key: Cache key
        value_func: Function to call if cache miss
        *args, **kwargs: Arguments for value_func
        
    Returns:
        Cached or computed value
    """
    cached_value = cache.get(key)
    if cached_value is not None:
        return cached_value
    
    computed_value = value_func(*args, **kwargs)
    cache.put(key, computed_value)
    return computed_value


# Decorator for caching function results
def cached(cache: LRUCache, key_func=None, ttl=None):
    """
    Decorator to cache function results
    
    Args:
        cache: Cache instance to use
        key_func: Function to generate cache key (default uses function name and args)
        ttl: Time to live override
    """
    def decorator(func):
        def wrapper(*args, **kwargs):
            # Generate cache key
            if key_func:
                cache_key = key_func(*args, **kwargs)
            else:
                cache_key = f"{func.__name__}:{hash((args, tuple(sorted(kwargs.items()))))}"
            
            # Try to get from cache
            cached_result = cache.get(cache_key)
            if cached_result is not None:
                return cached_result
            
            # Compute and cache result
            result = func(*args, **kwargs)
            cache.put(cache_key, result)
            return result
        
        return wrapper
    return decorator
