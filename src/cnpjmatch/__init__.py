"""CNPJMatch public API."""

from ._core import Candidate, MatchResult, Record, Report, match, normalize_cnpj
from ._io import Columns, load_records
from ._version import __version__

__all__ = [
    "Candidate",
    "Columns",
    "MatchResult",
    "Record",
    "Report",
    "__version__",
    "load_records",
    "match",
    "normalize_cnpj",
]
