#!/usr/bin/env python3
"""Runs programs over every font, DVI file and TeX source at hand and compares with the reference.

usage: wide.py [-n MAX] [-j JOBS] [PROGRAM...]
Fewer kinds of cases than the suites of run.py, but on hundreds of real files. Files that make the reference
crash are counted apart, the first differences of each program are named."""
import concurrent.futures as cf, os, random, re, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'tools/parity'))
from run import ours
BIN = os.path.join(ROOT, 'texlive-release/bin')
# program: (kind of input, argument lists; F is the input, O an output file)
RUNS = {
    't1disasm': ('pfb', ['F O']), 't1binary': ('pfa', ['F O']), 't1ascii': ('pfb', ['F O', '-l 200 F O']),
    't1asm': ('t1', ['F O', '-a F O']), 't1mac': ('pfb', ['F O']), 't1unmac': ('mac', ['F O', '--pfb F O']),
    't1lint': ('pfb', ['F']), 't1rawafm': ('pfb', ['F O']),
    't1testpage': ('pfb', ['F O']), 't1dotlessj': ('pfb', ['F O']), 'pfb2pfa': ('pfb', ['F O']),
    't1reencode': ('pfb', ['-e E F -o O']), 'ttf2afm': ('sfnt', ['F']),
    'cfftot1': ('otf', ['F O', '-a F O']), 'ttftotype42': ('ttf', ['F O']),
    'otfinfo': ('sfnt', ['-s F', '-f F', '-u F', '-g F', '-i F', '-z F', '-t F', '-p F']),
    'otftotfm': ('sfnt', ['-e E --no-updmap --no-type1 --pl F']),
    'ttf2tfm': ('ttf', ['F O', '-q -u F O']), 'mmpfb': ('pfb', ['-w 500 F']),
    'dv2dt': ('dvi', ['F O']), 'dt2dv': ('dt', ['F O']),
    'dvitype': ('dvi', ['F', '-output-level=2 -max-pages=3 F']), 'odvitype': ('dvi', ['F']),
    'bbox': ('img', ['F', '-l F', '-r 300 F']),
    'epsffit': ('eps', ['0 0 500 700 F O', '-c -a 10 10 400 600 F O', '-r -m 0 0 300 400 F O']),
    'odvicopy': ('dvi', ['F O']),
    'dvipng': ('dvi', ['F', '-T tight -D 200 --depth --height F', '--gif -bg Transparent -l 5 F']),
    'dvisvgm': ('dvi', ['-p1-5 F', '-n -b papersize -p1-5 F', '-f woff2 -Oall -p1-2 F', '-f ttf -L -a -p1-2 F']),
    'xdvipdfmx': ('xdv', ['-q -o O F', '-vv -z 1 -V 4 -d 5 -o O F', '--dvipdfm -r 300 -o O F']),
    'dvitodvi': ('dvi', ['-q 2:0(5cm,1cm),1(3cm,2cm) F O', '-q 0 F O']),
    'dvibook': ('dvi', ['F O', '-s4 -q F O', '-r -q F O']),
    'dviselect': ('dvi', ['-i F -o O 1:3', '-s -i F -o O =1:2']),
    'dviconcat': ('dvi', ['-o O F F']),
    'dvispc': ('dvi', ['-a F', '-s F', '-c F O', '-d F']),
    'dvi2tty': ('dvi', ['-q F', '-w100 -q F', '-b -q F']),
    'dvipos': ('dvi', ['F', '-b -o O F']),
    'disdvi': ('dvi', ['F']),
    'chkdvifont': ('dvi', ['F', '-c F', '-s F']),
    'dvilj': ('dvi', ['-eO -q F', '-r -eO -q F']),
    'dvilj4': ('dvi', ['-eO -q F', '-r -eO -q F']),
    'dvilj2p': ('dvi', ['-eO -q F', '-r -eO -q F']),
    'dvilj4l': ('dvi', ['-eO -q F', '-r -eO -q F']),
    'dvidvi': ('dvi', ['F O', '-m 2:0,1 F O']),
    'detex': ('tex', ['F', '-l F', '-w F', '-n F', '-1 F']), 'chktex': ('tex', ['-q F', '-v0 F']), 'lacheck': ('tex', ['F']),
    'vlna': ('texcopy', ['F']),
    'psselect': ('ps', ['-r F O', '-p1,2 F O', '-e F O', '-o F O']),
    'psbook': ('ps', ['F O', '-s4 F O']),
    'psnup': ('ps', ['-2 F O', '-4 F O', '-q -2 -d F O']),
    'pstops': ('ps', ['2:0L@.7(21cm,0)+1L@.7(21cm,14.85cm) F O', '-q 4:0@.7(0,14.85cm)+1@.7(10.5cm,14.85cm)+2@.7(0,0)+3@.7(10.5cm,0) F O']),
    'psresize': ('ps', ['-pa4 -Pletter F O', '-q -pa5 -Pa4 F O']),
    'ps2pk': ('pfb', ['-X300 F O', '-X600 F O']),
    'gsftopk': ('tfm', ['-t S', 'S 600']),
    'mf-nowin': ('mf', ['-interaction=nonstopmode \\mode:=ljfour;input F', '-interaction=nonstopmode \\mode:=proof;mag:=2;input F']),
    'mpost': ('mp', ['-interaction=nonstopmode F', '-interaction=nonstopmode -s prologues=3 F']),
    'pmpost': ('mp', ['-interaction=nonstopmode F']),
    'upmpost': ('mp', ['-interaction=nonstopmode -s prologues=3 F']),
    'texluac': ('lua', ['-o O F', '-s -o O F', '-l -l -p F']),
    'pk2bm': ('pk', ['-c 65 F', '-b -c 65 F', '-h -c 97 F', '-W80 -H80 -c 65 F']),
}


def find(*ext):
    r = []
    for top in ('texlive-release/texmf-dist', 'vendor/texlive-20260301-source/texk'):
        for d, _, fs in os.walk(os.path.join(ROOT, top)):
            r += [os.path.join(d, f) for f in fs if f.endswith(ext)]
    return sorted(r)


def dvis(ext='.dvi'):
    """Upstream's DVI files and those the other suites have left in build/, each once."""
    seen, r = set(), []
    for top in ('vendor/texlive-20260301-source', 'build/parity'):
        for d, _, fs in os.walk(os.path.join(ROOT, top)):
            for f in fs:
                p = os.path.join(d, f)
                if f.endswith(ext) and 0 < os.path.getsize(p) < 2000000:
                    with open(p, 'rb') as h:
                        b = h.read()
                    if b not in seen:
                        seen.add(b)
                        r.append(p)
    return sorted(r)


def native(d, fonts):
    """XDV files that each show some glyphs of one font."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import dvipdfmx
    out = []
    for i, f in enumerate(fonts):
        o = os.path.join(d, 'glyphs-%d.xdv' % i)
        with open(o, 'wb') as h:
            h.write(dvipdfmx.glyphs(f, i))
        out.append(o)
    return out


def tool(p):
    a = os.path.join(BIN, 'universal-darwin', p)
    return a if os.path.exists(a) else os.path.join(BIN, 'ref', p)


def prepare(d, needed=None):
    """Input files of each kind."""
    want = set(needed) if needed is not None else {'pfb', 'otf', 'ttf', 'sfnt', 'tex', 'texcopy', 'eps', 'img', 'tfm', 'pk', 'dvi', 'pfa', 't1', 'mac', 'dt', 'ps'}
    k = {}
    if want & {'pfb', 'pfa', 't1', 'mac', 'pk'}: k['pfb'] = find('.pfb')
    if want & {'otf', 'sfnt'}: k['otf'] = find('.otf')
    if want & {'ttf', 'sfnt'}: k['ttf'] = find('.ttf')
    if 'sfnt' in want: k['sfnt'] = k['otf'] + k['ttf']
    if want & {'tex', 'texcopy'}: k['tex'] = find('.tex', '.sty', '.ltx'); k['texcopy'] = k['tex']
    if want & {'eps', 'img'}: k['eps'] = find('.eps')
    if 'img' in want: k['img'] = k['eps'] + find('.pbm', '.ppm')
    if 'mf' in want: k['mf'] = find('.mf')
    if 'mp' in want: k['mp'] = find('.mp')
    if 'lua' in want: k['lua'] = find('.lua')
    if 'tfm' in want: k['tfm'] = find('.tfm')
    if want & {'dvi', 'dt', 'ps'}: k['dvi'] = dvis()
    if 'xdv' in want: k['xdv'] = dvis('.dvi') + dvis('.xdv') + native(d, find('.otf', '.ttf', '.ttc', '.pfb', '.dfont')[::7])
    def convert(src, prog, args, suffix):
        out = []
        for i, f in enumerate(src):
            o = os.path.join(d, '%s-%d%s' % (prog, i, suffix))
            subprocess.run([tool(prog)] + [x.replace('F', f, 1) if x == 'F' else o if x == 'O' else x for x in args], cwd=d,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
            if os.path.exists(o) and os.path.getsize(o):
                out.append(o)
        return out
    if 'pfa' in want: k['pfa'] = convert(k['pfb'][:300], 't1ascii', ['F', 'O'], '.pfa')
    if 't1' in want: k['t1'] = convert(k['pfb'][:300], 't1disasm', ['F', 'O'], '.t1')
    if 'mac' in want: k['mac'] = convert(k['pfb'][:300], 't1mac', ['F', 'O'], '.mac')
    if 'dt' in want: k['dt'] = convert(k['dvi'], 'dv2dt', ['F', 'O'], '.dt')
    if 'ps' in want: k['ps'] = convert(k['dvi'][:120], 'dvips', ['-q', 'F', '-o', 'O'], '.ps')
    if 'pk' in want:
        pks = []
        for top in ('texlive-release/texmf-var', 'vendor/texlive-20260301-source/texk'):
            for dp, _, fs in os.walk(os.path.join(ROOT, top)):
                pks += [os.path.join(dp, f) for f in fs if f.endswith('pk') and '.' in f and not f.endswith('config.pk')]
        k['pk'] = sorted(pks) + convert(k['pfb'][:40], 'ps2pk', ['-X300', 'F', 'O'], '.pk')
    return k


def one(exe, args, src):
    with tempfile.TemporaryDirectory(prefix='wide') as w:
        name = os.path.basename(src)
        stem = os.path.splitext(name)[0]
        shutil.copy(src, os.path.join(w, name))
        a = [name if x == 'F' else stem if x == 'S' else 'out' if x == 'O' else x.replace('O', 'out') if x == '-eO' else ENC if x == 'E' else x for x in args.split(' ')]
        bdir = os.path.dirname(exe).encode()
        try:
            p = subprocess.run([exe] + a, cwd=w, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
            out = re.sub(rb'0x[0-9a-f]+', b'0x', p.stdout) if exe.endswith('texluac') else p.stdout.replace(bdir, b'BIN')     # addresses
            r = [p.returncode, out, re.sub(rb'converted in [0-9.e-]+ sec', b'converted in T sec', p.stderr.replace(bdir, b'BIN'))]
        except subprocess.TimeoutExpired:
            r = ['timeout', b'', b'']
        for f in sorted(os.listdir(w)):
            with open(os.path.join(w, f), 'rb') as h:
                r.append((f, h.read().replace(bdir, b'BIN')))
        return r


ENC = os.path.join(ROOT, 'texlive-release/texmf-dist/fonts/enc/dvips/base/8r.enc')


def main(argv):
    n, jobs = 400, 6
    names = []
    it = iter(argv)
    for a in it:
        if a == '-n': n = int(next(it))
        elif a == '-j': jobs = int(next(it))
        else: names.append(a)
    names = names or list(RUNS)
    os.environ['TEX'] = os.path.join(BIN, 'universal-darwin/tex')      # what mpost has its labels set with
    if {'xdvipdfmx', 'dvipng', 'dvisvgm'} & set(names):
        os.environ.update(SOURCE_DATE_EPOCH='1700000000', MKTEXPK='0', MKTEXTFM='0')
    with tempfile.TemporaryDirectory(prefix='wide-in') as d, cf.ThreadPoolExecutor(jobs) as pool:
        kinds = prepare(d, [RUNS[p][0] for p in names])
        for p in names:
            kind, forms = RUNS[p]
            files = kinds[kind]
            if len(files) * len(forms) > n:
                files = random.Random(1).sample(files, n // len(forms))
            work = [(f, a) for f in files for a in forms]
            def pair(x):
                for _ in range(4):      # some write the time into their output
                    o, m = one(tool(p), x[1], x[0]), one(os.path.join(ours(os.path.join(BIN, 'new'), p), p), x[1], x[0])
                    if o == m or o[0] == 'timeout' or o[0] < 0:
                        break
                return o, m
            old, new = zip(*pool.map(pair, work))
            crash = sum(1 for o in old if o[0] == 'timeout' or o[0] < 0)
            bad = [(w, o, m) for w, o, m in zip(work, old, new) if o != m and not (o[0] == 'timeout' or o[0] < 0)]
            print('%s: %d runs, %d differ%s' % (p, len(work), len(bad), ', reference crashed in %d' % crash if crash else ''), flush=True)
            for (f, a), o, m in bad[:3]:
                what = [t for t, x, y in zip(('status', 'stdout', 'stderr'), o, m) if x != y] + ([] if o[3:] == m[3:] else ['files'])
                print('    %s %s: %s' % (a, os.path.relpath(f, ROOT) if f.startswith(ROOT) else os.path.basename(f), ', '.join(what)))


if __name__ == '__main__':
    main(sys.argv[1:])
