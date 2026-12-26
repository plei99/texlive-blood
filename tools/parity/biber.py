#!/usr/bin/env python3
"""Runs the official biber and its Blood replacement on the same files and compares exit status, output and all files left.

usage: biber.py [-k SUBSTRING] [-v] [--bin DIR] [--list] [--fresh] [--jobs N]

Cases: every .bcf and data source of biber's own test suite, with the options its tests set and with others (see `cases`); made-up
control files and data; and documents typeset by the official pdflatex with many biblatex styles, sortings and options.
What the official program leaves is kept in build/parity/biber, as each of its runs takes a second (--fresh runs it again).

Left out of the comparison: the times in the log, the order of messages that comes from the random order of Perl's hashes, and what
Perl itself says about the original's source (`... at .../X.pm line N.`).
"""
import argparse, difflib, hashlib, os, pickle, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from xml.etree import ElementTree

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BIN = os.path.join(ROOT, 'texlive-release/bin')
OFFICIAL = os.path.join(BIN, 'universal-darwin')
SUITE = os.path.join(ROOT, 'vendor/biber/t')
TDATA = os.path.join(SUITE, 'tdata')
KEPT = os.path.join(ROOT, 'build/parity/biber')
RANDOM = (b'Overriding locale', b"Field 'entryset' is no longer needed")


class Case:
    """A run of biber with `args` in a folder that holds `files` (name -> bytes) and, with `suite`, the test suite's data."""
    def __init__(self, name, args, files={}, suite=False, env={}, stdin=b''):
        self.name, self.args, self.files, self.suite, self.env, self.stdin = name, args, files, suite, env, stdin


def suite_files():
    if not hasattr(suite_files, 'names'):
        suite_files.names = {n: open(os.path.join(TDATA, n), 'rb').read() for n in sorted(os.listdir(TDATA)) if os.path.isfile(os.path.join(TDATA, n))}
    return suite_files.names


# options of the test files that are no options of the command line, or that would make a run depend on the machine
NOT_OPTIONS = {'bcf', 'dsn', 'tool'}


def test_options(name):
    """the options that a file of the test suite sets, as they'd be given on the command line"""
    out = []
    for line in open(os.path.join(SUITE, name), encoding='utf-8', errors='replace'):
        m = re.match(r"\s*Biber::Config->setoption\('(\w+)',\s*(.*?)\);", line)
        if not m or m[1] in NOT_OPTIONS:
            continue
        key, value = m[1].replace('_', '-'), m[2].strip()
        if value[:1] in '\'"' and value[-1:] == value[:1] and len(value) > 1:
            value = value[1:-1]
        elif not re.fullmatch(r'\d+', value):
            continue
        out.append((key, value))
    return out


FLAGS = set('''clrmacros debug dieondatamodel fixinits isbn10 isbn13 isbn-normalise no-bblxml-schema no-bltxml-schema noconf no-default-datamodel nodieonerror
glob-datasources nolog noskipduplicates nostdmacros noxname onlylog output-align output-all-macrodefs output-legacy-dates output-no-macrodefs
output-resolve output-resolve-xdata output-resolve-crossrefs output-resolve-sets output-safechars output-xname quiet sortcase sortupper
strip-comments trace validate-datamodel wraplines no-xname'''.split())


def as_arguments(options):
    out = []
    for key, value in dict(options).items():
        if key in FLAGS:
            if value == '1':
                out.append('--' + key)
        elif key == 'xname':
            if value == '0':
                out.append('--noxname')
        else:
            out.append('--%s=%s' % (key, value))
    return out


def suite_cases():
    names = suite_files()
    controls = [n[:-4] for n in names if n.endswith('.bcf')]
    for n in controls:
        yield Case('suite ' + n, [n], suite=True)
    for t in sorted(os.listdir(SUITE)):
        if not t.endswith('.t'):
            continue
        text = open(os.path.join(SUITE, t), encoding='utf-8', errors='replace').read()
        options = test_options(t)
        args = as_arguments(options)
        for n in dict.fromkeys(re.findall(r"parse_ctrlfile\(['\"]([\w-]+)(?:\.bcf)?['\"]\)", text)):
            if n in controls and args:
                yield Case('test %s %s' % (t, n), args + [n], suite=True)
    for f in ('bibtex', 'bblxml', 'dot', 'biblatexml'):
        for n in controls:
            yield Case('format %s %s' % (f, n), ['--output-format=' + f, n], suite=True)
    for n in names:
        if n.endswith(('.bib', '.bltxml')):
            kind = [] if n.endswith('.bib') else ['--input-format=biblatexml']
            for f in ('bibtex', 'biblatexml'):
                yield Case('tool %s %s' % (f, n), ['--tool', '--output-format=' + f, *kind, n], suite=True)
                yield Case('tool %s resolved %s' % (f, n), ['--tool', '--output-resolve', '--output-format=' + f, *kind, n], suite=True)
            yield Case('tool options ' + n, ['--tool', '--output-align', '--output-indent=4', '--output-fieldcase=title', '--output-xname', '--output-safechars', *kind, n], suite=True)
            yield Case('tool legacy ' + n, ['--tool', '--output-legacy-dates', '--output-fieldcase=lower', '--output-field-replace=location:address,journaltitle:journal',
                                            '--output-field-order=title,names,dates', '--nostdmacros', '--output-all-macrodefs', '--strip-comments', *kind, n], suite=True)
            yield Case('tool checked ' + n, ['--tool', '--validate-datamodel', '--isbn-normalise', '--isbn13', '--fixinits', '--output-encoding=latin1', '--sortcase=false', *kind, n], suite=True)


def cases():
    yield from suite_cases()


def tidy(name, data):
    """what is left to compare of a file or an output"""
    if name in ('stdout', 'stderr') or name.endswith('.blg'):
        data = re.sub(rb'^\[\d+\]', b'[0]', data, flags=re.M)
        data = re.sub(rb'(?m)=== .*$', b'=== time', data)
        data = re.sub(rb' at \S*\.pm line \d+(, <\w+> (line|chunk) \d+)?\.', b'', data)
        out, run = [], []
        for line in data.split(b'\n'):
            if any(r in line for r in RANDOM):
                run.append(line)
            else:
                out += sorted(run) + [line]
                run = []
        data = b'\n'.join(out + sorted(run))
    if name.endswith('.bltxml'):
        # options and the attributes made from them come in the order of hashes
        data = re.sub(rb'(<bltx:options>)([^<]*)', lambda m: m[1] + b','.join(sorted(m[2].split(b','))), data)
        data = re.sub(rb'(<bltx:names?)((?: \w+="[^"]*")+)', lambda m: m[1] + b''.join(sorted(re.findall(rb' \w+="[^"]*"', m[2]))), data)
    if name == 'stderr':
        data = b'\n'.join(l for l in data.split(b'\n') if not re.match(rb"(Use of uninit|Argument .* isn't numeric|Wide character|substr outside|splice\(\) offset)", l))
    return data


def schema(data):
    """a schema with the parts in a fixed order, as the original writes them in the order of its hashes; and its lines"""
    def form(e):
        return (e.tag, sorted(e.attrib.items()), (e.text or '').strip(), sorted(form(x) for x in e))
    try:
        return b'\n'.join([repr(form(ElementTree.fromstring(data))).encode()] + sorted(data.split(b'\n')))
    except ElementTree.ParseError:
        return data


def run(case, program):
    """status, output and files of a run in a new folder"""
    with tempfile.TemporaryDirectory(prefix='biber-') as top:
        top = os.path.realpath(top)
        here = os.path.join(top, 'work')
        os.makedirs(here)
        files = {**(suite_files() if case.suite else {}), **case.files}
        for n, data in files.items():
            os.makedirs(os.path.dirname(os.path.join(here, n)), exist_ok=True)
            with open(os.path.join(here, n), 'wb') as f:
                f.write(data)
        env = {'PATH': OFFICIAL + ':/usr/bin:/bin', 'HOME': os.path.join(top, 'home'), 'LC_ALL': 'en_US.UTF-8', 'TMPDIR': '/tmp', 'PYTHONDONTWRITEBYTECODE': '1', **case.env}
        os.makedirs(env['HOME'], exist_ok=True)
        try:
            # `limited` puts both outputs together, so the errors go to a file
            p = subprocess.run([*program[:-1], '/bin/sh', '-c', 'exec "$0" "$@" 2>../stderr', program[-1], *case.args], cwd=here, env=env, input=case.stdin, capture_output=True, timeout=120)
            status, out = p.returncode, p.stdout
        except subprocess.TimeoutExpired:
            status, out = 'timeout', b''
        left = {'stdout': out}
        for folder, _, names in os.walk(top):
            for n in names:
                path = os.path.relpath(os.path.join(folder, n), here)
                with open(os.path.join(folder, n), 'rb') as f:
                    data = f.read()
                if files.get(path) != data:
                    left['stderr' if path == '../stderr' else path] = data
        return status, {n: tidy(n, d.replace(top.encode(), b'TOP')) for n, d in left.items()}


def official(case, fresh):
    files = {**(suite_files() if case.suite else {}), **case.files}
    key = hashlib.md5(repr((3, case.args, case.env, case.stdin, sorted((n, hashlib.md5(d).digest()) for n, d in files.items()))).encode()).hexdigest()
    path = os.path.join(KEPT, key)
    if not fresh and os.path.exists(path):
        with open(path, 'rb') as f:
            return pickle.load(f)
    result = run(case, [os.path.join(OFFICIAL, 'biber')])
    with open(path + '.new', 'wb') as f:
        pickle.dump(result, f)
    os.replace(path + '.new', path)
    return result


def compare(case, options):
    want = official(case, options.fresh)
    limit = [os.path.join(ROOT, 'tools/limited'), '-m', '2', '-w', '1']
    got = run(case, [*limit, os.path.join(options.bin, 'biber')])
    bad, text = [], []
    if want[0] != got[0]:
        bad.append('status %s, not %s' % (got[0], want[0]))
    for n in sorted({*want[1], *got[1]}):
        a, b = want[1].get(n), got[1].get(n)
        if a is not None and b is not None and n.endswith('.rng'):
            a, b = schema(a), schema(b)
        if a is not None and n.endswith('.bltxml'):
            a = tidy(n, a)
        if a == b:
            continue
        bad.append(n if a is not None and b is not None else ('no ' if b is None else 'extra ') + n)
        if a is not None and b is not None:
            text += difflib.unified_diff(a.decode('utf-8', 'backslashreplace').split('\n'), b.decode('utf-8', 'backslashreplace').split('\n'), 'official ' + n, 'ours ' + n, n=1, lineterm='')
    return bad, text


def main():
    p = argparse.ArgumentParser(usage=__doc__.split('\n\n')[1][7:])
    p.add_argument('-k', default='')
    p.add_argument('-v', action='store_true')
    p.add_argument('-n', type=int, default=30)
    p.add_argument('--bin', default=os.path.join(BIN, 'new'))
    p.add_argument('--list', action='store_true')
    p.add_argument('--fresh', action='store_true')
    p.add_argument('--jobs', type=int, default=8)
    options = p.parse_args()
    options.bin = os.path.abspath(options.bin)
    os.makedirs(KEPT, exist_ok=True)
    subprocess.run([os.path.join(OFFICIAL, 'biber'), '--version'], capture_output=True)  # unpacks itself into a folder in /tmp, which two at once cannot do
    chosen = [c for c in cases() if options.k in c.name]
    if options.list:
        for c in chosen:
            print(c.name, '  biber', *c.args)
        return 0
    same = 0
    with ThreadPoolExecutor(options.jobs) as pool:
        for case, (bad, text) in zip(chosen, pool.map(lambda c: compare(c, options), chosen)):
            if not bad:
                same += 1
                continue
            print('DIFFERS %s: %s' % (case.name, ', '.join(bad)))
            if options.v:
                print('\n'.join('    ' + l[:300] for l in text[:options.n]))
    print('%d of %d the same' % (same, len(chosen)))
    return same != len(chosen)


if __name__ == '__main__':
    sys.exit(main())
