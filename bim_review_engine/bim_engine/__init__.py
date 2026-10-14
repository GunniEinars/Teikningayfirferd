"""Package init for the BIM drawing ingestion engine."""

from .constants import ENGINE_VERSION, SCHEMA_VERSION

__version__ = ENGINE_VERSION
__all__ = ["ENGINE_VERSION", "SCHEMA_VERSION", "__version__"]
