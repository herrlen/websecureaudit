"""websecure – Entwicklerregeln aus WEBSECURE.md als prüfbarer Code.

    from websecure import scan
    bericht = scan("./mein-theme")
    print(bericht.score, bericht.counts)
"""
from .cli import __version__
from .rules import RULES, MANUAL_RULES, Rule
from .scanner import Finding, Report, scan, read_baseline, write_baseline

__all__ = ["scan", "Report", "Finding", "Rule", "RULES", "MANUAL_RULES",
           "read_baseline", "write_baseline", "__version__"]
