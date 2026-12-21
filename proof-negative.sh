#!/usr/bin/env bash
# Run only with the dedicated compiler checkout described in docs/BUILD.md.
set -euo pipefail
cd "$(dirname "$0")"
export HL_O3=0
./verify-rattle.sh
python3 - <<'PY'
import shutil
import subprocess
import tempfile
from pathlib import Path

with tempfile.TemporaryDirectory() as tmp:
    scratch=Path(tmp)
    for directory in ("proofs","specs"):
        shutil.copytree(directory,scratch/directory)
    shutil.copy2("verify-rattle.sh",scratch)
    source=Path("book.rt").read_text()
    rule="if maker < taker { maker } else { taker }"
    if source.count(rule)!=1:
        raise SystemExit("The fill rule changed. Review this negative control.")
    wrong="if maker < taker { taker } else { maker }"
    (scratch/"book.rt").write_text(source.replace(rule,wrong))
    try:
        result=subprocess.run([scratch/"verify-rattle.sh"],stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT,text=True,check=False)
        if result.returncode==0:
            raise SystemExit("FAIL: the incorrect fill rule was accepted")
        if not all(word in result.stdout for word in ("fill_size-ensures-as-written","goal does not follow")):
            print(result.stdout)
            raise SystemExit("Unexpected build error. No proof rejection established.")
        print("Rejected the larger fill quantity as expected.")
        for line in result.stdout.splitlines():
            if "known.args.maker" in line and "known.args.taker" in line:
                print(line.strip())
    finally:
        print("Restoring the checked source in the compiler workspace.",flush=True)
        subprocess.run(["./verify-rattle.sh"],check=True)
PY
