"""Keep the release number, BASIC startup banner and README in sync."""
import argparse
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("action", choices=("check", "patch", "minor"))
action = parser.parse_args().action
version = Path("VERSION")
current = version.read_text().strip()
major, minor, patch = map(int, current.split("."))
if action == "minor":
    minor, patch = minor + 1, 0
elif action == "patch":
    patch += 1
new = f"{major}.{minor}.{patch}"

updates = {}
for path, template in (
    (Path("README.md"), "# QLbits {}\n"),
    (Path("src/entry_asm"), "'QLbits {} installed:"),
):
    text = path.read_text()
    old = template.format(current)
    if text.count(old) != 1:
        raise SystemExit(f"{path} does not match VERSION ({current})")
    updates[path] = text.replace(old, template.format(new))

if action != "check":
    for path, text in updates.items():
        path.write_text(text)
    version.write_text(new + "\n")
    print(f"QLbits {current} -> {new}")
