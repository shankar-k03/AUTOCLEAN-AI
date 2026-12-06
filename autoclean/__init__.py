"""AutoClean AI core engine (UI-independent)."""
from .cleaning import CleaningOptions, CleaningResult, OperationLog, clean_dataframe
from .io import DatasetLoadError, LoadedDataset, load_dataset, list_sheets
from .profiling import QualityReport, build_quality_report

__version__ = "2.0.0-dev"
__all__ = [
    "CleaningOptions", "CleaningResult", "OperationLog", "clean_dataframe",
    "DatasetLoadError", "LoadedDataset", "load_dataset", "list_sheets",
    "QualityReport", "build_quality_report",
]
