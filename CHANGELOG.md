# Changelog

## 0.1.0

First public release.

- `vasp-scout scan`: recursively inspect a tree of VASP run directories and
  report status (converged / finished / running_or_incomplete / error /
  no_output), final energy, magnetic moment and ionic step count, with
  `--status` filtering and text / JSON / CSV output.
- INCAR lint during scan: missing ENCUT, ISMEAR/SIGMA misuse, IBRION/NSW
  mismatch, ISPIN=2 without MAGMOM, LSORBIT mixed with ISPIN=2.
- `vasp-scout qstat`: summarize PBS `qstat -a` output by state and user.
- Zero third-party dependencies; Python >= 3.10; read-only by design.
