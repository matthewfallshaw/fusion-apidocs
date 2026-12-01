#!/usr/bin/env python3
"""Tests for CLI functionality."""

import json
from pathlib import Path
from typing import Any, Dict, Generator
from unittest.mock import patch

import pytest
import requests

from fusion_apidocs.cli import main


@pytest.fixture
def fixture_data() -> Dict[str, Any]:
    """Load the test fixture data."""
    fixture_path = Path(__file__).parent / 'fixtures' / 'toctree.fixture.json'
    with open(fixture_path) as f:
        return json.load(f)  # type: ignore[no-any-return]


@pytest.fixture
def mock_cache_location(tmp_path: Any, fixture_data: Dict[str, Any]) -> Generator[Any, None, None]:
    """Mock cache location to use fixture data."""
    cache_file = tmp_path / "toctree.json"
    cache_file.write_text(json.dumps(fixture_data))

    with patch('fusion_apidocs.core.user_cache_dir', return_value=str(tmp_path)):
        yield tmp_path


class TestCLIShowCommand:
    """Test the enhanced show command functionality."""

    @patch('fusion_apidocs.cli.extract_content')
    @patch('sys.argv', ['fusion-fusion-apidocs', 'show', 'GUID-1C665B4D-7BF7-4FDF-98B0-AA7EE12B5AC2'])
    def test_show_command_without_children(self, mock_extract: Any, mock_cache_location: Any, capsys: Any) -> None:
        """Test show command for node without children."""
        mock_extract.return_value = "New to Fusion content"

        result = main()

        assert result == 0
        # Should extract content with default Python language
        mock_extract.assert_called_once()
        args = mock_extract.call_args[0]
        assert args[1] == 'python'  # language argument

        captured = capsys.readouterr()
        assert "New to Fusion content" in captured.out
        assert "Related Documentation" not in captured.out

    @patch('fusion_apidocs.cli.extract_content')
    @patch('sys.argv', ['fusion-apidocs', 'show', 'GUID-C1545D80-D804-4CF3-886D-9B5C54B2D7A2'])
    def test_show_command_with_children(self, mock_extract: Any, mock_cache_location: Any, capsys: Any) -> None:
        """Test show command for node with children (User's Manual)."""
        mock_extract.return_value = "User's Manual content"

        result = main()

        assert result == 0
        mock_extract.assert_called_once()

        captured = capsys.readouterr()
        assert "User's Manual content" in captured.out
        assert "Related Documentation" in captured.out
        assert "GUID-D93DF10F-4209-4073-A2A0-4FA8788C8709\tBasic Concepts of Fusion's API" in captured.out

    @patch('fusion_apidocs.cli.extract_content')
    @patch('sys.argv', ['fusion-apidocs', '--show-urls', 'show', 'Fusion API Reference Manual'])
    def test_show_command_with_children_and_urls(self, mock_extract: Any, mock_cache_location: Any, capsys: Any) -> None:
        """Test show command with children and URLs enabled."""
        mock_extract.return_value = "API Objects content"

        result = main()

        assert result == 0
        captured = capsys.readouterr()
        assert "API Objects content" in captured.out
        assert "Related Documentation" in captured.out
        assert "https://help.autodesk.com/cloudhelp/ENU/Fusion-360-API/files/Index.htm" in captured.out

    @patch('sys.argv', ['fusion-apidocs', 'show', 'nonexistent-node'])
    def test_show_command_node_not_found(self, mock_cache_location: Any, capsys: Any) -> None:
        """Test show command when node is not found."""
        result = main()

        assert result == 1
        captured = capsys.readouterr()
        assert "Node not found: nonexistent-node" in captured.err

    @patch('fusion_apidocs.cli.extract_content')
    @patch('sys.argv', ['fusion-apidocs', '--language', 'cpp', 'show', 'FilletEdgeSetInputs'])
    def test_show_command_with_cpp_language(self, mock_extract: Any, mock_cache_location: Any, capsys: Any) -> None:
        """Test show command with C++ language option."""
        mock_extract.return_value = "C++ API Objects content"

        result = main()

        assert result == 0
        # Should extract content with C++ language
        mock_extract.assert_called_once()
        args = mock_extract.call_args[0]
        assert args[1] == 'cpp'  # language argument

        captured = capsys.readouterr()
        assert "C++ API Objects content" in captured.out

    @patch('fusion_apidocs.cli.extract_content')
    @patch('sys.argv', ['fusion-apidocs', 'show', 'FilletEdgeSetInputs.count'])
    def test_show_member(self, mock_extract: Any, mock_cache_location: Any, capsys: Any) -> None:
        """Member pages aren't in the toctree; their URL is derived from the object's."""
        mock_extract.return_value = "count content"

        assert main() == 0
        assert mock_extract.call_args[0][0] == (
            "https://help.autodesk.com/cloudhelp/ENU/Fusion-360-API/files/"
            "fusion_FilletEdgeSetInputs_count.htm")

    @patch('fusion_apidocs.cli.extract_content')
    @patch('sys.argv', ['fusion-apidocs', 'show', 'FilletEdgeSetInputs.bogus'])
    def test_show_missing_member(self, mock_extract: Any, mock_cache_location: Any, capsys: Any) -> None:
        """A 404 (e.g. a mistyped member) is reported, not printed as content."""
        response = requests.Response()
        response.status_code = 404
        mock_extract.side_effect = requests.HTTPError(response=response)

        assert main() == 1
        captured = capsys.readouterr()
        assert "Page not found (HTTP 404)" in captured.err
        assert "fusion_FilletEdgeSetInputs_bogus.htm" in captured.err
        assert captured.out == ""

    @patch('sys.argv', ['fusion-apidocs', 'show', 'Arc'])
    def test_show_ambiguous_name(self, mock_cache_location: Any, capsys: Any) -> None:
        """A name in several namespaces lists the qualified alternatives."""
        assert main() == 1
        captured = capsys.readouterr()
        assert "drawing.Arc" in captured.err and "electron.Arc" in captured.err


class TestCLIListCommand:
    """Test the list command functionality."""

    @patch('sys.argv', ['fusion-apidocs', 'list', 'GUID-C1545D80-D804-4CF3-886D-9B5C54B2D7A2'])
    def test_list_command(self, mock_cache_location: Any, capsys: Any) -> None:
        """Test listing children of a node."""
        result = main()

        assert result == 0
        captured = capsys.readouterr()
        assert "Basic Concepts of Fusion's API" in captured.out

    @patch('sys.argv', ['fusion-apidocs', 'list', 'nonexistent-node'])
    def test_list_command_no_children(self, mock_cache_location: Any, capsys: Any) -> None:
        """Test listing children when none exist."""
        result = main()

        assert result == 1
        captured = capsys.readouterr()
        assert "No children found for node: nonexistent-node" in captured.err


class TestCLIRootCommand:
    """Test the root command (no subcommand)."""

    @patch('sys.argv', ['fusion-apidocs'])
    def test_root_command_lists_all_books(self, mock_cache_location: Any, capsys: Any) -> None:
        """Test that running fusion-apidocs with no args lists all books."""
        result = main()

        assert result == 0
        captured = capsys.readouterr()
        # Should show books from fixture
        assert "Get Started in Fusion" in captured.out
        assert "Programming Interface" in captured.out

    @patch('sys.argv', ['fusion-apidocs', '-v'])
    def test_root_command_with_headers(self, mock_cache_location: Any, capsys: Any) -> None:
        """Test root command with verbose headers."""
        result = main()

        assert result == 0
        captured = capsys.readouterr()
        assert "ID\tTITLE" in captured.out


class TestCLIShortcuts:
    """Test shortcut commands."""

    @patch('sys.argv', ['fusion-apidocs', 'manual'])
    def test_manual_shortcut(self, mock_cache_location: Any, capsys: Any) -> None:
        """Test manual shortcut command."""
        result = main()

        assert result == 0
        captured = capsys.readouterr()
        assert "Basic Concepts of Fusion's API" in captured.out

    @patch('sys.argv', ['fusion-apidocs', 'reference'])
    def test_reference_shortcut(self, mock_cache_location: Any, capsys: Any) -> None:
        """reference lists API objects across categories, not the category nodes."""
        result = main()

        assert result == 0
        lines = capsys.readouterr().out.splitlines()
        assert "GUID-BB0FE998-ED8A-40F3-AD64-409A6E9E2D82\tFilletEdgeSetInputs" in lines
        assert "GUID-553CCB10-53E5-4249-90E3-66761485189C\tArc 🧪" in lines
        assert not any(line.startswith("\t") for line in lines)  # no id-less categories
        assert not any("\tIndex" in line for line in lines)

    @patch('sys.argv', ['fusion-apidocs', 'examples'])
    def test_examples_shortcut(self, mock_cache_location: Any, capsys: Any) -> None:
        assert main() == 0
        assert "Modeling\tModeling" in capsys.readouterr().out


class TestCLIUpdateCommand:
    """Test the update command functionality."""

    @patch('fusion_apidocs.core.requests.get')
    @patch('sys.argv', ['fusion-apidocs', 'update'])
    def test_update_command(self, mock_get: Any, mock_cache_location: Any, capsys: Any) -> None:
        """Test update command downloads fresh cache."""
        mock_response = mock_get.return_value
        mock_response.text = '{"books": []}'
        mock_response.raise_for_status.return_value = None

        result = main()

        assert result == 0
        mock_get.assert_called_once_with(
            "https://help.autodesk.com/view/fusion360/ENU/data/toctree.json",
            timeout=30
        )

        captured = capsys.readouterr()
        assert "Documentation cache updated successfully." in captured.out
