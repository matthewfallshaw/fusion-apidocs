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

## Intended Use

Autodesk provides Fusion 360 API documentation as a [CHM file](https://help.autodesk.com/cloudhelp/ENU/Fusion-360-API/ExtraFiles/FusionAPI.chm), which is… CHM!? … who?… regardless, it's nearly impossible for language models to access or search programmatically.

This tool solves that problem by:

- Providing fast command-line navigation of the documentation tree
- Extracting clean markdown from documentation pages

## Usage

Run `fusion-apidocs --help` for usage information.
