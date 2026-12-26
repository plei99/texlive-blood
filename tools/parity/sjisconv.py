import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def cases():
    yield ('empty', {}, [], {})
    yield ('extra_args', {}, ['ignored'], {})
    for name, typed in stdin_cases():
        yield name + '-typed', {}, [], {}, typed


def stdin_cases():
    src = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/cjkutils/tests/sjisconv.tex')
    if os.path.exists(src):
        with open(src, 'rb') as f:
            yield ('upstream', f.read())
    yield ('empty', b'')
    yield ('boundaries', bytes([0x80, 0x81, 0x40, 0x9F, 0x7E, 0xA0, 0xDF, 0xE0, 0x50, 0xEF, 0xFC, 0xF0]))
    yield ('trailing_lead', b'abc' + bytes([0xE0]))
