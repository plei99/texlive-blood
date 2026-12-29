#!/usr/bin/env python3
"""Runs a program from the official TeX Live and its Blood replacement on the same inputs, each in its
own directory (a native build stands in for programs the release lacks, see refbin.sh), and compares exit status, terminal output and every file written.

usage: run.py PROGRAM [-k SUBSTRING] [-v] [--bin DIR]

tools/parity/PROGRAM.py lists the cases: `cases()` yields (name, {file: contents}, arguments, environment).
`setup(binary, dir)`, if there is one, puts files that all cases need into a directory, and gives the environment for them.
"""
import argparse, difflib, importlib, os, shutil, signal, subprocess, sys, tempfile, threading
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
BINS = [os.path.join(ROOT, 'texlive-release/bin', d) for d in ('universal-darwin', 'new')]
sys.path.insert(0, HERE)
# programs that have another name here: see docs/licences.md
RENAMED = {'vlna': 'suture'}


def ours(bin_dir, program):
    """The directory that has our program under its original's name: called by that, it says the same."""
    if program not in RENAMED:
        return bin_dir
    d = os.path.join(ROOT, 'build/old-names', os.path.basename(bin_dir))
    os.makedirs(d, exist_ok=True)
    link, to = os.path.join(d, program), os.path.join(bin_dir, RENAMED[program])
    if not os.path.islink(link) or os.readlink(link) != to:
        if os.path.lexists(link):
            os.remove(link)
        os.symlink(to, link)
    return d


def launch(args, timeout, most=64 << 20, input=None, **more):
    """subprocess.run with the output captured, but a program that prints more than `most` bytes counts as one that takes too long,
    and with it goes all that it started: a wrapper or a driver under it would otherwise run on for ever."""
    p = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True,
                         **({'stdin': subprocess.PIPE} if input is not None else {'stdin': subprocess.DEVNULL}), **more)
    got, over = {}, []

    def end():
        over.append(True)
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass

    def read(name, f):
        parts, size = [], 0
        for part in iter(lambda: f.read1(1 << 16), b''):
            parts.append(part)
            size += len(part)
            if size > most:
                end()
                break
        got[name] = b''.join(parts)
        f.close()

    def write():
        try:
            p.stdin.write(input)
            p.stdin.close()
        except OSError:
            pass

    work = [threading.Thread(target=read, args=(n, f)) for n, f in (('stdout', p.stdout), ('stderr', p.stderr))]
    work += [threading.Thread(target=write)] if input is not None else []
    timer = threading.Timer(timeout, end)
    timer.start()
    try:
        for t in work:
            t.start()
        for t in work:
            t.join()
        p.wait()
    except BaseException:
        end()
        raise
    finally:
        timer.cancel()
    if over:
        raise subprocess.TimeoutExpired(args, timeout)
    return subprocess.CompletedProcess(args, p.returncode, got['stdout'], got['stderr'])


def run(bin_dir, program, files, args, env, typed=None, more={}):
    """What a program prints and writes. `typed` is its standard input."""
    with tempfile.TemporaryDirectory() as top:
        d = os.path.join(top, 'w')
        os.mkdir(d)
        for name, data in files.items():
            p = os.path.join(d, name)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            if data is None:
                os.makedirs(p)
            else:
                with open(p, 'wb') as f:
                    f.write(data.encode() if isinstance(data, str) else data)
        e = {k: v for k, v in os.environ.items() if not k.startswith(('TEX', 'BIB', 'BST'))}
        e.update(more)
        e.update(env, PATH=bin_dir + ':/usr/bin:/bin')
        try:
            r = launch([program] + args, 60, input=typed, cwd=d, env=e, executable=os.path.join(bin_dir, program))
            got = {'status': str(r.returncode).encode(), 'stdout': r.stdout, 'stderr': r.stderr}
        except subprocess.TimeoutExpired:
            got = {'status': b'timeout', 'stdout': b'', 'stderr': b''}
        for base, _, names in os.walk(d):
            for n in names:
                p = os.path.join(base, n)
                rel = os.path.relpath(p, d)
                with open(p, 'rb') as f:
                    data = f.read()
                if files.get(rel) is None or data != (files[rel].encode() if isinstance(files[rel], str) else files[rel]):
                    got[rel] = data
        # what a program's cases say can never be equal, such as addresses
        mask = getattr(importlib.import_module(program), 'mask', bytes)
        return {k: mask(v).replace(os.path.realpath(d).encode(), b'WORK').replace(d.encode(), b'WORK').replace(bin_dir.encode(), b'BIN').replace(os.path.realpath(bin_dir).encode(), b'BIN')
                for k, v in got.items()}


def main():
    ap = argparse.ArgumentParser(usage=__doc__)
    ap.add_argument('program')
    ap.add_argument('-k', default='')
    ap.add_argument('-v', action='store_true', help='show whole differences')
    ap.add_argument('--bin', default='new', help='the directory in texlive-release/bin to test')
    o = ap.parse_args()
    BINS[1] = ours(os.path.join(ROOT, 'texlive-release/bin', o.bin), o.program)
    cases = [c for c in importlib.import_module(o.program).cases() if o.k in c[0]]

    # the release's ttf2pk for arm64 leaves glyphs blank, `%' and `&' among them; the same source built here doesn't
    bins = BINS if os.path.exists(os.path.join(BINS[0], o.program)) and o.program != 'ttf2pk' else [os.path.join(ROOT, 'texlive-release/bin/ref'), BINS[1]]

    setup = getattr(importlib.import_module(o.program), 'setup', None)
    kept = [tempfile.TemporaryDirectory() for b in bins] if setup else []
    more = [setup(os.path.join(b, o.program), k.name) for b, k in zip(bins, kept)] or [{}, {}]

    def both(c):
        r = [run(b, o.program, *c[1:], more=m) for b, m in zip(bins, more)]
        for n in range(3):                  # some write the time, which may have changed in between
            if r[0] == r[1]:
                if n: again.append(c[0])
                break
            r = [run(b, o.program, *c[1:], more=m) for b, m in zip(bins, more)]
        return r
    bad, again = 0, []
    with ThreadPoolExecutor(8) as pool:
        for c, (a, b) in zip(cases, pool.map(both, cases)):
            wrong = [k for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]
            if not wrong:
                continue
            bad += 1
            print('DIFFERS %s: %s' % (c[0], ', '.join(wrong)))
            for k in wrong:
                x, y = (r.get(k, b'(no file)').decode('latin-1').split('\n') for r in (a, b))
                lines = list(difflib.unified_diff(x, y, 'release ' + k, 'blood ' + k, n=1, lineterm=''))
                print('\n'.join('    ' + s[:200] for s in (lines if o.v else lines[:14])))
    print('%d cases, %d differ' % (len(cases), bad) + (', equal at a second try: ' + ' '.join(again[:9]) if again else ''))
    return bad > 0


if __name__ == '__main__':
    sys.exit(main())
