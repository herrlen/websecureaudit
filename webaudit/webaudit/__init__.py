"""webaudit – Audit-Werkzeug für Webanwendungen.

Prüft Sicherheit, Aktualität, SEO- und GEO-Optimierung, erzeugt einen
Phasenplan mit Kostenindikation und ein ausführbares Arbeitspaket, mit dem
Claude die Befunde weitgehend automatisiert behebt.
"""

__version__ = "1.10.0"

from .config import Config  # noqa: E402
from .models import Category, Finding, ScanResult, Severity  # noqa: E402

__all__ = ["Config", "Finding", "ScanResult", "Severity", "Category",
           "scan", "__version__"]


def scan(target, config=None, progress=None):
    """Bequemer Einstieg: `from webaudit import scan`."""
    from .scanner import scan as _scan
    return _scan(target, config, progress)
