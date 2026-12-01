#!/usr/bin/env python3
"""Core functionality for Fusion 360 API documentation navigation."""

import json
import re
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, NamedTuple, Optional, Tuple, TypeVar

import requests
from platformdirs import user_cache_dir

T = TypeVar('T')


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

    def age_seconds(self) -> Optional[float]:
        """Seconds since the cache was written, or None if there is no cache."""
        if not self.cache_file.exists():
            return None
        return time.time() - self.cache_file.stat().st_mtime


# Pages in the Fusion API book live under this path; other books (user docs) don't.
API_BOOK_PATH = '/Fusion-360-API/'

# Shortcut targets, found by page file name, falling back to title. Autodesk
# reassigns node ids when it restructures the docs, so ids aren't used.
SHORTCUTS: Dict[str, Tuple[str, str]] = {
    'manual': ('UserManualIndex_UM.htm', "Fusion API User's Manual"),
    'reference': ('ReferenceManual_UM.htm', 'Fusion API Reference Manual'),
    'examples': ('SampleList.htm', 'Sample Programs'),
}

# An object page in the reference manual: <namespace>_<Object>.htm,
# e.g. fusion_FilletEdgeSetInputs.htm. Member pages add _<member>.
_OBJECT_PAGE = re.compile(r'^([a-z]+)_([A-Za-z0-9]+)\.htm$')

# A missed lookup re-downloads the toctree, unless the cache is younger than this.
REFRESH_ON_MISS_MIN_AGE_SECONDS = 60 * 60


class ApiObject(NamedTuple):
    """An object (class or enum) page in the API reference manual."""

    namespace: str
    name: str
    node: DocumentationNode

    @property
    def qualified_name(self) -> str:
        return f"{self.namespace}.{self.name}"


class AmbiguousNameError(LookupError):
    """A name matched API objects in more than one namespace."""

    def __init__(self, query: str, candidates: List[ApiObject]) -> None:
        self.query = query
        self.candidates = candidates
        names = ', '.join(c.qualified_name for c in candidates)
        super().__init__(f"'{query}' is ambiguous; qualify it with a namespace: {names}")


def _basename(url: str) -> str:
    return url.rsplit('/', 1)[-1]


class DocumentationNavigator:
    """Main interface for navigating Fusion 360 API documentation."""

    def __init__(self, toctree_data: Optional[Dict[str, Any]] = None) -> None:
        self.cache = DocumentationCache()
        self.base_url = "https://help.autodesk.com"

        # Data passed in explicitly is never refreshed from the network.
        self._from_cache = toctree_data is None
        self._load(toctree_data if toctree_data is not None else self.cache.get_toctree_data())

    def _load(self, toctree_data: Dict[str, Any]) -> None:
        self.toctree_data = toctree_data
        self._nodes: List[Dict[str, Any]] = []

        def walk(node_data: Dict[str, Any]) -> None:
            self._nodes.append(node_data)
            for child_data in node_data.get('children') or []:
                walk(child_data)

        for root_data in self._root_data():
            walk(root_data)
        self._api_objects: Optional[List[ApiObject]] = None

    def _root_data(self) -> List[Dict[str, Any]]:
        # Handle both test format (toc.children) and real format (books)
        if 'toc' in self.toctree_data:
            roots: List[Dict[str, Any]] = self.toctree_data.get('toc', {}).get('children', [])
        else:
            roots = self.toctree_data.get('books', [])
        return roots

    def _with_refresh(self, lookup: Callable[[], T]) -> T:
        """Run lookup; if it finds nothing and the cache isn't brand new, re-download and retry."""
        result = lookup()
        if result or not self._from_cache:
            return result
        age = self.cache.age_seconds()
        if age is not None and age < REFRESH_ON_MISS_MIN_AGE_SECONDS:
            return result
        try:
            self._load(self.cache.download_toctree())
        except requests.RequestException:
            return result  # offline: report the miss, not the network error
        return lookup()

    def update_cache(self) -> Dict[str, Any]:
        """Force update of cached documentation data."""
        data = self.cache.download_toctree()
        self._load(data)
        return data

    def list_root_nodes(self) -> List[DocumentationNode]:
        """List all root documentation nodes."""
        return [DocumentationNode.from_dict(child) for child in self._root_data()]

    def find_node_by_id(self, node_id: str) -> Optional[DocumentationNode]:
        """Find a node by exact id, then by case-insensitive id (GUID case varies)."""
        if not node_id:
            return None
        for exact in (True, False):
            for node_data in self._nodes:
                candidate = node_data.get('id') or ''
                if candidate == node_id or (not exact and candidate.lower() == node_id.lower()):
                    return DocumentationNode.from_dict(node_data)
        return None

    def find_node_by_title(self, title: str) -> Optional[DocumentationNode]:
        """Find a node by case-insensitive title, preferring the Fusion API book."""
        matches = [n for n in self._nodes if (n.get('ttl') or n.get('title') or '').lower() == title.lower()]
        matches.sort(key=lambda n: API_BOOK_PATH not in (n.get('ln') or n.get('url') or ''))
        return DocumentationNode.from_dict(matches[0]) if matches else None

    def _find_node_by_page(self, filename: str) -> Optional[DocumentationNode]:
        for node_data in self._nodes:
            url = node_data.get('ln') or node_data.get('url') or ''
            if API_BOOK_PATH in url and _basename(url) == filename:
                return DocumentationNode.from_dict(node_data)
        return None

    def get_shortcut(self, shortcut_name: str) -> Optional[DocumentationNode]:
        """Get a node by shortcut name (see SHORTCUTS)."""
        target = SHORTCUTS.get(shortcut_name)
        if target is None:
            return None
        filename, title = target
        return self._with_refresh(
            lambda: self._find_node_by_page(filename) or self.find_node_by_title(title))

    def api_objects(self) -> List[ApiObject]:
        """Every object page under the reference manual, in documentation order."""
        if self._api_objects is None:
            objects: List[ApiObject] = []
            reference = self.get_shortcut('reference')

            def walk(node: DocumentationNode) -> None:
                match = _OBJECT_PAGE.match(_basename(node.url))
                if match:
                    objects.append(ApiObject(match.group(1), match.group(2), node))
                for child in node.children:
                    walk(child)

            if reference is not None:
                walk(reference)
            self._api_objects = objects
        return self._api_objects

    def find_api_object(self, query: str) -> Optional[DocumentationNode]:
        """Find an API object or member page by name.

        Accepts Object, Object.member, Object_member, and any of those prefixed
        with a namespace (fusion.Object, adsk.fusion.Object, fusion_Object).
        Members aren't in the toctree, so their URL is derived from the object's.
        Raises AmbiguousNameError if an unqualified name exists in several namespaces.
        """
        tokens = re.split(r'[._]', query.strip())
        if len(tokens) > 1 and tokens[0].lower() == 'adsk':
            tokens = tokens[1:]
        if not all(re.fullmatch(r'\w+', t) for t in tokens):
            return None
        objects = self.api_objects()

        # Some objects share a namespace's name (cam.CAM, drawing.Drawing). Namespaces
        # are lowercase and objects capitalised, so 'drawing.Sheets' is qualified but
        # 'Drawing.sheets' is a member; a lowercase reading that finds nothing falls back.
        readings: List[Tuple[Optional[str], List[str]]] = []
        if len(tokens) > 1 and tokens[0] in {o.namespace for o in objects}:
            readings.append((tokens[0], tokens[1:]))
        readings.append((None, tokens))

        for namespace, rest in readings:
            if len(rest) not in (1, 2):
                continue
            candidates = [o for o in objects if o.name.lower() == rest[0].lower()
                          and namespace in (None, o.namespace)]
            if len(candidates) > 1:
                raise AmbiguousNameError(query, candidates)
            if candidates:
                return self._object_or_member(candidates[0], rest[1:])
        return None

    @staticmethod
    def _object_or_member(obj: ApiObject, member_tokens: List[str]) -> DocumentationNode:
        if not member_tokens:
            return obj.node
        member = member_tokens[0]
        return DocumentationNode(
            id=f"{obj.qualified_name}.{member}",
            title=f"{obj.name}.{member}",
            url=re.sub(r'\.htm$', f'_{member}.htm', obj.node.url),
        )

    def resolve(self, query: str, prefer_id: bool = False) -> Optional[DocumentationNode]:
        """Find the node a user means by query: an id, an API name, or a title.

        API names win over plain ids by default, because sample-program category
        ids ('Drawing', 'Features') collide with object names. prefer_id=True
        reverses that, for listing children. GUIDs are matched as ids only.
        """
        def lookup() -> Optional[DocumentationNode]:
            if query.upper().startswith('GUID-'):
                return self.find_node_by_id(query)
            by_id = self.find_node_by_id(query)
            if prefer_id and by_id is not None:
                return by_id
            return self.find_api_object(query) or by_id or self.find_node_by_title(query)

        return self._with_refresh(lookup)

    def list_children(self, node_id: str) -> List[DocumentationNode]:
        """List children of the node that node_id resolves to."""
        node = self.resolve(node_id, prefer_id=True)
        return node.children if node is not None else []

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


