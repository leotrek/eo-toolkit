"""Metadata-only command-line inspection."""

import json
from enum import StrEnum
from pathlib import Path
from typing import Annotated

import typer

from eo_toolkit import __version__
from eo_toolkit.exceptions import EOToolkitError, GeospatialProcessingError
from eo_toolkit.io import read_metadata

app = typer.Typer(no_args_is_help=True, help="Lightweight Earth Observation raster utilities.")


class OutputFormat(StrEnum):
    """Supported metadata renderings."""

    text = "text"
    json = "json"


def version_callback(value: bool) -> None:
    if value:
        typer.echo(f"eo-toolkit {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: Annotated[
        bool,
        typer.Option(
            "--version", callback=version_callback, is_eager=True, help="Show package version."
        ),
    ] = False,
) -> None:
    """Inspect geospatial rasters without loading pixels."""


@app.command("inspect")
def inspect_raster(
    path: Path,
    output_format: Annotated[OutputFormat, typer.Option("--format")] = OutputFormat.text,
) -> None:
    """Display GeoTIFF metadata; exit 2 on invalid input, 1 on processing failure."""
    try:
        metadata = read_metadata(path).to_dict()
    except EOToolkitError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1 if isinstance(exc, GeospatialProcessingError) else 2) from exc
    if output_format == OutputFormat.json:
        typer.echo(json.dumps(metadata, indent=2, allow_nan=False))
    else:
        for key, value in metadata.items():
            typer.echo(f"{key}: {value}")


if __name__ == "__main__":
    app()
