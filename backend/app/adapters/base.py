"""Base adapter interface for all SolSense solar data sources."""
from abc import ABC, abstractmethod


class BaseSolarAdapter(ABC):
    """Abstract base class for solar data source adapters."""

    source_type: str = None

    @abstractmethod
    def to_canonical(self, raw_data, plant_id, **kwargs):
        """Convert raw source-specific data into a canonical solar reading dict."""
        raise NotImplementedError
