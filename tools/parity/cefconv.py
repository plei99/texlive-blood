import os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def cases():
    yield ('empty', {}, [], {})
    yield ('extra_args', {}, ['ignored'], {})

def stdin_cases():
    src = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/cjkutils/tests/cefconv.tex')
    if os.path.exists(src):
        with open(src, 'rb') as f:
            yield ('upstream', f.read())
    yield ('empty', b'')
    yield ('all_planes', b'&C0-1a2B;&C1-0000;&C7-ffff;&CX-abcd;&CY-9876;&U-4e00;')
    yield ('malformed_reprocess', b'&&C0-1234;&C&C1-0001;&C8-1234;&C0-123g;&C0-1234X&U-abcd;&C0-12')
    yield ('eof_in_macro', b'hello &C0-12')
    yield ('high_bytes_in_macro', b'&C0-\xa1\xa212;&\xa1')

if __name__ == '__main__':
    bad = 0
    cs = list(stdin_cases())
    for name, data in cs:
        outs = []
        for d in ('ref', 'new'):
            p = os.path.join(ROOT, 'texlive-release/bin', d, 'cefconv')
            r = subprocess.run([p], input=data, capture_output=True)
            outs.append((r.returncode, r.stdout, r.stderr))
        if outs[0] != outs[1]:
            bad += 1
            print(f'DIFFERS {name}')
    print(f'{len(cs)} stdin cases, {bad} differ')
    sys.exit(bad > 0)
