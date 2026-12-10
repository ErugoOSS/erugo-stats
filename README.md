# erugo-stats

A daily count of pulls of the Erugo container image, added up across
Docker Hub (`wardy784/erugo`) and GitHub Container Registry
(`ghcr.io/erugooss/erugo`).

A scheduled workflow runs [update.py](update.py) every hour. It writes:

- `pulls.json`, which the pulls badge in Erugo's README reads through shields.io
- `history.csv`, a line per day with both counts, the total, and the UTC time
  the counts were taken (`measured_at`). Each run replaces the day's line, so
  it holds the latest count for that day.

The badge:

```markdown
[![Pulls](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/ErugoOSS/erugo-stats/main/pulls.json)](https://github.com/ErugoOSS/Erugo)
```

Docker Hub's count comes from its public API. GHCR has no API for download
counts, so the script reads the number from the package page on GitHub. If
GitHub changes that page, the workflow fails rather than publishing a lower
number, and the badge keeps the last good count until it's fixed.

To run it by hand: `python3 update.py`, or use "Run workflow" on the
Actions tab.
