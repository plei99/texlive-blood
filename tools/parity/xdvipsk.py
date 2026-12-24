"""xdvipsk: extended dvips parity suite covering CLI options, DSC 3.0 / HiResBoundingBox /
DocumentSuppliedResources, Type 1 /GlyphNames2Unicode and built-in font_glyph_maps, glyph renaming
(in .enc, /Encoding, and encrypted /CharStrings), mapline/mapfile/g2umapline/g2umapfile/.g2u,
VTeX private specials (-Q), turbo EPS inclusion (-H), .xdvips.log (-g / -g0), LuaTeX/pTeX/Omega
DVIs, upstream dvipsk testdata, specials, fonts, and damaged inputs."""
import os
from dvips import Dvi, EPOCH, SP, SRC, UP, sample, specials
from fonts import DIST, damaged, read

PLAY = os.path.join(SRC, 'seetexk/tests/play.dvi')

EPS_SIMPLE = (
    '%!PS-Adobe-2.0 EPSF-2.0\n'
    '%%BoundingBox: 0 0 100 50\n'
    '%%EndComments\n'
    '0 0 moveto 100 50 lineto stroke\n'
    '%%EOF\n'
)

EPS_DOS = (
    '%!PS-Adobe-2.0 EPSF-2.0\r\n'
    '%%BoundingBox: 10 20 110 70\r\n'
    '%%EndComments\r\n'
    '10 20 moveto 110 70 lineto stroke\r\n'
    '%%EOF\r\n'
)

CUSTOM_G2U = (
    '/GlyphNames2Unicode <<\n'
    '  /A <0042>\n'
    '  /B <0043 0044>\n'
    '>> def\n'
)

CUSTOM_LUA_MAP = (
    'return {\n'
    "  ['A'] = { 0x005A },\n"
    "  ['B'] = { 0x0058, 0x0059 },\n"
    '}\n'
)

OWN_MAP = 'mycmr CMR10 <cmr10.pfb\n'


def math_dvi():
    """DVI using cmr10, cmmi10, cmsy10, cmex10, cmr7, cmmi7 (exercises font_glyph_maps)."""
    d = Dvi().page().down(30 * SP)
    d.font('cmr10').text('Hello+1').right(10 * SP)
    d.font('cmmi10').text('Ax').raw(b'\x0b').right(10 * SP)  # A, x, alpha
    d.font('cmsy10').raw(b'\x0f').right(10 * SP)            # bullet
    d.font('cmex10').raw(b'\x50').right(10 * SP)            # summationtext -> <2211FE01>
    d.font('cmr7').text('1=').right(5 * SP)
    d.font('cmmi7').text('in')
    return d.done()


def eufm_dvi():
    """DVI using eufm10 (Euler Fraktur, in font_glyph_maps with Unicode overrides & renaming)."""
    d = Dvi().page().down(30 * SP).font('eufm10').text('ABCabc')
    return d.done()


def cases():
    # ---- CLI / help / version / error paths ----
    yield 'cli-help', {}, ['--help'], EPOCH
    yield 'cli-version', {}, ['--version'], EPOCH
    yield 'cli-v', {}, ['-v'], EPOCH
    yield 'cli-question', {}, ['-?'], EPOCH
    yield 'cli-no-args', {}, [], EPOCH
    yield 'cli-missing', {}, ['nosuch.dvi'], EPOCH
    yield 'cli-missing-g0', {}, ['-g0', 'nosuch.dvi'], EPOCH
    yield 'cli-bad-opt', {}, ['-!'], EPOCH
    yield 'cli-same-output', {'doc.dvi': sample()}, ['-o', 'doc.dvi', 'doc.dvi'], EPOCH
    yield 'cli-second-input', {'a.dvi': sample(), 'b.dvi': sample()}, ['a.dvi', 'b.dvi'], EPOCH

    # ---- Core documents & options ----
    play_bytes = read(PLAY)
    yield 'play-default', {'play.dvi': play_bytes}, ['play.dvi'], EPOCH
    yield 'play-quiet-g0', {'play.dvi': play_bytes}, ['-q', '-g0', '-o', 'out.ps', 'play.dvi'], EPOCH
    yield 'play-reverse-pp', {'play.dvi': play_bytes}, ['-r', '-pp', '11-15,28-30', '-o', 'out.ps', 'play.dvi'], EPOCH
    yield 'play-landscape', {'play.dvi': play_bytes}, ['-t', 'landscape', '-o', 'out.ps', 'play.dvi'], EPOCH
    yield 'play-papersize-T', {'play.dvi': play_bytes}, ['-T', '5in,7in', '-O', '0.5in,-0.25in', '-o', 'out.ps', 'play.dvi'], EPOCH
    yield 'play-dpi-300', {'play.dvi': play_bytes}, ['-D', '300', '-Z', '-o', 'out.ps', 'play.dvi'], EPOCH
    yield 'play-nocomments', {'play.dvi': play_bytes}, ['-N', '-o', 'out.ps', 'play.dvi'], EPOCH
    yield 'play-enclose-ctrlD', {'play.dvi': play_bytes}, ['-s', '-F', '-o', 'out.ps', 'play.dvi'], EPOCH
    yield 'play-title', {'play.dvi': play_bytes}, ['-title', 'My Title', '-o', 'out.ps', 'play.dvi'], EPOCH
    yield 'play-separate', {'play.dvi': play_bytes}, ['-i', '-S', '5', '-o', 'sec.ps', 'play.dvi'], EPOCH
    yield 'play-stdout', {'play.dvi': play_bytes}, ['-q', '-o', '-', 'play.dvi'], EPOCH
    yield 'play-no-partial-j0', {'play.dvi': play_bytes}, ['-j0', '-o', 'out.ps', 'play.dvi'], EPOCH
    yield 'play-Ppdf', {'play.dvi': play_bytes}, ['-Ppdf', '-o', 'out.ps', 'play.dvi'], EPOCH
    yield 'play-odd-even', {'play.dvi': play_bytes}, ['-A', '-n', '3', '-o', 'out.ps', 'play.dvi'], EPOCH

    # ---- Math / font_glyph_maps / glyph renaming ----
    yield 'math-cm-suite', {'math.dvi': math_dvi()}, ['math.dvi'], EPOCH
    yield 'math-epsf', {'math.dvi': math_dvi()}, ['-E', '-o', 'math.eps', 'math.dvi'], EPOCH
    yield 'math-crop', {'math.dvi': math_dvi()}, ['-k', '-T', '6in,8in', '-o', 'out.ps', 'math.dvi'], EPOCH
    yield 'font-eufm10', {'eufm.dvi': eufm_dvi()}, ['eufm.dvi'], EPOCH

    # ---- xdvipsk-specific options ----
    yield 'opt-turbo-H', {'doc.dvi': specials('psfile=fig.eps'), 'fig.eps': EPS_SIMPLE}, ['-H', 'doc.dvi'], EPOCH
    yield 'opt-turbo-H-quiet', {'doc.dvi': specials('psfile=fig.eps'), 'fig.eps': EPS_SIMPLE}, ['-H', '-q', 'doc.dvi'], EPOCH
    yield 'opt-turbo-H0', {'doc.dvi': specials('psfile=fig.eps'), 'fig.eps': EPS_SIMPLE}, ['-H0', 'doc.dvi'], EPOCH
    yield 'opt-vtex-Q-on', {
        'doc.dvi': specials('mt:foo', 'vtex:bar', 'MC:baz', 'BMC:q', 'EMC:r')
    }, ['-Q', 'doc.dvi'], EPOCH
    yield 'opt-vtex-Q-off', {
        'doc.dvi': specials('mt:foo', 'vtex:bar', 'MC:baz', 'BMC:q', 'EMC:r')
    }, ['-Q0', 'doc.dvi'], EPOCH
    yield 'opt-resize-I-inline', {'doc.dvi': sample()}, ['-IRGB:t,CMYK:b', 'doc.dvi'], EPOCH
    yield 'opt-resize-I-sep', {'doc.dvi': sample()}, ['-I', 'RGB:t,CMYK:b', 'doc.dvi'], EPOCH
    yield 'opt-emsearch-W', {'doc.dvi': sample()}, ['-W', 'doc.dvi'], EPOCH
    yield 'opt-noToUnicode', {'doc.dvi': sample()}, ['-noToUnicode', '-J0', 'doc.dvi'], EPOCH

    # ---- xdvipsk-specific specials (mapline, mapfile, g2umapline, g2umapfile, .g2u) ----
    yield 'spec-g2umapline', {
        'doc.dvi': Dvi().page().down(30 * SP).special('g2umapline=A,0042').special('g2umapline=B,0043 0044').font('cmr10').text('ABC').done()
    }, ['doc.dvi'], EPOCH
    yield 'spec-g2umapfile-global', {
        'doc.dvi': Dvi().page().down(30 * SP).special('g2umapfile=my.lua').font('cmr10').text('ABC').done(),
        'my.lua': CUSTOM_LUA_MAP,
    }, ['doc.dvi'], {**EPOCH, 'TEXPSHEADERS': '.:'}
    yield 'spec-g2umapfile-pfb', {
        'doc.dvi': Dvi().page().down(30 * SP).special('g2umapfile=pfb:cmr10/my.lua').font('cmr10').text('ABC').done(),
        'my.lua': CUSTOM_LUA_MAP,
    }, ['doc.dvi'], {**EPOCH, 'TEXPSHEADERS': '.:'}
    yield 'spec-dot-g2u-file', {
        'doc.dvi': Dvi().page().down(30 * SP).font('cmr10').text('ABC').done(),
        'cmr10.g2u': CUSTOM_G2U,
    }, ['doc.dvi'], {**EPOCH, 'TEXPSHEADERS': '.:'}
    yield 'spec-mapline', {
        'doc.dvi': Dvi().page().down(30 * SP).special('mapline=mycmr CMR10 <cmr10.pfb').font('mycmr').text('Hello').done(),
        'mycmr.tfm': read(os.path.join(DIST, 'tfm/public/cm/cmr10.tfm')),
    }, ['doc.dvi'], {**EPOCH, 'TEXFONTS': '.:'}
    yield 'spec-mapfile', {
        'doc.dvi': Dvi().page().down(30 * SP).special('mapfile=own.map').font('mycmr').text('Hello').done(),
        'own.map': OWN_MAP,
        'mycmr.tfm': read(os.path.join(DIST, 'tfm/public/cm/cmr10.tfm')),
    }, ['doc.dvi'], {**EPOCH, 'TEXFONTS': '.:', 'TEXFONTMAPS': '.:'}

    # ---- Specials: color, EPS, tpic, emTeX, hyper ----
    yield 'spec-color-eps', {
        'doc.dvi': specials('background rgb 1 1 0.9', 'color push rgb 1 0 0', 'psfile=fig.eps hscale=50 vscale=50', 'color pop', 'psfile=dos.eps clip'),
        'fig.eps': EPS_SIMPLE,
        'dos.eps': EPS_DOS,
    }, ['doc.dvi'], EPOCH
    yield 'spec-tpic', {
        'doc.dvi': specials('pn 8', 'pa 0 0', 'pa 1000 500', 'pa 500 1000', 'sh 0.5', 'fp', 'ar 500 500 200 200 0 6.283'),
    }, ['doc.dvi'], EPOCH
    yield 'spec-emtex', {
        'doc.dvi': specials('em:linewidth 1pt', 'em:point 1', 'em:moveto', 'em:point 2', 'em:line 1,2,2pt', 'em:lineto'),
    }, ['doc.dvi'], EPOCH
    yield 'spec-hyper-z', {
        'doc.dvi': specials('html:<a name="top">', 'html:</a>', 'html:<a href="#top">', 'html:</a>'),
    }, ['-z', 'doc.dvi'], EPOCH
    yield 'spec-missing-fig', {
        'doc.dvi': specials('psfile=missing_fig.eps'),
    }, ['doc.dvi'], EPOCH

    # ---- Upstream dvipsk testdata (all .dvi files, copied into test dir) ----
    up_data = {n: read(os.path.join(UP, n)) for n in os.listdir(UP) if os.path.isfile(os.path.join(UP, n))}
    here = {**EPOCH, 'TEXFONTS': '.:', 'VFFONTS': '.:', 'TEXPSHEADERS': '.:', 'TEXPICTS': '.', 'ENCFONTS': '.:', 'TEXFONTMAPS': '.:'}
    for n in sorted(up_data):
        if not n.endswith('.dvi'):
            continue
        aux = {k: v for k, v in up_data.items() if not k.endswith(('.tex', '.xps', '.ps')) or k in ('config.ps',)}
        yield 'upstream-' + n, aux, ['-o', 'out.ps', n], here
        if not n.startswith('overflow') and n != 'intoverflow.dvi':
            yield 'upstream-sys-' + n, {n: up_data[n]}, ['-o', 'out.ps', n], EPOCH

    # ---- Damaged / truncated DVI inputs ----
    small = math_dvi()
    for cut in (0, 1, 14, 30, len(small) // 2):
        yield 'cut-%d' % cut, {'doc.dvi': small[:cut]}, ['doc.dvi'], EPOCH
    for i, b in enumerate(damaged(small, 7, 15)):
        yield 'damaged-%d' % i, {'doc.dvi': b}, ['doc.dvi'], EPOCH
