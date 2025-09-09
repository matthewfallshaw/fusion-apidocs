#!/usr/bin/env python3
"""Shared test configuration and fixtures."""

import json
from pathlib import Path
from typing import Any, Dict, Generator, Optional
from unittest.mock import patch

import pytest

from fusion_apidocs.core import DocumentationNode


@pytest.fixture
def fixture_data() -> Dict[str, Any]:
    """Load the toctree test fixture data."""
    fixture_path = Path(__file__).parent / 'fixtures' / 'toctree.fixture.json'
    with open(fixture_path) as f:
        return json.load(f)  # type: ignore[no-any-return]


@pytest.fixture
def mock_cache_location(tmp_path: Any, fixture_data: Dict[str, Any]) -> Generator[Any, None, None]:
    """Mock cache location to use fixture data instead of real cache."""
    cache_file = tmp_path / "toctree.json"
    cache_file.write_text(json.dumps(fixture_data))

    with patch('fusion_apidocs.core.user_cache_dir', return_value=str(tmp_path)):
        yield tmp_path


@pytest.fixture
def api_page_fixture() -> str:
    """Path to API page HTML fixture for content extractor tests."""
    fixture_path = Path(__file__).parent / 'fixtures' / 'sample_api_page.html'
    return f'file://{fixture_path}'


@pytest.fixture
def manual_page_fixture() -> str:
    """Path to manual page HTML fixture for content extractor tests."""
    fixture_path = Path(__file__).parent / 'fixtures' / 'sample_user_manual.html'
    return f'file://{fixture_path}'


def get_node_by_id(nodes: Any, node_id: str) -> Optional[DocumentationNode]:
    """Helper function to find a node by ID in a list of nodes."""
    return next((node for node in nodes if node.id == node_id), None)


def assert_node_has_properties(node: Optional[DocumentationNode], expected_id: str, expected_title: str, expected_url: Optional[str] = None) -> None:
    """Helper function to assert node has expected properties."""
    assert node is not None, f"Node with ID {expected_id} should exist"
    assert node.id == expected_id
    assert node.title == expected_title
    if expected_url is not None:
        assert node.url == expected_url
