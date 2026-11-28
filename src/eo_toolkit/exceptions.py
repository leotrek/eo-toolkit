"""Stable exception hierarchy for library and command-line callers."""


class EOToolkitError(Exception):
    """Base error for toolkit operations."""


class InvalidEOInputError(EOToolkitError):
    """Input is missing, unreadable, or has invalid band/window selections."""


class UnsupportedDataFormatError(EOToolkitError):
    """A readable dataset is not a supported format."""


class InvalidRasterMetadataError(EOToolkitError):
    """Raster metadata is absent or inconsistent."""


class GeospatialProcessingError(EOToolkitError):
    """Raster processing or output creation failed."""
