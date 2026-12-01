#!/usr/bin/env python3
"""Tests for api_content_extractor module."""

from typing import Any
from unittest.mock import patch

import pytest
import requests

from fusion_apidocs.api_content_extractor import clean_markdown, extract_content


class TestExtractContent:
    """Test the extract_content function."""


    def test_basic_html_to_markdown_conversion(self, api_page_fixture: str) -> None:
        """Test basic HTML to markdown conversion using fixture."""
        result = extract_content(api_page_fixture)

        assert '# Lorem Ipsum API Sample' in result
        assert 'Lorem ipsum dolor sit amet' in result

    def test_removes_copy_buttons(self, api_page_fixture: str) -> None:
        """Test that copy buttons are removed from content."""
        result = extract_content(api_page_fixture)

        # Copy Code buttons should be removed
        assert 'Copy Code' not in result
        assert 'Lorem Ipsum API Sample' in result

    def test_removes_copycode_scripts(self, api_page_fixture: str) -> None:
        """Test that copyCode scripts are removed."""
        result = extract_content(api_page_fixture)

        # copyCode function should be removed
        assert 'copyCode' not in result
        assert 'Lorem Ipsum API Sample' in result

    def test_language_filtering_python_default(self, api_page_fixture: str) -> None:
        """Test that C++ content is removed when language=python (default)."""
        result = extract_content(api_page_fixture)

        # Python code should be present
        assert 'import lorem.ipsum' in result
        # C++ code should be removed
        assert '#include <Lorem/Application.h>' not in result

    def test_language_filtering_cpp(self, api_page_fixture: str) -> None:
        """Test that Python content is removed when language=cpp."""
        result = extract_content(api_page_fixture, language='cpp')

        # Python code should be removed
        assert 'import lorem.ipsum' not in result
        # C++ code should be present
        assert '#include <Lorem/Application.h>' in result

    def test_pre_blocks_converted_to_code_blocks(self, api_page_fixture: str) -> None:
        """Test that <pre> blocks are converted to markdown code blocks."""
        result = extract_content(api_page_fixture)

        # Should convert pre blocks to markdown code blocks
        assert '```python' in result
        assert 'import lorem.ipsum' in result

    def test_cpp_code_detection(self, api_page_fixture: str) -> None:
        """Test that C++ code is properly detected and labeled."""
        result = extract_content(api_page_fixture, language='cpp')

        # Should detect C++ and use cpp language tag
        assert '```cpp' in result
        assert 'Ptr<' in result

    def test_file_url_support(self, api_page_fixture: str) -> None:
        """Test that file:// URLs work for local testing."""
        result = extract_content(api_page_fixture)

        assert '# Lorem Ipsum API Sample' in result
        assert 'Lorem ipsum dolor sit amet' in result

    @patch('fusion_apidocs.api_content_extractor.requests.get')
    def test_error_handling_network_error(self, mock_get: Any) -> None:
        """Test graceful handling of network errors."""
        # Mock a 404 error
        mock_response = mock_get.return_value
        mock_response.raise_for_status.side_effect = Exception("404 Not Found")

        result = extract_content('http://example.com/test')

        assert 'Error processing documentation:' in result
        assert 'http://example.com/test' in result

    @patch('fusion_apidocs.api_content_extractor.requests.get')
    def test_fetch_failure_raises(self, mock_get: Any) -> None:
        """Fetch failures propagate so callers can tell them from content."""
        mock_get.side_effect = requests.ConnectionError("offline")

        with pytest.raises(requests.ConnectionError):
            extract_content('http://example.com/test')

    def test_copyright_notice_cleanup(self, api_page_fixture: str) -> None:
        """Test that copyright notices are cleaned up properly."""
        result = extract_content(api_page_fixture)

        # Should keep essential copyright text
        assert '© Copyright 2025 Autodesk, Inc.' in result
        # Should remove table structure and extra content
        assert '<table>' not in result
        assert 'Comment on this page' not in result

    def test_language_filtering_sequential_headers(self, api_page_fixture: str) -> None:
        """Test language filtering on properly structured API page."""
        # Use API page since it has proper tabbed structure
        result = extract_content(api_page_fixture)

        # Python should be present, C++ should be filtered out
        assert 'import lorem.ipsum' in result
        assert '#include <Lorem/Application.h>' not in result

        # Test C++ filtering
        result_cpp = extract_content(api_page_fixture, language='cpp')

        # C++ should be present, Python should be filtered out
        assert '#include <Lorem/Application.h>' in result_cpp
        assert 'import lorem.ipsum' not in result_cpp


class TestCleanMarkdown:
    """Test the clean_markdown function."""

    def test_removes_excessive_blank_lines(self) -> None:
        """Test that excessive blank lines are reduced."""
        content = """Header

Content line 1



Content line 2




Content line 3"""

        result = clean_markdown(content)

        # Should have max 2 consecutive blank lines
        assert '\n\n\n\n' not in result
        assert content.count('\n') > result.count('\n')

    def test_preserves_up_to_two_blank_lines(self) -> None:
        """Test that up to 2 blank lines are preserved."""
        content = """Header


Content"""

        result = clean_markdown(content)

        # Should preserve exactly 2 blank lines
        assert result == content

    def test_handles_empty_content(self) -> None:
        """Test handling of empty content."""
        result = clean_markdown("")
        assert result == ""

    def test_handles_only_whitespace(self) -> None:
        """Test handling of content with only whitespace."""
        result = clean_markdown("   \n\n  \n   ")
        # Should still have some structure but cleaned up
        assert len(result.strip()) == 0 or result.count('\n') <= 2
