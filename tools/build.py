#!/usr/bin/env python3
"""Translate and build TeX Live programs in Blood.

usage: build.py [-n] [-k] [NAME...]     the programs in apps/ when no name is given; the
  others have a finished hand-written version
  -n  skip translation, only run `blood build`
Binaries land in build/bin. Results are summarised in build/status.json.
"""
import concurrent.futures as cf
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'c2b'))
LINK = [sys.executable, os.path.join(ROOT, 'tools', 'c2b', 'link.py')]
BLOOD = os.path.join(ROOT, '.toolchain', 'bin', 'blood')


def load(n):
    with open(os.path.join(ROOT, 'tools', 'c2b', n)) as f:
        return json.load(f)


LIBS, PROGS, OPTS = load('libs.json'), load('programs.json'), load('options.json')


def ns(n):
    return re.sub(r'\W', '_', n) + ('_' if n in LIBS or n[0].isdigit() else '')


def link(args):
    p = subprocess.run(LINK + args + ['--no-runtime'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=ROOT)
    return p.returncode, p.stdout.decode()


def deps_of(prog, log, linkmod):
    by = {os.path.join(linkmod.REF, s['archive']): n for n, s in LIBS.items()}
    seen = []

    def need(n):
        for d in LIBS[n].get('deps', []):
            need(d)
        if n not in seen and not LIBS[n].get('inline'):
            seen.append(n)
    for a in log.program(os.path.join(linkmod.REF, PROGS[prog]))[1]:
        if a in by:
            need(by[a])
    return seen


def icu_data():
    """A static library holding ICU's data file and nothing else."""
    d = os.path.join(ROOT, 'build', 'icudata')
    lib = os.path.join(d, 'libicudt78.a')
    with DATA:
        if not os.path.exists(lib):
            os.makedirs(d, exist_ok=True)
            dat = glob.glob(os.path.join(ROOT, 'vendor', 'texlive-*', 'libs/icu/icu-src/source/data/in/icudt78l.dat'))[0]
            obj = os.path.join(ROOT, 'build', 'icudt78.o')
            asm = '.section __TEXT,__const\n.globl _icudt78_dat\n.p2align 4\n_icudt78_dat:\n.incbin "%s"\n' % dat
            subprocess.run(['clang', '-c', '-mmacosx-version-min=15.0', '-x', 'assembler', '-', '-o', obj], input=asm.encode(), check=True)
            subprocess.run(['ar', 'rcs', lib, obj], check=True)
    return d


DATA = threading.Lock()


def stage(n):
    """A workspace holding just this program and its libraries: Blood loads every member it sees."""
    ws = os.path.join(ROOT, 'build', 'ws', n)
    app = os.path.join(ROOT, 'apps', ns(n))
    os.makedirs(ws, exist_ok=True)
    want, todo = {}, [app]
    while todo:
        d = todo.pop()
        want[os.path.basename(d)] = d
        with open(os.path.join(d, 'package.blood')) as f:
            for x in re.findall(r'Dep \{ name: "(\w+)"', f.read()):
                if x not in want:
                    todo.append(os.path.join(ROOT, 'pkg', x))
    for x in os.listdir(ws):
        if x not in ('.blood', 'workspace.blood'):
            shutil.rmtree(os.path.join(ws, x))
    for x, d in want.items():
        subprocess.run(['cp', '-Rc', d, os.path.join(ws, x)], check=True)       # APFS clone
    if 'icudata' in want:
        subprocess.run(['cp', '-Rc', icu_data(), os.path.join(ws, 'icudata', 'data')], check=True)
    with open(os.path.join(ws, 'workspace.blood'), 'w') as f:
        f.write('Workspace { members: [%s] }\n' % ', '.join('"%s"' % x for x in sorted(want)))
    return ws


def compile_one(n):
    out = os.path.join(ROOT, 'build', 'bin', n)
    log = os.path.join(ROOT, 'build', 'log', n + '.txt')
    opt = OPTS.get(n, [])
    try:
        p = subprocess.run([BLOOD, 'build', ns(n) + '.main', '--lto', 'thin', '-o', out] + opt, cwd=stage(n), stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, timeout=1500)
        rc, txt = p.returncode, p.stdout.decode(errors='replace')
    except subprocess.TimeoutExpired:
        rc, txt = 124, 'timed out'
    with open(log, 'w') as f:
        f.write(txt)
    return n, rc, txt


def main(argv):
    if '-h' in argv or '--help' in argv:
        return print(__doc__.strip())
    if argv[0:1] == ['--app']:              # one already translated package, for the self-tests
        return subprocess.run([BLOOD, 'build', argv[1] + '.main', '-o', argv[2]], cwd=stage(argv[1])).returncode
    skip = '-n' in argv
    names = [a for a in argv if not a.startswith('-')] or [n for n in PROGS if os.path.isdir(os.path.join(ROOT, 'apps', ns(n)))]
    os.makedirs(os.path.join(ROOT, 'build', 'bin'), exist_ok=True)
    os.makedirs(os.path.join(ROOT, 'build', 'log'), exist_ok=True)
    status = {}
    if not skip:
        import link as linkmod
        log = linkmod.Log()
        libs = []
        for n in names:
            for d in deps_of(n, log, linkmod):
                if d not in libs:
                    libs.append(d)
        bad = set()
        with cf.ThreadPoolExecutor(6) as ex:
            done = {}
            for l in libs:                      # dependency order: wait only for one's own deps
                deps = [done[d] for d in LIBS[l].get('deps', [])]
                done[l] = ex.submit(lambda l=l, deps=deps: ([d.result() for d in deps], link(['lib', l]))[1])
            for l, f in done.items():
                rc, txt = f.result()
                if rc:
                    bad.add(l)
                    print('LIB %s\n%s' % (l, '\n'.join(txt.splitlines()[-12:])))
            for n, (rc, txt) in zip(names, ex.map(lambda n: link(['app', ns(n), PROGS[n]]), names)):
                status[n] = 'translated' if rc == 0 else 'translate'
                if rc:
                    print('APP %s\n%s' % (n, '\n'.join(txt.splitlines()[-8:])))
        subprocess.run(LINK + ['runtime'], check=True)
        names = [n for n in names if status[n] == 'translated']
    with cf.ThreadPoolExecutor(6) as ex:
        for n, rc, txt in ex.map(compile_one, names):
            status[n] = 'ok' if rc == 0 else 'build'
            if rc:
                print('BUILD %s: %s' % (n, '\n  '.join([x for x in txt.splitlines() if x.startswith('[') or 'error' in x][:3] or txt.splitlines()[:4])[:600]))
    p = os.path.join(ROOT, 'build', 'status.json')
    old = {}
    if os.path.exists(p):
        with open(p) as f:
            old = json.load(f)
    old.update(status)
    with open(p, 'w') as f:
        json.dump(old, f, indent=1, sort_keys=True)
    ok = sum(1 for v in status.values() if v == 'ok')
    print('%d of %d programs built' % (ok, len(status)))


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
