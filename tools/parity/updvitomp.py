"""upDVItoMP parity suite: DVI files with Japanese and other fonts, across and down."""
import pmpost
from pmpost import mask


def cases():
    pmpost.PROGRAM = 'upmpost'
    yield from pmpost.converted()
