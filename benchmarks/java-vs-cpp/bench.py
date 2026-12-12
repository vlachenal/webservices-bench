#!/usr/bin/env python3
"""Comparative benchmark: Java (webservices-bench + client) vs C++ (webservices-bench-cpp + client-cpp) on PostgreSQL.
Monitors CPU and memory of server, client and PostgreSQL processes through /proc (Linux).

Usage: WSBENCH_PROJECTS=<projects folder> ANCH_PREFIX=<AnCH prefix> NGINX_PREFIX=<nginx prefix> python3 bench.py
The PostgreSQL database of webservices-bench (sql/customer.sql, apibenchmark account) has to be running and port
8080 free. Results are then extracted by report_data.py (see results-java-vs-cpp.md)."""
import csv, json, os, re, shutil, signal, subprocess, sys, threading, time, urllib.request

# Configuration (environment variables) +
# Folder of webservices-bench, webservices-bench-client, webservices-bench-cpp and webservices-bench-client-cpp
# (built: Gradle bootJar, CMake Release builds in build/ and build-release/)
HOME = os.environ.get('WSBENCH_PROJECTS', os.path.abspath(os.path.join(os.path.dirname(__file__), '../../..')))
# Output folder: logs, /proc samples and results.json
OUT = os.path.abspath(os.environ.get('WSBENCH_OUT', 'run'))
# AnCH framework installation prefix (shared libraries) and nginx built with anch-rest module
ANCH_LIB = os.path.join(os.environ.get('ANCH_PREFIX', '/usr/local'), 'lib')
NGINX = os.environ.get('NGINX_PREFIX', '/usr/local/nginx')
# Test suites comment prefix
TAG = os.environ.get('WSBENCH_TAG', 'cmp-' + time.strftime('%Y%m%d'))
# Configuration -

TICK = os.sysconf('SC_CLK_TCK')
PAGE = os.sysconf('SC_PAGE_SIZE')
# CPU sampling period: CPU of a test suite is interpolated at its first and last call, from the surrounding samples
PERIOD = float(os.environ.get('WSBENCH_PERIOD', '0.02'))
# Processes list and memory refresh period (listing /proc is too expensive for every CPU sample)
SLOW_PERIOD = 0.2
# Executions of each test suite (results are the medians)
REPEAT = int(os.environ.get('WSBENCH_REPEAT', '3'))


def _cpu():
    with open('/proc/cpuinfo') as f:
        for line in f:
            if line.startswith('model name'):
                return line.split(':', 1)[1].strip()[:64]
    return 'unknown'


def _memory():
    with open('/proc/meminfo') as f:
        return str(round(int(f.readline().split()[1]) / 2**20)) + 'GB'


CPU = os.environ.get('WSBENCH_CPU', _cpu())
MEM = os.environ.get('WSBENCH_MEMORY', _memory())

PROTOCOLS = ['rest', 'thrift', 'protobuf']
# Numbers of simultaneous calls (comma separated)
NB_CALLS = [int(n) for n in os.environ.get('WSBENCH_NB_CALLS', '1,4,8').split(',')]
# Servers to run (comma separated: java, cpp)
SERVERS = os.environ.get('WSBENCH_SERVERS', 'java,cpp').split(',')
# Maximum size of the servers' PostgreSQL connections pools (servers' configuration when empty)
DB_POOL = os.environ.get('WSBENCH_DB_POOL', '')
# Threads of the C++ server's nginx thread pool, which executes the handlers (nginx configuration when empty)
CPP_THREADS = os.environ.get('WSBENCH_CPP_THREADS', '')


def log(*args):
    print(time.strftime('%H:%M:%S'), *args, flush=True)


# /proc helpers +
def cpu_ticks(pid):
    try:
        with open(f'/proc/{pid}/stat') as f:
            fields = f.read().rsplit(')', 1)[1].split()
        return int(fields[11]) + int(fields[12])  # utime + stime
    except (FileNotFoundError, ProcessLookupError, IndexError):
        return None


def rss(pid):
    try:
        with open(f'/proc/{pid}/statm') as f:
            return int(f.read().split()[1]) * PAGE
    except (FileNotFoundError, ProcessLookupError):
        return 0


def pss(pid):
    try:
        with open(f'/proc/{pid}/smaps_rollup') as f:
            for line in f:
                if line.startswith('Pss:'):
                    return int(line.split()[1]) * 1024
    except (FileNotFoundError, ProcessLookupError, PermissionError):
        pass
    return 0


def children(pid):
    res = []
    try:
        for tid in os.listdir(f'/proc/{pid}/task'):
            with open(f'/proc/{pid}/task/{tid}/children') as f:
                res += [int(c) for c in f.read().split()]
    except FileNotFoundError:
        pass
    return res


def tree(pid):
    res = [pid]
    for c in children(pid):
        res += tree(c)
    return res


def postgres_pids():
    res = []
    for d in os.listdir('/proc'):
        if d.isdigit():
            try:
                with open(f'/proc/{d}/comm') as f:
                    if f.read().strip() in ('postgres', 'postmaster'):
                        res.append(int(d))
            except (FileNotFoundError, ProcessLookupError):
                pass
    return res
# /proc helpers -


class Monitor(threading.Thread):
    """Samples CPU ticks and memory of server / client / postgres process groups"""

    def __init__(self, groups, samples_file):
        super().__init__(daemon=True)
        self.groups = groups  # name -> (callable returning pids, memory function)
        self.stop_evt = threading.Event()
        self.samples = []
        self.samples_file = samples_file
        self.last = {}  # (group, pid) -> ticks: processes ending between samples keep their last value
        self.pids = {}  # group -> pids, refreshed every SLOW_PERIOD
        self.mem = {}  # group -> memory, refreshed every SLOW_PERIOD
        self.refreshed = 0.0

    def sample(self):
        now = time.monotonic()
        slow = now - self.refreshed >= SLOW_PERIOD
        if slow:
            self.refreshed = now
        row = {'t': now}
        for name, (pids_fn, mem_fn) in self.groups.items():
            if slow or name not in self.pids:
                self.pids[name] = pids_fn()
            mem = 0
            for pid in self.pids[name]:
                t = cpu_ticks(pid)
                if t is not None:
                    self.last[(name, pid)] = t
                    if slow:
                        mem += mem_fn(pid)
            if slow:
                self.mem[name] = mem
            row[name + '_ticks'] = sum(v for (g, _), v in self.last.items() if g == name)
            row[name + '_mem'] = self.mem.get(name, 0)
        return row

    def run(self):
        while not self.stop_evt.is_set():
            self.samples.append(self.sample())
            self.stop_evt.wait(PERIOD)
        self.refreshed = 0.0
        self.samples.append(self.sample())

    def stop(self):
        self.stop_evt.set()
        self.join()
        with open(self.samples_file, 'w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(self.samples[0].keys()))
            w.writeheader()
            w.writerows(self.samples)
        res = {'wall_s': self.samples[-1]['t'] - self.samples[0]['t']}
        for name in self.groups:
            ticks = [s[name + '_ticks'] for s in self.samples]
            mems = [s[name + '_mem'] for s in self.samples]
            cpu_s = (ticks[-1] - ticks[0]) / TICK
            # Peak CPU over 1 s
            peaks, j = [], 0
            for i, s in enumerate(self.samples):
                while s['t'] - self.samples[j]['t'] > 1.0:
                    j += 1
                if s['t'] - self.samples[j]['t'] >= 0.5:
                    peaks.append((ticks[i] - ticks[j]) / TICK / (s['t'] - self.samples[j]['t']) * 100)
            peaks = peaks or [0]
            res[name] = {'cpu_s': round(cpu_s, 2),
                         'cpu_avg_pct': round(cpu_s / res['wall_s'] * 100, 1),
                         'cpu_peak_pct': round(max(peaks), 1),
                         'mem_avg_mb': round(sum(mems) / len(mems) / 2**20, 1),
                         'mem_peak_mb': round(max(mems) / 2**20, 1)}
        res['wall_s'] = round(res['wall_s'], 2)
        return res


def wait_http(url, timeout=120):
    end = time.time() + timeout
    while time.time() < end:
        try:
            with urllib.request.urlopen(url, timeout=2) as r:
                if r.status < 500:
                    return
        except Exception:
            time.sleep(0.5)
    raise RuntimeError('Server did not start: ' + url)


# Servers +
class JavaServer:
    name = 'java'

    def start(self):
        env = dict(os.environ, HARDWARE_CPU=CPU, HARDWARE_MEMORY=MEM)
        self.log = open(f'{OUT}/java-server.log', 'w')
        args = ['--logging.level.com.github.vlachenal=INFO']
        if DB_POOL:
            args.append(f'--ds.customer.maximumPoolSize={DB_POOL}')
        self.proc = subprocess.Popen(['java', '-jar', f'{HOME}/webservices-bench/build/libs/webservices-bench.jar'] + args,
                                     cwd=OUT, env=env, stdout=self.log, stderr=subprocess.STDOUT)
        wait_http('http://127.0.0.1:8080/rest/customer')
        self.pids = lambda: [self.proc.pid]

    def stop(self):
        self.proc.send_signal(signal.SIGTERM)
        self.proc.wait(60)
        self.log.close()


class CppServer:
    name = 'cpp'

    def start(self):
        work = f'{OUT}/nginx-run'
        shutil.rmtree(work, ignore_errors=True)
        os.makedirs(f'{work}/logs')
        os.makedirs(f'{work}/tmp')
        p = f'{HOME}/webservices-bench-cpp'
        with open(f'{p}/conf/wsbench-postgresql.ini') as f:
            ini = f.read()
        if DB_POOL:
            ini = re.sub(r'(?m)^(\[anch::sql\.wsbench\.pool\][^\[]*?^max-size=)\d+', rf'\g<1>{DB_POOL}', ini)
        with open(f'{work}/wsbench-postgresql.ini', 'w') as f:
            f.write(ini)
        with open(f'{p}/nginx/nginx.conf') as f:
            conf = f.read()
        conf = (conf.replace('@NGINX_MODULE@', f'{NGINX}/modules/ngx_http_anch_rest_module.so')
                .replace('@WSBENCH_APP@', f'{p}/build/libwsbench-nginx.so')
                .replace('@WSBENCH_CONF@', f'{work}/wsbench-postgresql.ini')
                .replace('@WORK_DIR@', work)
                .replace('listen 8080', 'listen 127.0.0.1:8080'))
        if CPP_THREADS:
            conf = re.sub(r'(?m)^thread_pool default threads=\d+;', f'thread_pool default threads={CPP_THREADS};', conf)
        # nginx removes environment variables from workers: keep hardware ones
        conf = 'env WSBENCH_CPU;\nenv WSBENCH_MEMORY;\n' + conf
        with open(f'{work}/nginx.conf', 'w') as f:
            f.write(conf)
        env = dict(os.environ, LD_LIBRARY_PATH=ANCH_LIB, WSBENCH_CPU=CPU, WSBENCH_MEMORY=MEM)
        subprocess.run([f'{NGINX}/sbin/nginx', '-p', work, '-c', f'{work}/nginx.conf'], cwd=work, env=env, check=True)
        wait_http('http://127.0.0.1:8080/rest/customer')
        with open(f'{work}/nginx.pid') as f:
            self.master = int(f.read())
        self.pids = lambda: tree(self.master)

    def stop(self):
        os.kill(self.master, signal.SIGQUIT)
        for _ in range(100):
            if not os.path.exists(f'/proc/{self.master}'):
                return
            time.sleep(0.2)
# Servers -


# Clients +
def java_client(proto, nb, mapper, comment):
    env = dict(os.environ, CPU=CPU, MEMORY=MEM)
    return (['java', '-jar', f'{HOME}/webservices-bench-client/build/libs/webservices-bench-client-0.1.0.jar',
             proto, str(nb), 'none', comment, mapper], OUT, env)


def cpp_client(proto, nb, mapper, comment):
    d = f'{HOME}/webservices-bench-client-cpp/build-release'
    env = dict(os.environ, LD_LIBRARY_PATH=ANCH_LIB, WSBENCH_CPU=CPU, WSBENCH_MEMORY=MEM)
    return ([f'{d}/wsbench-client-cpp', '-f', d, '-z', 'none', '-c', comment, '-m', mapper, proto, str(nb)], d, env)
# Clients -


def run(server, client_fn, proto, nb, mapper, comment, results):
    cmd, cwd, env = client_fn(proto, nb, mapper, comment)
    with open(f'{OUT}/logs/{comment}.log', 'w') as out:
        holder = {}
        mon = Monitor({'server': (server.pids, rss),
                       'client': (lambda: tree(holder['p'].pid) if 'p' in holder else [], rss),
                       'postgres': (postgres_pids, pss)},
                      f'{OUT}/samples/{comment}.csv')
        holder['p'] = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=out, stderr=subprocess.STDOUT)
        mon.start()
        code = holder['p'].wait()
        res = mon.stop()
    res.update({'comment': comment, 'stack': server.name, 'protocol': proto, 'nb': nb, 'mapper': mapper, 'exit': code})
    log(f'{comment}: exit={code} wall={res["wall_s"]}s server_cpu={res["server"]["cpu_s"]}s '
        f'client_cpu={res["client"]["cpu_s"]}s pg_cpu={res["postgres"]["cpu_s"]}s '
        f'server_mem_peak={res["server"]["mem_peak_mb"]}MB client_mem_peak={res["client"]["mem_peak_mb"]}MB')
    if results is not None:
        results.append(res)
        with open(f'{OUT}/results.json', 'w') as f:
            json.dump(results, f, indent=1)


def main():
    log('Output in', OUT, '- test suites comment prefix', TAG)
    os.makedirs(f'{OUT}/logs', exist_ok=True)
    os.makedirs(f'{OUT}/samples', exist_ok=True)
    results = []
    idles = {}
    plans = [(JavaServer(), java_client, ['manual', 'mapstruct']), (CppServer(), cpp_client, ['manual'])]
    plans = [plan for plan in plans if plan[0].name in SERVERS]
    for server, client_fn, mappers in plans:
        log('Start', server.name, 'server')
        server.start()
        try:
            idle = Monitor({'server': (server.pids, rss)}, f'{OUT}/samples/{server.name}-idle.csv')
            idle.start(); time.sleep(3)
            idle_res = idle.stop()['server']
            log(server.name, 'idle:', idle_res)
            idles[server.name] = idle_res
            with open(f'{OUT}/idle.json', 'w') as f:
                json.dump(idles, f, indent=1)
            for mapper in mappers:  # warm-up (JIT of every mapper, connections pools), not recorded
                for proto in PROTOCOLS:
                    run(server, client_fn, proto, 4, mapper, f'{TAG}-warmup-{server.name}-{mapper}-{proto}', None)
            for rep in range(1, REPEAT + 1):  # repetitions spread in time, mappers order alternated
                for mapper in (mappers if rep % 2 else mappers[::-1]):
                    for proto in PROTOCOLS:
                        for nb in NB_CALLS:
                            run(server, client_fn, proto, nb, mapper, f'{TAG}-{server.name}-{mapper}-{proto}-{nb}-r{rep}', results)
        finally:
            server.stop()
            time.sleep(2)
    log('Done')


if __name__ == '__main__':
    main()
