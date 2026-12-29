#!/usr/bin/env python3
"""CPU cycles of every program on the cases of its own parity suite, against the release or, for programs it lacks, a native build.

usage: sweep.py [--bin DIR] [-n RUNS] [-c CASES] [-w WORST] [PROGRAM...]

Most cases are small, so this shows start-up and short runs; bench.py has the large inputs. For each program: the sum over the
cases for both sides, the ratio, the ratio without what an empty process costs (- if there is little else), and the ratio in
the case that costs the release most. With -w also the
cases with the lowest ratios, among those that take more than twice what an empty process does.
"""
import argparse, importlib, json, os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'tools/parity'))
from run import launch, ours as ours_in

EMPTY = 4.3e6
BARE = 3.8e6  # an empty C program


def cycles(bin_dir, program, files, args, env, typed=None, more={}):
    """None if the run fails to end by itself."""
    with tempfile.TemporaryDirectory() as d:
        for name, data in files.items():
            p = os.path.join(d, name)
            os.makedirs(p if data is None else os.path.dirname(p), exist_ok=True)
            if data is not None:
                with open(p, 'wb') as f:
                    f.write(data.encode() if isinstance(data, str) else data)
        e = {k: v for k, v in os.environ.items() if not k.startswith(('TEX', 'BIB', 'BST'))}
        e.update(more)
        e.update(env, PATH=bin_dir + ':/usr/bin:/bin')
        try:
            r = launch(['/usr/bin/time', '-l', '-o', d + '.time', os.path.join(bin_dir, program)] + args, 60, input=typed, cwd=d, env=e)
            with open(d + '.time') as f:
                m = re.search(r'(\d+)\s+cycles elapsed', f.read())
            return int(m[1]) if m and 0 <= r.returncode < 128 else None
        except subprocess.TimeoutExpired:
            return None
        finally:
            if os.path.exists(d + '.time'): os.remove(d + '.time')


def measure(program, bins, runs, most):
    m = importlib.import_module(program)
    cases = list(m.cases())
    cases = cases[::max(1, -(-len(cases) // most))]
    setup = getattr(m, 'setup', None)
    kept = [tempfile.TemporaryDirectory() for _ in bins]
    more = [setup(os.path.join(b, program), k.name) if setup else {} for b, k in zip(bins, kept)]
    got = []
    for c in cases:
        least = [None, None]
        for _ in range(runs):
            r = [cycles(b, program, *c[1:], more=x) for b, x in zip(bins, more)]
            if None in r: break
            least = [min(x for x in (a, b) if x) for a, b in zip(least, r)]
        if None not in least: got.append((least[0], least[1], c[0]))
    return got


def main():
    ap = argparse.ArgumentParser(usage=__doc__)
    ap.add_argument('programs', nargs='*')
    ap.add_argument('--bin', default='new')
    ap.add_argument('-n', type=int, default=3)
    ap.add_argument('-c', type=int, default=40)
    ap.add_argument('-j', type=int, default=4)
    ap.add_argument('-w', type=int, default=0)
    o = ap.parse_args()
    d = os.path.join(ROOT, 'texlive-release/bin')
    names = o.programs or sorted(json.load(open(os.path.join(ROOT, 'tools/programs.json'))))

    def one(p):
        if not os.path.exists(os.path.join(ROOT, 'tools/parity', p + '.py')): return p, 'no suite', []
        old = os.path.join(d, 'universal-darwin')
        side = 'release' if os.path.exists(os.path.join(old, p)) and p != 'ttf2pk' else 'native'
        try: return p, side, measure(p, [old if side == 'release' else os.path.join(d, 'ref'), ours_in(os.path.join(d, o.bin), p)], o.n, o.c)
        except Exception as e: return p, repr(e)[:60], []
    with ThreadPoolExecutor(o.j) as pool:
        for p, side, got in pool.map(one, names):
            if not got: print('%-14s %s' % (p, side), flush=True); continue
            a, b, top = sum(x[0] for x in got), sum(x[1] for x in got), max(got)
            own, ours = a - len(got) * BARE, max(b - len(got) * BARE, 1)
            work = '%6.2f' % (own / ours) if own > len(got) * 1e6 else '     -'
            print('%-14s %-7s %3d cases %8.1f %8.1f Mc  %6.2f  work %s  top %6.2f  %.1f Mc %s' % (p, side, len(got), a / 1e6, b / 1e6, a / b, work, top[0] / top[1], top[0] / 1e6, top[2][:40]), flush=True)
            for a, b, name in sorted((x for x in got if max(x[:2]) > EMPTY * 2), key=lambda x: x[0] / x[1])[:o.w]:
                print('    %6.2f %8.1f %8.1f Mc  %s' % (a / b, a / 1e6, b / 1e6, name), flush=True)


if __name__ == '__main__':
    main()
