"""Memory and state management system for the Pantheon framework."""

import json
import logging
from abc import ABC, abstractmethod
from collections import defaultdict
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Set, Union
from weakref import WeakSet
import threading


@dataclass
class MemoryEntry:
    """A single memory entry with metadata."""
    key: str
    value: Any
    created_at: datetime
    accessed_at: datetime
    access_count: int = 0
    ttl: Optional[float] = None  # Time to live in seconds
    tags: Set[str] = None
    metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.tags is None:
            self.tags = set()
        if self.metadata is None:
            self.metadata = {}
            
    def is_expired(self) -> bool:
        """Check if this memory entry has expired."""
        if self.ttl is None:
            return False
        return (datetime.now() - self.created_at).total_seconds() > self.ttl
        
    def touch(self) -> None:
        """Update access time and count."""
        self.accessed_at = datetime.now()
        self.access_count += 1
        
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "key": self.key,
            "value": self.value,
            "created_at": self.created_at.isoformat(),
            "accessed_at": self.accessed_at.isoformat(),
            "access_count": self.access_count,
            "ttl": self.ttl,
            "tags": list(self.tags),
            "metadata": self.metadata,
        }


class MemoryStore(ABC):
    """Abstract base class for memory storage backends."""
    
    @abstractmethod
    def get(self, key: str) -> Optional[MemoryEntry]:
        """Retrieve a memory entry by key."""
        pass
        
    @abstractmethod
    def set(self, entry: MemoryEntry) -> None:
        """Store a memory entry."""
        pass
        
    @abstractmethod
    def delete(self, key: str) -> bool:
        """Delete a memory entry."""
        pass
        
    @abstractmethod
    def exists(self, key: str) -> bool:
        """Check if a key exists."""
        pass
        
    @abstractmethod
    def keys(self, pattern: Optional[str] = None) -> List[str]:
        """Get all keys, optionally matching a pattern."""
        pass
        
    @abstractmethod
    def clear(self) -> None:
        """Clear all entries."""
        pass
        
    @abstractmethod
    def size(self) -> int:
        """Get the number of entries."""
        pass


class InMemoryStore(MemoryStore):
    """In-memory storage backend with LRU eviction."""
    
    def __init__(self, max_size: int = 10000):
        self.max_size = max_size
        self._data: Dict[str, MemoryEntry] = {}
        self._access_order: List[str] = []
        self._lock = threading.RLock()
        
    def get(self, key: str) -> Optional[MemoryEntry]:
        """Retrieve a memory entry by key."""
        with self._lock:
            entry = self._data.get(key)
            if entry:
                if entry.is_expired():
                    del self._data[key]
                    self._access_order.remove(key)
                    return None
                    
                entry.touch()
                # Move to end for LRU
                if key in self._access_order:
                    self._access_order.remove(key)
                self._access_order.append(key)
                
            return entry
            
    def set(self, entry: MemoryEntry) -> None:
        """Store a memory entry."""
        with self._lock:
            # Remove old entry if exists
            if entry.key in self._data:
                self._access_order.remove(entry.key)
                
            self._data[entry.key] = entry
            self._access_order.append(entry.key)
            
            # Evict if necessary
            while len(self._data) > self.max_size:
                oldest_key = self._access_order.pop(0)
                del self._data[oldest_key]
                
    def delete(self, key: str) -> bool:
        """Delete a memory entry."""
        with self._lock:
            if key in self._data:
                del self._data[key]
                self._access_order.remove(key)
                return True
            return False
            
    def exists(self, key: str) -> bool:
        """Check if a key exists."""
        with self._lock:
            entry = self._data.get(key)
            if entry and entry.is_expired():
                del self._data[key]
                self._access_order.remove(key)
                return False
            return entry is not None
            
    def keys(self, pattern: Optional[str] = None) -> List[str]:
        """Get all keys, optionally matching a pattern."""
        with self._lock:
            # Clean up expired entries first
            expired_keys = [k for k, v in self._data.items() if v.is_expired()]
            for key in expired_keys:
                del self._data[key]
                self._access_order.remove(key)
                
            keys = list(self._data.keys())
            if pattern:
                import fnmatch
                keys = [k for k in keys if fnmatch.fnmatch(k, pattern)]
            return keys
            
    def clear(self) -> None:
        """Clear all entries."""
        with self._lock:
            self._data.clear()
            self._access_order.clear()
            
    def size(self) -> int:
        """Get the number of entries."""
        with self._lock:
            return len(self._data)


class Memory:
    """
    Main memory management system for agents.
    
    Provides hierarchical memory with working memory, episodic memory,
    and semantic memory layers.
    """
    
    def __init__(
        self,
        store: Optional[MemoryStore] = None,
        namespace: str = "default",
        working_memory_ttl: float = 3600.0,  # 1 hour
        max_working_memory: int = 1000,
    ):
        self.store = store or InMemoryStore()
        self.namespace = namespace
        self.working_memory_ttl = working_memory_ttl
        self.max_working_memory = max_working_memory
        self.logger = logging.getLogger(f"pantheon.memory.{namespace}")
        
        # Memory layers
        self._working_memory_keys: Set[str] = set()
        self._episodic_memory_keys: Set[str] = set()
        self._semantic_memory_keys: Set[str] = set()
        
        # Index for fast retrieval
        self._tags_index: Dict[str, Set[str]] = defaultdict(set)
        self._lock = threading.RLock()
        
    def _make_key(self, key: str, layer: str = "working") -> str:
        """Create a namespaced key."""
        return f"{self.namespace}:{layer}:{key}"
        
    def store_working(
        self, 
        key: str, 
        value: Any, 
        ttl: Optional[float] = None,
        tags: Optional[Set[str]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Store data in working memory (temporary, task-specific)."""
        full_key = self._make_key(key, "working")
        ttl = ttl or self.working_memory_ttl
        
        entry = MemoryEntry(
            key=full_key,
            value=value,
            created_at=datetime.now(),
            accessed_at=datetime.now(),
            ttl=ttl,
            tags=tags or set(),
            metadata=metadata or {}
        )
        
        with self._lock:
            self.store.set(entry)
            self._working_memory_keys.add(full_key)
            
            # Update tag index
            for tag in entry.tags:
                self._tags_index[tag].add(full_key)
                
            # Evict old working memory if needed
            self._evict_working_memory()
            
        self.logger.debug(f"Stored working memory: {key}")
        
    def store_episodic(
        self, 
        key: str, 
        value: Any,
        tags: Optional[Set[str]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Store data in episodic memory (experiences, events)."""
        full_key = self._make_key(key, "episodic")
        
        entry = MemoryEntry(
            key=full_key,
            value=value,
            created_at=datetime.now(),
            accessed_at=datetime.now(),
            tags=tags or set(),
            metadata=metadata or {}
        )
        
        with self._lock:
            self.store.set(entry)
            self._episodic_memory_keys.add(full_key)
            
            # Update tag index
            for tag in entry.tags:
                self._tags_index[tag].add(full_key)
                
        self.logger.debug(f"Stored episodic memory: {key}")
        
    def store_semantic(
        self, 
        key: str, 
        value: Any,
        tags: Optional[Set[str]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Store data in semantic memory (facts, knowledge)."""
        full_key = self._make_key(key, "semantic")
        
        entry = MemoryEntry(
            key=full_key,
            value=value,
            created_at=datetime.now(),
            accessed_at=datetime.now(),
            tags=tags or set(),
            metadata=metadata or {}
        )
        
        with self._lock:
            self.store.set(entry)
            self._semantic_memory_keys.add(full_key)
            
            # Update tag index
            for tag in entry.tags:
                self._tags_index[tag].add(full_key)
                
        self.logger.debug(f"Stored semantic memory: {key}")
        
    def get(self, key: str, layer: Optional[str] = None) -> Any:
        """Retrieve data from memory."""
        if layer:
            full_key = self._make_key(key, layer)
            entry = self.store.get(full_key)
            return entry.value if entry else None
        else:
            # Search all layers in order: working, episodic, semantic
            for layer_name in ["working", "episodic", "semantic"]:
                full_key = self._make_key(key, layer_name)
                entry = self.store.get(full_key)
                if entry:
                    return entry.value
            return None
            
    def get_by_tags(self, tags: Set[str], layer: Optional[str] = None) -> Dict[str, Any]:
        """Retrieve all entries that have any of the specified tags."""
        with self._lock:
            matching_keys = set()
            for tag in tags:
                matching_keys.update(self._tags_index.get(tag, set()))
                
            # Filter by layer if specified
            if layer:
                layer_prefix = f"{self.namespace}:{layer}:"
                matching_keys = {k for k in matching_keys if k.startswith(layer_prefix)}
                
            results = {}
            for full_key in matching_keys:
                entry = self.store.get(full_key)
                if entry:
                    # Extract original key
                    original_key = full_key.split(":", 2)[2]
                    results[original_key] = entry.value
                    
            return results
            
    def search(self, query: str, layer: Optional[str] = None) -> Dict[str, Any]:
        """Search memory entries by key pattern."""
        pattern = f"{self.namespace}:{layer if layer else '*'}:*{query}*"
        matching_keys = self.store.keys(pattern)
        
        results = {}
        for full_key in matching_keys:
            entry = self.store.get(full_key)
            if entry:
                # Extract original key
                original_key = full_key.split(":", 2)[2]
                results[original_key] = entry.value
                
        return results
        
    def delete(self, key: str, layer: Optional[str] = None) -> bool:
        """Delete data from memory."""
        if layer:
            full_key = self._make_key(key, layer)
            return self._delete_key(full_key)
        else:
            # Delete from all layers
            deleted = False
            for layer_name in ["working", "episodic", "semantic"]:
                full_key = self._make_key(key, layer_name)
                if self._delete_key(full_key):
                    deleted = True
            return deleted
            
    def _delete_key(self, full_key: str) -> bool:
        """Delete a specific key and update indices."""
        with self._lock:
            entry = self.store.get(full_key)
            if entry:
                # Remove from tag index
                for tag in entry.tags:
                    self._tags_index[tag].discard(full_key)
                    
                # Remove from layer sets
                self._working_memory_keys.discard(full_key)
                self._episodic_memory_keys.discard(full_key)
                self._semantic_memory_keys.discard(full_key)
                
                return self.store.delete(full_key)
            return False
            
    def _evict_working_memory(self) -> None:
        """Evict old working memory entries."""
        if len(self._working_memory_keys) <= self.max_working_memory:
            return
            
        # Get entries with access time
        entries_with_access = []
        for key in list(self._working_memory_keys):
            entry = self.store.get(key)
            if entry:
                entries_with_access.append((entry.accessed_at, key))
                
        # Sort by access time and remove oldest
        entries_with_access.sort()
        to_remove = len(entries_with_access) - self.max_working_memory
        
        for _, key in entries_with_access[:to_remove]:
            self._delete_key(key)
            
    def clear_working_memory(self) -> None:
        """Clear all working memory."""
        with self._lock:
            for key in list(self._working_memory_keys):
                self._delete_key(key)
                
        self.logger.info("Cleared working memory")
        
    def get_stats(self) -> Dict[str, Any]:
        """Get memory statistics."""
        with self._lock:
            return {
                "namespace": self.namespace,
                "total_entries": self.store.size(),
                "working_memory": len(self._working_memory_keys),
                "episodic_memory": len(self._episodic_memory_keys),
                "semantic_memory": len(self._semantic_memory_keys),
                "total_tags": len(self._tags_index),
                "timestamp": datetime.now().isoformat(),
            }
            
    def export_memory(self, layer: Optional[str] = None) -> Dict[str, Any]:
        """Export memory contents for serialization."""
        if layer:
            keys = getattr(self, f"_{layer}_memory_keys", set())
        else:
            keys = (self._working_memory_keys | 
                   self._episodic_memory_keys | 
                   self._semantic_memory_keys)
            
        exported = {}
        for full_key in keys:
            entry = self.store.get(full_key)
            if entry:
                original_key = full_key.split(":", 2)[2]
                exported[original_key] = entry.to_dict()
                
        return exported