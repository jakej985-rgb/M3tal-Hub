#!/usr/bin/env python3
"""Remove m3tal-godash references from M3tal-Hub. Standard library only."""
import json
import os
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."


def path(p):
    return os.path.join(ROOT, p)


def read(p):
    with open(path(p), "r", encoding="utf-8") as f:
        return f.read()


def write(p, s):
    with open(path(p), "w", encoding="utf-8") as f:
        f.write(s)


def drop_block(text, start_marker, end_marker, label):
    i = text.index(start_marker)
    j = text.index(end_marker, i)
    print(f"  {label}: removing {j - i} chars")
    return text[:i] + text[j:]


def drop_line(text, line, label):
    target = line + "\n"
    if target not in text:
        raise SystemExit(f"line not found for {label}: {line!r}")
    print(f"  {label}: removing 1 line")
    return text.replace(target, "", 1)


# 1. Delete the app page.
target = path("apps/m3tal-godash.html")
if os.path.exists(target):
    os.remove(target)
    print("apps/m3tal-godash.html: deleted")

# 2. apps/manifest.yml: drop the whole m3tal-godash entry.
m = read("apps/manifest.yml")
m = drop_block(m, "  - id: m3tal-godash\n", "  - id: m3tal-core\n", "apps/manifest.yml")
write("apps/manifest.yml", m)

# 3. apps/status.json: drop the m3tal-godash object.
s = read("apps/status.json")
s = drop_block(
    s,
    '    "m3tal-godash": {\n',
    '    "m3tal-core": {\n',
    "apps/status.json",
)
json.loads(s)
write("apps/status.json", s)

# 4. index.html: drop the m3tal-godash card.
h = read("index.html")
i = h.index('<a class="card-main-link" href="./apps/m3tal-godash.html">')
i = h.rindex('<div class="card info-card">', 0, i)
j = h.index('<div class="card info-card">', i + 1)
print(f"  index.html: removing {j - i} chars")
h = h[:i] + h[j:]
write("index.html", h)

# 5. docs table row.
d = read("docs/packaging/12-app-installation-standard.md")
d = drop_line(
    d,
    "| `m3tal-godash` | Infrastructure | `m3tal-godash` | `/usr/bin/m3tal-godash` | Tight (`Depends: m3tal`) |",
    "docs/packaging/12-app-installation-standard.md",
)
write("docs/packaging/12-app-installation-standard.md", d)

# 6. plan list entry.
p = read("plan/14-Infrastructure-And-Libraries.md")
p = drop_line(p, "- m3tal-godash", "plan/14-Infrastructure-And-Libraries.md")
write("plan/14-Infrastructure-And-Libraries.md", p)

# 7. test_hub_verification.py assertions.
t = read("scripts/test_hub_verification.py")
for line, label in [
    ('        "m3tal-godash",', "expected_infra_libs"),
    ('        "m3tal-godash",', "rejected_list"),
    ('        "M3tal GoDash",', "expected_projects"),
    (
        '        "m3tal-godash": {"category": "infrastructure", "type": "service", "version": "0.2.0", "package": "service"},',
        "infra_library_specs",
    ),
    ('        "m3tal-godash": ["os-linux", "os-docker"],', "platform map"),
]:
    t = drop_line(t, line, f"test_hub_verification.py {label}")
write("scripts/test_hub_verification.py", t)

print("done")
