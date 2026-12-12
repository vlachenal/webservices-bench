#!/usr/bin/env python3
"""Build data/*.csv from a bench.py run: results.json, idle.json, samples/*.csv, and calls.csv / windows.csv
extracted from PostgreSQL with calls.sql and windows.sql.

Usage: python3 report_data.py <run folder> <test suites comment prefix>"""
import csv, json, os, sys

RUN = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else 'run')
PREFIX = (sys.argv[2] if len(sys.argv) > 2 else 'cmp') + '-'
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
TICK = os.sysconf('SC_CLK_TCK')
CALLS = 3003  # 1001 customers x (create, list, get)


def stack_label(stack, mapper):
    return 'C++' if stack == 'cpp' else ('Java (manual)' if mapper == 'manual' else 'Java (MapStruct)')


def write(name, rows):
    with open(f'{DATA}/{name}.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


runs = {r['comment']: r for r in json.load(open(f'{RUN}/results.json'))}
windows = {c: (int(s) / 1e9, int(e) / 1e9) for c, s, e in csv.reader(open(f'{RUN}/windows.csv'))}

# Suites: CPU and memory during the calls window (first client start to last client end, CLOCK_MONOTONIC) +
suites, timeline = [], []
for comment, (t0, t1) in sorted(windows.items()):
    run = runs[comment]
    samples = [{k: float(v) for k, v in r.items()} for r in csv.DictReader(open(f'{RUN}/samples/{comment}.csv'))]
    before = [s for s in samples if s['t'] < t0]
    after = [s for s in samples if s['t'] > t1]
    a = before[-1] if before else samples[0]
    b = after[0] if after else samples[-1]
    inside = [s for s in samples if t0 <= s['t'] <= t1] or [a, b]
    row = {'suite': comment[len(PREFIX):], 'stack': stack_label(run['stack'], run['mapper']), 'protocol': run['protocol'],
           'nb': run['nb'], 'window_s': round(t1 - t0, 3), 'throughput': round(CALLS / (t1 - t0))}
    for g in ('server', 'client', 'postgres'):
        cpu = (b[g + '_ticks'] - a[g + '_ticks']) / TICK
        row[g + '_cpu_s'] = round(cpu, 2)
        row[g + '_cpu_ms_per_1k'] = round(cpu / CALLS * 1e6)  # CPU milliseconds per 1000 calls
        row[g + '_cpu_pct'] = round(cpu / (b['t'] - a['t']) * 100)
    for g in ('server', 'client'):
        row[g + '_mem_peak_mb'] = round(max(s[g + '_mem'] for s in inside) / 2**20, 1)
    row['run_wall_s'] = run['wall_s']
    row['client_cpu_total_s'] = run['client']['cpu_s']
    suites.append(row)
    # Timeline: CPU % over 1 s (5 samples), memory, around the calls window
    for i, s in enumerate(samples):
        if s['t'] < t0 - 0.5 or s['t'] > t1 + 0.5:
            continue
        j, k = max(0, i - 2), min(len(samples) - 1, i + 2)
        dt = samples[k]['t'] - samples[j]['t']
        if dt <= 0:
            continue
        p = {'suite': row['suite'], 't': round(s['t'] - t0, 2)}
        for g in ('server', 'client', 'postgres'):
            p[g + '_cpu_pct'] = round((samples[k][g + '_ticks'] - samples[j][g + '_ticks']) / TICK / dt * 100)
        p['server_mem_mb'] = round(s['server_mem'] / 2**20, 1)
        p['client_mem_mb'] = round(s['client_mem'] / 2**20, 1)
        timeline.append(p)
# Suites -

# Latencies per suite and method +
latencies = []
for r in csv.DictReader(open(f'{RUN}/calls.csv')):
    run = runs[r['comment']]
    latencies.append({'suite': r['comment'][len(PREFIX):], 'stack': stack_label(run['stack'], run['mapper']),
                      'protocol': r['protocol'], 'nb': int(r['nb_threads']), 'method': r['method'],
                      'calls': int(r['calls']), 'errors': int(r['errors']),
                      'client_avg_us': float(r['client_avg_us']), 'client_p50_us': float(r['client_p50_us']),
                      'client_p95_us': float(r['client_p95_us']), 'server_avg_us': float(r['server_avg_us']),
                      'overhead_avg_us': round(float(r['client_avg_us']) - float(r['server_avg_us']), 1)})
# Latencies -

# Idle servers (3 s after start, before any call) +
idle = [{'stack': {'java': 'Java', 'cpp': 'C++'}[k], 'server_mem_mb': v['mem_avg_mb'], 'server_cpu_pct': v['cpu_avg_pct']}
        for k, v in json.load(open(f'{RUN}/idle.json')).items()]
# Idle servers -

os.makedirs(DATA, exist_ok=True)
write('suites', suites)
write('timeline', timeline)
write('latencies', latencies)
write('idle', idle)
print(len(suites), 'suites,', len(latencies), 'latencies,', len(timeline), 'timeline points')
