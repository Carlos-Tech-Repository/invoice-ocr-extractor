"""Errors whose messages are safe to show in the local web UI."""


class AppError(Exception):
    """Base class for expected application failures."""


class ConfigurationError(AppError):
    """A required local setting or API key is missing or invalid."""


class UnsupportedDocumentError(AppError):
    """The uploaded file is outside the supported document contract."""


class VisionError(AppError):
    """The configured vision provider could not read a document."""


class ExtractionError(AppError):
    """LangExtract could not create a usable structured extraction."""
