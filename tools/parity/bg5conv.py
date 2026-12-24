import os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def cases():
    yield ('empty', {}, [], {})
    yield ('extra_args', {}, ['ignored', '--flag'], {})

def stdin_cases():
    src = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/cjkutils/tests/bg5conv.tex')
    if os.path.exists(src):
        with open(src, 'rb') as f:
            yield ('upstream', f.read())
    yield ('empty', b'')
    yield ('ascii', b'Hello, world!\n12345\n')
    yield ('boundaries', bytes([0xA0, 0xA1, 0x40, 0xFE, 0x7E, 0xFF, 0x00, 0x80]))
    yield ('trailing_lead', b'abc' + bytes([0xA1]))
    yield ('all_pairs', bytes([b for lead in range(0xA1, 0xFF, 7) for trail in (0x00, 0x40, 0x7F, 0xA1, 0xFE, 0xFF) for b in (lead, trail)]))

if __name__ == '__main__':
    bad = 0
    for name, data in stdin_cases():
        outs = []
        for d in ('ref', 'new'):
            p = os.path.join(ROOT, 'texlive-release/bin', d, 'bg5conv')
            r = subprocess.run([p], input=data, capture_output=True)
            outs.append((r.returncode, r.stdout, r.stderr))
        if outs[0] != outs[1]:
            bad += 1
            print(f'DIFFERS {name}')
    print(f'{len(list(stdin_cases()))} stdin cases, {bad} differ')
    sys.exit(bad > 0)
