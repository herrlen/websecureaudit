"""webaudit – Audit-Werkzeug für Webanwendungen.

Prüft Sicherheit, Aktualität, SEO- und GEO-Optimierung, erzeugt einen
Phasenplan mit Kostenindikation und ein ausführbares Arbeitspaket, mit dem
Claude die Befunde weitgehend automatisiert behebt.
"""

# Die Version steht nur in pyproject.toml. Sie hier ein zweites Mal zu
# pflegen, ging am 2026-08-20 schief: pip installierte 1.11.0, der Bericht
# wies 1.10.0 aus. Der Fallback greift nur, wenn das Paket nicht installiert
# ist, sondern direkt aus dem Quellverzeichnis importiert wird.
def _version() -> str:
    from importlib.metadata import PackageNotFoundError, version
    try:
        return version("webaudit")
    except PackageNotFoundError:
        pass
    # Direkt aus dem Quellverzeichnis gestartet: dann steht die Wahrheit
    # nebenan in pyproject.toml. Bewusst mit einem regulaeren Ausdruck statt
    # tomllib – das gibt es erst ab Python 3.11.
    import pathlib
    import re
    datei = pathlib.Path(__file__).resolve().parents[1] / "pyproject.toml"
    try:
        treffer = re.search(r'^version\s*=\s*"([^"]+)"',
                            datei.read_text(encoding="utf-8"), re.M)
        if treffer:
            return treffer.group(1)
    except OSError:
        pass
    return "0.0.0+unbekannt"


__version__ = _version()

from .config import Config  # noqa: E402
from .models import Category, Finding, ScanResult, Severity  # noqa: E402

__all__ = ["Config", "Finding", "ScanResult", "Severity", "Category",
           "scan", "__version__"]


def scan(target, config=None, progress=None):
    """Bequemer Einstieg: `from webaudit import scan`."""
    from .scanner import scan as _scan
    return _scan(target, config, progress)
