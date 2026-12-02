#!/usr/bin/env python3
"""Weekly review and retention for the Morning Briefing.

  weekly.py digest --end YYYY-MM-DD [--days 7] --out FILE
      Condensed digest of the daily editions in the window (page layer only, no spoken
      text) that the weekly writing step starts from.
  weekly.py build briefing/weekly/data/YYYY-Www.json
      Validate, lint the spoken text, enforce the 30 minute cap, write the F5-TTS script
      and update briefing/weekly/data/index.json.
  weekly.py uncovered --keep 7
      Print dates of daily editions that are older than the retention window and not yet
      covered by any weekly review (one per line), so maintenance.sh can catch up first.
  weekly.py prune --keep 7 [--site DIR] [--dry-run]
      Delete daily editions older than the newest KEEP days, but only those covered by a
      weekly review. Removes data, scripts, audio (repo and SITE_DIR) and updates indexes.
  weekly.py prune-weekly --keep-days 90 [--site DIR] [--dry-run]
      Delete weekly reviews whose week ended more than KEEP_DAYS days ago.
"""
import argparse
import json
import re
import sys
from datetime import date as Date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from build import LINT_RULES, SEVERITIES, WPM, words  # noqa: E402

DATA = ROOT / "data"
WEEKLY = ROOT / "weekly"
WDATA = WEEKLY / "data"
WSCRIPTS = ROOT / "scripts" / "weekly"
SECTION_IDS = ["themes", "vulns", "attacks", "ai", "tech", "business", "policy"]
MAX_WORDS, MIN_WORDS = 4300, 3000  # about 21 to 30 minutes at 145 wpm


def fail(msg):
    print(f"ERROR: {msg}")
    sys.exit(1)


def daily_dates():
    return sorted(p.stem for p in DATA.glob("????-??-??.json"))


def weekly_reviews():
    out = []
    for p in sorted(WDATA.glob("????-W??.json")):
        w = json.loads(p.read_text(encoding="utf-8"))
        out.append(w)
    return out


def covered_dates():
    cov = set()
    for w in weekly_reviews():
        d, end = Date.fromisoformat(w["start"]), Date.fromisoformat(w["end"])
        while d <= end:
            cov.add(d.isoformat())
            d += timedelta(days=1)
    return cov


# ---------------------------------------------------------------- digest
def cmd_digest(a):
    end = Date.fromisoformat(a.end)
    start = end - timedelta(days=a.days - 1)
    dates = [d for d in daily_dates() if start.isoformat() <= d <= end.isoformat()]
    if not dates:
        fail(f"no daily editions between {start} and {end}")
    out = [f"# Daily editions {start} to {end} ({len(dates)} editions)", ""]
    for d in dates:
        b = json.loads((DATA / f"{d}.json").read_text(encoding="utf-8"))
        out += [f"## {d} ({Date.fromisoformat(d).strftime('%A')}): {b['title']}", ""]
        for s in b["sections"]:
            if not s["items"]:
                continue
            out.append(f"### {s['id']}")
            for it in s["items"]:
                tags = ", ".join(it.get("tags", []))
                out.append(f"- [{it['severity']}] {it['headline']}" + (f" ({tags})" if tags else ""))
                out.append(f"  {it['summary']} Why: {it['why']}" + (f" Action: {it['action']}" if it.get("action") else ""))
                out.append("  Sources: " + " ; ".join(f"{x['name']} {x['url']}" for x in it["sources"]))
            out.append("")
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text("\n".join(out), encoding="utf-8")
    print(f"digest: {len(dates)} editions ({dates[0]} to {dates[-1]}) -> {a.out}")


# ---------------------------------------------------------------- build
def lint(label, text, warnings):
    for rx, why in LINT_RULES:
        m = rx.search(text)
        if m:
            s = max(0, m.start() - 30)
            warnings.append(f"{label}: {why}: ...{text[s:m.end() + 30]!r}...")


def cmd_build(a):
    path = Path(a.file)
    w = json.loads(path.read_text(encoding="utf-8"))
    for k in ("week", "start", "end", "title", "description", "headlines", "intro", "sections", "outro"):
        if k not in w:
            fail(f"missing top-level key '{k}'")
    if not re.fullmatch(r"\d{4}-W\d{2}", w["week"]):
        fail("week must look like 2026-W49")
    if path.stem != w["week"]:
        fail(f"file name must be {w['week']}.json")
    Date.fromisoformat(w["start"]), Date.fromisoformat(w["end"])
    if not 3 <= len(w["headlines"]) <= 6:
        fail("headlines: give 3 to 6")
    ids, warnings, parts = set(), [], [p for p in w["intro"].split("\n\n") if p.strip()]
    lint("intro", w["intro"], warnings)
    lint("outro", w["outro"], warnings)
    for s in w["sections"]:
        if s.get("id") not in SECTION_IDS:
            fail(f"section id {s.get('id')!r} not in {SECTION_IDS}")
        for k in ("title", "spoken_intro", "items"):
            if k not in s:
                fail(f"section {s['id']}: missing '{k}'")
        if s["items"]:
            parts.append(s["spoken_intro"].strip())
            lint(f"{s['id']}.spoken_intro", s["spoken_intro"], warnings)
        for it in s["items"]:
            for k in ("id", "headline", "severity", "summary", "spoken", "sources"):
                if not it.get(k):
                    fail(f"item {it.get('id') or it.get('headline')}: missing '{k}'")
            if it["id"] in ids:
                fail(f"duplicate item id {it['id']}")
            ids.add(it["id"])
            if it["severity"] not in SEVERITIES:
                fail(f"item {it['id']}: severity must be one of {sorted(SEVERITIES)}")
            for src in it["sources"]:
                if not src.get("name") or not str(src.get("url", "")).startswith("http"):
                    fail(f"item {it['id']}: every source needs a name and an http(s) url")
            lint(f"{it['id']}.spoken", it["spoken"], warnings)
            parts += [p.strip() for p in it["spoken"].split("\n\n") if p.strip()]
    parts += [p for p in w["outro"].split("\n\n") if p.strip()]

    total = sum(words(p) for p in parts)
    minutes = round(total / WPM)
    n_items = sum(len(s["items"]) for s in w["sections"])
    if total > MAX_WORDS:
        warnings.append(f"LENGTH: {total} spoken words (~{minutes} min) is over the 30 minute cap "
                        f"({MAX_WORDS} words). Cut the smaller items and tighten the leads.")
    elif total < MIN_WORDS:
        warnings.append(f"LENGTH: only {total} spoken words (~{minutes} min). Go deeper on the big stories.")
    w["stats"] = {"words": total, "minutes": minutes, "items": n_items,
                  "sources": sum(len(i["sources"]) for s in w["sections"] for i in s["items"])}
    w.setdefault("generated_at", datetime.now(timezone.utc).isoformat(timespec="minutes"))
    path.write_text(json.dumps(w, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    s, e = Date.fromisoformat(w["start"]), Date.fromisoformat(w["end"])
    title = f"#{w['week']} - Weekly Review {s.strftime('%B')} {s.day} to {e.strftime('%B')} {e.day} {e.year}"
    outlets = sorted({x["name"] for sec in w["sections"] for i in sec["items"] for x in i["sources"]})
    txt = (f"{title}\n\nDESCRIPTION\n-----------\n{w['description'].strip()}\n\n"
           f"FULL SCRIPT\n-----------\n" + "\n\n".join(parts) + "\n\n---\n"
           f"Source: Weekly review of the daily tech, AI and security briefings. Outlets: {', '.join(outlets)}\n"
           f"Generated: {Date.today().isoformat()}\n")
    WSCRIPTS.mkdir(parents=True, exist_ok=True)
    for old in WSCRIPTS.glob(f"#{w['week']} - *.txt"):
        old.unlink()
    (WSCRIPTS / f"{title}.txt").write_text(txt, encoding="utf-8")
    (WSCRIPTS / f"{w['week']}.txt").write_text(txt, encoding="utf-8")

    idx_path = WDATA / "index.json"
    idx = json.loads(idx_path.read_text()) if idx_path.exists() else {"reviews": []}
    entry = {"week": w["week"], "start": w["start"], "end": w["end"], "title": w["title"], "minutes": minutes, "items": n_items}
    idx["reviews"] = sorted([r for r in idx["reviews"] if r["week"] != w["week"]] + [entry], key=lambda r: r["end"], reverse=True)
    idx["latest"] = idx["reviews"][0]["week"]
    idx_path.write_text(json.dumps(idx, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"OK {w['week']} ({w['start']} to {w['end']}): {n_items} items, {total} spoken words (~{minutes} min)")
    print(f"Script: {WSCRIPTS / (title + '.txt')}")
    if warnings:
        print(f"\n{len(warnings)} warning(s):")
        for x in warnings:
            print("  -", x)


# ---------------------------------------------------------------- retention
def old_dates(keep):
    cutoff = (datetime.now().date() - timedelta(days=keep - 1)).isoformat()
    return [d for d in daily_dates() if d < cutoff]


def cmd_uncovered(a):
    cov = covered_dates()
    for d in old_dates(a.keep):
        if d not in cov:
            print(d)


def cmd_prune(a):
    cov = covered_dates()
    site = Path(a.site).expanduser() if a.site else None
    removed, skipped = [], []
    for d in old_dates(a.keep):
        if d not in cov:
            skipped.append(d)
            continue
        targets = [DATA / f"{d}.json", ROOT / "scripts" / f"{d}.txt", *(ROOT / "scripts").glob(f"#{d} - *.txt")]
        if site:
            targets += [site / "data" / f"{d}.json", site / "scripts" / f"{d}.txt", *(site / "audio").glob(f"{d}.*")]
        for t in targets:
            if t.exists():
                print(("would delete " if a.dry_run else "delete ") + str(t))
                if not a.dry_run:
                    t.unlink()
        removed.append(d)
    if not a.dry_run and removed:
        for idx_path in [DATA / "index.json"] + ([site / "data" / "index.json"] if site else []):
            if idx_path.exists():
                idx = json.loads(idx_path.read_text())
                idx["briefings"] = [b for b in idx["briefings"] if b["date"] not in removed]
                idx["latest"] = idx["briefings"][0]["date"] if idx["briefings"] else None
                idx_path.write_text(json.dumps(idx, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"pruned {len(removed)} edition(s)" + (f"; kept {len(skipped)} not yet covered by a weekly review: {', '.join(skipped)}" if skipped else ""))


def cmd_prune_weekly(a):
    cutoff = (datetime.now().date() - timedelta(days=a.keep_days)).isoformat()
    site = Path(a.site).expanduser() if a.site else None
    removed = [w["week"] for w in weekly_reviews() if w["end"] < cutoff]
    for wk in removed:
        targets = [WDATA / f"{wk}.json", WSCRIPTS / f"{wk}.txt", *WSCRIPTS.glob(f"#{wk} - *.txt")]
        if site:
            targets += [site / "weekly" / "data" / f"{wk}.json", site / "weekly" / "scripts" / f"{wk}.txt",
                        *(site / "weekly" / "audio").glob(f"{wk}.*")]
        for t in targets:
            if t.exists():
                print(("would delete " if a.dry_run else "delete ") + str(t))
                if not a.dry_run:
                    t.unlink()
    if not a.dry_run and removed:
        for idx_path in [WDATA / "index.json"] + ([site / "weekly" / "data" / "index.json"] if site else []):
            if idx_path.exists():
                idx = json.loads(idx_path.read_text())
                idx["reviews"] = [r for r in idx["reviews"] if r["week"] not in removed]
                idx["latest"] = idx["reviews"][0]["week"] if idx["reviews"] else None
                idx_path.write_text(json.dumps(idx, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"pruned {len(removed)} weekly review(s) older than {a.keep_days} days")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("digest"); p.add_argument("--end", required=True); p.add_argument("--days", type=int, default=7); p.add_argument("--out", required=True)
    p = sub.add_parser("build"); p.add_argument("file")
    p = sub.add_parser("uncovered"); p.add_argument("--keep", type=int, default=7)
    p = sub.add_parser("prune"); p.add_argument("--keep", type=int, default=7); p.add_argument("--site"); p.add_argument("--dry-run", action="store_true")
    p = sub.add_parser("prune-weekly"); p.add_argument("--keep-days", type=int, default=90); p.add_argument("--site"); p.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    {"digest": cmd_digest, "build": cmd_build, "uncovered": cmd_uncovered, "prune": cmd_prune,
     "prune-weekly": cmd_prune_weekly}[a.cmd](a)


if __name__ == "__main__":
    main()
