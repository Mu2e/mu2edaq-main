#!/usr/bin/env python3
"""Collect every staged mega-review finding into one reviewable filing plan.

Each package agent wrote its findings to <pkg>/<doc|docs>/ISSUES-PENDING.md
because GitHub writes are denied to agents in this session. The agents did not
use one identical layout, so this parser keys only on what they share:

  * an issue starts at a "## <ID>-NNN" heading (or "## N." in the doc-repo file)
  * the body runs from the first "**Severity:**" line through the
    "<!-- mega-review-fingerprint: ... -->" line
  * the title is a "**Title:** `...`" line or the backticked text in the heading

and recognises the special cases the agents recorded in prose:

  * "FILED as [#N]" in the heading         -> edit issue N (body was a stub)
  * "comment on [owner/repo]#N"            -> comment on issue N, not create
  * "Comment to add to existing issue #N"  -> comment (blockquoted body)
  * "file this against `Owner/repo`"       -> route to that repo

Output (all under docs/mega-review/issues/):
  manifest.json            one record per action, for the tracker and for review
  bodies/<repo>/<ID>.md    the exact text that will be sent
  file-issues.sh           the script the user runs; dry-run unless --go

Usage: stage_issues.py [--root PATH]
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ID_HEAD = re.compile(r"^## (?:(?P<id>[A-Z][A-Z0-9]*-\d{3})\b|(?P<num>\d+)\.)(?P<rest>.*)$")
COMMENT_HEAD = re.compile(r"^## Comment to add to existing issue #(\d+)")
FP = re.compile(r"<!--\s*mega-review-fingerprint:\s*([0-9a-f]{6,40})\s*-->")
TITLE_LINE = re.compile(r"^\*\*Title:\*\*\s*`(.+)`\s*$")
CATEGORY = re.compile(r"^\*\*Category:\*\*\s*(bug|documentation|enhancement)\b", re.I)
SEVERITY = re.compile(r"^\*\*Severity:\*\*\s*(S[1-4])")
FILED = re.compile(r"FILED as \[#(\d+)\]")
COMMENT_ON = re.compile(r"comment on (?:`?(Mu2e/[\w.-]+)`?)?#(\d+)", re.I)
ROUTE = re.compile(r"file this against `(Mu2e/[\w.-]+)`")

# Remotes that cannot take issues, mapped to the repo that can.
REPO_OVERRIDES = {
    "artdaq-core-mu2e": "Mu2e/artdaq-core-mu2e",   # submodule points at a fork with issues disabled
}
SKIP_PACKAGES = {"mu2edaq-kerberos-standards"}     # a worktree of mu2edaq-kerberos


def remote_repo(pkg_dir: Path) -> str:
    if pkg_dir.name in REPO_OVERRIDES:
        return REPO_OVERRIDES[pkg_dir.name]
    url = subprocess.run(["git", "-C", str(pkg_dir), "remote", "get-url", "origin"],
                         capture_output=True, text=True).stdout.strip()
    m = re.search(r"[:/]([\w.-]+)/([\w.-]+?)(?:\.git)?$", url)
    return f"{m.group(1)}/{m.group(2)}" if m else ""


def split_blocks(lines):
    """Yield (heading_line, block_lines) for each issue or comment section."""
    cur_head, cur = None, []
    for ln in lines:
        if ID_HEAD.match(ln) or COMMENT_HEAD.match(ln):
            if cur_head is not None:
                yield cur_head, cur
            cur_head, cur = ln, []
        elif cur_head is not None:
            cur.append(ln)
    if cur_head is not None:
        yield cur_head, cur


def extract_body(block):
    """From the first **Severity:** line through the fingerprint line, inclusive."""
    start = next((i for i, l in enumerate(block) if SEVERITY.match(l)), None)
    end = next((i for i, l in enumerate(block) if FP.search(l)), None)
    if start is None or end is None or end < start:
        return None
    return "\n".join(block[start:end + 1]).strip() + "\n"


def parse_file(path: Path, default_repo: str, package: str):
    out, problems = [], []
    for head, block in split_blocks(path.read_text().splitlines()):
        cm = COMMENT_HEAD.match(head)
        if cm:
            quoted = [re.sub(r"^>\s?", "", l) for l in block if l.startswith(">")]
            fp = FP.search("\n".join(block))
            out.append(dict(package=package, id=f"{package}-comment-{cm.group(1)}",
                            repo=default_repo, action="comment", number=int(cm.group(1)),
                            title=f"comment on #{cm.group(1)}", label=None, severity=None,
                            fingerprint=fp.group(1) if fp else None,
                            body="\n".join(quoted).strip() + "\n", source=str(path)))
            continue
        m = ID_HEAD.match(head)
        issue_id = m.group("id") or f"DOC-{int(m.group('num')):03d}"
        text = "\n".join(block)
        # Title: explicit **Title:** line wins, else backticked text in the heading.
        title = next((TITLE_LINE.match(l).group(1) for l in block if TITLE_LINE.match(l)), None)
        if title is None:
            bt = re.search(r"`([^`]+)`", m.group("rest"))
            # some agents wrote "## ID — [area] title" with no backticks
            plain = re.match(r"\s*[\u2014-]+\s*(\[.+)$", m.group("rest"))
            title = bt.group(1) if bt else (plain.group(1).strip() if plain else None)
        if title is None:
            # or put the backticked title alone on the first non-empty line
            first = next((l.strip() for l in block if l.strip()), "")
            whole = re.fullmatch(r"`([^`]+)`", first)
            title = whole.group(1) if whole else None
        body = extract_body(block)
        fp = FP.search(text)
        cat = next((CATEGORY.match(l).group(1).lower() for l in block if CATEGORY.match(l)), None)
        sev = next((SEVERITY.match(l).group(1) for l in block if SEVERITY.match(l)), None)
        rec = dict(package=package, id=issue_id, repo=default_repo, action="create",
                   number=None, title=title, label=cat, severity=sev,
                   fingerprint=fp.group(1) if fp else None, body=body, source=str(path))
        filed = FILED.search(head)
        com = COMMENT_ON.search(head) or COMMENT_ON.search(
            "\n".join(l for l in block if "Dedup note" in l or "do not file" in l.lower()))
        if "SUPERSEDED" in head:
            rec.update(action="superseded")
        elif filed:
            rec.update(action="edit", number=int(filed.group(1)))
        elif com:
            rec.update(action="comment", number=int(com.group(2)))
            if com.group(1):
                rec["repo"] = com.group(1)
        route = ROUTE.search(text)
        if route:
            rec["repo"] = route.group(1)
        missing = [k for k in ("title", "body", "fingerprint", "label", "severity") if not rec[k]]
        if rec["action"] != "create":
            missing = [k for k in missing if k not in ("title", "label")]
        if missing:
            problems.append(f"{path}: {issue_id}: missing {', '.join(missing)}")
        out.append(rec)
    return out, problems


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=Path(__file__).resolve().parents[3], type=Path,
                    help="mu2edaq-main checkout (default: inferred from this file)")
    args = ap.parse_args()
    root: Path = args.root
    outdir = root / "docs/mega-review/issues"

    records, problems = [], []
    for pending in sorted(root.glob("*/doc*/ISSUES-PENDING.md")):
        pkg = pending.parent.parent
        if pkg.name in SKIP_PACKAGES:
            continue
        r, p = parse_file(pending, remote_repo(pkg), pkg.name)
        records += r; problems += p
    docfile = root / "docs/mega-review/ISSUES-PENDING-documentation.md"
    if docfile.exists():
        r, p = parse_file(docfile, "Mu2e/mu2edaq-documentation", "mu2edaq-documentation")
        records += r; problems += p

    # Same fingerprint staged twice for one repo (two agents saw the same defect).
    seen, dupes = {}, []
    for r in records:
        key = (r["repo"], r["fingerprint"])
        if r["fingerprint"] and key in seen:
            dupes.append(f"{r['id']} duplicates {seen[key]} in {r['repo']} (fingerprint {r['fingerprint']})")
            r["action"] = "skip-duplicate"
        else:
            seen[key] = r["id"]

    import shutil
    shutil.rmtree(outdir / "bodies", ignore_errors=True)   # drop bodies from earlier drafts
    (outdir / "bodies").mkdir(parents=True, exist_ok=True)
    for r in records:
        if not r["body"]:
            continue
        f = outdir / "bodies" / r["repo"].split("/")[1] / f"{r['id']}.md"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(r["body"])
        r["body_file"] = str(f.relative_to(outdir))
    manifest = [{k: v for k, v in r.items() if k != "body"} for r in records]
    (outdir / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    write_script(outdir, [r for r in records if r.get("body_file")
                          and r["action"] not in ("skip-duplicate", "superseded")])

    by_action = {}
    for r in records:
        by_action[r["action"]] = by_action.get(r["action"], 0) + 1
    print(f"{len(records)} records from {len({r['source'] for r in records})} files: {by_action}")
    print(f"{len({r['repo'] for r in records})} target repos")
    for d in dupes:
        print("DUPLICATE:", d)
    for p in problems:
        print("PROBLEM:", p)
    return 1 if problems else 0


SCRIPT_HEAD = r'''#!/usr/bin/env bash
# File the September 2026 mega-review findings on GitHub.
# Generated by docs/mega-review/tools/stage_issues.py -- do not edit; regenerate.
#
#   ./file-issues.sh                 dry run: print what would happen, touch nothing
#   ./file-issues.sh --go            file everything
#   ./file-issues.sh --go --repo Mu2e/mu2edaq-fts     one repository only
#
# Safe to re-run: before every create or comment it checks whether that finding's
# fingerprint is already on GitHub, and skips it if so. Results append to filed.tsv.
set -u
cd "$(dirname "$0")"
GO=0; ONLY=""
while [ $# -gt 0 ]; do
  case "$1" in
    --go) GO=1 ;;
    --repo) ONLY="$2"; shift ;;
    -h|--help) sed -n '2,11p' "$0"; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac; shift
done
command -v gh >/dev/null || { echo "gh not found" >&2; exit 1; }
LOG=filed.tsv; LABELLED=" "

ensure_label() {  # $1 repo
  case "$LABELLED" in *" $1 "*) return ;; esac
  [ $GO -eq 1 ] && gh label create mega-review -R "$1" -c 6F42C1 \
      -d "Filed by the Sept 2026 DAQ mega-review" >/dev/null 2>&1
  LABELLED="$LABELLED$1 "
}

already_on_github() {  # $1 repo $2 fingerprint $3 issue-number-or-empty
  if [ -n "$3" ]; then
    gh issue view "$3" -R "$1" --json body,comments \
      --jq '.body, .comments[].body' 2>/dev/null | grep -q "mega-review-fingerprint: $2"
  else
    gh search issues "mega-review-fingerprint: $2" --repo "$1" --json number \
      --jq '.[].number' 2>/dev/null | grep -q .
  fi
}

act() {  # $1 action $2 repo $3 id $4 number $5 label $6 bodyfile $7 fingerprint $8 title
  [ -n "$ONLY" ] && [ "$ONLY" != "$2" ] && return
  if [ $GO -eq 0 ]; then
    printf '%-8s %-40s %-26s %s\n' "$1" "$2${4:+#$4}" "$3" "$8"; return
  fi
  ensure_label "$2"
  if [ "$1" != edit ] && already_on_github "$2" "$7" "$4"; then
    printf 'exists\t%s\t%s\t%s\n' "$2" "$3" "$7" | tee -a "$LOG"; return
  fi
  case "$1" in
    create)  out=$(gh issue create -R "$2" --title "$8" --label mega-review --label "$5" \
                   --body-file "$6" 2>&1) ;;
    comment) out=$(gh issue comment "$4" -R "$2" --body-file "$6" 2>&1) ;;
    edit)    out=$(gh issue edit "$4" -R "$2" --body-file "$6" --add-label mega-review \
                   --add-label "$5" 2>&1) ;;
  esac
  rc=$?
  printf '%s\t%s\t%s\t%s\t%s\n' "$([ $rc -eq 0 ] && echo "$1" || echo FAILED)" "$2" "$3" "$7" \
    "$(echo "$out" | tail -1)" | tee -a "$LOG"
  sleep 4   # stay well under GitHub's secondary rate limit for content creation
}

'''


def write_script(outdir: Path, records):
    def q(s):
        return "'" + str(s).replace("'", "'\\''") + "'"
    order = {"edit": 0, "create": 1, "comment": 2}
    lines = [SCRIPT_HEAD]
    for r in sorted(records, key=lambda r: (r["repo"], order[r["action"]], r["id"])):
        lines.append("act {} {} {} {} {} {} {} {}".format(
            r["action"], q(r["repo"]), q(r["id"]), q(r["number"] or ""), q(r["label"] or "bug"),
            q(r["body_file"]), q(r["fingerprint"]), q(r["title"] or "")))
    lines.append('\n[ $GO -eq 0 ] && echo && echo "dry run -- re-run with --go to file"\n')
    p = outdir / "file-issues.sh"
    p.write_text("\n".join(lines))
    p.chmod(0o755)


if __name__ == "__main__":
    sys.exit(main())
