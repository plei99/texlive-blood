#!/usr/bin/env python3
"""Damages the input files of a program's parity cases at random and compares the original with its replacement.

usage: mutate.py [--bin DIR] [-n RUNS] [--seed N] [-v] PROGRAM...

Runs that the original does not survive (a signal, a timeout) are left out: there is nothing to compare with.
A program that writes a file of more than 64 MB is stopped by a signal.
"""
import argparse, importlib, os, random, resource, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
import run

WORDS = [b'0', b'-1', b'255', b'256', b'65536', b'2147483648', b'99999999999', b'{', b'}', b'(', b')', b'"', b'\\', b'%', b'\n', b'\n\n', b'\r', b'\0', b' ', b'\t', b'\xff', b'\xc3\xa9', b'\xe3\x81\x82', b'']


def damaged(r, data, others):
    """`data` with one to five changes; text keeps its lines more often than not."""
    data = bytearray(data)
    text = b'\0' not in data[:2000]
    for _ in range(r.choice([1, 1, 2, 3, 5])):
        n = len(data)
        at = r.randrange(n + 1)
        what = r.randrange(9)
        if what == 0 and n: data[at % n] = r.randrange(32, 127) if text and r.random() < .8 else r.randrange(256)
        elif what == 1: del data[at:at + r.choice([1, 2, 4, 30])]
        elif what == 2: data[at:at] = r.choice(WORDS)
        elif what == 3: del data[at:]
        elif what == 4: data[at:at] = data[r.randrange(n + 1):][:r.choice([1, 5, 50])]
        elif what == 5 and n: data[at % n] ^= 1 << r.randrange(8)
        elif text:
            lines = bytes(data).split(b'\n')
            i, j = r.randrange(len(lines)), r.randrange(len(lines))
            if what == 6: lines[i], lines[j] = lines[j], lines[i]
            elif what == 7: del lines[i]
            else: lines.insert(i, (r.choice(others) if others and r.random() < .5 else lines[j]))
            data = bytearray(b'\n'.join(lines))
        elif what == 6 and n: data[at % n:at % n + 4] = r.randrange(1 << 32).to_bytes(4, 'big')
    return bytes(data)


def local(name, files, args, env, *_):
    """The case with copies of the files that its arguments name by their full paths, so that these can be damaged too."""
    files, args = dict(files), list(args)
    for i, a in enumerate(args):
        base = os.path.basename(a)
        if a.startswith('/') and base not in files and os.path.isfile(a) and os.path.getsize(a) < 300000:
            with open(a, 'rb') as f: files[base] = f.read()
            args[i] = base
    return name, files, args, env


def main():
    ap = argparse.ArgumentParser(usage=__doc__)
    ap.add_argument('programs', nargs='+')
    ap.add_argument('--bin', default='new')
    ap.add_argument('-n', type=int, default=200)
    ap.add_argument('--seed', type=int, default=1)
    ap.add_argument('-j', type=int, default=6)
    ap.add_argument('-v', action='store_true')
    o = ap.parse_args()
    size = resource.getrlimit(resource.RLIMIT_FSIZE)[1]
    size = 64 << 20 if size == resource.RLIM_INFINITY else min(size, 64 << 20)
    resource.setrlimit(resource.RLIMIT_FSIZE, (size, size))
    d = os.path.join(run.ROOT, 'texlive-release/bin')
    for p in o.programs:
        m = importlib.import_module(p)
        old = os.path.join(d, 'universal-darwin')
        bins = [old if os.path.exists(os.path.join(old, p)) and p != 'ttf2pk' else os.path.join(d, 'ref'), os.path.join(d, o.bin)]
        cases = [c for c in (local(*c) for c in m.cases()) if any(v and len(v) < 300000 for v in c[1].values())]
        if not cases: print(p, 'no cases with files'); continue
        lines = [l for c in cases[:60] for v in c[1].values() if v and len(v) < 50000 for l in (v.encode() if isinstance(v, str) else v).split(b'\n')[:200]]
        setup = getattr(m, 'setup', None)
        kept = [tempfile.TemporaryDirectory() for _ in bins]
        more = [setup(os.path.join(b, p), k.name) if setup else {} for b, k in zip(bins, kept)]

        def one(seed):
            r = random.Random('%s %d' % (p, seed))
            name, files, args, env = r.choice(cases)[:4]
            files = {k: v.encode() if isinstance(v, str) else v for k, v in files.items()}
            f = r.choice([k for k, v in files.items() if v and len(v) < 300000])
            files[f] = damaged(r, files[f], lines)
            got = [run.run(b, p, files, args, env, more=x) for b, x in zip(bins, more)]
            if got[0] != got[1]: got = [run.run(b, p, files, args, env, more=x) for b, x in zip(bins, more)]
            return seed, name, f, files, args, got
        lost, bad = 0, []
        with ThreadPoolExecutor(o.j) as pool:
            for seed, name, f, files, args, (a, b) in pool.map(one, range(o.seed, o.seed + o.n)):
                if a['status'] == b'timeout' or a['status'][:1] == b'-': lost += 1; continue
                if a == b: continue
                keys = [k for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]
                bad.append(seed)
                if o.v:
                    print('  %d %s, %s damaged, %s: %s' % (seed, name, f, args, ' '.join(keys)))
                    k = keys[0] if keys != ['stderr'] else 'stderr'
                    x, y = (g.get(k, b'(no file)').decode('latin-1').split('\n') for g in (a, b))
                    i = next((i for i, (s, t) in enumerate(zip(x, y)) if s != t), min(len(x), len(y)))
                    print('     %s:%d\n      - %r\n      + %r' % (k, i + 1, '\n'.join(x[i:i + 1])[:160], '\n'.join(y[i:i + 1])[:160]))
        print('%-14s %d runs, %d without the original, %d differ: %s' % (p, o.n, lost, len(bad), ' '.join(map(str, bad[:20]))), flush=True)


if __name__ == '__main__':
    sys.exit(main())
