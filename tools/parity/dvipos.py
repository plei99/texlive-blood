"""dvipos: extract ConTeXt position specials, bounding boxes, and framed DVIs."""
import os

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'vendor', 'texlive-20260301-source', 'texk', 'dvipos', 'tests')


def cases():
    play = open(os.path.join(SRC, 'play.dvi'), 'rb').read()
    ptmr = open(os.path.join(SRC, 'ptmr.tfm'), 'rb').read()
    env = {'TFMFONTS': SRC + ':'}

    yield 'upstream-play-bbox', {'play.dvi': play, 'ptmr.tfm': ptmr}, ['-b', '-o', 'play.loc', 'play.dvi'], env
    yield 'play-framed', {'play.dvi': play, 'ptmr.tfm': ptmr}, ['-f', '-p', '1:3', 'play.dvi'], env
    yield 'play-debug-v', {'play.dvi': play, 'ptmr.tfm': ptmr}, ['-v', '-d', '-p', '1:1', 'play.dvi'], env
    yield 'play-smash-mag', {'play.dvi': play, 'ptmr.tfm': ptmr}, ['--smashchars', '--mag=1200', '-b=custom.pos', '-p', '2:4', 'play.dvi'], env
    yield 'play-short-s-quirk', {'play.dvi': play, 'ptmr.tfm': ptmr}, ['-s', '-m', '1200', '-b=custom.pos', '-p', '2:4', 'play.dvi'], env
    yield 'play-framesize', {'play.dvi': play, 'ptmr.tfm': ptmr}, ['--framesize=13108', '-f', '-p', '1:2', 'play.dvi'], env
    yield 'help', {}, ['-h'], env
    yield 'no-args', {}, [], env
    yield 'missing-file', {}, ['nosuch.dvi'], env
    yield 'bad-mag', {'play.dvi': play}, ['-m', 'abc', 'play.dvi'], env

    # Synthetic DVI containing ConTeXt pos:pxy, pos:pxywhd, pos:pxyplus, pos:begbox/endbox, pos:beglines/endlines
    def xxx1(s):
        b = s.encode('ascii')
        return bytes([239, len(b)]) + b
    def i32(v):
        return (v & 0xFFFFFFFF).to_bytes(4, 'big')
    pre = bytes([247, 2]) + i32(25400000) + i32(473628672) + i32(1000) + bytes([3]) + b'pos'
    bop_pos = len(pre)
    fdef = bytes([243, 0]) + i32(0) + i32(655360) + i32(655360) + bytes([0, 4]) + b'ptmr'
    body = (
        bytes([139]) + i32(1) + b'\x00' * 36 + i32(-1)
        + fdef + bytes([171])  # fnt_num_0
        + xxx1('pos:begbox mybox')
        + xxx1('pos:pxy p1')
        + b'Hi'
        + bytes([132]) + i32(65536) + i32(131072)  # set_rule
        + xxx1('pos:pxywhd p2 10pt 2pt 1pt')
        + xxx1('pos:endbox mybox')
        + xxx1('pos:beglines ln1')
        + bytes([145, 0, 10])  # right2
        + b'Line'
        + xxx1('pos:pxyplus p3 5pt 3pt 1pt 2pt,0.5pt,1.5pt,-2pt,3,4pt')
        + xxx1('pos:endlines ln1')
        + bytes([140])  # eop
    )
    post_pos = len(pre) + len(body)
    post = (
        bytes([248]) + i32(bop_pos) + i32(25400000) + i32(473628672) + i32(1000)
        + i32(1000000) + i32(1000000) + (2).to_bytes(2, 'big') + (1).to_bytes(2, 'big')
        + fdef
    )
    postpost = bytes([249]) + i32(post_pos) + bytes([2, 223, 223, 223, 223])
    while (len(pre) + len(body) + len(post) + len(postpost)) % 4 != 0:
        postpost += bytes([223])
    syn = pre + body + post + postpost
    # Note: upstream dvipos.c:254 has `if (bbxfname) free(frmfname); if (frmfname) free(frmfname);`
    # causing SIGABRT when both -b and -f are passed together; test them separately.
    yield 'syn-pos-bbox', {'syn.dvi': syn, 'ptmr.tfm': ptmr}, ['-b', '-o', 'syn.loc', 'syn.dvi'], env
    yield 'syn-pos-framed', {'syn.dvi': syn, 'ptmr.tfm': ptmr}, ['-f', 'syn.dvi'], env
