#!/usr/bin/env python3
"""Tests for core apidocs functionality (migrated from bash script)."""

import json
from typing import Any
from unittest.mock import patch

from fusion_apidocs.core import DocumentationCache, DocumentationNode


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


