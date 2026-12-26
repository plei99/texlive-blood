import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def cases():
    yield ('empty', {}, [], {})
    yield ('extra_args', {}, ['ignored'], {})
    for name, typed in stdin_cases():
        yield name + '-typed', {}, [], {}, typed


def stdin_cases():
    src = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/cjkutils/tests/cefsconv.tex')
    if os.path.exists(src):
        with open(src, 'rb') as f:
            yield ('upstream', f.read())
    yield ('empty', b'')
    yield ('mixed', b'&C0-1a2B;\x81\x40&&U-4e00;&C\xe0\x40&C0-123\x9f\x7e')
    yield ('trailing_lead', b'&CX-0001;' + bytes([0x82]))
