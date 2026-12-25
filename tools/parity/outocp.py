"""outocp: upstream uni2lat.ocp, distribution OCPs, malformed inputs, and CLI errors."""
import os, struct
from run import ROOT

OTPS = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c/otps')


def read(p):
    with open(p, 'rb') as f:
        return f.read()


def cases():
    yield 'upstream-uni2lat', {'uni2lat.ocp': read(os.path.join(OTPS, 'uni2lat.ocp'))}, ['uni2lat'], {}
    yield 'ext-given', {'uni2lat.ocp': read(os.path.join(OTPS, 'uni2lat.ocp'))}, ['uni2lat.ocp'], {}
    # Synthetic OCP with tables, states, printable and non-printable args
    words = [14, 2, 2, 1, 2, 1, 3, 2, 65, 1000, 3, (23 << 24) | 0, (2 << 24) | 65, (36 << 24) | 0]
    syn = b''.join(struct.pack('>I', w) for w in words)
    yield 'syn-table-state', {'syn.ocp': syn}, ['syn.ocp'], {}
    words0 = [12, 2, 2, 1, 0, 1, 1, 1, 0, 0, 1, 0]
    yield 'syn-op0', {'syn0.ocp': b''.join(struct.pack('>I', w) for w in words0)}, ['syn0.ocp'], {}
    yield 'err-trunc', {'bad.ocp': b'\x00\x00\x00'}, ['bad.ocp'], {}
    yield 'err-hi-bit', {'bad.ocp': b'\x80\x00\x00\x01'}, ['bad.ocp'], {}
    yield 'err-many-tables', {'bad.ocp': struct.pack('>IIIIIII', 7, 2, 2, 100, 0, 0, 0)}, ['bad.ocp'], {}
    for a in ([], ['a', 'b'], ['nosuch']):
        yield 'args-' + '_'.join(a), {}, a, {}
