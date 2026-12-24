"""pDVItoMP parity suite: DVI files with Japanese and other fonts, across and down."""
import pmpost
from pmpost import mask


def cases():
    pmpost.PROGRAM = 'pmpost'
    yield from pmpost.converted()
