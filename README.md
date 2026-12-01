# API Documentation Tools

A command-line tool for navigating and extracting Fusion 360 API documentation, designed to make the documentation accessible to language models and developers.

## Installation

Add as a development dependency to your `pyproject.toml`:

```toml
[project.optional-dependencies]
dev = [
    "fusion-apidocs @ git+https://github.com/matthewfallshaw/fusion-apidocs.git",
    # ... other dev dependencies
]
```

Then install with:

```bash
pip install -e ".[dev]"
```

For more information about `pyproject.toml` configuration, see the [Python Packaging User Guide](https://packaging.python.org/en/latest/guides/writing-pyproject-toml/).

### Use without installing

Run it from a checkout of this repo, from any working directory:

```bash
uv run --directory path/to/fusion-apidocs fusion-apidocs show Sketch.modelToSketchSpace
```

This runs the checkout's current source, so a `git pull` takes effect immediately. Don't use `uvx --from path/to/fusion-apidocs` instead: it keeps running the first build it made, even with `--refresh`.

## Intended Use

Autodesk provides Fusion 360 API documentation as a [CHM file](https://help.autodesk.com/cloudhelp/ENU/Fusion-360-API/ExtraFiles/FusionAPI.chm), which is… CHM!? … who?… regardless, it's nearly impossible for language models to access or search programmatically.

This tool solves that problem by:

- Providing fast command-line navigation of the documentation tree
- Extracting clean markdown from documentation pages

## Usage

Run `fusion-apidocs --help` for usage information.

```bash
fusion-apidocs reference                       # list every API object
fusion-apidocs show FilletEdgeSetInputs        # an object's page
fusion-apidocs show FilletEdgeSetInputs.count  # a member's page (or FilletEdgeSetInputs_count)
fusion-apidocs show drawing.Arc                # qualify names that exist in several namespaces
fusion-apidocs show GUID-BB0FE998-ED8A-40F3-AD64-409A6E9E2D82
fusion-apidocs list "Design (core & fusion)"   # nodes without an id can be named by title
```

`show` and `list` take a node id, an API name (optionally prefixed `adsk.fusion.` or `fusion.`), or a page title; titles in the Fusion API book win over the user docs. If a lookup finds nothing and the cached docs index is over an hour old, it is re-downloaded and the lookup retried.

## Development

```bash
uv run --extra dev pytest
```
