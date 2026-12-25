"""The METAFONT suite for `mf-nowin`, the only one of its names whose release build runs without X11."""
import re
from mf import cases, setup


def mask(data):
    """Bases have a layout of their own; each program reads the ones it wrote."""
    if data[:4] in (b'W2MF', b'BLOO'): return b'a base'
    # with a base, pictures are not kept in METAFONT's own memory; under -ini they are, and all figures are the same
    return re.sub(rb'%CAPSULE\d+|Memory usage \S+ \(\d+|\d+ words of memory', b'A FIGURE', data) if b'(preloaded base=mf' in data[:200] else data
