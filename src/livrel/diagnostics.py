"""Structured diagnostics for Livrel validation."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path
from typing import Any, Literal

import yaml

Severity = Literal["error", "warning"]


@dataclass(frozen=True)
class DiagnosticLocation:
    """An optional source location attached to a diagnostic."""

    file: Path
    line: int | None = None
    column: int | None = None


@dataclass(frozen=True)
class Diagnostic:
    """A stable validation finding."""

    code: str
    severity: Severity
    message: str
    location: DiagnosticLocation | None = None
    parameters: Mapping[str, object] | None = None


@dataclass(frozen=True)
class ValidationResult:
    """The diagnostics and aggregate status produced by validation."""

    diagnostics: tuple[Diagnostic, ...]

    @property
    def error_count(self) -> int:
        """Return the number of error diagnostics."""
        return sum(diagnostic.severity == "error" for diagnostic in self.diagnostics)

    @property
    def warning_count(self) -> int:
        """Return the number of warning diagnostics."""
        return sum(diagnostic.severity == "warning" for diagnostic in self.diagnostics)

    @property
    def valid(self) -> bool:
        """Return whether no error diagnostics were found."""
        return self.error_count == 0

    def is_blocking(self, strict: bool = False) -> bool:
        """Return whether diagnostics should cause a validation failure."""
        return not self.valid or (strict and self.warning_count > 0)

    def as_dict(self, strict: bool = False) -> dict[str, object]:
        """Return a stable machine-readable representation."""
        return {
            "valid": self.valid,
            "blocking": self.is_blocking(strict),
            "counts": {"errors": self.error_count, "warnings": self.warning_count},
            "diagnostics": [
                _diagnostic_dict(diagnostic) for diagnostic in self.diagnostics
            ],
        }

    def to_json(self, strict: bool = False) -> str:
        """Serialize the validation result as deterministic JSON."""
        return json.dumps(
            self.as_dict(strict), ensure_ascii=False, indent=2, sort_keys=True
        )


def diagnostic(
    code: str,
    *,
    location: DiagnosticLocation | None = None,
    **parameters: object,
) -> Diagnostic:
    """Create a diagnostic from a centrally defined code."""
    definition = _definitions().get(code)
    if definition is None:
        raise ValueError(f"Unknown diagnostic code: {code}")
    severity = definition["severity"]
    message = definition["message"].format(**parameters)
    return Diagnostic(
        code=code,
        severity=severity,
        message=message,
        location=location,
        parameters=parameters or None,
    )


def render_diagnostics(result: ValidationResult) -> str:
    """Render diagnostics for the human-oriented CLI output."""
    if not result.diagnostics:
        return "Manifest is valid."
    lines = [_render_diagnostic(item) for item in result.diagnostics]
    lines.append(f"{result.error_count} error(s), {result.warning_count} warning(s).")
    if result.valid:
        lines.append("Manifest is valid.")
    return "\n".join(lines)


def _definitions() -> dict[str, dict[str, str]]:
    resource = files("livrel.resources").joinpath("diagnostics.yaml")
    data = yaml.safe_load(resource.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Diagnostic definitions must be a mapping.")
    definitions: dict[str, dict[str, str]] = {}
    for code, definition in data.items():
        if (
            not isinstance(code, str)
            or not isinstance(definition, dict)
            or definition.get("severity") not in {"error", "warning"}
            or not isinstance(definition.get("message"), str)
        ):
            raise ValueError("Invalid diagnostic definition.")
        definitions[code] = {
            "severity": definition["severity"],
            "message": definition["message"],
        }
    return definitions


def _diagnostic_dict(diagnostic: Diagnostic) -> dict[str, Any]:
    location = None
    if diagnostic.location is not None:
        location = {
            "file": diagnostic.location.file.as_posix(),
            "line": diagnostic.location.line,
            "column": diagnostic.location.column,
        }
    return {
        "code": diagnostic.code,
        "severity": diagnostic.severity,
        "message": diagnostic.message,
        "location": location,
        "parameters": dict(diagnostic.parameters or {}),
    }


def _render_diagnostic(diagnostic: Diagnostic) -> str:
    location = ""
    if diagnostic.location is not None:
        line = (
            f":{diagnostic.location.line}"
            if diagnostic.location.line is not None
            else ""
        )
        location = f"{diagnostic.location.file}{line}: "
    return (
        f"{location}{diagnostic.severity.upper()} {diagnostic.code}: "
        f"{diagnostic.message}"
    )
