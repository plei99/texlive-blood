#!/usr/bin/env python3
"""Where a benchmark case spends its time.

usage: profile.py CASE BINARY [N [RUNS]]     BINARY needs symbols (blood build --symbols, or a clang build)
"""
import bisect
import collections
import os
import re
import shutil
import subprocess
import sys

import bench as b


def sample(case, exe, side):
    lib, d = b.WORK + '/sampler.dylib', b.WORK + '/prof/' + case
    src = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sampler.c')
    if not os.path.exists(lib) or os.path.getmtime(lib) < os.path.getmtime(src):
        subprocess.run(['clang', '-O2', '-dynamiclib', src, '-o', lib], check=True)
    _, files, _, args = b.CASES[case]
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    for f in files:
        f = os.path.join(b.WORK, 'in', f)
        shutil.copytree(f, d, dirs_exist_ok=True) if os.path.isdir(f) else shutil.copy(f, d)
    out = d + '/.pcs'
    subprocess.run([exe] + args, cwd=d, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                   env=dict(b.env(side), PWD=d, DYLD_INSERT_LIBRARIES=lib, PROF_OUT=out))
    with open(out) as f:
        slide = int(f.readline(), 16)
        rows = [(int(p, 16) - slide, int(l, 16) - slide, s) for p, l, s in (x.split() for x in f)]
    return rows


def main():
    case, exe, n = sys.argv[1], os.path.abspath(sys.argv[2]), int((sys.argv[3:] or [30])[0])
    syms = []
    for l in subprocess.run(['nm', '-n', exe], stdout=subprocess.PIPE).stdout.decode().splitlines():
        m = re.match(r'([0-9a-f]{16}) [tT] (.*)', l)
        if m:
            syms.append((int(m.group(1), 16), re.sub(r'^_(blood\$)?|\$[0-9a-f]{32}', '', m.group(2))))
    at = [s[0] for s in syms]

    def name(pc):
        i = bisect.bisect(at, pc) - 1
        return syms[i][1] if 0 <= i and pc - at[i] < 1 << 20 else None
    runs = int((sys.argv[4:] or [1])[0])
    rows = sum((sample(case, exe, 'blood' if '/build/bin/' in exe or '/build/sym/' in exe else 'ref' if '/ref/' in exe else 'xe' if '/xe/' in exe else 'new') for _ in range(runs)), [])
    c = collections.Counter(name(p) or '%s < %s' % (s, name(l) or '(system)') for p, l, s in rows)
    print('%d samples' % len(rows))
    for k, v in c.most_common(n):
        print('%6.1f%%  %s' % (100 * v / len(rows), k))


if __name__ == '__main__':
    main()
