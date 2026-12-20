#!/usr/bin/env python3
"""Draw charts comparing the C++ results of two report data folders (plain SVG, helpers of make_charts.py).

Usage: python3 compare_charts.py <before report> <after report> <charts name> [<before label> <after label>]
Reads data-<report>/suites.csv (data/suites.csv for an empty report name: laptop campaign) and writes
charts-<charts name>/throughput.svg and server-cpu.svg."""
import csv, os, sys

import make_charts as mc

BEFORE, AFTER, NAME = sys.argv[1:4]
LABELS = sys.argv[4:6] if len(sys.argv) > 5 else ['Before', 'After']
COLORS = ['#94a3b8', '#2563eb']
CHARTS = f'{mc.DIR}/charts-{NAME}'


def load(report):
    rows = list(csv.DictReader(open(f'{mc.DIR}/data' + (f'-{report}' if report else '') + '/suites.csv')))
    res = []
    for r in rows:
        if r['stack'] != 'C++':
            continue
        res.append({k: (v if k in ('suite', 'stack', 'protocol') else float(v)) for k, v in r.items()})
    return res


def panels(series, key, title, name, unit, ranges=None):
    """One panel per protocol: key by number of simultaneous calls, one line per series"""
    pw, ph, top, w = 320, 230, 54, 960
    svg = mc.Svg(w, top + ph + 10, title)
    svg.text(0, 18, title, 15, mc.TEXT, weight='bold')
    svg.legend(0, 42, [(label, COLORS[i], 1) for i, label in enumerate(LABELS)])
    tv, vmax = mc.ticks(max(r[ranges[1] if ranges else key] for rows in series for r in rows))
    levels = sorted({int(r['nb']) for rows in series for r in rows})
    for i, (proto, label) in enumerate(mc.PROTOCOLS):
        ox = i * pw
        left, right, y0, y1 = ox + 52, ox + pw - 60, top + ph - 26, top + 26
        svg.text(ox + 52, top + 12, label, 13, mc.TEXT, weight='bold')
        y = lambda v: y0 - (y0 - y1) * v / vmax
        xs = {nb: left + 10 + (right - left - 10) * j / (len(levels) - 1) for j, nb in enumerate(levels)}
        for t in tv:
            svg.line(left, y(t), right + 10, y(t))
            svg.text(left - 6, y(t) + 4, mc.fmt(t), 11, mc.MUTED, 'end')
        for nb, x in xs.items():
            svg.text(x, y0 + 18, str(nb), 11, mc.MUTED, 'middle')
        labels = []
        for s, rows in enumerate(series):
            pts = sorted((r for r in rows if r['protocol'] == proto), key=lambda r: r['nb'])
            svg.polyline([(xs[int(r['nb'])], y(r[key])) for r in pts], COLORS[s])
            for r in pts:
                x = xs[int(r['nb'])]
                tip = f"{LABELS[s]}, {int(r['nb'])} calls: {mc.fmt(r[key])} {unit}"
                if ranges:  # range of the repetitions
                    dx = (s * 2 - 1) * 3
                    svg.line(x + dx, y(r[ranges[0]]), x + dx, y(r[ranges[1]]), COLORS[s], 1.5)
                    tip += f" (runs: {mc.fmt(r[ranges[0]])} to {mc.fmt(r[ranges[1]])})"
                svg.circle(x, y(r[key]), 3.5, COLORS[s], tip)
            labels.append((y(pts[-1][key]), pts[-1][key], s))
        prev = -1e9
        for yy, v, s in sorted(labels):
            yy = max(yy + 4, prev + 13)
            prev = yy
            svg.text(right + 8, yy, mc.fmt(v), 11, COLORS[s])
    svg.text(w / 2, top + ph + 6, 'simultaneous calls', 11, mc.MUTED, 'middle')
    with open(f'{CHARTS}/{name}', 'w') as f:
        f.write('\n'.join(svg.parts + ['</svg>\n']))


if __name__ == '__main__':
    os.makedirs(CHARTS, exist_ok=True)
    series = [load(BEFORE), load(AFTER)]
    panels(series, 'server_cpu_ms_per_1k', 'C++ server CPU time (ms) per 1000 calls by number of simultaneous calls',
           'server-cpu.svg', 'ms')
    panels(series, 'throughput', 'C++ throughput (calls per second): median, bars from slowest to fastest run',
           'throughput.svg', 'calls/s', ('throughput_min', 'throughput_max'))
    print('Charts written in', CHARTS)
