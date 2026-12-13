#!/usr/bin/env python3
"""Add up Erugo's pulls on Docker Hub and GHCR and write the badge file.

Writes:
  pulls.json   shields.io endpoint data for the README badge
  history.csv  one line per day: date, Docker Hub, GHCR, total, and when
               the counts were taken (UTC, ISO 8601)
  charts/      the README's charts, redrawn from history.csv (charts.py)

Docker Hub has a public API for the total. GHCR has no API for download
counts, so the number is read from the package's page on GitHub. If that
page stops matching, this fails instead of writing a badge that quietly
drops the GHCR pulls.
"""

import csv
import datetime as dt
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

import charts

DOCKERHUB = "https://hub.docker.com/v2/repositories/wardy784/erugo/"
GHCR_PAGE = "https://github.com/orgs/ErugoOSS/packages/container/package/erugo"
GHCR_RE = re.compile(r'Total downloads</span>\s*<h3 title="(\d+)"')
HERE = Path(__file__).resolve().parent
UA = {"User-Agent": "erugo-stats"}


def fetch(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode()


def dockerhub_pulls():
    return int(json.loads(fetch(DOCKERHUB))["pull_count"])


def ghcr_pulls():
    try:
        page = fetch(GHCR_PAGE)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            # Nothing published to GHCR yet.
            return 0
        raise
    m = GHCR_RE.search(page)
    if not m:
        sys.exit(f"Couldn't find the download count on {GHCR_PAGE}. GitHub may have changed the page.")
    return int(m.group(1))


def short(n):
    for size, suffix in ((1_000_000_000, "B"), (1_000_000, "M"), (1_000, "k")):
        if n >= size:
            value = n / size
            text = f"{value:.1f}" if value < 100 else f"{value:.0f}"
            return text.removesuffix(".0") + suffix
    return str(n)


def main():
    # Scheduled runs often start hours late, so the date alone doesn't say
    # when the count was taken. Record the time too.
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    hub = dockerhub_pulls()
    ghcr = ghcr_pulls()
    total = hub + ghcr
    print(f"Docker Hub {hub:,} + GHCR {ghcr:,} = {total:,}")

    badge = {"schemaVersion": 1, "label": "pulls", "message": short(total), "color": "blue"}
    (HERE / "pulls.json").write_text(json.dumps(badge, indent=2) + "\n")

    # One line per day. Running it again on the same day replaces that day's
    # line instead of adding a second one.
    history = HERE / "history.csv"
    rows = []
    if history.exists():
        with history.open(newline="") as f:
            rows = [r for r in csv.reader(f) if r]
    header = ["date", "dockerhub", "ghcr", "total", "measured_at"]
    if not rows:
        rows = [header]
    elif "measured_at" not in rows[0]:
        # Older file without the column: add it, left blank on the old lines.
        rows = [header] + [r + [""] for r in rows[1:]]
    today = now.date().isoformat()
    rows = [r for r in rows if r[0] != today]
    rows.append([today, str(hub), str(ghcr), str(total), now.strftime("%Y-%m-%dT%H:%M:%SZ")])
    with history.open("w", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows(rows)

    charts.main()


if __name__ == "__main__":
    main()
