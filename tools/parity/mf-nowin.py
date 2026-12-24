"""The METAFONT suite for `mf-nowin`, the only one of its names whose release build runs without X11."""
from mf import cases


def mask(data):
    """Bases have a layout of their own; each program reads the ones it wrote."""
    return b'a base' if data[:4] in (b'W2MF', b'BLOO') else data
