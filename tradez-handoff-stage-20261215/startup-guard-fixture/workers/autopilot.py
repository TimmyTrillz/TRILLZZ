from pathlib import Path
root=Path(__file__).resolve().parents[1]
with (root/"evidence/runtime/fixture-entry.txt").open("a") as f:
    f.write("synthetic pass\n")