#!/usr/bin/env python3
"""Draw charts/*.svg from data/*.csv (no dependency: plain SVG).

Usage: python3 make_charts.py
WSBENCH_REPORT=<name> draws charts-<name>/*.svg from data-<name>/*.csv (results of another machine).
WSBENCH_CHART_NB=<n,...> numbers of simultaneous calls with call duration and CPU charts (1,8 by default)."""
import csv, os
from xml.sax.saxutils import escape

DIR = os.path.dirname(os.path.abspath(__file__))
REPORT = os.environ.get('WSBENCH_REPORT', '')
DATA = f'{DIR}/data' + ('-' + REPORT if REPORT else '')
CHARTS = f'{DIR}/charts' + ('-' + REPORT if REPORT else '')
CHART_NB = [int(n) for n in os.environ.get('WSBENCH_CHART_NB', '1,8').split(',')]
STACKS = ['C++', 'Java (manual)', 'Java (MapStruct)']
STACK_COLORS = {'C++': '#2563eb', 'Java (manual)': '#ea580c', 'Java (MapStruct)': '#0d9488'}
ROLE_COLORS = ['#7c3aed', '#ca8a04', '#64748b']  # server, client, PostgreSQL
PROTOCOLS = [('rest', 'REST (JSON)'), ('thrift', 'Thrift (HTTP, compact)'), ('protobuf', 'Protocol Buffers')]
METHODS = [('create', 'create'), ('list', 'list'), ('get', 'get')]
FONT = 'font-family="-apple-system,Segoe UI,Helvetica,Arial,sans-serif"'
TEXT, MUTED, GRID = '#1f2937', '#6b7280', '#e5e7eb'


def load(name):
    rows = list(csv.DictReader(open(f'{DATA}/{name}.csv')))
    for r in rows:
        for k, v in r.items():
            try:
                r[k] = float(v)
            except ValueError:
                pass
    return rows


def fmt(v):
    return f'{v:,.0f}'.replace(',', ' ')


def text_width(s, size=12):
    return len(s) * size * 0.56


def ticks(vmax, n=4):
    """About n nice ticks from 0 to vmax or just above"""
    raw = vmax / n
    p = 10 ** (len(str(int(raw))) - 1) if raw >= 1 else 1
    step = next(m * p for m in (1, 2, 2.5, 5, 10) if m * p >= raw)
    count = int(-(-vmax // step))
    return [step * i for i in range(count + 1)], step * count


class Svg:
    def __init__(self, width, height, title):
        self.w, self.h = width, height
        self.parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" {FONT} role="img">',
                      f'<title>{escape(title)}</title>',
                      f'<rect width="{width}" height="{height}" fill="#ffffff"/>']

    def text(self, x, y, s, size=12, color=TEXT, anchor='start', weight='normal'):
        self.parts.append(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{color}" text-anchor="{anchor}" font-weight="{weight}">{escape(s)}</text>')

    def line(self, x1, y1, x2, y2, color=GRID, width=1):
        self.parts.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{color}" stroke-width="{width}"/>')

    def rect(self, x, y, w, h, color, opacity=1.0, tip=None):
        t = f'<title>{escape(tip)}</title>' if tip else ''
        self.parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{max(0, w):.1f}" height="{h:.1f}" fill="{color}" fill-opacity="{opacity}">{t}</rect>')

    def polyline(self, pts, color, width=2):
        p = ' '.join(f'{x:.1f},{y:.1f}' for x, y in pts)
        self.parts.append(f'<polyline points="{p}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linejoin="round"/>')

    def circle(self, x, y, r, color, tip=None):
        t = f'<title>{escape(tip)}</title>' if tip else ''
        self.parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{color}">{t}</circle>')

    def legend(self, x, y, items):
        for label, color, opacity in items:
            self.rect(x, y - 9, 10, 10, color, opacity)
            self.text(x + 15, y, label, 12, MUTED)
            x += 15 + text_width(label) + 18

    def save(self, name):
        with open(f'{CHARTS}/{name}', 'w') as f:
            f.write('\n'.join(self.parts + ['</svg>\n']))


def stack_legend():
    return [(s, STACK_COLORS[s], 1) for s in STACKS]


# Throughput by number of simultaneous calls, one panel per protocol +
def throughput(suites):
    pw, ph, top, w = 320, 230, 54, 960
    svg = Svg(w, top + ph + 10, 'Throughput (calls/s) by number of simultaneous calls')
    svg.text(0, 18, 'Throughput (calls per second) by number of simultaneous calls: median, bars from slowest to fastest run', 15, TEXT, weight='bold')
    svg.legend(0, 42, stack_legend())
    tv, vmax = ticks(max(r['throughput'] for r in suites))
    for i, (proto, label) in enumerate(PROTOCOLS):
        ox = i * pw
        left, right, y0, y1 = ox + 52, ox + pw - 60, top + ph - 26, top + 26
        svg.text(ox + 52, top + 12, label, 13, TEXT, weight='bold')
        y = lambda v: y0 - (y0 - y1) * v / vmax
        levels = sorted({int(r['nb']) for r in suites})
        if levels == [1, 4, 8]:
            xs = {1: left + 10, 4: (left + right) / 2, 8: right}
        else:  # evenly spaced levels
            xs = {nb: left + 10 + (right - left - 10) * i / (len(levels) - 1) for i, nb in enumerate(levels)}
        for t in tv:
            svg.line(left, y(t), right + 10, y(t))
            svg.text(left - 6, y(t) + 4, fmt(t), 11, MUTED, 'end')
        for nb, x in xs.items():
            svg.text(x, y0 + 18, str(nb), 11, MUTED, 'middle')
        labels = []
        for s in STACKS:
            pts = sorted((r for r in suites if r['protocol'] == proto and r['stack'] == s), key=lambda r: r['nb'])
            if not pts:
                continue
            svg.polyline([(xs[int(r['nb'])], y(r['throughput'])) for r in pts], STACK_COLORS[s])
            for r in pts:
                tip = f"{s}, {int(r['nb'])} calls: {fmt(r['throughput'])} calls/s"
                if 'throughput_min' in r:  # range of the repetitions
                    dx = (STACKS.index(s) - 1) * 5
                    svg.line(xs[int(r['nb'])] + dx, y(r['throughput_min']), xs[int(r['nb'])] + dx, y(r['throughput_max']), STACK_COLORS[s], 1.5)
                    tip += f" (runs: {fmt(r['throughput_min'])} to {fmt(r['throughput_max'])})"
                svg.circle(xs[int(r['nb'])], y(r['throughput']), 3.5, STACK_COLORS[s], tip)
            labels.append((y(pts[-1]['throughput']), pts[-1]['throughput'], s))
        prev = -1e9
        for yy, v, s in sorted(labels):
            yy = max(yy + 4, prev + 13)
            prev = yy
            svg.text(right + 8, yy, fmt(v), 11, STACK_COLORS[s])
    svg.text(w / 2, top + ph + 6, 'simultaneous calls', 11, MUTED, 'middle')
    svg.save('throughput.svg')
# Throughput -


# Call duration per method: server time and client + network part +
def latency(lat, nb):
    pw, top, w, bar, gap, ggap = 320, 58, 960, 12, 3, 14
    ph = len(METHODS) * (len(STACKS) * (bar + gap) + ggap) + 40
    svg = Svg(w, top + ph, f'Mean call duration (µs) per method, {nb} simultaneous calls')
    svg.text(0, 18, f'Mean call duration (µs) per method, {nb} simultaneous call{"s" if nb > 1 else ""}', 15, TEXT, weight='bold')
    svg.legend(0, 42, stack_legend() + [('dark: server time, light: client + network', '#9ca3af', 1)])
    rows = [r for r in lat if r['nb'] == nb]
    tv, vmax = ticks(max(r['client_avg_us'] for r in rows))
    for i, (proto, label) in enumerate(PROTOCOLS):
        ox = i * pw
        left, right = ox + 50, ox + pw - 46
        x = lambda v: left + (right - left) * v / vmax
        svg.text(left, top + 12, label, 13, TEXT, weight='bold')
        yy = top + 24
        y_end = top + ph - 26
        for t in tv:
            svg.line(x(t), yy - 4, x(t), y_end)
            svg.text(x(t), y_end + 14, fmt(t), 11, MUTED, 'middle')
        for method, mlabel in METHODS:
            svg.text(left - 6, yy + (len(STACKS) * (bar + gap)) / 2 + 3, mlabel, 11, MUTED, 'end')
            for s in STACKS:
                r = next((q for q in rows if q['protocol'] == proto and q['method'] == method and q['stack'] == s), None)
                if r:
                    tip = (f"{s} {method}: {fmt(r['client_avg_us'])} µs (server {fmt(r['server_avg_us'])} µs, "
                           f"p50 {fmt(r['client_p50_us'])} µs, p95 {fmt(r['client_p95_us'])} µs)")
                    svg.rect(x(0), yy, x(r['server_avg_us']) - x(0), bar, STACK_COLORS[s], 1, tip)
                    svg.rect(x(r['server_avg_us']), yy, x(r['client_avg_us']) - x(r['server_avg_us']), bar, STACK_COLORS[s], 0.35, tip)
                    svg.text(x(r['client_avg_us']) + 4, yy + bar - 2, fmt(r['client_avg_us']), 10, MUTED)
                yy += bar + gap
            yy += ggap
    svg.save(f'latency-{nb}.svg')
# Latency -


# Horizontal stacked bars per stack, one panel per protocol +
def stacked(suites, nb, parts, unit, title, name):
    pw, top, w, bar, gap = 320, 58, 960, 18, 10
    ph = len(STACKS) * (bar + gap) + 44
    svg = Svg(w, top + ph, title)
    svg.text(0, 18, title, 15, TEXT, weight='bold')
    svg.legend(0, 42, [(label, ROLE_COLORS[i], 1) for i, (_, label) in enumerate(parts)])
    rows = [r for r in suites if r['nb'] == nb]
    tv, vmax = ticks(max(sum(r[f] for f, _ in parts) for r in rows))
    for i, (proto, label) in enumerate(PROTOCOLS):
        ox = i * pw
        left, right = ox + 112, ox + pw - 46
        x = lambda v: left + (right - left) * v / vmax
        svg.text(ox, top + 12, label, 13, TEXT, weight='bold')
        yy = top + 24
        y_end = yy + len(STACKS) * (bar + gap)
        for t in tv:
            svg.line(x(t), yy - 4, x(t), y_end)
            svg.text(x(t), y_end + 14, fmt(t), 11, MUTED, 'middle')
        for s in STACKS:
            r = next((q for q in rows if q['protocol'] == proto and q['stack'] == s), None)
            svg.text(left - 6, yy + bar - 5, s, 11, MUTED, 'end')
            if r:
                acc = 0
                tip = f'{s}: ' + ', '.join(f'{lab} {fmt(r[f])} {unit}' for f, lab in parts)
                for j, (f, _) in enumerate(parts):
                    svg.rect(x(acc), yy, x(acc + r[f]) - x(acc), bar, ROLE_COLORS[j], 1, tip)
                    acc += r[f]
                svg.text(x(acc) + 4, yy + bar - 5, fmt(acc), 11, TEXT)
            yy += bar + gap
    svg.save(name)
# Stacked -


# Peak memory per stack (every suite) +
def memory(suites, idle):
    w, top, bar, gap, left = 960, 58, 18, 6, 130
    groups = [('Server', 'server_mem_peak_mb'), ('Client', 'client_mem_peak_mb')]
    h = top + len(STACKS) * (2 * (bar + gap) + 14) + 30
    svg = Svg(w, h, 'Peak resident memory (MB) during calls, every test suite')
    svg.text(0, 18, 'Peak resident memory (MB) during calls, every test suite', 15, TEXT, weight='bold')
    svg.legend(0, 42, [(g, ROLE_COLORS[i], 1) for i, (g, _) in enumerate(groups)])
    peaks = {s: {f: max(r[f] for r in suites if r['stack'] == s) for _, f in groups} for s in STACKS}
    _, vmax = ticks(max(v for p in peaks.values() for v in p.values()))
    x = lambda v: left + (w - left - 90) * v / vmax
    yy = top
    for s in STACKS:
        svg.text(left - 8, yy + bar + 6, s, 12, TEXT, 'end')
        for i, (g, f) in enumerate(groups):
            svg.rect(x(0), yy, x(peaks[s][f]) - x(0), bar, ROLE_COLORS[i], 1, f'{s} {g.lower()}: {peaks[s][f]:.1f} MB')
            svg.text(x(peaks[s][f]) + 5, yy + bar - 5, f'{fmt(peaks[s][f])} MB', 11, TEXT)
            yy += bar + gap
        yy += 14
    idle_txt = ', '.join(f"{r['stack']} {fmt(r['server_mem_mb'])} MB" for r in idle)
    svg.text(0, h - 8, f'Idle servers (before any call): {idle_txt}. Java server: default JVM heap (1/4 of RAM).', 11, MUTED)
    svg.save('memory.svg')
# Memory -


if __name__ == '__main__':
    os.makedirs(CHARTS, exist_ok=True)
    suites, lat, idle = load('suites'), load('latencies'), load('idle')
    throughput(suites)
    for nb in CHART_NB:
        latency(lat, nb)
    for nb in sorted(CHART_NB, reverse=True):
        stacked(suites, nb, [('server_cpu_ms_per_1k', 'Server'), ('client_cpu_ms_per_1k', 'Client'), ('postgres_cpu_ms_per_1k', 'PostgreSQL')],
                'ms', f'CPU time (ms) per 1000 calls, {"1 call at a time" if nb == 1 else f"{nb} simultaneous calls"}', f'cpu-{nb}.svg')
    memory(suites, idle)
    print('Charts written in', CHARTS)
