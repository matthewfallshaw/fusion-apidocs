#!/usr/bin/env python3
"""Fusion 360 API documentation navigator CLI."""

import argparse
import os
import sys

import requests

from .api_content_extractor import extract_content
from .core import AmbiguousNameError, DocumentationCache, DocumentationNavigator


def main() -> int:
    """Main entry point for the apidocs console script."""
    parser = argparse.ArgumentParser(
        prog='fusion-apidocs',
        description='Navigate Fusion 360 API documentation'
    )

    parser.add_argument('-v', '--verbose', action='store_true',
                       help='Show column headers')
    parser.add_argument('--show-urls', action='store_true',
                       help='Include full URLs in output')
    parser.add_argument('--language', choices=['python', 'cpp'], default='python',
                       help='For show command: filter to python|cpp (default: python)')

    subparsers = parser.add_subparsers(dest='command', help='Commands')

    # List command
    list_parser = subparsers.add_parser('list', help='List children of the specified node')
    list_parser.add_argument('node_id', help='Node ID or title to list children of')

    # Show command
    show_parser = subparsers.add_parser('show', help='Show documentation content for node')
    show_parser.add_argument(
        'node_id',
        help='Node ID, API name (Object, Object.member, fusion.Object), or page title')

    # Update command
    subparsers.add_parser('update', help='Update documentation (always downloads)')

    # Shortcuts
    subparsers.add_parser('reference', help='List API objects')
    subparsers.add_parser('manual', help='List User\'s Manual')
    subparsers.add_parser('examples', help='List API Examples')

    args = parser.parse_args()

    try:
        # Handle update command first
        if args.command == 'update':
            cache = DocumentationCache()
            cache.download_toctree()
            print("Documentation cache updated successfully.")
            return 0

        # Create navigator
        navigator = DocumentationNavigator()

        # Handle different commands
        if args.command is None:
            # List all documentation books (root nodes)
            nodes = navigator.list_root_nodes()
            output = navigator.format_output(nodes, args.show_urls, args.verbose)
            print(output)

        elif args.command == 'list':
            # List children of specified node
            nodes = navigator.list_children(args.node_id)
            if not nodes:
                print(f"No children found for node: {args.node_id}", file=sys.stderr)
                return 1
            output = navigator.format_output(nodes, args.show_urls, args.verbose)
            print(output)

        elif args.command == 'show':
            # Show content for specified node
            node = navigator.resolve(args.node_id)
            if node is None:
                print(f"Node not found: {args.node_id}", file=sys.stderr)
                return 1

            if not node.url:
                print(f"No URL available for node: {args.node_id}", file=sys.stderr)
                return 1

            full_url = node.full_url(navigator.base_url)
            if args.show_urls:
                print(f"URL: {full_url}\n\n")
            try:
                content = extract_content(full_url, args.language)
            except requests.HTTPError as e:
                if e.response is not None and e.response.status_code == 404:
                    print(f"Page not found (HTTP 404): {full_url}", file=sys.stderr)
                    return 1
                raise
            print(content)

            # If node has children, list them at the end
            if node.has_children():
                print("\n---\n\n## Related Documentation\n")
                children_output = navigator.format_output(node.children, args.show_urls, False)
                print(children_output)

        elif args.command == 'reference':
            # Shortcut to list API objects
            nodes = [obj.node for obj in navigator.api_objects()]
            if not nodes:
                print("Reference node not found", file=sys.stderr)
                return 1
            output = navigator.format_output(nodes, args.show_urls, args.verbose)
            print(output)

        elif args.command == 'manual':
            # Shortcut to list User's Manual
            node = navigator.get_shortcut('manual')
            if node is None:
                print("Manual node not found", file=sys.stderr)
                return 1
            nodes = node.children
            output = navigator.format_output(nodes, args.show_urls, args.verbose)
            print(output)

        elif args.command == 'examples':
            # Shortcut to list API Examples
            node = navigator.get_shortcut('examples')
            if node is None:
                print("Examples node not found", file=sys.stderr)
                return 1
            nodes = node.children
            output = navigator.format_output(nodes, args.show_urls, args.verbose)
            print(output)

        else:
            parser.print_help()
            return 1

        return 0

    except AmbiguousNameError as e:
        print(str(e), file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    except BrokenPipeError:
        # Reader (e.g. `head`) closed the pipe. Point stdout at devnull so the
        # interpreter's exit-time flush doesn't raise again (see Python's signal docs).
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 1
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
