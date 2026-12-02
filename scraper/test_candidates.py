"""Try every candidate in scraper/candidates.yaml with add_source --dry-run and summarise."""
import os
import subprocess
import sys

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
cands = yaml.safe_load(open(os.path.join(HERE, "candidates.yaml"), encoding="utf-8"))
summary = []
for c in cands:
    result = "niet bruikbaar"
    for url in c["urls"]:
        p = subprocess.run([sys.executable, "-m", "scraper.add_source", "--dry-run", "--url", url, "--name", c["name"],
                            "--city", c.get("city", ""), "--kind", c.get("kind", "club"), "--report", "/dev/null"],
                           capture_output=True, text=True, timeout=180)
        out = p.stdout.strip().replace("\n", " | ")
        print(f"### {c['name']} {url} -> code {p.returncode}\n{p.stdout}{p.stderr[-500:]}")
        if p.returncode == 0:
            result = f"OK via {url}"
            break
        result = f"niet bruikbaar ({out[:160]})"
    summary.append(f"{c['name']:<20} {result}")
print("\n===== SAMENVATTING =====")
print("\n".join(summary))
