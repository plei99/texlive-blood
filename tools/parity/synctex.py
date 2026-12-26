"""Parity tests for synctex against official TeX Live 2026 release."""
import gzip
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
UP_TESTS = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c/synctexdir/tests')
DOCS = os.path.join(ROOT, 'build/agents/small/synctex_docs')


def _read(path):
    with open(path, 'rb') as f:
        return f.read()


def cases():
    footest = _read(os.path.join(UP_TESTS, 'footest.synctex'))
    bartest = _read(os.path.join(UP_TESTS, 'bartest.synctex.gz'))
    doc_plain = _read(os.path.join(DOCS, 'doc_plain.synctex'))
    doc_gz = _read(os.path.join(DOCS, 'doc_gz.synctex.gz'))
    bigdoc_gz = _read(os.path.join(DOCS, 'bigdoc.synctex.gz'))

    # Post-scriptum modified copy (plain and multi-member gzip)
    ps_patch = b'Magnification:1.25\nX Offset:12pt\nY Offset:5mm\n!45\n'
    doc_plain_ps = doc_plain + ps_patch
    doc_gz_ps = doc_gz + gzip.compress(ps_patch)

    # 1. Help & CLI error cases
    yield ('no_args', {}, [], {})
    yield ('help', {}, ['help'], {})
    yield ('help_view', {}, ['help', 'view'], {})
    yield ('help_edit', {}, ['help', 'edit'], {})
    yield ('help_update', {}, ['help', 'update'], {})
    yield ('help_unknown', {}, ['help', 'bogus'], {})
    yield ('unknown_subcmd', {}, ['bogus'], {})

    yield ('view_missing_i', {}, ['view'], {})
    yield ('view_bad_i', {}, ['view', '-i', 'abc', '-o', 'foo.pdf'], {})
    yield ('view_missing_o', {}, ['view', '-i', '1:0:a.tex'], {})
    yield ('view_bad_h', {'footest.synctex': footest},
           ['view', '-i', '1:0:test.tex', '-o', 'footest.pdf', '-h', 'badhint'], {})
    yield ('view_no_file', {}, ['view', '-i', '1:0:a.tex', '-o', 'missing.pdf'], {})
    yield ('view_no_tag', {'footest.synctex': footest},
           ['view', '-i', '1:0:nonexistent.tex', '-o', 'footest.pdf'], {})

    yield ('edit_missing_o', {}, ['edit'], {})
    yield ('edit_bad_o', {}, ['edit', '-o', '1:foo:bar:baz.pdf'], {})
    yield ('edit_bad_h', {'footest.synctex': footest},
           ['edit', '-o', '1:100:200:footest.pdf', '-h', 'badhint'], {})
    yield ('edit_no_file', {}, ['edit', '-o', '1:100:200:missing.pdf'], {})

    yield ('update_no_args', {}, ['update'], {})
    yield ('update_missing_o', {}, ['update', '-m', '1000'], {})
    yield ('update_noop', {'footest.synctex': footest}, ['update', '-o', 'footest.pdf'], {})
    yield ('update_missing_m', {'footest.synctex': footest}, ['update', '-o', 'footest.pdf', '-m'], {})
    yield ('update_missing_x', {'footest.synctex': footest}, ['update', '-o', 'footest.pdf', '-x'], {})
    yield ('update_missing_y', {'footest.synctex': footest}, ['update', '-o', 'footest.pdf', '-y'], {})

    # 2. test file
    yield ('test_missing_o', {}, ['test', 'file'], {})
    yield ('test_no_file', {}, ['test', 'file', '-o', 'missing.pdf'], {})
    yield ('test_plain', {'footest.synctex': footest}, ['test', 'file', '-o', 'footest.pdf'], {})
    yield ('test_gz', {'bartest.synctex.gz': bartest}, ['test', 'file', '-o', 'bartest.pdf'], {})
    yield ('test_build_dir', {'out/footest.synctex': footest},
           ['test', 'file', '-o', 'footest.pdf', '-d', 'out'], {})

    # 3. view on upstream footest.synctex & bartest.synctex.gz
    yield ('view_footest_1', {'footest.synctex': footest},
           ['view', '-i', '1:0:test.tex', '-o', 'footest'], {})
    yield ('view_footest_24', {'footest.synctex': footest},
           ['view', '-i', '24:0:test.tex', '-o', 'footest.pdf'], {})
    yield ('view_footest_50', {'footest.synctex': footest},
           ['view', '-i', '50:0:test.tex', '-o', 'footest.pdf'], {})
    yield ('view_footest_hint', {'footest.synctex': footest},
           ['view', '-i', '24:0:test.tex', '-o', 'footest.pdf', '-h', 'pre/2:hello/post'], {})
    yield ('view_footest_dir', {'bdir/footest.synctex': footest},
           ['view', '-i', '24:0:test.tex', '-o', 'footest.pdf', '-d', 'bdir'], {})
    yield ('view_footest_exec', {'footest.synctex': footest},
           ['view', '-i', '24:0:test.tex', '-o', 'footest.pdf', '-x',
            'echo %{output} %{page} %{page+1} %{x} %{y} %{h} %{v} %{width} %{height} %{before} %{offset} %{middle} %{after} > view_out.txt'], {})
    yield ('view_bartest_1', {'bartest.synctex.gz': bartest},
           ['view', '-i', '1:0:test.tex', '-o', 'bartest.pdf'], {})
    yield ('view_bartest_30', {'bartest.synctex.gz': bartest},
           ['view', '-i', '30:0:test.tex', '-o', 'bartest.pdf'], {})
    yield ('view_bartest_100', {'bartest.synctex.gz': bartest},
           ['view', '-i', '100:0:test.tex', '-o', 'bartest.pdf'], {})

    # 4. view on TeX Live 2026 pdflatex doc (plain + gz + included file + post-scriptum)
    for tag, fname, data in [('plain', 'doc.synctex', doc_plain), ('gz', 'doc.synctex.gz', doc_gz)]:
        yield (f'view_doc_{tag}_line7', {fname: data},
               ['view', '-i', '7:0:doc.tex', '-o', 'doc.pdf'], {})
        yield (f'view_doc_{tag}_line9', {fname: data},
               ['view', '-i', '9:0:doc.tex', '-o', 'doc.pdf'], {})
        yield (f'view_doc_{tag}_inc', {fname: data},
               ['view', '-i', '2:0:inc.tex', '-o', 'doc.pdf'], {})
        yield (f'view_doc_{tag}_inc_dotslash', {fname: data},
               ['view', '-i', '5:0:./inc.tex', '-o', 'doc.pdf'], {})
        yield (f'view_doc_{tag}_page2', {fname: data},
               ['view', '-i', '16:0:doc.tex', '-o', 'doc.pdf'], {})

    yield ('view_doc_plain_ps', {'doc.synctex': doc_plain_ps},
           ['view', '-i', '7:0:doc.tex', '-o', 'doc.pdf'], {})
    yield ('view_doc_gz_ps', {'doc.synctex.gz': doc_gz_ps},
           ['view', '-i', '7:0:doc.tex', '-o', 'doc.pdf'], {})

    # 5. edit on upstream bartest & footest
    yield ('edit_bartest_0_0', {'bartest.synctex.gz': bartest},
           ['edit', '-o', '1:0:0:bartest.pdf'], {})
    yield ('edit_bartest_mid', {'bartest.synctex.gz': bartest},
           ['edit', '-o', '1:150:345:bartest.pdf'], {})
    yield ('edit_bartest_p2', {'bartest.synctex.gz': bartest},
           ['edit', '-o', '2:200:250:bartest.pdf'], {})
    yield ('edit_bartest_hint', {'bartest.synctex.gz': bartest},
           ['edit', '-o', '1:150:345:bartest.pdf', '-h', '3:hello'], {})
    yield ('edit_bartest_exec', {'bartest.synctex.gz': bartest},
           ['edit', '-o', '1:150:345:bartest.pdf', '-x',
            'echo %{output} %{input} %{line} %{column} %{offset} %{context} > edit_out.txt', '-h', '3:hello'], {})
    yield ('edit_footest_mid', {'footest.synctex': footest},
           ['edit', '-o', '1:186.8:343.7:footest.pdf'], {})
    yield ('edit_footest_far', {'footest.synctex': footest},
           ['edit', '-o', '1:500:700:footest.pdf'], {})
    yield ('edit_footest_dir', {'bdir/footest.synctex': footest},
           ['edit', '-o', '1:186.8:343.7:footest.pdf', '-d', 'bdir'], {})

    # 6. edit on TeX Live 2026 pdflatex doc (plain + gz + ps)
    for tag, fname, data in [('plain', 'doc.synctex', doc_plain), ('gz', 'doc.synctex.gz', doc_gz)]:
        yield (f'edit_doc_{tag}_p1_top', {fname: data},
               ['edit', '-o', '1:150:180:doc.pdf'], {})
        yield (f'edit_doc_{tag}_p1_inc', {fname: data},
               ['edit', '-o', '1:160:380:doc.pdf'], {})
        yield (f'edit_doc_{tag}_p2_tab', {fname: data},
               ['edit', '-o', '2:160:190:doc.pdf'], {})

    yield ('edit_doc_plain_ps', {'doc.synctex': doc_plain_ps},
           ['edit', '-o', '1:180:220:doc.pdf'], {})

    # 7. Big 30-page document (view & edit)
    yield ('view_bigdoc_p15', {'bigdoc.synctex.gz': bigdoc_gz},
           ['view', '-i', '140:0:bigdoc.tex', '-o', 'bigdoc.pdf'], {})
    yield ('view_bigdoc_p30', {'bigdoc.synctex.gz': bigdoc_gz},
           ['view', '-i', '280:0:bigdoc.tex', '-o', 'bigdoc.pdf'], {})
    yield ('edit_bigdoc_p15', {'bigdoc.synctex.gz': bigdoc_gz},
           ['edit', '-o', '15:200:300:bigdoc.pdf'], {})
    yield ('edit_bigdoc_p30', {'bigdoc.synctex.gz': bigdoc_gz},
           ['edit', '-o', '30:200:400:bigdoc.pdf'], {})
    # 8. Damaged synctex regressions (preamble, record errors + Ignored fallthrough, negative void hbox width, gz CRC)
    yield ('damaged_bad_preamble', {'doc.synctex': b'NotSyncTeX\n'},
           ['view', '-i', '1:0:doc.tex', '-o', 'doc.pdf'], {})
    bad_rec = (
        b'SyncTeX Version:1\nInput:1:doc.tex\nOutput:pdf\nMagnification:1000\nUnit:1\nX Offset:0\nY Offset:0\n'
        b'Content:\n{1\n(1,BAD:10,20:30,40,50\nx1,2:10,20\nh1,3:10,20:-5,10,0\n)\n}\n'
        b'Postamble:\nCount:3\nPost scriptum:\nMagnification:1000\n'
    )
    yield ('damaged_bad_hbox_and_neg_width', {'doc.synctex': bad_rec},
           ['view', '-i', '3:0:doc.tex', '-o', 'doc.pdf'], {})
    bad_gz_crc = bytearray(doc_gz)
    bad_gz_crc[-5] ^= 0xFF
    yield ('damaged_gz_crc', {'doc.synctex.gz': bytes(bad_gz_crc)},
           ['view', '-i', '7:0:doc.tex', '-o', 'doc.pdf'], {})
