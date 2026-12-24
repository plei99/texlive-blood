import os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def cases():
    yield ('empty', {}, [], {})
    yield ('extra_args', {}, ['ignored'], {})

def stdin_cases():
    src = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/cjkutils/tests/sjisconv.tex')
    if os.path.exists(src):
        with open(src, 'rb') as f:
            yield ('upstream', f.read())
    yield ('empty', b'')
    yield ('boundaries', bytes([0x80, 0x81, 0x40, 0x9F, 0x7E, 0xA0, 0xDF, 0xE0, 0x50, 0xEF, 0xFC, 0xF0]))
    yield ('trailing_lead', b'abc' + bytes([0xE0]))

if __name__ == '__main__':
    bad = 0
    cs = list(stdin_cases())
    for name, data in cs:
        outs = []
        for d in ('ref', 'new'):
            p = os.path.join(ROOT, 'texlive-release/bin', d, 'sjisconv')
            r = subprocess.run([p], input=data, capture_output=True)
            outs.append((r.returncode, r.stdout, r.stderr))
        if outs[0] != outs[1]:
            bad += 1
            print(f'DIFFERS {name}')
    print(f'{len(cs)} stdin cases, {bad} differ')
    sys.exit(bad > 0)
