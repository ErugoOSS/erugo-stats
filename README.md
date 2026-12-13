# erugo-stats

A daily count of pulls of the Erugo container image, added up across
Docker Hub (`wardy784/erugo`) and GitHub Container Registry
(`ghcr.io/erugooss/erugo`).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/total-dark.svg">
  <img alt="Line chart of total pulls of the Erugo image over time, Docker Hub and GHCR added together" src="charts/total.svg">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/daily-dark.svg">
  <img alt="Bar charts of pulls per day, one for Docker Hub and one for GHCR" src="charts/daily.svg">
</picture>

The numbers behind the charts are in [history.csv](history.csv).

A scheduled workflow runs [update.py](update.py) every hour. It writes:

- `pulls.json`, which the pulls badge in Erugo's README reads through shields.io
- `history.csv`, a line per day with both counts, the total, and the UTC time
  the counts were taken (`measured_at`). Each run replaces the day's line, so
  it holds the latest count for that day.
- the charts above, in `charts/`, drawn from `history.csv` by
  [charts.py](charts.py). There's a light and a dark copy of each, and
  GitHub shows the one that matches your theme.

The badge:

```markdown
[![Pulls](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/ErugoOSS/erugo-stats/main/pulls.json)](https://github.com/ErugoOSS/Erugo)
```

Docker Hub's count comes from its public API. GHCR has no API for download
counts, so the script reads the number from the package page on GitHub. If
GitHub changes that page, the workflow fails rather than publishing a lower
number, and the badge keeps the last good count until it's fixed.

To run it by hand: `python3 update.py`, or use "Run workflow" on the
Actions tab. To redraw the charts without fetching new counts:
`python3 charts.py`.
