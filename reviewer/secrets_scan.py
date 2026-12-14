"""Secret scan with gitleaks. The report is redacted: secret values never leave this module."""
from __future__ import annotations

import json
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Hit:
    rule: str
    file: str


class GitleaksScanner:
    def __init__(self, binary: str = "gitleaks"):
        self.binary = binary

    def scan_text(self, name: str, text: str) -> list[Hit]:
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "scan.txt").write_text(text, encoding="utf-8")
            report = Path(tmp, "report.json")
            proc = subprocess.run(
                [self.binary, "dir", tmp, "--no-banner", "--redact",
                 "--report-format", "json", "--report-path", str(report)],
                capture_output=True, text=True, timeout=60,
            )
            if proc.returncode not in (0, 1):  # 1 = leaks found
                raise RuntimeError(f"gitleaks failed (exit {proc.returncode})")
            if not report.exists():
                return []
            data = json.loads(report.read_text(encoding="utf-8") or "[]")
            return [Hit(rule=d.get("RuleID", "unknown"), file=name) for d in data]
