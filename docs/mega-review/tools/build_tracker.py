#!/usr/bin/env python3
"""Build the mega-review progress tracker from the package manifests.

Reads every <pkg>/<doc|docs>/package.yaml, docs/mega-review/state.yaml (which
agents are running, wave status) and docs/mega-review/tracker-template.html
(the hand-written prose), and writes:

  docs/mega-review/PROJECT-STATUS.html   standalone page for local viewing
  <--artifact PATH>                       the same page without the document
                                          skeleton, for publishing as an Artifact

Usage: build_tracker.py [--root PATH] [--artifact PATH]
"""
import argparse
import html
import re
import subprocess
from collections import Counter
from pathlib import Path

import yaml

# Group and tier for every package, so packages without a manifest yet still
# appear in the right place. Mirrors CONTRACT.md §1 and §3.
GROUPS = {
    "substrate": "mu2edaq-discovery mu2edaq-config",
    "monitoring": "mu2edaq-dashboard mu2edaq-diskwatcher mu2edaq-heartbeatmonitor mu2edaq-bigredbox "
                  "mu2edaq-downtime-logger mu2edaq-phone-notification-system mu2edaq-snapshot-viewer "
                  "mu2edaq-trigger-scalers",
    "data-movement": "mu2edaq-fts mu2edaq-file-reaper",
    "control-room": "mu2edaq-controlcenter mu2edaq-desktop mu2edaq-controlroom-setup mu2edaq-controlroom",
    "network-arbitration": "mu2edaq-reverse-proxy mu2edaq-resource-manager mu2edaq-cluster-tools "
                           "mu2edaq-commandline-tools",
    "identity": "mu2edaq-kerberos Bootstrap",
    "operations": "mu2edaq-operations mu2edaq-power-recovery mu2edaq-shifter-tools mu2edaq-CFOControl "
                  "mu2edaq-runlog-db mu2edaq-dataformat-viewer mu2edaq-kpp-scripts",
    "artdaq-data-path": "artdaq-core-mu2e artdaq-mu2e mu2e-pcie-utils mu2ebintools mu2e-tdaq-suite",
    "otsdaq-plugins": "otsdaq-mu2e otsdaq-mu2e-config otsdaq-mu2e-calorimeter otsdaq-mu2e-crv "
                      "otsdaq-mu2e-dqm otsdaq-mu2e-extmon otsdaq-mu2e-stm otsdaq-mu2e-sync "
                      "otsdaq-mu2e-tracker otsdaq-mu2e-trigger",
}
TIER_B = set("artdaq-core-mu2e artdaq-mu2e mu2e-pcie-utils otsdaq-mu2e otsdaq-mu2e-config "
             "otsdaq-mu2e-calorimeter otsdaq-mu2e-crv otsdaq-mu2e-dqm otsdaq-mu2e-extmon "
             "otsdaq-mu2e-stm otsdaq-mu2e-sync otsdaq-mu2e-tracker otsdaq-mu2e-trigger".split())
TIER_C = {"mu2edaq-kpp-scripts", "mu2e-tdaq-suite"}
SEVS = ("S1", "S2", "S3", "S4")
CHIP = {"done": "done", "running": "prog", "draft": "part", "todo": "todo"}
LABEL = {"done": "documented", "running": "agent running", "draft": "draft on disk", "todo": "not started"}


def e(s):
    return html.escape(str(s), quote=True)


def manifest(pkg: Path):
    for d in ("doc", "docs"):
        p = pkg / d / "package.yaml"
        if p.exists():
            try:
                return yaml.safe_load(p.read_text()) or {}, d
            except yaml.YAMLError:
                return {"_invalid": True}, d
    return None, None


def man_count(pkg: Path):
    return sum(1 for p in pkg.glob("man/man*/*") if p.is_file())


def has_draft(pkg: Path) -> bool:
    """Uncommitted review files left by an agent that was stopped mid-run."""
    out = subprocess.run(["git", "-C", str(pkg), "status", "--porcelain", "--", "doc", "docs", "man"],
                         capture_output=True, text=True).stdout
    return bool(out.strip())


def committed(pkg: Path, rel: str) -> bool:
    r = subprocess.run(["git", "-C", str(pkg), "ls-files", "--error-unmatch", rel],
                       capture_output=True)
    return r.returncode == 0


def collect(root: Path, state):
    running = set(state.get("running") or [])
    rows = []
    for group, names in GROUPS.items():
        for name in names.split():
            pkg = root / name
            m, d = manifest(pkg)
            done = bool(m) and committed(pkg, f"{d}/package.yaml")
            status = ("done" if done else "running" if name in running
                      else "draft" if has_draft(pkg) else "todo")
            sev = Counter()
            for f in (m or {}).get("findings") or []:
                if isinstance(f, dict) and f.get("severity") in SEVS:
                    sev[f["severity"]] += 1
            deps = [x.get("package") for x in ((m or {}).get("interactions") or {}).get("depends_on") or []
                    if isinstance(x, dict)]
            tier = "B" if name in TIER_B else "C" if name in TIER_C else "A"
            rows.append(dict(name=name, group=group, tier=tier, status=status, sev=sev,
                             deps=[x for x in deps if x], man=man_count(pkg) if done else None,
                             summary=((m or {}).get("summary") or "").strip()))
    return rows


def issue_plan():
    """Actionable records in the generated filing plan, and how many repos they touch."""
    import json
    p = Path(__file__).resolve().parents[1] / "issues" / "manifest.json"
    if not p.exists():
        return 0, 0
    live = [r for r in json.loads(p.read_text()) if r["action"] in ("create", "comment", "edit")]
    return len(live), len({r["repo"] for r in live})


def render_tiles(rows):
    n = len(rows)
    done = sum(r["status"] == "done" for r in rows)
    running = sum(r["status"] == "running" for r in rows)
    draft = sum(r["status"] == "draft" for r in rows)
    sev = sum((r["sev"] for r in rows), Counter())
    total = sum(sev.values())
    man = sum(r["man"] or 0 for r in rows)
    pct = round(100 * done / n)
    staged, repos = issue_plan()
    return f"""
    <div class="tile"><div class="n">{done} / {n}</div><div class="l">packages documented &middot; {running} in progress &middot; {draft} drafts waiting</div><div class="bar"><span style="width:{pct}%"></span></div></div>
    <div class="tile"><div class="n">{total}</div><div class="l">findings in documented packages</div>
      <div class="sevbar">{''.join(f'<span class="s{s[1]}">{s} {sev[s]}</span>' for s in SEVS)}</div></div>
    <div class="tile"><div class="n">{man}</div><div class="l">man pages in documented packages</div></div>
    <div class="tile"><div class="n">{staged}</div><div class="l">issues staged across {repos} repos &middot; 0 filed</div></div>"""


def render_waves(state):
    out = []
    for w in state.get("waves", []):
        st = w["status"]
        lab = {"done": "done", "prog": "in progress", "todo": "pending"}[st]
        out.append(f'<tr><td>{e(w["name"])}</td><td>{e(w["scope"])}</td>'
                   f'<td><span class="chip {st}">{lab}</span></td></tr>')
    return "\n".join(out)


def render_packages(rows):
    out, cur = [], None
    for r in rows:
        if r["group"] != cur:
            cur = r["group"]
            g = [x for x in rows if x["group"] == cur]
            gd = sum(x["status"] == "done" for x in g)
            out.append(f'<tr class="grp"><th colspan="5">{e(cur)} <span class="gc">{gd} / {len(g)}</span></th></tr>')
        sev = " ".join(f'<span class="sev s{s[1]}">{s}&times;{r["sev"][s]}</span>'
                       for s in SEVS if r["sev"][s]) or ('<span class="muted">none</span>'
                                                         if r["status"] == "done" else "")
        deps = ", ".join(x.replace("mu2edaq-", "") for x in r["deps"]) if r["status"] == "done" else ""
        out.append(
            f'<tr><td class="mono">{e(r["name"])}</td><td class="c">{r["tier"]}</td>'
            f'<td><span class="chip {CHIP[r["status"]]}">{LABEL[r["status"]]}</span></td>'
            f'<td>{sev}</td><td class="deps">{e(deps) if deps else ("<span class=muted>none</span>" if r["status"]=="done" else "")}</td></tr>')
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[3])
    ap.add_argument("--artifact", type=Path, help="also write a skeleton-free copy here")
    a = ap.parse_args()
    mr = a.root / "docs/mega-review"
    state = yaml.safe_load((mr / "state.yaml").read_text())
    rows = collect(a.root, state)
    page = (mr / "tracker-template.html").read_text()
    page = (page.replace("{{UPDATED}}", e(state.get("updated", "")))
                .replace("{{WAVE}}", e(state.get("wave", "")))
                .replace("{{TILES}}", render_tiles(rows))
                .replace("{{WAVES}}", render_waves(state))
                .replace("{{PACKAGES}}", render_packages(rows)))
    assert "{{" not in page, "unfilled placeholder in template"
    (mr / "PROJECT-STATUS.html").write_text(
        '<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        + page.replace("<!--BODY-->", "</head>\n<body>", 1) + "\n</body>\n</html>\n")
    if a.artifact:
        a.artifact.parent.mkdir(parents=True, exist_ok=True)
        a.artifact.write_text(page.replace("<!--BODY-->", "", 1))
    done = sum(r["status"] == "done" for r in rows)
    print(f"{len(rows)} packages: {done} done, "
          f"{sum(r['status']=='running' for r in rows)} running; wrote PROJECT-STATUS.html"
          + (f" and {a.artifact}" if a.artifact else ""))


if __name__ == "__main__":
    main()
