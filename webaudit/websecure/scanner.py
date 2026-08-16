"""Prüf-Engine: wendet den Regelkatalog auf einen Projektordner an."""
from __future__ import annotations

import fnmatch
import hashlib
import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from .rules import (MANUAL_RULES, RULES, SEVERITY_LABEL, SEVERITY_ORDER, Rule)

# Verzeichnisse, die nie geprüft werden: Fremdcode, Build-Artefakte, VCS.
SKIP_DIRS = {
    ".git", ".svn", ".hg", "node_modules", "vendor", "bower_components",
    "dist", "build", "out", ".next", ".nuxt", ".svelte-kit", "__pycache__",
    ".venv", "venv", "env", ".tox", ".pytest_cache", ".mypy_cache",
    "coverage", ".cache", ".parcel-cache", ".yarn", ".pnpm-store",
    "wp-admin", "wp-includes",   # WordPress-Core: nicht unser Code
    ".idea", ".vscode", "storybook-static",
}
SKIP_FILES = re.compile(
    r"(\.min\.(js|css)$|\.map$|-min\.js$|\.bundle\.js$|package-lock\.json$|"
    r"composer\.lock$|yarn\.lock$|pnpm-lock\.yaml$|\.(png|jpe?g|gif|webp|avif|"
    r"svg|ico|woff2?|ttf|eot|otf|pdf|zip|gz|tgz|mp4|webm|mp3|wasm)$)", re.I)

MAX_FILE_BYTES = 1_500_000
SUPPRESS = re.compile(r"websecure:\s*ignore(?:\s+(WS-[A-Z0-9-]+))?", re.I)


@dataclass
class Finding:
    rule: Rule
    path: str
    line: int
    excerpt: str

    @property
    def fingerprint(self) -> str:
        normal = re.sub(r"\s+", " ", self.excerpt).strip()
        raw = f"{self.rule.id}|{self.path}|{normal}"
        return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]

    def to_dict(self) -> dict:
        return {
            "rule": self.rule.id, "title": self.rule.title,
            "severity": self.rule.severity, "group": self.rule.group,
            "path": self.path, "line": self.line,
            "excerpt": self.excerpt[:200],
            "why": self.rule.why, "fix": self.rule.fix,
            "audit_id": self.rule.audit_id,
            "fingerprint": self.fingerprint,
        }


@dataclass
class Report:
    root: str
    findings: list[Finding] = field(default_factory=list)
    files_scanned: int = 0
    files_skipped: int = 0
    suppressed: int = 0
    baselined: int = 0
    duration_s: float = 0.0

    def by_severity(self, severity: str) -> list[Finding]:
        return [f for f in self.findings if f.rule.severity == severity]

    @property
    def counts(self) -> dict[str, int]:
        return {sev: len(self.by_severity(sev))
                for sev in ("critical", "high", "medium", "low")}

    @property
    def score(self) -> int:
        """0–100. Kritische Funde wiegen so schwer, dass ein einziger reicht,
        um aus 'gut' 'handeln' zu machen."""
        weight = {"critical": 30, "high": 12, "medium": 4, "low": 1}
        abzug = sum(weight[f.rule.severity] for f in self.findings)
        return max(0, 100 - abzug)

    @property
    def grade(self) -> tuple[str, str]:
        s = self.score
        if self.counts["critical"]:
            return "E", "Kritisch – sofort handeln"
        if s >= 90:
            return "A", "Sehr gut"
        if s >= 75:
            return "B", "Gut"
        if s >= 55:
            return "C", "Befriedigend"
        if s >= 35:
            return "D", "Handlungsbedarf"
        return "E", "Kritisch – sofort handeln"

    def to_dict(self) -> dict:
        letter, label = self.grade
        return {
            "root": self.root,
            "score": self.score, "grade": letter, "grade_label": label,
            "counts": self.counts,
            "files_scanned": self.files_scanned,
            "suppressed": self.suppressed,
            "baselined": self.baselined,
            "duration_s": round(self.duration_s, 2),
            "findings": [f.to_dict() for f in self.findings],
            "manual": [{"id": i, "titel": t, "severity": s, "beschreibung": d}
                       for i, t, s, d in MANUAL_RULES],
        }


def _read_ignore(root: Path) -> list[str]:
    patterns: list[str] = []
    for name in (".websecureignore", ".gitignore"):
        f = root / name
        if not f.exists():
            continue
        for line in f.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = line.split("#")[0].strip()
            if line and not line.startswith("!"):
                patterns.append(line.rstrip("/"))
    return patterns


def _ignored(rel: str, patterns: list[str]) -> bool:
    """Greift für Dateinamen (`*.min.js`), einfache Verzeichnisnamen (`dist`)
    und Pfadpräfixe (`tests/fixtures`) gleichermaßen."""
    rel = rel.replace(os.sep, "/").lstrip("./")
    parts = rel.split("/")
    for pattern in patterns:
        pattern = pattern.replace(os.sep, "/").strip("/")
        # `**` auf fnmatch abbilden: dessen `*` überquert ohnehin `/`
        if pattern.startswith("**/"):
            pattern = pattern[3:]
        pattern = pattern.replace("/**", "/*")
        if not pattern:
            continue
        # 1) Volltreffer oder Glob auf dem gesamten relativen Pfad
        if fnmatch.fnmatch(rel, pattern) or fnmatch.fnmatch(rel, f"*/{pattern}"):
            return True
        # 2) Pfadpräfix: alles unterhalb von "tests/fixtures"
        if rel == pattern or rel.startswith(pattern + "/"):
            return True
        if fnmatch.fnmatch(rel, pattern + "/*") or fnmatch.fnmatch(rel, f"*/{pattern}/*"):
            return True
        # 3) Einzelner Pfadbestandteil, z.B. "dist" irgendwo im Baum
        if "/" not in pattern and any(fnmatch.fnmatch(p, pattern) for p in parts):
            return True
    return False


def collect_files(root: Path, extra_ignores: list[str] | None = None
                  ) -> tuple[list[Path], int]:
    ignores = _read_ignore(root) + list(extra_ignores or [])
    files: list[Path] = []
    skipped = 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [
            d for d in dirnames
            if ((d not in SKIP_DIRS and not d.startswith("."))
                or d in (".github", ".well-known", ".husky"))
            and not _ignored(
                str((Path(dirpath) / d).relative_to(root)), ignores)
        ]
        for name in filenames:
            path = Path(dirpath) / name
            rel = str(path.relative_to(root))
            if SKIP_FILES.search(name) or _ignored(rel, ignores):
                skipped += 1
                continue
            try:
                if path.stat().st_size > MAX_FILE_BYTES:
                    skipped += 1
                    continue
            except OSError:
                skipped += 1
                continue
            files.append(path)
    return files, skipped


def _suppressed(lines: list[str], idx: int, rule_id: str) -> bool:
    for candidate in (lines[idx], lines[idx - 1] if idx else ""):
        m = SUPPRESS.search(candidate)
        if m and (m.group(1) is None or m.group(1).upper() == rule_id):
            return True
    return False


def _matches_filename(rule: Rule, rel: str, name: str) -> bool:
    return any(fnmatch.fnmatch(name, g) or fnmatch.fnmatch(rel, g)
               for g in rule.globs)


def scan(root: str | Path, rules: list[Rule] | None = None,
         baseline: set[str] | None = None,
         extra_ignores: list[str] | None = None) -> Report:
    import time
    start = time.monotonic()
    root = Path(root).resolve()
    if not root.exists():
        raise FileNotFoundError(f"Pfad nicht gefunden: {root}")
    rules = rules or RULES
    baseline = baseline or set()

    report = Report(root=str(root))
    files, skipped = collect_files(root, extra_ignores)
    report.files_skipped = skipped

    # Regeln nach Art vorsortieren
    line_rules = [r for r in rules if r.pattern is not None and not r.require]
    file_rules = [r for r in rules if r.pattern is None and "dateiname" in r.tags]
    require_rules = [r for r in rules if r.require]
    project_rules = [r for r in rules if "projekt" in r.tags and not r.require]

    require_seen: dict[str, bool] = {r.id: False for r in require_rules}
    require_files: dict[str, list[str]] = {r.id: [] for r in require_rules}

    for path in files:
        rel = str(path.relative_to(root))
        name = path.name

        # 1) Regeln, die schon am Dateinamen greifen
        for rule in file_rules:
            if _matches_filename(rule, rel, name) and not (
                    rule.exempt and rule.exempt.search(rel)):
                report.findings.append(Finding(rule, rel, 0, name))

        # 2) Inhaltsregeln
        candidates = [r for r in line_rules
                      if _matches_filename(r, rel, name)]
        req_candidates = [r for r in require_rules
                          if _matches_filename(r, rel, name)]
        if not candidates and not req_candidates:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if "\x00" in text[:1024]:      # Binärdatei
            report.files_skipped += 1
            continue
        report.files_scanned += 1
        lines = text.splitlines()

        for rule in req_candidates:
            require_files[rule.id].append(rel)
            if rule.pattern and rule.pattern.search(text):
                require_seen[rule.id] = True

        for idx, line in enumerate(lines):
            if len(line) > 2000:       # generierte Zeile
                continue
            for rule in candidates:
                m = rule.pattern.search(line)
                if not m:
                    continue
                if rule.exempt and rule.exempt.search(line):
                    continue
                if rule.context and not rule.context(rel, lines, idx):
                    continue
                if _suppressed(lines, idx, rule.id):
                    report.suppressed += 1
                    continue
                report.findings.append(
                    Finding(rule, rel, idx + 1, line.strip()[:300]))

    # 3) Regeln, die das Fehlen von etwas melden
    for rule in require_rules:
        if require_files[rule.id] and not require_seen[rule.id]:
            report.findings.append(
                Finding(rule, require_files[rule.id][0], 0,
                        "Konfigurationsdatei vorhanden, aber kein "
                        "Sicherheits-Header gesetzt"))

    # 4) Projektweite Sonderregeln
    for rule in project_rules:
        if rule.id == "WS-603":
            has_pkg = (root / "package.json").exists()
            has_lock = any((root / n).exists() for n in
                           ("package-lock.json", "yarn.lock", "pnpm-lock.yaml",
                            "npm-shrinkwrap.json"))
            if has_pkg and not has_lock:
                report.findings.append(
                    Finding(rule, "package.json", 0, "Kein Lockfile gefunden"))

    # 5) Baseline anwenden
    if baseline:
        vorher = len(report.findings)
        report.findings = [f for f in report.findings
                           if f.fingerprint not in baseline]
        report.baselined = vorher - len(report.findings)

    report.findings.sort(
        key=lambda f: (-SEVERITY_ORDER[f.rule.severity], f.rule.id, f.path, f.line))
    report.duration_s = time.monotonic() - start
    return report


# --------------------------------------------------------------------- Baseline
def write_baseline(report: Report, path: str | Path) -> int:
    data = {
        "erstellt_fuer": report.root,
        "hinweis": "Bekannte, bewusst zurückgestellte Funde. Neue Funde "
                   "erscheinen weiterhin. Regelmäßig abbauen.",
        "eintraege": [
            {"fingerprint": f.fingerprint, "rule": f.rule.id,
             "path": f.path, "line": f.line, "excerpt": f.excerpt[:120]}
            for f in report.findings
        ],
    }
    Path(path).write_text(json.dumps(data, indent=2, ensure_ascii=False),
                          encoding="utf-8")
    return len(report.findings)


def read_baseline(path: str | Path) -> set[str]:
    p = Path(path)
    if not p.exists():
        return set()
    data = json.loads(p.read_text(encoding="utf-8"))
    return {e["fingerprint"] for e in data.get("eintraege", [])}
