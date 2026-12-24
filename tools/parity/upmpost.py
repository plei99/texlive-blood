"""upMetaPost parity suite: that of `pmpost`, with e-upTeX for the labels."""
import pmpost
from pmpost import mask


def cases():
    yield from pmpost.cases('upmpost')
