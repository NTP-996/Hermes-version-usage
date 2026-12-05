"""mutate.py NAME FILE OLD NEW [more FILE OLD NEW ...]: fresh scratch copy of the repo with exact-string replacements.

Never touches the repository: it reads it, and writes the copy under verify-B2/mut/NAME.
"""
import shutil, sys
from pathlib import Path

S = Path("<scratchpad>/hvm-r1/verify-B2")
REPO = Path("<repo>")
name, rest = sys.argv[1], sys.argv[2:]
dest = S / "mut" / name
assert str(dest).startswith(str(S / "mut"))
if dest.exists():
    shutil.rmtree(dest)
ignore = shutil.ignore_patterns("__pycache__")
shutil.copytree(REPO / "hvm", dest / "hvm", ignore=ignore)
shutil.copytree(REPO / "tests/hvm_tests", dest / "tests/hvm_tests", ignore=ignore)
shutil.copytree(REPO / "scripts", dest / "scripts", ignore=ignore)
shutil.copy2(REPO / "pyproject.toml", dest / "pyproject.toml")
assert len(rest) % 3 == 0 and rest, "FILE OLD NEW triples"
for i in range(0, len(rest), 3):
    rel, old, new = rest[i : i + 3]
    path = dest / rel
    text = path.read_text()
    count = text.count(old)
    assert count == 1, f"{rel}: OLD occurs {count} times, not once:\n{old}"
    path.write_text(text.replace(old, new))
    print(f"mutated {rel}: {old.strip().splitlines()[0][:90]!r} -> {new.strip().splitlines()[0][:90] if new.strip() else ''!r}")
print(dest)
