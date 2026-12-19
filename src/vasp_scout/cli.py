"""Command line interface for vasp-scout."""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from pathlib import Path

from . import __version__
from .parser import find_calc_dirs, parse_qstat, summarise_calc, summarise_qstat

_COLUMNS = [
    "path", "status", "final_energy_ev", "fermi_ev", "magnetization",
    "max_force_ev_per_angstrom", "rms_force_ev_per_angstrom", "ionic_steps",
]


def _cmd_scan(args: argparse.Namespace) -> int:
    root = Path(args.path)
    if not root.exists():
        print(f"error: {root} does not exist", file=sys.stderr)
        return 2
    summaries = [summarise_calc(d) for d in find_calc_dirs(root)]
    if args.status:
        summaries = [s for s in summaries if s.status == args.status]

    if args.format == "json":
        print(json.dumps([s.to_dict() for s in summaries], indent=2, ensure_ascii=False))
    elif args.format == "csv":
        buffer = io.StringIO()
        writer = csv.DictWriter(buffer, fieldnames=_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        for summary in summaries:
            writer.writerow(summary.to_dict())
        print(buffer.getvalue(), end="")
    else:
        if not summaries:
            print("No VASP calculation directories found.")
            return 0
        for s in summaries:
            energy = f"{s.final_energy_ev:.6f} eV" if s.final_energy_ev is not None else "-"
            force = (
                f"Fmax={s.max_force_ev_per_angstrom:.4f} eV/A"
                if s.max_force_ev_per_angstrom is not None else "Fmax=-"
            )
            print(f"{s.status:<24} steps={s.ionic_steps:<4} E={energy:<16} {force:<18} {s.path}")
            for error in s.errors:
                print(f"    error: {error}")
            for warning in s.warnings:
                print(f"    warn:  {warning}")
        counts: dict[str, int] = {}
        for s in summaries:
            counts[s.status] = counts.get(s.status, 0) + 1
        print("\n" + ", ".join(f"{k}: {v}" for k, v in sorted(counts.items())))
    return 0


def _cmd_qstat(args: argparse.Namespace) -> int:
    text = Path(args.file).read_text(errors="replace") if args.file else sys.stdin.read()
    jobs = parse_qstat(text)
    if args.user:
        jobs = [j for j in jobs if j["user"] == args.user]
    if args.format == "json":
        print(json.dumps(jobs, indent=2, ensure_ascii=False))
        return 0
    for job in jobs:
        print(f"{job['state']}  {job['job']:<18} {job['user']:<12} {job['queue']:<12} {job['name']}")
    counts = summarise_qstat(jobs)
    if counts:
        print("\n" + ", ".join(f"{k}: {v}" for k, v in sorted(counts.items())))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="vasp-scout",
        description="Read-only inspection of VASP runs and PBS queues.",
    )
    parser.add_argument("--version", action="version", version=f"vasp-scout {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    scan = sub.add_parser("scan", help="summarise calculation directories")
    scan.add_argument("path", nargs="?", default=".", help="directory to scan (default: .)")
    scan.add_argument("--format", choices=["text", "json", "csv"], default="text")
    scan.add_argument(
        "--status",
        choices=["converged", "finished", "running_or_incomplete", "error", "no_output"],
        help="only show calculations with this status",
    )
    scan.set_defaults(func=_cmd_scan)

    qstat = sub.add_parser("qstat", help="summarise saved `qstat -a` output")
    qstat.add_argument("file", nargs="?", help="file with qstat output (default: stdin)")
    qstat.add_argument("--user", help="only show this user's jobs")
    qstat.add_argument("--format", choices=["text", "json"], default="text")
    qstat.set_defaults(func=_cmd_qstat)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
