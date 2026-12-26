#!/usr/bin/env python3
"""luajit.py [-n RUNS] [-s] [-o FILE] [-only NAME,...] PROGRAM[:OPTION...]...: times of LuaJIT's benchmarks.

Each PROGRAM is a texluajit, with options after colons, as `texlive-release/bin/ref/texluajit:-joff`. All print the same or it is said.
The time is the user's, of the fastest of RUNS runs; the programs take turns. The last line is the geometric mean of the ratios to the
first program. -s: a tenth of the work, for a quick look. -o: adds the times to a file as JSON.
"""
import hashlib, json, math, os, resource, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BENCH = os.path.join(ROOT, 'vendor/luajit-tests/bench')
DATA = os.path.join(ROOT, 'build/bench')
# name, argument, file for stdin, the argument for a quick look
RUNS = [('array3d', 200, 0, 100), ('binary-trees', 16, 0, 13), ('chameneos', 1e7, 0, 1e6), ('coroutine-ring', 1e7, 0, 1e6),
        ('euler14-bit', 1e7, 0, 1e6), ('fannkuch', 10, 0, 9), ('fasta', 5e6, 0, 5e5), ('k-nucleotide', '', 'fasta1', ''), ('life', '', 0, ''),
        ('mandelbrot', 2000, 0, 500), ('mandelbrot-bit', 2000, 0, 500), ('md5', 10000, 0, 1000), ('meteor', '', 0, ''), ('nbody', 5e6, 0, 5e5),
        ('nsieve', 11, 0, 8), ('nsieve-bit', 11, 0, 8), ('nsieve-bit-fp', 11, 0, 8), ('partialsums', 1e7, 0, 1e6),
        ('pidigits-nogmp', 2000, 0, 600), ('ray', 8, 0, 6), ('recursive-ack', 10, 0, 8), ('recursive-fib', 37, 0, 31),
        ('revcomp', '', 'fasta1', ''), ('scimark-fft', 20000, 0, 2000), ('scimark-lu', 2000, 0, 200), ('scimark-sor', 20000, 0, 2000),
        ('scimark-sparse', 5e4, 0, 5e3), ('series', 5000, 0, 500), ('spectral-norm', 1500, 0, 400), ('sum-file', '', 'sums', '')]


def number(x):
    return str(int(x)) if x != '' else ''


def data(first):
    os.makedirs(DATA, exist_ok=True)
    f = os.path.join(DATA, 'fasta1')
    if not os.path.exists(f):
        with open(f, 'w') as out:
            subprocess.run([first, os.path.join(BENCH, 'fasta.lua'), '1000000'], stdout=out, check=True)
    f = os.path.join(DATA, 'sums')
    if not os.path.exists(f):
        with open(os.path.join(BENCH, 'SUMCOL_1.txt')) as one, open(f, 'w') as out:
            out.write(one.read() * 1500)


def run(command, stdin):
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    with open(stdin or '/dev/null') as f:
        try: p = subprocess.run(command, stdin=f, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=BENCH, timeout=120)
        except subprocess.TimeoutExpired: return 120.0, '', 1, b'takes too long'
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    return after.ru_utime - before.ru_utime + after.ru_stime - before.ru_stime, hashlib.md5(p.stdout).hexdigest(), p.returncode, p.stdout[-300:]


def main(argv):
    runs, quick, out, only, programs = 3, False, None, None, []
    while argv:
        a = argv.pop(0)
        if a == '-n': runs = int(argv.pop(0))
        elif a == '-s': quick = True
        elif a == '-o': out = argv.pop(0)
        elif a == '-only': only = argv.pop(0).split(',')
        elif a.startswith('-'): return print(__doc__.strip())
        else: programs.append(a)
    if not programs: return print(__doc__.strip())
    commands = [[os.path.abspath(p.split(':')[0])] + p.split(':')[1:] for p in programs]
    data(commands[0][0])
    print('%-16s' % '' + ''.join('%10s' % ('(%d)' % (i + 1)) for i in range(len(programs))))
    all_times, logs = {}, [0.0] * len(programs)
    count = 0
    for name, full, stdin, small in RUNS:
        if only and name not in only: continue
        n = number(small if quick else full)
        times, sums = [1e9] * len(programs), [None] * len(programs)
        for _ in range(runs):
            for i, c in enumerate(commands):
                t, s, status, tail = run(c + [name + '.lua'] + ([n] if n else []), stdin and os.path.join(DATA, stdin))
                times[i] = min(times[i], t)
                sums[i] = s if not status else 'status %d: %s' % (status, tail.decode(errors='replace'))
        count += 1
        for i, t in enumerate(times): logs[i] += math.log(max(t, 0.002) / max(times[0], 0.002))
        note = ''.join('  (%d) differs%s' % (i + 1, ': ' + s if s.startswith('status') else '') for i, s in enumerate(sums) if s != sums[0])
        print('%-16s' % name + ''.join('%10.3f' % t for t in times) + ''.join('%7.2f' % (t / max(times[0], 0.002)) for t in times[1:]) + note, flush=True)
        all_times[name] = times
    if count: print('%-16s' % 'mean' + ' ' * 10 * len(programs) + ''.join('%7.2f' % math.exp(x / count) for x in logs[1:]))
    if out:
        with open(out, 'a') as f: f.write(json.dumps({'programs': programs, 'times': all_times}) + '\n')


if __name__ == "__main__": main(sys.argv[1:])
