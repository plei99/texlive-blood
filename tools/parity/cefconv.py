import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def cases():
    yield ('empty', {}, [], {})
    yield ('extra_args', {}, ['ignored'], {})
    for name, typed in stdin_cases():
        yield name + '-typed', {}, [], {}, typed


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
