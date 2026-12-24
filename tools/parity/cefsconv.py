import os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def cases():
    yield ('empty', {}, [], {})
    yield ('extra_args', {}, ['ignored'], {})

def stdin_cases():
    src = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/cjkutils/tests/cefsconv.tex')
    if os.path.exists(src):
        with open(src, 'rb') as f:
            yield ('upstream', f.read())
    yield ('empty', b'')
    yield ('mixed', b'&C0-1a2B;\x81\x40&&U-4e00;&C\xe0\x40&C0-123\x9f\x7e')
    yield ('trailing_lead', b'&CX-0001;' + bytes([0x82]))

if __name__ == '__main__':
    bad = 0
    cs = list(stdin_cases())
    for name, data in cs:
        outs = []
        for d in ('ref', 'new'):
            p = os.path.join(ROOT, 'texlive-release/bin', d, 'cefsconv')
            r = subprocess.run([p], input=data, capture_output=True)
            outs.append((r.returncode, r.stdout, r.stderr))
        if outs[0] != outs[1]:
            bad += 1
            print(f'DIFFERS {name}')
    print(f'{len(cs)} stdin cases, {bad} differ')
    sys.exit(bad > 0)
