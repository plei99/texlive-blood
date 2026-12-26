import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def cases():
    yield ('empty', {}, [], {})
    yield ('extra_args', {}, ['ignored', '--flag'], {})
    for name, typed in stdin_cases():
        yield name + '-typed', {}, [], {}, typed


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
