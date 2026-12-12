#!/usr/bin/env python3
"""Build data/*.csv from a bench.py run (medians of the repetitions of each test suite): results.json, idle.json, samples/*.csv, and calls.csv / windows.csv
extracted from PostgreSQL with calls.sql and windows.sql.

Usage: python3 report_data.py <run folder> <test suites comment prefix>
WSBENCH_REPORT=<name> writes data-<name>/*.csv instead of data/*.csv (results of another machine)."""
import csv, json, os, re, statistics, sys

RUN = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else 'run')
PREFIX = (sys.argv[2] if len(sys.argv) > 2 else 'cmp') + '-'
REPORT = os.environ.get('WSBENCH_REPORT', '')
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data' + ('-' + REPORT if REPORT else ''))
TICK = os.sysconf('SC_CLK_TCK')
CALLS = 3003  # 1001 customers x (create, list, get)


def stack_label(stack, mapper):
    return 'C++' if stack == 'cpp' else ('Java (manual)' if mapper == 'manual' else 'Java (MapStruct)')


def ticks_at(samples, group, t):
    """CPU ticks of a group at time t, linearly interpolated between the surrounding samples"""
    key = group + '_ticks'
    if t <= samples[0]['t']:
        return samples[0][key]
    for a, b in zip(samples, samples[1:]):
        if a['t'] <= t <= b['t']:
            return a[key] + (b[key] - a[key]) * (t - a['t']) / (b['t'] - a['t'])
    return samples[-1][key]


def nearest(samples, t):
    return min(samples, key=lambda s: abs(s['t'] - t))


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
    inside = [s for s in samples if t0 <= s['t'] <= t1] or [nearest(samples, (t0 + t1) / 2)]
    row = {'suite': comment[len(PREFIX):], 'stack': stack_label(run['stack'], run['mapper']), 'protocol': run['protocol'],
           'nb': run['nb'], 'window_s': round(t1 - t0, 3), 'throughput': round(CALLS / (t1 - t0))}
    for g in ('server', 'client', 'postgres'):
        cpu = (ticks_at(samples, g, t1) - ticks_at(samples, g, t0)) / TICK
        row[g + '_cpu_s'] = round(cpu, 2)
        row[g + '_cpu_ms_per_1k'] = round(cpu / CALLS * 1e6)  # CPU milliseconds per 1000 calls
        row[g + '_cpu_pct'] = round(cpu / (t1 - t0) * 100)
    for g in ('server', 'client'):
        row[g + '_mem_peak_mb'] = round(max(s[g + '_mem'] for s in inside) / 2**20, 1)
    row['run_wall_s'] = run['wall_s']
    row['client_cpu_total_s'] = run['client']['cpu_s']
    suites.append(row)
    # Timeline: every 0.1 s, CPU % over 0.5 s, memory, around the calls window
    t = t0 - 0.5
    while t <= t1 + 0.5:
        if samples[0]['t'] <= t - 0.25 and t + 0.25 <= samples[-1]['t']:
            s = nearest(samples, t)
            p = {'suite': row['suite'], 't': round(t - t0, 2)}
            for g in ('server', 'client', 'postgres'):
                p[g + '_cpu_pct'] = round((ticks_at(samples, g, t + 0.25) - ticks_at(samples, g, t - 0.25)) / TICK / 0.5 * 100)
            p['server_mem_mb'] = round(s['server_mem'] / 2**20, 1)
            p['client_mem_mb'] = round(s['client_mem'] / 2**20, 1)
            timeline.append(p)
        t += 0.1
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



def medians(rows, key_fields, spread=()):
    """Median of every numeric field over the repetitions (rows with the same suite), min and max of spread fields"""
    groups = {}
    for r in rows:
        groups.setdefault(r['suite'], []).append(r)
    res = []
    for suite, rs in groups.items():
        m = {'suite': suite}
        for k, v in rs[0].items():
            if k == 'suite':
                continue
            if k in key_fields or not isinstance(v, (int, float)):
                m[k] = v
            else:
                med = statistics.median(r[k] for r in rs)
                m[k] = round(med, 3) if isinstance(med, float) else med
            if k in spread:
                m[k + '_min'] = min(r[k] for r in rs)
                m[k + '_max'] = max(r[k] for r in rs)
        m['runs'] = len(rs)
        res.append(m)
    return res


def base(row):
    """Suite name without its repetition suffix"""
    row['suite'] = re.sub(r'-r\d+$', '', row['suite'])
    return row


first_run = {r['suite'] for r in suites if r['suite'].endswith('-r1') or not re.search(r'-r\d+$', r['suite'])}
timeline = [base(p) for p in timeline if p['suite'] in first_run]
suites = medians([base(r) for r in suites], ('stack', 'protocol', 'nb'), ('throughput',))
for r in suites:
    r['throughput'] = round(r['throughput'])
latencies = [base(r) for r in latencies]
errors = {}
for r in latencies:
    errors[(r['suite'], r['method'])] = errors.get((r['suite'], r['method']), 0) + r['errors']
latencies = [{**r, 'suite': r['suite']} for r in medians([{**r, 'suite': r['suite'] + '|' + r['method']} for r in latencies],
                                                           ('stack', 'protocol', 'nb', 'method'))]
for r in latencies:
    r['suite'] = r['suite'].split('|')[0]
    r['calls'] = int(r['calls'])
    r['errors'] = errors[(r['suite'], r['method'])]  # every error of the repetitions

os.makedirs(DATA, exist_ok=True)
write('suites', suites)
write('timeline', timeline)
write('latencies', latencies)
write('idle', idle)
print(len(suites), 'suites,', len(latencies), 'latencies,', len(timeline), 'timeline points')
