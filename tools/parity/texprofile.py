"""Parity cases for texprofile: the data of real runs of texprof, made anew each time, and damaged files."""
import os
import subprocess
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REL = os.path.join(ROOT, 'texlive-release')

SMALL = r'''\catcode`\{=1 \catcode`\}=2 \catcode`\#=6 \font\r=cmr10 \r \hsize=200pt \vsize=300pt \parindent=10pt
\baselineskip=12pt \def\a#1{x#1 \b{#1}}\def\b#1{\hbox{#1}\c}\def\c{}
\def\loop#1{\count1=#1\relax \step}\def\step{\ifnum\count1>0 \a{q}\advance\count1 by -1 \expandafter\step\fi}
\everypar{\c}\output{\shipout\box255 }\catcode`\~=13 \def~{\penalty10000\ }
\loop{40}\par \def\c{y}\loop{30}~~\!\par \def\!{\a!}\!\! \expandafter\def\csname\endcsname{z}\csname\endcsname
\par\vfill\penalty-10000 \end
'''
TABLES = 'R S N F C M L T G A'.split()


def sample(name, text, *options):
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, name + '.tex'), 'w') as f:
            f.write(text)
        env = dict(os.environ, TEXMFCNF=REL + '/texmf-dist/web2c', TEXMFROOT=REL, SELFAUTOPARENT=REL)
        subprocess.run([REL + '/bin/ref/texprof', '-prof', '-interaction=batchmode', *options, name], cwd=d, env=env,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        with open(os.path.join(d, name + '.tprof'), 'rb') as f:
            return f.read()


def cases():
    small = sample('small', SMALL, '-ini')
    words = r'\def\w{lorem \v ipsum dolor }\def\v{\it sit\rm\/ }\def\u{\w\w$x^2+\sqrt{y}$ \w\footnote*{\v} }' + '\n'
    plain = sample('plain-doc', r'\input plain ' + words + (r'\u\u\u\par\proclaim A. \u\par' + '\n') * 60 + '\\bye\n', '-ini')
    for name, data in ('small', small), ('plain', plain):
        yield (name, {'x.tprof': data}, ['x.tprof'], {})
        yield (name + '-extension', {'x.tprof': data}, ['x'], {})
        for t in TABLES:
            for o in ('', 'm', 'i', 'sn', 'p0', 'misnp0'):
                yield ('%s-%s-%s' % (name, t, o), {'x.tprof': data}, ['-' + t + o, 'x'], {})
        for o in ('-Lp5', '-Gp.5', '-Gp-1', '-Lp1e1', '-Tt3', '-Tt1', '-Tt100', '-TMGLFCp0', '-ARSM'):
            yield (name + o, {'x.tprof': data}, [o, 'x'], {})
    for o in ('-Tt0', '-Tt101', '-Tt', '-Lp', '-Lpx', '-x', '--foo', '--help', '--version', '-h', '-?', '-R--version', '-Rhelp'):
        yield ('option' + o, {'x.tprof': small}, [o, 'x'], {})
    yield ('no-file', {}, ['-A'], {})
    yield ('two-files', {'x.tprof': small}, ['x', 'x'], {})
    yield ('missing', {}, ['nothing'], {})
    for n in (0, 5, 8, 12, 30, 40, 60, 200, len(small) // 2, len(small) - 9, len(small) - 1):
        yield ('cut-%d' % n, {'x.tprof': small[:n]}, ['x'], {})
    for at in (0, 26, 9, 11, 13, 17, 19):
        bad = bytearray(small)
        bad[at] ^= 1
        yield ('bad-%d' % at, {'x.tprof': bytes(bad)}, ['x'], {})
