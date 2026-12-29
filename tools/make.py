#!/usr/bin/env python3
"""Build the hand-written programs (lib/, cmd/) and install them for testing.

usage: make.py [--quick] [--source DIR] [--bin DIR] [BINARY...]     all of NAMES when none is named
  --quick       no profile-guided step
  --source DIR  take lib/ and cmd/ from another checkout
  --bin DIR     install into texlive-release/bin/DIR instead of bin/new
Each program is a link to one of the binaries. They go to texlive-release/bin/new, next to the official ones,
so that they find the same fonts and macros. The engines, METAFONT, LuaJIT and dvipic are built twice: the first build counts what the
files in tools/pgo do, the second is optimised for that.
"""
import os, re, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLOOD = os.path.join(ROOT, '.toolchain/bin/blood')
RELEASE = os.path.join(ROOT, 'texlive-release')
TRAIN = os.path.join(ROOT, 'tools/pgo')
SOURCE = ROOT
NAMES = {
    'tl': '''kpsewhich kpseaccess kpsestat kpsereadlink bibtex upbibtex pbibtex tftopl ptftopl uptftopl
             vftovp pltotf ppltotf uppltotf vptovf tangle weave mft wovp2ovf gftype gftopk gftodvi pktype pktogf dvicopy
             updvitype pdvitype ptekf makejvf ttf2afm ttfdump synctex dvips afm2tfm
             hishrink histretch pdftosrc'''.split(),
    'dvitools': '''bbox chkdvifont disdvi dt2dv dv2dt dvi2tty dvibook dviconcat dvidvi dvilj dvilj2p dvilj4 dvilj4l
                 dvipos dviselect dvispc dvitodvi dvitype epsffit extconv gsftopk pk2bm psbook psnup psresize
                 psselect pstops'''.split(),
    'fonttools': '''cfftot1 mmafm mmpfb otfinfo otftotfm pfb2pfa t1ascii t1asm t1binary t1disasm t1dotlessj t1lint t1mac
                  t1rawafm t1reencode t1testpage t1unmac ttf2pk ttf2tfm ttftotype42'''.split(),
    'webtools': '''afm2pl mag odvicopy odvitype ofm2opl omfonts
                 opl2ofm otangle otp2ocp outocp ovf2ovp ovp2ovf patgen pktest pooltype twill wofm2opl wopl2ofm
                 wovf2ovp'''.split(),
    'texttools': '''autosp axohelp bg5conv bibtex8 bibtexu cef5conv cefconv cefsconv chktex detex devnag gregorio hbf2gf lacheck
                  msxlint pmxab prepmx scor2prt sjisconv squeeze teckit_compile tex2aspc texprofile xml2pmx xsqueeze'''.split(),
    'metafont': '''mf mf-nowin inimf mpost mfplain r-mpost pmpost r-pmpost upmpost r-upmpost dvitomp pdvitomp updvitomp
                   xdvipdfmx dvipdfmx dvipdfm'''.split(),
    'dvipic': 'dvipng dvigif dvisvgm'.split(),
    'luajit': '''mflua mflua-nowin inimflua mfluajit mfluajit-nowin inimfluajit xdvipsk'''.split(),
    'engine': '''tex initex etex pdftex pdfetex latex pdflatex ptex eptex uptex euptex platex uplatex platex-dev
                 uplatex-dev texprof xetex xelatex xelatex-dev hitex hinitex hilatex aleph lamed'''.split(),
    'luajittex': 'luajithbtex texluajit texluajitc'.split(),
    'luatex': 'luahbtex dviluatex lualatex lualatex-dev dvilualatex dvilualatex-dev texlua texluac'.split(),
    # these are not under the GPL, and so not in a binary with programs that are: see docs/licences.md
    'indextools': 'makeindex mendex upmendex'.split(),
    'plexus': 'ctangle ctie ctwill ctwill-refsort ctwill-twinx cweave tie'.split(),
    'tex4ht': ['t4ht'],     # the binary itself is a program too
    'suture': [],
    'ps2pk': [],
    'latexmk': [],
    'biber': [],
    'collate_test': ['collate_cmd'],
}
# Names that are hard links: `latexminted` follows links, and trusts only a program that is called `kpsewhich` itself.
OWN_FILES = {'kpsewhich'}
# Files that are not under the GPL say so in their first line. Only these libraries may be in one binary with them: see docs/licences.md
OTHER_TERMS = '// Not under the GPL'
WITH_OTHER_TERMS = {'host', 'icu', 'kanji', 'keep', 'kpath'}
PACKAGE = {name: name if name == 'tl' else name + '_cmd' for name in NAMES}
PACKAGE['collate_test'] = 'collate_cmd'
# the same program as LuaTeX, with another Lua
PACKAGE['luajittex'] = 'luatex_cmd'
# binaries whose Lua machine also speaks LuaJIT's dialect
JIT = {'luajit', 'luajittex'}
# those that speak no other
ONLY_JIT = {'luajittex'}
# programs that gain more from speed than from size; the others are built for size
LEVEL = {'engine': '2', 'luatex': '2', 'luajittex': '2', 'metafont': '2', 'texttools': '2', 'indextools': '2', 'suture': '2', 'fonttools': '2', 'biber': '2'}
# program, arguments; with a third element the run is kept and goes on from the last one like it, after a word more in that line
RUNS = {'engine': [
    ('tex', ['-ini', '-jobname=plain', 'plain.tex', '\\dump']),
    ('pdftex', ['-ini', '-etex', '-progname=latex', '-jobname=latex', 'latex.ini']),
    ('tex', ['-fmt=plain', 'words']),
    ('tex', ['-fmt=plain', 'prose']),
    ('tex', ['-fmt=plain', 'program']),
    ('pdftex', ['-progname=latex', '-fmt=latex', '-output-format=dvi', 'article']),
    ('pdftex', ['-progname=latex', '-fmt=latex', '-output-format=dvi', 'report']),
    ('pdftex', ['-ini', '-etex', '-jobname=pdfplain', 'plain.tex', '\\dump']),
    ('pdftex', ['-fmt=pdfplain', '-output-format=pdf', 'prose']),
    ('pdftex', ['-progname=pdflatex', '-fmt=latex', '-output-format=pdf', 'article']),
    ('pdftex', ['-progname=pdflatex', '-fmt=latex', '-output-format=pdf', 'report']),
    *[('pdftex', ['-progname=pdflatex', '-fmt=latex', '-output-format=pdf', '-synctex=1', 'report'], n) for n in (0, 400, 900)],
    ('platex', ['-ini', '-etex', '-jobname=platex', 'platex.ini']),
    ('uplatex', ['-ini', '-etex', '-jobname=uplatex', 'uplatex.ini']),
    ('platex', ['-fmt=platex', 'japanese']),
    ('uplatex', ['-fmt=uplatex', 'japanese']),
    ('texprof', ['-ini', '-jobname=profplain', 'plain.tex', '\\dump']),
    ('texprof', ['-fmt=profplain', '-prof', 'prose']),
    ('hitex', ['-ini', '-jobname=hintplain', 'plain.tex', '\\dump']),
    ('hitex', ['-fmt=hintplain', 'prose']),
    ('xelatex', ['-ini', '-etex', '-jobname=xelatex', 'xelatex.ini']),
    ('xelatex', ['-no-pdf', 'report']),
    ('xelatex', ['-no-pdf', 'unicode']),
    ('xelatex', ['-no-pdf', 'unicode']),
    *[('xelatex', ['-no-pdf', '-synctex=1', 'report'], n) for n in (0, 300, 700)],
    ('aleph', ['-ini', '-etex', '-jobname=alplain', 'plain.tex', '\\dump']),
    ('aleph', ['-fmt=alplain', 'prose']),
    ('aleph', ['-fmt=alplain', 'omega']),
], 'luatex': [
    ('luahbtex', ['-ini', '-jobname=lualatex', '-progname=lualatex', 'lualatex.ini']),
    ('luahbtex', ['-fmt=lualatex', 'report']),
    ('luahbtex', ['-fmt=lualatex', 'unicode']),
    ('luahbtex', ['-fmt=lualatex', 'unicode']),
    ('luatex', ['-ini', '-jobname=luaplain', r'\input plain \dump']),
    ('luatex', ['-fmt=luaplain', 'prose']),
    ('luatex', ['-fmt=luaplain', 'program']),
    *[('luatex', ['--luaonly', 'lua_%s.lua' % x]) for x in ('code', 'data', 'libs', 'mplib')],
    ('texluac', ['-p', 'lua_code.lua']),
], 'metafont': [
    ('mf-nowin', ['-ini', r'\input mf; dump']),
    *[('mf-nowin', ['-base=mf', '-progname=mf', r'\mode=%s; mag=%s; batchmode; input %s' % x]) for x in
      (('supre', 3, 'cmbx12'), ('ljfour', 1, 'cmti9'), ('ljfour', 2, 'cmssdc10'), ('supre', 2, 'cmfib8'), ('cx', 1, 'cmcsc10'), ('proof', 1, 'cmsy7'))],
    ('mpost', ['-interaction=batchmode', 'figures']),
    ('mpost', ['-interaction=batchmode', '-s', 'outputformat="svg"', 'figures']),
    ('mpost', ['-interaction=batchmode', '-s', 'outputformat="png"', '-s', 'outputformatoptions="format=rgba antialias=good"', 'figures']),
    ('mpost', ['-interaction=batchmode', '-s', 'outputformat="png"', '-s', 'outputformatoptions="format=gray antialias=fast"', 'figures']),
    ('mpost', ['-interaction=batchmode', '-numbersystem=double', 'figures']),
    ('mpost', ['-interaction=batchmode', 'connections']),
    ('mpost', ['-interaction=batchmode', 'garrigues']),
], 'luajittex': [
    ('luajithbtex', ['-ini', '-jobname=lualatex', '-progname=lualatex', 'lualatex.ini']),
    ('luajithbtex', ['-fmt=lualatex', '-progname=lualatex', 'report']),
    ('luajithbtex', ['-fmt=lualatex', '-progname=lualatex', 'unicode']),
    ('luajithbtex', ['-fmt=lualatex', '-progname=lualatex', 'unicode']),
    ('luajittex', ['-ini', '-jobname=luaplain', r'\input plain \dump']),
    ('luajittex', ['-fmt=luaplain', 'prose']),
    ('luajittex', ['-fmt=luaplain', 'program']),
    *[('luajittex', ['--luaonly', x]) for x in ('jit_code.lua', 'jit_data.lua', 'lua_libs.lua', 'lua_mplib.lua')],
    ('texluajitc', ['-b', 'jit_code.lua', 'jit_code.luc']),
], 'luajit': [
    ('mflua-nowin', ['-ini', r'\input mf; dump']),
    ('mflua-nowin', ['-base=mf', '-progname=mf', r'\mode=ljfour; mag=2; batchmode; input cmr10']),
    ('mfluajit-nowin', ['-ini', r'\input mf; dump']),
    ('mfluajit-nowin', ['-base=mf', '-progname=mf', r'\mode=ljfour; mag=1; batchmode; input cmti10']),
    ('xdvipsk', ['-q', 'pages.dvi', '-o', 'pages.ps']),
    ('xdvipsk', ['-q', '-z', '-D', '600', '-V', 'pages.dvi', '-o', 'pages2.ps']),
], 'dvipic': [
    ('dvisvgm', ['-p-', 'pages.dvi']),
    ('dvisvgm', ['-n', '-p-', 'pages.dvi']),
    ('dvisvgm', ['-f', 'woff2', '-p-', 'pages.dvi']),
    ('dvisvgm', ['-f', 'woff', '-p1', '-e', 'pages.dvi']),
    ('dvisvgm', ['-Oall', '-p1', '-a', '--cache=none', 'pages.dvi']),
    ('dvipng', ['pages.dvi']),
    ('dvipng', ['-T', 'tight', '-D', '300', '--truecolor', 'pages.dvi']),
    ('dvipng', ['--gif', '-D', '120', '-bg', 'Transparent', 'pages.dvi']),
]}

# what LuaJIT writes in another way, in the scripts for Lua 5.3
OLD_LUA = {'table.unpack': 'unpack', '(bits*31~i)&0xffffff': 'bit.band(bit.bxor(bits*31,i),0xffffff)', 'bits>>3&1': 'bit.band(bit.rshift(bits,3),1)',
           'bits|0x10': 'bit.bor(bits,0x10)', 'seed//65536%n': 'math.floor(seed/65536)%n'}


def suffix(where):
    """Builds for different directories may run at the same time."""
    return '' if where == 'new' else '-' + where


def check_terms(name, packages):
    """A binary has to be under one set of terms."""
    def other(d):
        for x in os.listdir(os.path.join(SOURCE, d)):
            if x.endswith('.blood') and x not in ('.blood', 'package.blood'):
                with open(os.path.join(SOURCE, d, x)) as f:
                    yield f.readline().startswith(OTHER_TERMS)
    marked = {d: set(other(d)) for d in packages}
    own = {d for d, m in marked.items() if m == {True}}
    mixed = {d for d, m in marked.items() if m == {True, False}}
    gpl = {d for d, m in marked.items() if m == {False} and os.path.basename(d) not in WITH_OTHER_TERMS}
    if mixed or own and gpl:
        sys.exit('%s: %s would be in one binary with code under the GPL (%s); see docs/licences.md' %
                 (name, ', '.join(sorted(own | mixed)), ', '.join(sorted(gpl or mixed))))


def stage(name, where='new'):
    """A workspace with one program and the libraries it needs, so that nothing else has to be in order."""
    ws = os.path.join(ROOT, 'build/ws', 'make-' + name + suffix(where))
    want, todo = {}, ['cmd/' + PACKAGE[name]]
    while todo:
        d = todo.pop()
        want[os.path.basename(d)] = d
        with open(os.path.join(SOURCE, d, 'package.blood')) as f:
            todo += ['lib/' + x for x in re.findall(r'Dep \{ name: "(\w+)"', f.read()) if x not in want]
    check_terms(name, want.values())
    os.makedirs(ws, exist_ok=True)
    for x in os.listdir(ws):
        if x not in ('.blood', 'workspace.blood'):
            shutil.rmtree(os.path.join(ws, x))
    for x, d in want.items():
        shutil.copytree(os.path.join(SOURCE, d), os.path.join(ws, x))
    if name in JIT:
        p = os.path.join(ws, 'lua', 'variant.blood')
        with open(p) as f:
            text = f.read().replace('WITH_JIT: bool = false', 'WITH_JIT: bool = true')
        if name in ONLY_JIT:
            text = text.replace('ONLY_JIT: bool = false', 'ONLY_JIT: bool = true')
        with open(p, 'w') as f:
            f.write(text)
    with open(os.path.join(ws, 'workspace.blood'), 'w') as f:
        f.write('Workspace { members: [%s] }\n' % ', '.join('"%s"' % x for x in sorted(want)))
    return ws


def compile(ws, name, out, *options):
    p = subprocess.run([BLOOD, 'build', PACKAGE[name], '--release', '--lto', 'full', '-o', out, *options], cwd=ws,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p.returncode:
        sys.exit('%s: build failed\n%s' % (name, p.stdout[-4000:]))
    stale = re.search(r'pgo: ([1-9]\d*) stale fn', p.stdout)
    if stale:       # the profile belongs to other code; both builds have to be made in the same workspace
        print('%s: the profile does not fit %s functions' % (name, stale[1]))


def install(out, where, names):
    # a release build is stripped and signed; running `strip` on it breaks the signature, and macOS then hangs the program
    subprocess.run(['codesign', '-v', out], check=True)
    d = os.path.join(RELEASE, 'bin', where)
    os.makedirs(d, exist_ok=True)
    base = os.path.basename(out)
    shutil.copy2(out, os.path.join(d, base + '.new'))
    os.replace(os.path.join(d, base + '.new'), os.path.join(d, base))       # never write into a program that has run
    for n in names:
        p = os.path.join(d, n)
        if os.path.lexists(p):
            os.remove(p)
        if n in OWN_FILES:
            os.link(os.path.join(d, base), p)
        else:
            os.symlink(base, p)
    return d


def train(name, where, ws, tmp):
    """Runs an instrumented build on the training documents; gives the merged profile."""
    raw = os.path.join(tmp, 'raw')
    out = os.path.join(tmp, name)
    compile(ws, name, out, '--opt', LEVEL.get(name, 's'), '--pgo', 'generate=' + raw)       # at the level the profile is used with
    bins = install(out, 'gen' + suffix(where), NAMES[name])
    work = os.path.join(tmp, 'work')
    shutil.copytree(TRAIN, work)
    shutil.copy(os.path.join(RELEASE, 'texmf-dist/tex/plain/base/plain.tex'), work)
    for doc, kind in (('prose', 'plain'), ('report', 'latex'), ('japanese', 'japanese'), ('program', 'program')):
        with open(os.path.join(work, doc + '.tex'), 'w') as f:
            subprocess.run([sys.executable, os.path.join(TRAIN, 'prose.py'), kind], stdout=f, check=True)
    if name == 'luajittex':
        # LaTeX's Lua files as LuaJIT can read them; found here before the others
        sys.path.insert(0, os.path.join(ROOT, 'tools/parity'))
        import lua51
        lua51.write(os.path.join(RELEASE, 'texmf-dist'), work)
    for part in 'code', 'data':
        with open(os.path.join(work, 'lua_%s.lua' % part)) as f:
            script = f.read()
        for new, old in OLD_LUA.items():
            script = script.replace(new, old)
        with open(os.path.join(work, 'jit_%s.lua' % part), 'w') as f:
            f.write(script)
    for i, (prog, args, *line) in enumerate(RUNS[name]):
        env = dict(os.environ, LLVM_PROFILE_FILE=os.path.join(raw, '%d.profraw' % i), PWD=work, TEXMFVAR=os.path.join(work, 'var'),
                   TEX=os.path.join(RELEASE, 'bin/universal-darwin/tex'))       # for the labels of MetaPost
        if line:
            env.update(TEX_INSTANT=os.path.join(work, 'again'), TEX_INSTANT_STRIDE='10000000')
            if line[0]:
                path = os.path.join(work, args[-1] + '.tex')
                with open(path) as f:
                    text = f.read().split('\n')
                at = next(k for k in range(line[0], len(text)) if text[k][:1].isalpha())
                text[at] += ' again'
                with open(path, 'w') as f:
                    f.write('\n'.join(text))
        p = subprocess.run([os.path.join(bins, prog)] + args, cwd=work, env=env, stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace')
        if p.returncode:
            sys.exit('training run failed: %s %s\n%s' % (prog, ' '.join(args), p.stdout[-2000:]))
    tool = subprocess.run(['xcrun', '-f', 'llvm-profdata'], stdout=subprocess.PIPE, text=True, check=True).stdout.strip()
    merged = os.path.join(ROOT, 'build/%s%s.profdata' % (name, suffix(where)))
    # most documents are not Japanese: their runs count four times
    subprocess.run([tool, 'merge', '-o', merged] + ['-weighted-input=%d,%s' % (1 if 'platex' in prog else 4, os.path.join(raw, '%d.profraw' % i))
                                                    for i, (prog, *_) in enumerate(RUNS[name])], check=True)
    if os.path.getsize(merged) < 100000:
        sys.exit('%s: the profile is empty; does the program end without the functions of atexit?' % name)
    return merged


def main(argv):
    if '-h' in argv or '--help' in argv:
        return print(__doc__.strip())
    global SOURCE
    if '--source' in argv:
        i = argv.index('--source')
        SOURCE = os.path.abspath(argv[i + 1])
        argv = argv[:i] + argv[i + 2:]
    where = 'new'
    if '--bin' in argv:
        i = argv.index('--bin')
        where = argv[i + 1]
        argv = argv[:i] + argv[i + 2:]
    names = [a for a in argv if not a.startswith('-')] or [n for n in NAMES if not n.endswith('_test')]
    for name in names:
        ws = stage(name, where)
        with tempfile.TemporaryDirectory(dir=os.path.join(ROOT, 'build')) as tmp:
            options = ['--opt', LEVEL.get(name, 's')]
            if name in RUNS:
                options += ([] if '--quick' in argv else ['--pgo', 'use=' + train(name, where, ws, tmp)])
            out = os.path.join(tmp, name)
            compile(ws, name, out, *options)
            d = install(out, where, NAMES[name])
            print('%s: %d bytes, %d programs in %s' % (name, os.path.getsize(out), len(NAMES[name]), os.path.relpath(d, ROOT)))


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
