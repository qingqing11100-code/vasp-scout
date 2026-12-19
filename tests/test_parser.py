import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from vasp_scout.parser import (  # noqa: E402
    lint_incar,
    parse_incar,
    parse_oszicar,
    parse_outcar,
    parse_qstat,
    summarise_calc,
    summarise_qstat,
)

FIXTURE = Path(__file__).parent / "fixtures" / "sample_calc"


def test_parse_outcar():
    parsed = parse_outcar((FIXTURE / "OUTCAR").read_text())
    assert parsed["final_energy_ev"] == -123.5
    assert parsed["fermi_ev"] == 4.3
    assert parsed["magnetization"] == 3.48
    assert parsed["max_force_ev_per_angstrom"] == 0.012345
    assert parsed["rms_force_ev_per_angstrom"] == 0.00321
    assert parsed["ionic_steps"] == 2
    assert parsed["ionic_converged"] is True
    assert parsed["parameters"]["ENCUT"] == "520.0"


def test_parse_oszicar():
    steps = parse_oszicar((FIXTURE / "OSZICAR").read_text())
    assert len(steps) == 2
    assert steps[-1]["energy_ev"] == -123.5
    assert steps[-1]["magnetization"] == 3.48


def test_summarise_calc_converged():
    summary = summarise_calc(FIXTURE)
    assert summary.status == "converged"
    assert summary.final_energy_ev == -123.5
    assert summary.max_force_ev_per_angstrom == 0.012345
    assert summary.warnings == []


def test_lint_incar_catches_relax_without_nsw():
    tags = parse_incar("IBRION = 2\nNSW = 0\nISPIN = 2\n")
    warnings = lint_incar(tags)
    assert any("NSW" in w for w in warnings)
    assert any("MAGMOM" in w for w in warnings)
    assert any("ENCUT" in w for w in warnings)


def test_parse_qstat():
    text = """Job ID          Name    User    Time Use S Queue
--------------- ------- ------- -------- - -----
83104.mn01      relax   alice   10:00:00 R batch03
83105.mn01      static  alice   00:00:00 Q batch03
83106.mn01      band    bob     00:00:00 H batch04
"""
    jobs = parse_qstat(text)
    assert len(jobs) == 3
    assert summarise_qstat(jobs) == {"R": 1, "Q": 1, "H": 1}
