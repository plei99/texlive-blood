#!/usr/bin/env python3
"""Tests of aleph and lamed: DVI files, logs, terminal output and exit codes must be those of the reference.

The official release has no Aleph, so the reference is one built from the same sources. The documents are those of
tex.py, the files in tools/parity/aleph, upstream's own tests, and random ones. What the reference tells of the
memory it used is not compared after a format is loaded.

At the end of a line with text in a direction of its own, the reference makes a node with `new_dir(dir-64)`, whose
parameter is a `small_number`, unsigned in C; it then reads its tables of directions far past their ends. Such documents
need a reference whose `new_dir` takes an integer (one word in alephcoerce.h and one in aleph0.c): --ref-bin.

    python3 tools/parity/aleph.py [-k TEXT] [--ref-bin DIR] [--new-bin DIR] [--random N] [--seed N] [-v]
"""
import argparse
import difflib
import os
import re
import resource
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tex  # noqa: E402
import aleph_files  # noqa: E402
import aleph_random  # noqa: E402

ROOT = os.environ.get('TEXLIVE_BLOOD', os.path.dirname(os.path.dirname(HERE)))
DOCS = os.path.join(HERE, 'aleph')
SOURCE = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c')
REFERENCE = os.path.join(ROOT, 'texlive-release/bin/ref')
# how much of the pool is left depends on the length of the paths in it, which another reference changes
POOL = re.compile(rb'(?<=string characters )out of \d+')
MEMORY = re.compile(rb'(?m)^ *\d+ words of memory out of \d+$|^ *Memory usage before: .*\n(?: after.*\n)?|; still untouched: \d+')
# the reference shows the numbers of processes in its table of equivalents as if they were lists of tokens
PROCESSES = re.compile(rb'(\\errhelp=)[^{}]*\}')
# lines that end in a lone carriage return, and metric files that ask for more than there is
GIVES_UP = [b'ocp_buf_size', b'memory exhausted']
SAME_PLACE = True


class Case:
    def __init__(self, name, args, files, stdin=b'', prog='aleph', env=None, steps=None, seconds=60, expect=None):
        self.name, self.files, self.env, self.seconds, self.expect = name, files, env or {}, seconds, expect
        self.steps = steps or [(prog, args, stdin)]


def limit():
    resource.setrlimit(resource.RLIMIT_FSIZE, (500000000, 500000000))


def run(bin_dir, formats, case, where):
    shutil.rmtree(where, ignore_errors=True)
    os.makedirs(where)
    given = {}
    for name, data in case.files.items():
        path = os.path.join(where, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if data is None:
            os.makedirs(path, exist_ok=True)
            continue
        given[name] = data.encode() if isinstance(data, str) else data
        with open(path, 'wb') as f:
            f.write(given[name])
        if given[name].startswith(b'#!'):
            os.chmod(path, 0o755)
        os.utime(path, (1700000000, 1700000000))
    env = {k: v for k, v in os.environ.items() if not k.startswith(('TEX', 'BIB', 'BST'))}
    env.update(tex.FIXED_ENV, PATH=bin_dir + ':/usr/bin:/bin', TEXFORMATS='.:' + formats + ':')
    # the reference writes the width of text the other way over whatever is in its buffer if the place is gone already
    env['dvi_buf_size'] = '65536'
    env.update(case.env)
    got = {}
    loads = False
    for i, (prog, args, stdin) in enumerate(case.steps):
        loads = loads or '-ini' not in args
        try:
            r = subprocess.run([prog] + args, cwd=where, env=env, input=stdin, capture_output=True, timeout=case.seconds,
                               executable=os.path.join(bin_dir, prog), preexec_fn=limit)
            status, out, err = str(r.returncode).encode() if r.returncode >= 0 else b'crash', r.stdout, r.stderr
        except subprocess.TimeoutExpired:
            status, out, err = b'timeout', b'', b''
        got['status %d' % i], got['stdout %d' % i], got['stderr %d' % i] = status, out, err
    for top, _, names in os.walk(where):
        for n in names:
            name = os.path.relpath(os.path.join(top, n), where)
            if n.endswith('.fmt'):
                continue
            with open(os.path.join(top, n), 'rb') as f:
                data = f.read()
            if given.get(name) != data:
                got[name] = data
    for k, v in got.items():
        for path in (os.path.realpath(where), where):
            v = v.replace(path.encode(), b'WORK')
        v = v.replace(bin_dir.encode(), b'BIN')
        if loads and (k.endswith('.log') or k.startswith('stdout')):
            v = MEMORY.sub(b'<memory>', v)
            if b'\\errhelp=' in v.replace(b'\n', b''):
                # what the reference shows there is of any length, so lines may break anywhere
                v = PROCESSES.sub(rb'\1}', v.replace(b'\n', b''))
            v = v if SAME_PLACE else POOL.sub(b'<pool>', v)
        got[k] = v
    return got


def make_formats(bin_dir, to):
    """aleph.fmt is plain TeX with e-TeX's extensions, alephtex.fmt without, etexal.fmt e-TeX's own format."""
    os.makedirs(to)
    for name, args in (('aleph', ['-etex', '*aleph.ini']), ('alephtex', ['aleph.ini']), ('etexal', ['-etex', '\\input etex.src \\dump'])):
        env = {k: v for k, v in os.environ.items() if not k.startswith(('TEX', 'BIB', 'BST'))}
        env.update(tex.FIXED_ENV, PATH=bin_dir + ':/usr/bin:/bin')
        r = subprocess.run(['aleph', '-ini', '-jobname=' + name, '-interaction=nonstopmode'] + args, cwd=to, env=env,
                           stdin=subprocess.DEVNULL, capture_output=True, executable=os.path.join(bin_dir, 'aleph'))
        if r.returncode:
            raise RuntimeError('no format %s of %s: %s' % (name, bin_dir, r.stdout.decode('latin-1')[-800:]))


def tex_cases():
    """The cases of tex.py, for Aleph instead of tex, etex and pdftex."""
    def change(prog, args):
        args = [a for a in args if not a.startswith('-output-format')]
        return (['-etex'] if prog != 'tex' and '-ini' in args and '-etex' not in args else []) + args
    for c in tex.full_cases():
        if c['prog'] == 'latex':
            continue
        steps = c.get('two_step') or [(c['prog'], c['args'], c.get('stdin') or b'')]
        fmt = {'plain': ['-fmt=alephtex'], 'etex': ['-fmt=etexal'], 'pdfetex': ['-fmt=etexal']}.get(c.get('fmt'), [])
        steps = [('aleph', fmt + change(p, list(a)), s or b'') for p, a, s in steps]
        yield Case('tex.py ' + c['name'], None, c['files'], env=c.get('env'), steps=steps)


def documents():
    """The files in tools/parity/aleph. The first line of a document may give arguments: `% -ini -etex`."""
    names = sorted(os.listdir(DOCS))
    extra = {n: open(os.path.join(DOCS, n), 'rb').read() for n in names if not n.endswith('.tex')}
    for n in names:
        if not n.endswith('.tex'):
            continue
        data = open(os.path.join(DOCS, n), 'rb').read()
        head = data.split(b'\n', 1)[0].decode('latin-1')
        args = head[2:].split() if head.startswith('% -') else []
        yield Case('doc ' + n[:-4], ['-interaction=nonstopmode'] + args + ['doc.tex'], dict(extra, **{'doc.tex': data}))


def upstream():
    d = os.path.join(SOURCE, 'alephdir/tests')
    files = {n: open(os.path.join(d, n), 'rb').read() for n in sorted(os.listdir(d))}
    for n in os.listdir(os.path.join(SOURCE, 'tests')):
        if n.endswith(('.ofm', '.tfm')) or n in ('dump-basic.tex', 'basic.tex'):
            files[n] = open(os.path.join(SOURCE, 'tests', n), 'rb').read()
    yield Case('upstream version', ['-version'], {})
    for f in ('ofm', 'lmr1', 'cat'):
        basic = 'al-basic-' + f[:3]
        here = dict(files, **{basic + '.tex': files['dump-basic.tex'], 'al-%s.tex' % f: files[{'ofm': 'al-ofm', 'lmr1': 'lmr1', 'cat': 'catcd'}[f] + '.tex']})
        wanted = here.pop('al-%s.log' % f)
        yield Case('upstream ' + f, None, here, expect=('al-%s.log' % f, wanted), steps=[
            ('aleph', ['-ini', '-etex', basic], b''), ('aleph', ['-fmt=' + basic, '-interaction=batchmode', 'al-ofm' if f == 'ofm' else 'al-%s.tex' % f], b'')])


def random_cases(n, seed):
    for i in range(n):
        doc, files = aleph_random.document(seed + i)
        yield Case('random %d' % (seed + i), ['-interaction=nonstopmode', 'doc.tex'], dict(files, **{'doc.tex': doc}), seconds=15)


def file_cases(n, seed):
    for name, doc, files in aleph_files.cases(n, seed):
        args = ['-interaction=nonstopmode'] + (['-shell-escape'] if 'external' in name else []) + ['doc.tex']
        yield Case(name, args, dict(files, **{'doc.tex': doc}), seconds=15)


def main():
    ap = argparse.ArgumentParser(description='Compares aleph with the reference.')
    ap.add_argument('-k', default='', help='only cases with this text in their names')
    ap.add_argument('--ref-bin', default=REFERENCE)
    ap.add_argument('--new-bin', default=os.path.join(ROOT, 'texlive-release/bin/new'))
    ap.add_argument('--random', type=int, default=40)
    ap.add_argument('--files', type=int, default=40, help='random cases about files')
    ap.add_argument('--seed', type=int, default=1)
    ap.add_argument('-j', type=int, default=6)
    ap.add_argument('-v', action='store_true', help='show whole differences')
    ap.add_argument('--keep', help='leave the files of failing cases in this directory')
    o = ap.parse_args()
    global SAME_PLACE
    SAME_PLACE = os.path.abspath(o.ref_bin) == REFERENCE
    bins = [os.path.abspath(o.ref_bin), os.path.abspath(o.new_bin)]
    cases = [c for c in [*tex_cases(), *documents(), *upstream(), *random_cases(o.random, o.seed), *file_cases(o.files, o.seed)] if o.k in c.name]
    bad = 0
    with tempfile.TemporaryDirectory() as top, ThreadPoolExecutor(o.j) as pool:
        top = os.path.realpath(top)
        formats = [os.path.join(top, 'formats', s) for s in ('ref', 'new')]
        for b, f in zip(bins, formats):
            make_formats(b, f)

        def both(i, c):
            return [run(b, f, c, os.path.join(top, s, str(i))) for b, f, s in zip(bins, formats, ('ref', 'new'))]
        for i, (c, job) in enumerate([(c, pool.submit(both, i, c)) for i, c in enumerate(cases)]):
            a, b = job.result()
            wrong = [k for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]
            if c.expect:
                # as the scripts of the tests do: all but the lines with the date and the names of files
                lines = b.get(c.expect[0], b'').split(b'\n')
                if b'\n'.join(lines[1:2] + lines[4:]) != c.expect[1]:
                    wrong.append('not the log that upstream expects')
            if a.get('status 0') == b.get('status 0') == b'timeout':
                print('both run on without end: ' + c.name)
                continue
            gives_up = [w for w in GIVES_UP if any(w in v for k, v in a.items() if k.startswith('stderr'))]
            if wrong and gives_up:
                print('the reference gives up (%s): %s' % (gives_up[0].decode(), c.name))
                continue
            crash = [k for k in a if a[k] == b'crash' and k.startswith('status')]
            if wrong and crash:
                print('the reference crashes: ' + c.name + ('' if b[crash[0]] != b'crash' else ', and so does ours'))
                bad += b[crash[0]] == b'crash'
                continue
            if wrong:
                bad += 1
                print('DIFFERS %s: %s' % (c.name, ', '.join(wrong)))
                for k in wrong:
                    x, y = (s.get(k, b'(no file)').decode('latin-1').split('\n') for s in (a, b))
                    if k.endswith(('.dvi', '.ofl')) and not o.v:
                        print('    %s: %d and %d bytes' % (k, len(a.get(k, b'')), len(b.get(k, b''))))
                        continue
                    lines = list(difflib.unified_diff(x, y, 'reference ' + k, 'new ' + k, n=1, lineterm=''))
                    print('\n'.join('    ' + s[:200] for s in (lines if o.v else lines[:14])))
                if o.keep:
                    for s in ('ref', 'new'):
                        shutil.copytree(os.path.join(top, s, str(i)), os.path.join(o.keep, c.name.replace(' ', '_'), s), dirs_exist_ok=True)
            for s in ('ref', 'new'):
                shutil.rmtree(os.path.join(top, s, str(i)), ignore_errors=True)
    print('%d cases, %d differ' % (len(cases), bad))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
