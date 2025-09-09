#!/usr/bin/env python3
"""Tests for core apidocs functionality (migrated from bash script)."""

import json
from typing import Any, Dict
from unittest.mock import patch

from fusion_apidocs.core import (
    DocumentationCache,
    DocumentationNavigator,
    DocumentationNode,
)
from tests.conftest import assert_node_has_properties, get_node_by_id


class TestDocumentationCache:
    """Test the documentation cache functionality."""

    def test_cache_path_uses_platformdirs(self) -> None:
        """Test that cache uses proper platform cache directory."""
        cache = DocumentationCache()

        # Should use platformdirs for cross-platform cache location
        assert 'fusion-apidocs' in str(cache.cache_dir)
        # Should create cache directory structure
        assert cache.cache_file.name == 'toctree.json'

    @patch('fusion_apidocs.core.requests.get')
    def test_download_toctree(self, mock_get: Any, tmp_path: Any) -> None:
        """Test downloading toctree.json from Autodesk."""
        mock_response = mock_get.return_value
        mock_response.text = '{"test": "data"}'
        mock_response.raise_for_status.return_value = None

        cache = DocumentationCache()
        cache.cache_dir = tmp_path
        cache.cache_file = tmp_path / "toctree.json"
        result = cache.download_toctree()

        assert result == {"test": "data"}
        mock_get.assert_called_once_with(
            "https://help.autodesk.com/view/fusion360/ENU/data/toctree.json",
            timeout=30
        )

    def test_is_cache_fresh_new_file(self, tmp_path: Any) -> None:
        """Test cache freshness check with new file."""
        cache_file = tmp_path / "toctree.json"
        cache_file.write_text('{"test": "data"}')

        cache = DocumentationCache()
        cache.cache_file = cache_file
        assert cache.is_cache_fresh(max_age_days=28) is True

    def test_is_cache_fresh_old_file(self, tmp_path: Any) -> None:
        """Test cache freshness check with old file."""
        cache_file = tmp_path / "toctree.json"
        cache_file.write_text('{"test": "data"}')

        cache = DocumentationCache()
        cache.cache_file = cache_file

        # Mock time.time to simulate old file
        with patch('time.time', return_value=cache_file.stat().st_mtime + (30 * 24 * 60 * 60)):
            assert cache.is_cache_fresh(max_age_days=28) is False

    def test_load_cached_data(self, tmp_path: Any) -> None:
        """Test loading cached toctree data."""
        cache_file = tmp_path / "toctree.json"
        test_data = {"nodes": [{"id": "test", "title": "Test"}]}
        cache_file.write_text(json.dumps(test_data))

        cache = DocumentationCache()
        cache.cache_file = cache_file
        result = cache.load_cached_data()

        assert result == test_data


class TestDocumentationNode:
    """Test documentation node representation."""

    def test_node_creation_from_dict(self) -> None:
        """Test creating node from dictionary data."""
        data = {
            "id": "test-id",
            "title": "Test Title",
            "url": "test-url.html",
            "children": []
        }

        node = DocumentationNode.from_dict(data)

        assert node.id == "test-id"
        assert node.title == "Test Title"
        assert node.url == "test-url.html"
        assert node.children == []

    def test_node_full_url_generation(self) -> None:
        """Test generating full URL with base URL."""
        node = DocumentationNode("test-id", "Test", "path/to/doc.html")

        full_url = node.full_url("https://help.autodesk.com")

        assert full_url == "https://help.autodesk.com/path/to/doc.html"

    def test_node_has_children(self) -> None:
        """Test checking if node has children."""
        parent_data = {
            "id": "parent",
            "title": "Parent",
            "children": [{"id": "child", "title": "Child"}]
        }

        node = DocumentationNode.from_dict(parent_data)

        assert node.has_children() is True
        assert len(node.children) == 1

    def test_node_without_children(self) -> None:
        """Test node without children."""
        data = {"id": "leaf", "title": "Leaf Node"}

        node = DocumentationNode.from_dict(data)

        assert node.has_children() is False
        assert len(node.children) == 0


class TestDocumentationNavigator:
    """Test the main documentation navigation functionality."""


    def test_list_root_nodes(self, fixture_data: Dict[str, Any]) -> None:
        """Test listing root documentation nodes."""
        navigator = DocumentationNavigator(fixture_data)

        roots = navigator.list_root_nodes()

        assert len(roots) == 4  # 2 real books + 2 test entries
        # Find our test entries by ID
        manual_node = get_node_by_id(roots, "GUID-C1545D80-D804-4CF3-886D-9B5C54B2D7A2")
        api_node = get_node_by_id(roots, "ReferenceManualObjects")

        assert_node_has_properties(manual_node, "GUID-C1545D80-D804-4CF3-886D-9B5C54B2D7A2", "User's Manual")
        assert_node_has_properties(api_node, "ReferenceManualObjects", "API Objects")

    def test_find_node_by_id(self, fixture_data: Dict[str, Any]) -> None:
        """Test finding a specific node by ID."""
        navigator = DocumentationNavigator(fixture_data)

        node = navigator.find_node_by_id("ReferenceManualObjects")

        assert node is not None
        assert node.title == "API Objects"
        assert node.url == "reference/index.html"

    def test_find_nonexistent_node(self, fixture_data: Dict[str, Any]) -> None:
        """Test finding a node that doesn't exist."""
        navigator = DocumentationNavigator(fixture_data)

        node = navigator.find_node_by_id("nonexistent-id")

        assert node is None

    def test_list_children_of_node(self, fixture_data: Dict[str, Any]) -> None:
        """Test listing children of a specific node."""
        navigator = DocumentationNavigator(fixture_data)

        children = navigator.list_children("ReferenceManualObjects")

        assert len(children) == 1
        assert children[0].title == "API Child"

    def test_get_shortcuts(self, fixture_data: Dict[str, Any]) -> None:
        """Test predefined shortcuts for common nodes."""
        navigator = DocumentationNavigator(fixture_data)

        manual_node = navigator.get_shortcut('manual')
        reference_node = navigator.get_shortcut('reference')

        assert manual_node is not None
        assert reference_node is not None
        assert manual_node.title == "User's Manual"
        assert reference_node.title == "API Objects"

    def test_format_output_default(self, fixture_data: Dict[str, Any]) -> None:
        """Test default output formatting (ID + title)."""
        navigator = DocumentationNavigator(fixture_data)
        roots = navigator.list_root_nodes()

        output = navigator.format_output(roots, show_urls=False, show_headers=False)

        lines = output.strip().split('\n')
        assert len(lines) == 4  # 2 real books + 2 test entries
        # Check that our test entries are present
        assert any("User's Manual" in line for line in lines)
        assert any("API Objects" in line for line in lines)

    def test_format_output_with_urls(self, fixture_data: Dict[str, Any]) -> None:
        """Test output formatting with URLs included."""
        navigator = DocumentationNavigator(fixture_data)
        roots = navigator.list_root_nodes()

        output = navigator.format_output(roots, show_urls=True, show_headers=False)

        # Check that URLs are included for our test entries
        assert "https://help.autodesk.com/manual/index.html" in output
        assert "https://help.autodesk.com/reference/index.html" in output

    def test_format_output_with_headers(self, fixture_data: Dict[str, Any]) -> None:
        """Test output formatting with column headers."""
        navigator = DocumentationNavigator(fixture_data)
        roots = navigator.list_root_nodes()

        output = navigator.format_output(roots, show_urls=False, show_headers=True)

        lines = output.strip().split('\n')
        assert lines[0] == "ID\tTITLE"
        assert len(lines) == 5  # header + 4 data lines
