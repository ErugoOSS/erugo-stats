#!/usr/bin/env python3
"""Draw the README charts from history.csv.

Writes, into charts/:
  total.svg   total pulls over time
  daily.svg   pulls per day, Docker Hub and GHCR in separate panels

Each also gets a -dark copy, which the README shows to people using
GitHub's dark theme.

Plain SVG written by hand, so it needs nothing beyond the Python that's
already on the Actions runner. update.py calls this after each count; run
it on its own (python3 charts.py) to redraw without fetching new counts.
"""

import csv
import datetime as dt
import math
from collections import namedtuple
from pathlib import Path
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
OUT = HERE / "charts"
UTC = dt.timezone.utc

# The pulls-per-day chart shows this many days at most. Past that the bars
# get too thin to read.
DAILY_WINDOW = 90
# Readings closer together than this are skipped for the per-day chart.
# Scaling an hour's pulls up to a day makes a very noisy bar.
MIN_GAP_HOURS = 12

WIDTH = 800
FONT = 'system-ui, -apple-system, "Segoe UI", Helvetica, Arial, sans-serif'

THEMES = {
    "light": {
        "ink": "#191919",
        "muted": "#666666",
        "grid": "#e7e7e7",
        "axis": "#c2c2c2",
        "series": "#257de0",
        "page": "#ffffff",  # GitHub's light background
    },
    "dark": {
        "ink": "#efefef",
        "muted": "#9c9c9c",
        "grid": "#303030",
        "axis": "#474747",
        "series": "#338ced",
        "page": "#0d1117",  # GitHub's dark background
    },
}

Reading = namedtuple("Reading", "at dockerhub ghcr total")


def readings():
    with (HERE / "history.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    out = []
    for r in rows:
        if r.get("measured_at"):
            at = dt.datetime.strptime(r["measured_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
        else:
            # Older lines have no time on them. Call it midday.
            at = dt.datetime.combine(dt.date.fromisoformat(r["date"]), dt.time(12), UTC)
        out.append(Reading(at, int(r["dockerhub"]), int(r["ghcr"]), int(r["total"])))
    out.sort(key=lambda r: r.at)
    return out


def per_day(rows, field):
    """Pulls between one reading and the next, scaled to 24 hours.

    Returns (date, pulls) with the date of the later reading. A day with no
    reading of its own has no bar, and the next bar covers it instead.
    """
    bars = []
    if not rows:
        return bars
    prev = rows[0]
    for cur in rows[1:]:
        hours = (cur.at - prev.at).total_seconds() / 3600
        if hours < MIN_GAP_HOURS:
            continue
        pulls = getattr(cur, field) - getattr(prev, field)
        bars.append((cur.at.date(), pulls * 24 / hours))
        prev = cur
    return bars


# Scales and labels

def nice_step(span, ticks):
    raw = span / ticks
    mag = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 5, 10):
        if raw <= m * mag:
            return m * mag
    return 10 * mag


def y_scale(values, ticks=4, from_zero=False):
    """A rounded range and the tick values within it."""
    lo, hi = min(values), max(values)
    if from_zero:
        lo, hi = min(lo, 0), max(hi, 0)
    if hi == lo:
        hi = lo + max(abs(lo) * 0.01, 10)
    step = nice_step(hi - lo, ticks)
    lo = math.floor(lo / step) * step
    hi = math.ceil(hi / step) * step
    count = round((hi - lo) / step)
    return lo, hi, [lo + i * step for i in range(count + 1)], step


def tick_label(value, step, top):
    if top >= 1_000_000:
        unit, suffix = 1_000_000, "M"
    elif top >= 10_000:
        unit, suffix = 1_000, "k"
    else:
        unit, suffix = 1, ""
    scaled = step / unit
    decimals = 0 if scaled >= 1 else math.ceil(-math.log10(scaled) - 1e-9)
    if value == 0:
        return "0"
    return f"{value / unit:,.{decimals}f}" + suffix


def day_label(d):
    return f"{d.day} {d.strftime('%b')}"


def date_ticks(first, last, most=7):
    """Dates between first and last (inclusive) to put on the x axis."""
    span = (last - first).days
    for every in (1, 2, 7, 14):
        if span / every <= most:
            return [(first + dt.timedelta(days=i), day_label(first + dt.timedelta(days=i)))
                    for i in range(0, span + 1, every)]
    for every in (1, 2, 3, 6, 12, 24, 60):
        if span / 30.44 / every <= most:
            break
    ticks = []
    y, m = first.year, first.month
    while True:
        m += 1
        if m > 12:
            y, m = y + 1, 1
        d = dt.date(y, m, 1)
        if d > last:
            break
        if (m - 1) % every == 0:
            label = d.strftime("%b %Y") if every < 12 else str(y)
            ticks.append((d, label))
    return ticks


def text(x, y, body, fill, size=12, anchor="start", weight=None, extra=""):
    w = f' font-weight="{weight}"' if weight else ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" fill="{fill}" font-size="{size}" '
            f'text-anchor="{anchor}"{w}{extra}>{escape(body)}</text>')


def svg(height, theme, title, parts):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" '
        f'viewBox="0 0 {WIDTH} {height}" font-family=\'{FONT}\' role="img">\n'
        f"<title>{escape(title)}</title>\n"
        f'<g style="font-variant-numeric: tabular-nums">\n'
        + "\n".join(parts)
        + "\n</g>\n</svg>\n"
    )


def y_axis(parts, c, top, bottom, left, right, lo, hi, ticks, step):
    def y(v):
        return bottom - (v - lo) / (hi - lo) * (bottom - top)

    top_value = max(abs(lo), abs(hi))
    for v in ticks:
        colour = c["axis"] if v == 0 or v == lo else c["grid"]
        parts.append(f'<line x1="{left}" x2="{right}" y1="{y(v):.1f}" y2="{y(v):.1f}" '
                     f'stroke="{colour}" stroke-width="1"/>')
        parts.append(text(left - 8, y(v) + 4, tick_label(v, step, top_value), c["muted"], anchor="end"))
    return y


# Charts

def total_chart(rows, theme):
    c = THEMES[theme]
    height = 290
    left, right, top, bottom = 72, WIDTH - 96, 78, height - 34
    latest = rows[-1]
    title = "Total pulls"
    parts = [
        text(0, 22, title, c["ink"], size=17, weight=600),
        text(0, 44, f"Docker Hub and GHCR added together, up to {day_label(latest.at)} "
                    f"{latest.at.year} {latest.at:%H:%M} UTC", c["muted"], size=13),
    ]

    lo, hi, ticks, step = y_scale([r.total for r in rows])
    y = y_axis(parts, c, top, bottom, left, right, lo, hi, ticks, step)

    t0, t1 = rows[0].at, rows[-1].at
    span = max((t1 - t0).total_seconds(), 1)

    def x(t):
        return left + (t - t0).total_seconds() / span * (right - left)

    first_day = t0.date() + dt.timedelta(days=1) if t0.time() > dt.time(0) else t0.date()
    for d, label in date_ticks(first_day, t1.date()):
        t = dt.datetime.combine(d, dt.time(0), UTC)
        if t0 <= t <= t1:
            parts.append(text(x(t), bottom + 20, label, c["muted"], anchor="middle"))
            parts.append(f'<line x1="{x(t):.1f}" x2="{x(t):.1f}" y1="{bottom}" y2="{bottom + 4}" '
                         f'stroke="{c["axis"]}" stroke-width="1"/>')

    points = " ".join(f"{x(r.at):.1f},{y(r.total):.1f}" for r in rows)
    parts.append(f'<polyline points="{points}" fill="none" stroke="{c["series"]}" '
                 f'stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>')
    ex, ey = x(latest.at), y(latest.total)
    parts.append(f'<circle cx="{ex:.1f}" cy="{ey:.1f}" r="5" fill="{c["series"]}" '
                 f'stroke="{c["page"]}" stroke-width="2"/>')
    parts.append(text(ex + 10, ey + 5, f"{latest.total:,}", c["ink"], size=13, weight=600))
    return svg(height, theme, title, parts)


def bar_path(x, w, base, top_y):
    """A bar with its far end rounded, sitting on the baseline."""
    h = abs(base - top_y)
    r = min(4, w / 2, h)
    if h == 0:
        return ""
    if top_y < base:  # pointing up
        return (f"M{x:.1f},{base:.1f}V{top_y + r:.1f}A{r:.1f},{r:.1f} 0 0 1 {x + r:.1f},{top_y:.1f}"
                f"H{x + w - r:.1f}A{r:.1f},{r:.1f} 0 0 1 {x + w:.1f},{top_y + r:.1f}V{base:.1f}Z")
    return (f"M{x:.1f},{base:.1f}V{top_y - r:.1f}A{r:.1f},{r:.1f} 0 0 0 {x + r:.1f},{top_y:.1f}"
            f"H{x + w - r:.1f}A{r:.1f},{r:.1f} 0 0 0 {x + w:.1f},{top_y - r:.1f}V{base:.1f}Z")


def daily_chart(rows, theme):
    c = THEMES[theme]
    panels = [("Docker Hub", per_day(rows, "dockerhub")), ("GHCR", per_day(rows, "ghcr"))]
    last = max((b[-1][0] for _, b in panels if b), default=rows[-1].at.date())
    first = min((b[0][0] for _, b in panels if b), default=last)
    first = max(first, last - dt.timedelta(days=DAILY_WINDOW - 1))
    days = (last - first).days + 1

    panel_h, panel_gap = 120, 62
    top0 = 104
    height = top0 + 2 * panel_h + panel_gap + 64
    left, right = 72, WIDTH - 24
    slot = (right - left) / days
    bar_w = max(min(slot - 2, 28), 1)

    title = "Pulls per day"
    window = f"last {DAILY_WINDOW} days" if days >= DAILY_WINDOW else "since counting began"
    parts = [
        text(0, 22, title, c["ink"], size=17, weight=600),
        text(0, 44, f"Docker Hub and GHCR on their own scales, {window}", c["muted"], size=13),
    ]

    for i, (name, bars) in enumerate(panels):
        top = top0 + i * (panel_h + panel_gap)
        bottom = top + panel_h
        bars = [(d, v) for d, v in bars if d >= first]
        heading = name
        if bars:
            heading += f"  ·  {round(bars[-1][1]):,} on {day_label(bars[-1][0])}"
        parts.append(text(0, top - 22, heading, c["ink"], size=13, weight=600))
        if not bars:
            parts.append(text(left, top + panel_h / 2, "Not enough readings yet", c["muted"]))
            continue
        lo, hi, ticks, step = y_scale([v for _, v in bars], ticks=3, from_zero=True)
        y = y_axis(parts, c, top, bottom, left, right, lo, hi, ticks, step)
        base = y(0)
        for d, v in bars:
            bx = left + (d - first).days * slot + (slot - bar_w) / 2
            path = bar_path(bx, bar_w, base, y(v))
            if path:
                parts.append(f'<path d="{path}" fill="{c["series"]}"/>')

    axis_y = top0 + 2 * panel_h + panel_gap
    for d, label in date_ticks(first, last):
        cx = left + ((d - first).days + 0.5) * slot
        parts.append(text(cx, axis_y + 20, label, c["muted"], anchor="middle"))

    parts.append(text(0, height - 8, "Each bar is the change between two readings, scaled to 24 hours. "
                                     "A day without a bar is covered by the next one.",
                      c["muted"], size=12))
    return svg(height, theme, title, parts)


def main():
    rows = readings()
    if not rows:
        return
    OUT.mkdir(exist_ok=True)
    for theme in THEMES:
        suffix = "" if theme == "light" else f"-{theme}"
        (OUT / f"total{suffix}.svg").write_text(total_chart(rows, theme))
        (OUT / f"daily{suffix}.svg").write_text(daily_chart(rows, theme))


if __name__ == "__main__":
    main()
