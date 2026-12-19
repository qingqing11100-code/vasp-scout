"""Parsers for VASP OUTCAR / OSZICAR / INCAR and PBS qstat output.

Everything here is pure standard library and read-only: the tool never
submits, cancels, or modifies a calculation.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

_FLOAT = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[Ee][-+]?\d+)?"

_TOTEN_RE = re.compile(rf"free\s+energy\s+TOTEN\s*=\s*({_FLOAT})")
_FERMI_RE = re.compile(rf"E-fermi\s*:\s*({_FLOAT})")
_MAG_RE = re.compile(rf"number of electron\s+{_FLOAT}\s+magnetization\s+({_FLOAT})")
_FORCE_RE = re.compile(rf"FORCES:\s+max atom,\s+RMS\s+({_FLOAT})\s+({_FLOAT})")
_IONIC_RE = re.compile(r"Iteration\s+(\d+)\(\s*(\d+)\)")
_PARAM_RE = re.compile(
    r"^\s*(ENCUT|ISPIN|IBRION|NSW|ISMEAR|EDIFFG|LSORBIT|ICHARG)\s*=\s*(\S+)",
    re.MULTILINE,
)
_OSZICAR_F_RE = re.compile(
    rf"^\s*(\d+)\s+F=\s*({_FLOAT})\s+E0=\s*({_FLOAT})\s+d\s*E\s*=\s*({_FLOAT})"
    rf"(?:\s+mag=\s*({_FLOAT}))?",
    re.MULTILINE,
)

_ERROR_PATTERNS = {
    "ZBRENT": "ZBRENT bracketing error (often a bad ionic step / EDIFFG issue)",
    "Error EDDDAV": "EDDDAV diagonalisation error",
    "Error EDDRMM": "EDDRMM error",
    "VERY BAD NEWS": "VASP reported VERY BAD NEWS",
    "POSCAR file is empty": "POSCAR missing or empty",
    "internal error in subroutine": "internal VASP subroutine error",
}


@dataclass
class CalcSummary:
    path: str
    status: str = "unknown"  # converged | finished | running_or_incomplete | error | no_output
    final_energy_ev: float | None = None
    fermi_ev: float | None = None
    magnetization: float | None = None
    max_force_ev_per_angstrom: float | None = None
    rms_force_ev_per_angstrom: float | None = None
    ionic_steps: int = 0
    electronic_steps_last: int | None = None
    parameters: dict[str, str] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def _read_text(path: Path) -> str:
    try:
        return path.read_text(errors="replace")
    except OSError:
        return ""


def parse_outcar(text: str) -> dict:
    """Extract the headline numbers from OUTCAR text."""
    result: dict = {"parameters": {}, "errors": []}

    toten = _TOTEN_RE.findall(text)
    if toten:
        result["final_energy_ev"] = float(toten[-1])

    fermi = _FERMI_RE.findall(text)
    if fermi:
        result["fermi_ev"] = float(fermi[-1])

    mag = _MAG_RE.findall(text)
    if mag:
        result["magnetization"] = float(mag[-1])

    forces = _FORCE_RE.findall(text)
    if forces:
        result["max_force_ev_per_angstrom"] = float(forces[-1][0])
        result["rms_force_ev_per_angstrom"] = float(forces[-1][1])

    iterations = _IONIC_RE.findall(text)
    if iterations:
        result["ionic_steps"] = int(iterations[-1][0])
        result["electronic_steps_last"] = int(iterations[-1][1])

    for key, value in _PARAM_RE.findall(text):
        result["parameters"][key] = value

    result["ionic_converged"] = "reached required accuracy" in text
    result["normal_end"] = "General timing and accounting informations" in text

    for marker, description in _ERROR_PATTERNS.items():
        if marker in text:
            result["errors"].append(description)

    return result


def parse_oszicar(text: str) -> list[dict]:
    """Return one entry per ionic step recorded in OSZICAR."""
    steps = []
    for step, energy, e0, de, mag in _OSZICAR_F_RE.findall(text):
        steps.append(
            {
                "step": int(step),
                "energy_ev": float(energy),
                "e0_ev": float(e0),
                "de_ev": float(de),
                "magnetization": float(mag) if mag else None,
            }
        )
    return steps


def parse_incar(text: str) -> dict[str, str]:
    """Parse INCAR tags (comments stripped, last value wins)."""
    tags: dict[str, str] = {}
    for raw_line in text.splitlines():
        line = raw_line.split("#")[0].split("!")[0].strip()
        if "=" not in line:
            continue
        for part in line.split(";"):
            if "=" not in part:
                continue
            key, _, value = part.partition("=")
            key = key.strip().upper()
            value = value.strip()
            if key:
                tags[key] = value
    return tags


def lint_incar(tags: dict[str, str]) -> list[str]:
    """A few cheap sanity checks that catch common INCAR mistakes."""
    warnings: list[str] = []

    def as_float(key: str) -> float | None:
        try:
            return float(tags[key].split()[0])
        except (KeyError, ValueError, IndexError):
            return None

    def as_int(key: str) -> int | None:
        value = as_float(key)
        return int(value) if value is not None else None

    if "ENCUT" not in tags:
        warnings.append("ENCUT not set explicitly; the POTCAR default will be used")
    ismear, sigma = as_int("ISMEAR"), as_float("SIGMA")
    if ismear == -5 and sigma not in (None, 0.0):
        warnings.append("ISMEAR=-5 (tetrahedron) with SIGMA set; SIGMA is ignored")
    if ismear is not None and ismear >= 0 and sigma is not None and sigma > 0.2:
        warnings.append(f"SIGMA={sigma} is large; energies may not be comparable")
    ibrion, nsw = as_int("IBRION"), as_int("NSW")
    if ibrion in (1, 2, 3) and (nsw is None or nsw == 0):
        warnings.append("IBRION requests relaxation but NSW is 0/unset")
    if ibrion == -1 and nsw not in (None, 0):
        warnings.append("IBRION=-1 (static) with NSW>0; ionic steps will not move atoms")
    if as_int("ISPIN") == 2 and "MAGMOM" not in tags:
        warnings.append("ISPIN=2 without MAGMOM; default initial moments will be used")
    if tags.get("LSORBIT", "").upper().startswith("T") and as_int("ISPIN") == 2:
        warnings.append("LSORBIT with ISPIN=2: SOC runs usually use ISPIN=1 + MAGMOM direction")
    return warnings


def summarise_calc(directory: Path) -> CalcSummary:
    """Summarise one calculation directory."""
    summary = CalcSummary(path=str(directory))
    outcar = directory / "OUTCAR"
    oszicar = directory / "OSZICAR"
    incar = directory / "INCAR"

    if incar.is_file():
        summary.warnings.extend(lint_incar(parse_incar(_read_text(incar))))

    if not outcar.is_file() and not oszicar.is_file():
        summary.status = "no_output"
        return summary

    parsed: dict = {}
    if outcar.is_file():
        parsed = parse_outcar(_read_text(outcar))
        summary.final_energy_ev = parsed.get("final_energy_ev")
        summary.fermi_ev = parsed.get("fermi_ev")
        summary.magnetization = parsed.get("magnetization")
        summary.max_force_ev_per_angstrom = parsed.get("max_force_ev_per_angstrom")
        summary.rms_force_ev_per_angstrom = parsed.get("rms_force_ev_per_angstrom")
        summary.ionic_steps = parsed.get("ionic_steps", 0)
        summary.electronic_steps_last = parsed.get("electronic_steps_last")
        summary.parameters = parsed.get("parameters", {})
        summary.errors = parsed.get("errors", [])

    if oszicar.is_file():
        steps = parse_oszicar(_read_text(oszicar))
        if steps:
            summary.ionic_steps = max(summary.ionic_steps, steps[-1]["step"])
            if summary.final_energy_ev is None:
                summary.final_energy_ev = steps[-1]["energy_ev"]
            if summary.magnetization is None:
                summary.magnetization = steps[-1]["magnetization"]

    if summary.errors:
        summary.status = "error"
    elif parsed.get("ionic_converged"):
        summary.status = "converged"
    elif parsed.get("normal_end"):
        summary.status = "finished"
    else:
        summary.status = "running_or_incomplete"
    return summary


def find_calc_dirs(root: Path) -> list[Path]:
    """Find directories that look like VASP calculations under *root*."""
    if (root / "OUTCAR").is_file() or (root / "OSZICAR").is_file() or (root / "INCAR").is_file():
        return [root]
    found = set()
    for marker in ("OUTCAR", "OSZICAR"):
        for path in root.rglob(marker):
            found.add(path.parent)
    return sorted(found)


_QSTAT_RE = re.compile(
    r"^(?P<job>\S+)\s+(?P<name>\S+)\s+(?P<user>\S+)\s+(?P<time>\S+)\s+(?P<state>[A-Z])\s+(?P<queue>\S+)",
    re.MULTILINE,
)


def parse_qstat(text: str) -> list[dict]:
    """Parse `qstat -a`-style output into job dicts (read-only)."""
    jobs = []
    for match in _QSTAT_RE.finditer(text):
        job = match.groupdict()
        if job["job"].lower().startswith("job"):
            continue
        jobs.append(job)
    return jobs


def summarise_qstat(jobs: list[dict]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for job in jobs:
        counts[job["state"]] = counts.get(job["state"], 0) + 1
    return counts
