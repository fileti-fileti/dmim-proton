#!/usr/bin/env python3
"""Write the Phase 1 label inputs: inputs/labels/label_hplus.inp and label_na.inp.

docs/phase0a-label-settings.md, Results (report results/phase0a-label-settings-rp/,
2026-12-19): the label input is setting R, TZV2P-MOLOPT-GTH 600/60 Ry. The FORCE_EVAL is the
one src/prep_label_test.py wrote for R (ATOMIC guess, EPS_SCF 1e-7, analytical stress,
forces, Berry-phase dipole, Hirshfeld and Mulliken charges; ADR-0104), so a label equals the
Phase 0a R single point apart from the header and the project name (docs/phase1-dataset.md,
Reuse). label_na.inp adds the Na kind (DZVP-MOLOPT-SR-GTH, GTH-BLYP-q9) with D3 off for every
pair with Na (ADR-0106). Coordinates and cell come from coords.inc and cell.inc beside the
input. The SCF guess of chained frames is fixed with the label prep script, not here.

Writes a missing file, leaves an identical one, refuses one that differs. --check compares
the files on disk with what this script writes and exits 1 on a difference. Standard
library only; Python >= 3.6.
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
import prep_label_test as base  # noqa: E402

OUT = ROOT / "inputs" / "labels"
SETTING = "R"
VARIANTS = {"label_hplus.inp": False, "label_na.inp": True}   # file -> with Na
HEADER = """# Phase 1 label input, {variant} (docs/phase1-dataset.md).
# Phase 0a (i) setting R: {basis} {cutoff}/{rel} Ry, stress ANALYTICAL
# (results/phase0a-label-settings-rp/). Written by src/write_label_input.py from
# inputs/phase0b-seeds/force_eval.inc.
&GLOBAL
  PROJECT label
  RUN_TYPE ENERGY_FORCE
  PRINT_LEVEL LOW
&END GLOBAL
"""


def text(with_na):
    """The label input of one variant."""
    basis, cutoff, rel = base.SETTINGS[SETTING]
    template = (base.SEED_TEMPLATES / "force_eval.inc").read_text()
    fe = base.force_eval_text(template, basis, cutoff, rel, "ANALYTICAL", with_na, False)
    variant = ("NaFSI boxes, Na kind with D3 off for its pairs (ADR-0106)" if with_na
               else "HFSI boxes")
    return HEADER.format(variant=variant, basis=basis, cutoff=cutoff, rel=rel) + fe


def force_eval_block(inp):
    """The &FORCE_EVAL ... &END FORCE_EVAL block of an input text."""
    start, end = inp.index("&FORCE_EVAL"), inp.index("&END FORCE_EVAL")
    return inp[start:end + len("&END FORCE_EVAL")]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true",
                    help="compare the files on disk with the generated text; write nothing")
    ap.add_argument("--out", default=str(OUT), help=argparse.SUPPRESS)
    args = ap.parse_args(argv)
    out, bad = Path(args.out), 0
    for name, with_na in sorted(VARIANTS.items()):
        path, new = out / name, text(with_na)
        if path.exists() and path.read_text() == new:
            print("{}: up to date".format(path))
        elif args.check:
            print("{}: {}".format(path, "differs" if path.exists() else "missing"))
            bad = 1
        elif path.exists():
            print("refusing: {} differs from the generated text".format(path))
            bad = 1
        else:
            out.mkdir(parents=True, exist_ok=True)
            path.write_text(new)
            print("{}: written".format(path))
    return bad


if __name__ == "__main__":
    sys.exit(main())
