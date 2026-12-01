#!/usr/bin/env python3
"""Tests for navigating the toctree: lookup, shortcuts, API names, refresh."""

import copy
import json
import os
import time
from typing import Any, Dict
from unittest.mock import patch

import pytest
import requests

from fusion_apidocs.core import (
    AmbiguousNameError,
    DocumentationCache,
    DocumentationNavigator,
)
from tests.conftest import assert_node_has_properties

API_BASE = '/cloudhelp/ENU/Fusion-360-API/files/'
FILLET_INPUTS_GUID = 'GUID-BB0FE998-ED8A-40F3-AD64-409A6E9E2D82'
REFERENCE_GUID = 'GUID-7B5A90C8-E94C-48DA-B16B-430729B734DC'
API_BOOK = 3  # index of 'Programming Interface' in the fixture's books
REFERENCE = 2  # index of the reference manual within the API book


class TestDocumentationNavigator:
    """Navigating the toctree."""

    def test_list_root_nodes(self, fixture_data: Dict[str, Any]) -> None:
        roots = DocumentationNavigator(fixture_data).list_root_nodes()

        assert [r.title for r in roots] == [
            'Get Started in Fusion', 'Collaborate with teammates',
            'Design: Solid', 'Programming Interface']

    def test_find_node_by_id(self, fixture_data: Dict[str, Any]) -> None:
        node = DocumentationNavigator(fixture_data).find_node_by_id(REFERENCE_GUID)

        assert_node_has_properties(node, REFERENCE_GUID, 'Fusion API Reference Manual',
                                   API_BASE + 'ReferenceManual_UM.htm')

    def test_find_node_by_id_ignores_guid_case(self, fixture_data: Dict[str, Any]) -> None:
        node = DocumentationNavigator(fixture_data).find_node_by_id(FILLET_INPUTS_GUID.lower())

        assert node is not None and node.id == FILLET_INPUTS_GUID

    def test_find_nonexistent_node(self, fixture_data: Dict[str, Any]) -> None:
        assert DocumentationNavigator(fixture_data).find_node_by_id('nonexistent-id') is None

    def test_empty_id_matches_nothing(self, fixture_data: Dict[str, Any]) -> None:
        # Reference category nodes have id ''
        assert DocumentationNavigator(fixture_data).find_node_by_id('') is None

    def test_list_children_by_title(self, fixture_data: Dict[str, Any]) -> None:
        # Reference categories have no id, so title is the only handle on them
        children = DocumentationNavigator(fixture_data).list_children('Electronics (electron)')

        assert [c.title for c in children] == ['Arc 🧪']

    def test_list_children_prefers_id_over_object_name(self, fixture_data: Dict[str, Any]) -> None:
        # 'Features' is both a sample-program category id and an API object
        children = DocumentationNavigator(fixture_data).list_children('Features')

        assert [c.title for c in children] == ['Fillet Feature Edit API Sample']

    def test_format_output_default(self, fixture_data: Dict[str, Any]) -> None:
        navigator = DocumentationNavigator(fixture_data)

        output = navigator.format_output(navigator.list_root_nodes())

        assert output.split('\n')[1] == 'Fusion-Import_id\tCollaborate with teammates'

    def test_format_output_with_urls(self, fixture_data: Dict[str, Any]) -> None:
        navigator = DocumentationNavigator(fixture_data)
        node = navigator.find_node_by_id(FILLET_INPUTS_GUID)
        assert node is not None

        output = navigator.format_output([node], show_urls=True)

        assert output == (f'{FILLET_INPUTS_GUID}\tFilletEdgeSetInputs\t'
                          f'https://help.autodesk.com{API_BASE}fusion_FilletEdgeSetInputs.htm')

    def test_format_output_with_headers(self, fixture_data: Dict[str, Any]) -> None:
        navigator = DocumentationNavigator(fixture_data)

        lines = navigator.format_output(navigator.list_root_nodes(), show_headers=True).split('\n')

        assert lines[0] == 'ID\tTITLE'
        assert len(lines) == 5


class TestShortcuts:
    """Shortcuts are found by page file name, then title; never by id."""

    @pytest.mark.parametrize('name, title', [
        ('manual', "Fusion API User's Manual"),
        ('reference', 'Fusion API Reference Manual'),
        ('examples', 'Sample Programs'),
    ])
    def test_shortcut(self, fixture_data: Dict[str, Any], name: str, title: str) -> None:
        node = DocumentationNavigator(fixture_data).get_shortcut(name)

        assert node is not None and node.title == title

    def test_shortcut_survives_id_change(self, fixture_data: Dict[str, Any]) -> None:
        data = copy.deepcopy(fixture_data)
        data['books'][API_BOOK]['children'][REFERENCE]['id'] = 'GUID-SOMETHING-NEW'

        node = DocumentationNavigator(data).get_shortcut('reference')

        assert node is not None and node.id == 'GUID-SOMETHING-NEW'

    def test_shortcut_falls_back_to_title(self, fixture_data: Dict[str, Any]) -> None:
        data = copy.deepcopy(fixture_data)
        data['books'][API_BOOK]['children'][REFERENCE]['ln'] = API_BASE + 'Renamed.htm'

        node = DocumentationNavigator(data).get_shortcut('reference')

        assert node is not None and node.id == REFERENCE_GUID

    def test_unknown_shortcut(self, fixture_data: Dict[str, Any]) -> None:
        assert DocumentationNavigator(fixture_data).get_shortcut('nope') is None


class TestApiObjects:
    """The reference manual's object pages, and lookup by name."""

    def test_api_objects_are_reference_leaves(self, fixture_data: Dict[str, Any]) -> None:
        objects = DocumentationNavigator(fixture_data).api_objects()

        assert [o.qualified_name for o in objects] == [
            'core.Application', 'core.Attributes', 'fusion.ConfigurationTable',
            'fusion.Features', 'fusion.FilletEdgeSetInputs', 'fusion.FilletFeatureTypes',
            'drawing.Arc', 'drawing.ConfigurationTable', 'drawing.Drawing', 'electron.Arc',
        ]

    @pytest.mark.parametrize('query', [
        'FilletEdgeSetInputs', 'filletedgesetinputs', 'fusion.FilletEdgeSetInputs',
        'adsk.fusion.FilletEdgeSetInputs', 'fusion_FilletEdgeSetInputs', FILLET_INPUTS_GUID,
    ])
    def test_resolve_object(self, fixture_data: Dict[str, Any], query: str) -> None:
        node = DocumentationNavigator(fixture_data).resolve(query)

        assert node is not None and node.id == FILLET_INPUTS_GUID

    def test_resolve_enum_by_bare_name(self, fixture_data: Dict[str, Any]) -> None:
        # Title is 'FilletFeatureTypes Enum'; the name comes from the page file
        node = DocumentationNavigator(fixture_data).resolve('FilletFeatureTypes')

        assert node is not None and node.title == 'FilletFeatureTypes Enum'

    @pytest.mark.parametrize('query', [
        'FilletEdgeSetInputs.addConstantRadiusEdgeSet',
        'FilletEdgeSetInputs_addConstantRadiusEdgeSet',
        'adsk.fusion.FilletEdgeSetInputs.addConstantRadiusEdgeSet',
    ])
    def test_resolve_member(self, fixture_data: Dict[str, Any], query: str) -> None:
        node = DocumentationNavigator(fixture_data).resolve(query)

        assert node is not None
        assert node.url == API_BASE + 'fusion_FilletEdgeSetInputs_addConstantRadiusEdgeSet.htm'
        assert node.title == 'FilletEdgeSetInputs.addConstantRadiusEdgeSet'

    def test_object_beats_user_manual_title(self, fixture_data: Dict[str, Any]) -> None:
        # 'Attributes' is also a User's Manual chapter title
        node = DocumentationNavigator(fixture_data).resolve('Attributes')

        assert node is not None and node.url.endswith('core_Attributes.htm')

    def test_object_beats_sample_category_id(self, fixture_data: Dict[str, Any]) -> None:
        node = DocumentationNavigator(fixture_data).resolve('Drawing')

        assert node is not None and node.url.endswith('drawing_Drawing.htm')

    @pytest.mark.parametrize('query, url', [
        ('Drawing.name', 'drawing_Drawing_name.htm'),
        ('Drawing_name', 'drawing_Drawing_name.htm'),
        ('drawing.Drawing', 'drawing_Drawing.htm'),
        ('drawing.Drawing.name', 'drawing_Drawing_name.htm'),
        # 'Arc' is an object in drawing; capitalised 'Drawing' still means the object
        ('Drawing.arc', 'drawing_Drawing_arc.htm'),
        ('drawing.arc', 'drawing_Arc.htm'),
    ])
    def test_object_named_like_its_namespace(self, fixture_data: Dict[str, Any],
                                             query: str, url: str) -> None:
        node = DocumentationNavigator(fixture_data).resolve(query)

        assert node is not None and node.url == API_BASE + url

    def test_ambiguous_name_is_an_error(self, fixture_data: Dict[str, Any]) -> None:
        with pytest.raises(AmbiguousNameError) as excinfo:
            DocumentationNavigator(fixture_data).resolve('Arc')

        assert 'drawing.Arc' in str(excinfo.value) and 'electron.Arc' in str(excinfo.value)

    def test_namespace_disambiguates(self, fixture_data: Dict[str, Any]) -> None:
        node = DocumentationNavigator(fixture_data).resolve('electron.Arc')

        assert node is not None and node.url.endswith('electron_Arc.htm')

    def test_title_lookup_prefers_api_book(self, fixture_data: Dict[str, Any]) -> None:
        data = copy.deepcopy(fixture_data)
        # A user-docs page titled 'Index', in a book before the API book
        data['books'][2]['children'].append({
            'id': 'SLD-INDEX', 'ttl': 'Index', 'ln': '/cloudhelp/ENU/Fusion-Model/files/Index.htm'})

        node = DocumentationNavigator(data).resolve('Index')

        assert node is not None and node.id == 'GUID-A587DCD9-42AA-4AD5-AC7C-0E84798CBCB1'

    def test_title_lookup_reaches_user_docs(self, fixture_data: Dict[str, Any]) -> None:
        node = DocumentationNavigator(fixture_data).resolve('Fillet reference')

        assert node is not None and node.id == 'SLD-REF-FILLET'

    def test_plain_id_still_resolves(self, fixture_data: Dict[str, Any]) -> None:
        node = DocumentationNavigator(fixture_data).resolve('FT-OPEN')

        assert node is not None and node.title == 'Open the Fusion web client'


class TestRefreshOnMiss:
    """A lookup that misses re-downloads the toctree, unless the cache is new."""

    @staticmethod
    def _navigator_with_cache(tmp_path: Any, data: Dict[str, Any],
                              age_seconds: float) -> DocumentationNavigator:
        cache_file = tmp_path / 'toctree.json'
        cache_file.write_text(json.dumps(data))
        stamp = time.time() - age_seconds
        os.utime(cache_file, (stamp, stamp))
        with patch('fusion_apidocs.core.user_cache_dir', return_value=str(tmp_path)):
            return DocumentationNavigator()

    @staticmethod
    def _stale_data(fixture_data: Dict[str, Any]) -> Dict[str, Any]:
        data = copy.deepcopy(fixture_data)
        del data['books'][API_BOOK]
        return data

    def test_miss_on_old_cache_refreshes(self, tmp_path: Any, fixture_data: Dict[str, Any]) -> None:
        navigator = self._navigator_with_cache(tmp_path, self._stale_data(fixture_data), 86400)

        with patch.object(DocumentationCache, 'download_toctree',
                          return_value=fixture_data) as download:
            node = navigator.resolve('FilletEdgeSetInputs')

        download.assert_called_once()
        assert node is not None and node.id == FILLET_INPUTS_GUID

    def test_miss_while_offline_is_a_miss(self, tmp_path: Any, fixture_data: Dict[str, Any]) -> None:
        navigator = self._navigator_with_cache(tmp_path, fixture_data, 86400)

        with patch.object(DocumentationCache, 'download_toctree',
                          side_effect=requests.ConnectionError('offline')):
            assert navigator.resolve('nonexistent') is None

    def test_miss_on_new_cache_does_not_refresh(self, tmp_path: Any,
                                                fixture_data: Dict[str, Any]) -> None:
        navigator = self._navigator_with_cache(tmp_path, self._stale_data(fixture_data), 60)

        with patch.object(DocumentationCache, 'download_toctree') as download:
            assert navigator.resolve('FilletEdgeSetInputs') is None

        download.assert_not_called()

    def test_hit_does_not_refresh(self, tmp_path: Any, fixture_data: Dict[str, Any]) -> None:
        navigator = self._navigator_with_cache(tmp_path, fixture_data, 86400)

        with patch.object(DocumentationCache, 'download_toctree') as download:
            assert navigator.resolve('FilletEdgeSetInputs') is not None

        download.assert_not_called()

    def test_explicit_data_never_refreshes(self, fixture_data: Dict[str, Any]) -> None:
        with patch.object(DocumentationCache, 'download_toctree') as download:
            assert DocumentationNavigator(fixture_data).resolve('nonexistent') is None

        download.assert_not_called()
