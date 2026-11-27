"""MinerU as a reader: an optional, external dependency (https://github.com/opendatalab/MinerU), called through its
command line and never imported. Two readings of the same PDF:

* «visao»: the vision-language backend (``--tier standard``), which reads letters well but may modernise spelling;
* «basico»: the pipeline backend (``--tier basic``), letter by letter, which keeps the printed spelling but gets
  letters wrong.

Each lands in ``<book>/leituras/mineru-<name>/`` as MinerU leaves it (``middle_json.json`` and ``images/``).

Where MinerU lives: ``FACSIMILE_MINERU`` is its command (``mineru-kit``; default: the one on the PATH), and
``FACSIMILE_MINERU_ENV`` an optional shell file sourced first (model caches, telemetry off). A heavy run: one at a
time, at low priority; ``ler`` refuses to start while another MinerU is running."""
from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import zipfile
from pathlib import Path

from .. import Erro

TIERS = {"visao": "standard", "basico": "basic"}
SEM_MINERU = ("MinerU is not installed (or not found): set FACSIMILE_MINERU to its «mineru-kit» command (see "
              "docs/readers.md). Without MinerU, a book can be read by Apple Vision on macOS («--leituras apple-vision») "
              "or from the given text of each page («--leituras texto --texto <folder>»).")


def comando() -> str | None:
    return os.environ.get("FACSIMILE_MINERU") or shutil.which("mineru-kit")


def a_correr() -> list[str]:
    """MinerU runs going on now (its command line, not any process that merely mentions a MinerU folder)."""
    r = subprocess.run(["pgrep", "-fl", r"mineru-kit|/bin/mineru( |$)|mineru\.cli"], capture_output=True, text=True)
    return [l for l in r.stdout.splitlines() if l.strip() and "pgrep" not in l]


def ler(pdf: Path, destino: Path, leitura: str, forcar: bool = False) -> Path:
    """Reads ``pdf`` with one MinerU backend into ``destino`` and returns its middle_json."""
    mj = destino / "middle_json.json"
    if mj.exists():
        return mj
    cmd = comando()
    if not cmd:
        raise Erro(SEM_MINERU)
    if not forcar and (outros := a_correr()):
        raise Erro("another MinerU is running (one heavy run at a time; --forcar to start anyway):\n  " + "\n  ".join(outros))
    destino.mkdir(parents=True, exist_ok=True)
    z = destino.with_suffix(".zip")
    linha = (f"nice -n 15 {shlex.quote(cmd)} parse {shlex.quote(str(pdf))} -o {shlex.quote(str(z))} -f zip "
             f"--tier {TIERS[leitura]} --ocr-mode ocr")
    env_f = os.environ.get("FACSIMILE_MINERU_ENV")
    if env_f:
        linha = f"source {shlex.quote(env_f)} && {linha}"
    with open(destino.with_suffix(".log"), "w") as log:
        r = subprocess.run(["/bin/bash", "-c", linha], stdout=log, stderr=subprocess.STDOUT)
    if r.returncode != 0 or not z.exists():
        raise Erro(f"MinerU stopped with an error (code {r.returncode}): see {destino.with_suffix('.log')}")
    with zipfile.ZipFile(z) as zf:
        zf.extractall(destino)
    return mj
