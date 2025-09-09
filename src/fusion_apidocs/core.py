#!/usr/bin/env python3
"""Core functionality for Fusion 360 API documentation navigation."""

import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests
from platformdirs import user_cache_dir


class DocumentationNode:
    """Represents a single node in the documentation tree."""

    def __init__(self, id: str, title: str, url: str = "", children: Optional[List['DocumentationNode']] = None):
        self.id = id
        self.title = title
        self.url = url
        self.children = children or []

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'DocumentationNode':
        """Create a DocumentationNode from dictionary data."""
        children_data = data.get('children', [])
        children = [cls.from_dict(child) for child in children_data]

        # Handle both test format (title/url) and real format (ttl/ln)
        title = data.get('title') or data.get('ttl', '')
        url = data.get('url') or data.get('ln', '')

        return cls(
            id=data.get('id', ''),
            title=title,
            url=url,
            children=children
        )

    def has_children(self) -> bool:
        """Check if this node has children."""
        return len(self.children) > 0

    def full_url(self, base_url: str) -> str:
        """Generate the full URL for this node."""
        if not self.url:
            return ""
        if self.url.startswith(('http://', 'https://')):
            return self.url
        return f"{base_url.rstrip('/')}/{self.url.lstrip('/')}"


class DocumentationCache:
    """Handles caching of documentation data."""

    def __init__(self) -> None:
        self.cache_dir = Path(user_cache_dir("fusion-apidocs"))
        self.cache_file = self.cache_dir / "toctree.json"
        self.toctree_url = "https://help.autodesk.com/view/fusion360/ENU/data/toctree.json"

        # Ensure cache directory exists
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def is_cache_fresh(self, max_age_days: int = 28) -> bool:
        """Check if cached data is fresh enough."""
        if not self.cache_file.exists():
            return False

        file_age_seconds = time.time() - self.cache_file.stat().st_mtime
        max_age_seconds = max_age_days * 24 * 60 * 60

        return file_age_seconds < max_age_seconds

    def download_toctree(self) -> Dict[str, Any]:
        """Download fresh toctree data from Autodesk."""
        response = requests.get(self.toctree_url, timeout=30)
        response.raise_for_status()

        data: Dict[str, Any] = json.loads(response.text)

        # Save to cache
        with open(self.cache_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2)

        return data

    def load_cached_data(self) -> Optional[Dict[str, Any]]:
        """Load cached toctree data."""
        if not self.cache_file.exists():
            return None

        try:
            with open(self.cache_file, encoding='utf-8') as f:
                data: Dict[str, Any] = json.load(f)
                return data
        except (OSError, json.JSONDecodeError):
            return None

    def get_toctree_data(self, force_update: bool = False, max_age_days: int = 28) -> Dict[str, Any]:
        """Get toctree data, either from cache or by downloading."""
        if not force_update and self.is_cache_fresh(max_age_days):
            cached_data = self.load_cached_data()
            if cached_data is not None:
                return cached_data

        # Download fresh data
        return self.download_toctree()


class DocumentationNavigator:
    """Main interface for navigating Fusion 360 API documentation."""

    def __init__(self, toctree_data: Optional[Dict[str, Any]] = None) -> None:
        self.cache = DocumentationCache()
        self.base_url = "https://help.autodesk.com"

        # Load toctree data
        if toctree_data is not None:
            self.toctree_data = toctree_data
        else:
            self.toctree_data = self.cache.get_toctree_data()

        # Predefined shortcuts
        self.shortcuts = {
            'manual': 'GUID-C1545D80-D804-4CF3-886D-9B5C54B2D7A2',
            'reference': 'ReferenceManualObjects',
            'examples': 'GUID-DE98632B-3DC0-422B-A1C6-8A5A15C99E11'
        }

    def list_root_nodes(self) -> List[DocumentationNode]:
        """List all root documentation nodes."""
        # Handle both test format (toc.children) and real format (books)
        if 'toc' in self.toctree_data:
            toc = self.toctree_data.get('toc', {})
            children_data = toc.get('children', [])
        else:
            children_data = self.toctree_data.get('books', [])

        return [DocumentationNode.from_dict(child) for child in children_data]

    def find_node_by_id(self, node_id: str) -> Optional[DocumentationNode]:
        """Find a specific node by its ID."""
        def search_node(node_data: Dict[str, Any]) -> Optional[DocumentationNode]:
            if node_data.get('id') == node_id:
                return DocumentationNode.from_dict(node_data)

            for child_data in node_data.get('children', []):
                result = search_node(child_data)
                if result is not None:
                    return result

            return None

        # Search in root nodes
        if 'toc' in self.toctree_data:
            root_data = self.toctree_data.get('toc', {}).get('children', [])
        else:
            root_data = self.toctree_data.get('books', [])

        for child_data in root_data:
            result = search_node(child_data)
            if result is not None:
                return result

        return None

    def list_children(self, node_id: str) -> List[DocumentationNode]:
        """List children of a specific node."""
        node = self.find_node_by_id(node_id)
        if node is None:
            return []

        return node.children

    def get_shortcut(self, shortcut_name: str) -> Optional[DocumentationNode]:
        """Get a node by shortcut name."""
        node_id = self.shortcuts.get(shortcut_name)
        if node_id is None:
            return None

        return self.find_node_by_id(node_id)

    def format_output(self, nodes: List[DocumentationNode], show_urls: bool = False,
                     show_headers: bool = False) -> str:
        """Format nodes for output."""
        lines = []

        if show_headers:
            if show_urls:
                lines.append("ID\tTITLE\tURL")
            else:
                lines.append("ID\tTITLE")

        for node in nodes:
            if show_urls:
                url = node.full_url(self.base_url)
                lines.append(f"{node.id}\t{node.title}\t{url}")
            else:
                lines.append(f"{node.id}\t{node.title}")

        return '\n'.join(lines)

    def update_cache(self) -> Dict[str, Any]:
        """Force update of cached documentation data."""
        return self.cache.download_toctree()
