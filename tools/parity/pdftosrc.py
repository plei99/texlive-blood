"""pdftosrc: extract SourceObject, stream objects, and xref tables from PDF files."""
import os, struct, zlib

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DOC = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c/hitexdir/doc')


def _build_pdf(objects, catalog_extra=b'', trailer_extra=b''):
    """Builds a minimal valid PDF 1.4 with objects list of (num, gen, body_bytes)."""
    out = bytearray(b'%PDF-1.4\n')
    offsets = {}
    for num, gen, body in objects:
        offsets[num] = (len(out), gen)
        out += f'{num} {gen} obj\n'.encode() + body + b'\nendobj\n'
    max_num = max(offsets.keys())
    xref_off = len(out)
    out += f'xref\n0 {max_num + 1}\n'.encode()
    out += b'0000000000 65535 f \n'
    for n in range(1, max_num + 1):
        if n in offsets:
            off, gen = offsets[n]
            out += f'{off:010d} {gen:05d} n \n'.encode()
        else:
            out += b'0000000000 65535 f \n'
    out += f'trailer\n<< /Size {max_num + 1} /Root 1 0 R {trailer_extra.decode()} >>\nstartxref\n{xref_off}\n%%EOF\n'.encode()
    return bytes(out)


def _build_pdf15_objstm():
    """Builds a PDF 1.5 with an ObjStm (compressed objects) and an XRef stream."""
    out = bytearray(b'%PDF-1.5\n')
    # Obj 1: Catalog (will live in ObjStm 4 at index 0)
    # Obj 2: Pages (will live in ObjStm 4 at index 1)
    # Obj 3: normal FlateDecode stream
    payload = b'Hello compressed stream from PDF 1.5!\n' * 10
    zpayload = zlib.compress(payload)
    off3 = len(out)
    out += (
        f'3 0 obj\n<< /Length {len(zpayload)} /Filter /FlateDecode >>\nstream\n'.encode()
        + zpayload
        + b'\nendstream\nendobj\n'
    )
    # Obj 4: ObjStm containing obj 1 and obj 2
    o1 = b'<< /Type /Catalog /Pages 2 0 R >>'
    o2 = b'<< /Type /Pages /Kids [] /Count 0 >>'
    hdr = f'1 0 2 {len(o1) + 1} '.encode()
    stm_plain = hdr + o1 + b' ' + o2
    stm_z = zlib.compress(stm_plain)
    off4 = len(out)
    out += (
        f'4 0 obj\n<< /Type /ObjStm /N 2 /First {len(hdr)} /Length {len(stm_z)} /Filter /FlateDecode >>\nstream\n'.encode()
        + stm_z
        + b'\nendstream\nendobj\n'
    )
    # Obj 5: XRef stream covering objects 0..5
    off5 = len(out)
    entries = bytearray()
    entries += struct.pack('>BIH', 0, 0, 65535)   # 0: free
    entries += struct.pack('>BIH', 2, 4, 0)       # 1: in ObjStm 4, idx 0
    entries += struct.pack('>BIH', 2, 4, 1)       # 2: in ObjStm 4, idx 1
    entries += struct.pack('>BIH', 1, off3, 0)    # 3: normal
    entries += struct.pack('>BIH', 1, off4, 0)    # 4: normal
    entries += struct.pack('>BIH', 1, off5, 0)    # 5: xref stream itself
    ez = zlib.compress(bytes(entries))
    out += (
        f'5 0 obj\n<< /Type /XRef /Size 6 /Root 1 0 R /W [1 4 2] /Filter /FlateDecode /Length {len(ez)} >>\nstream\n'.encode()
        + ez
        + b'\nendstream\nendobj\n'
    )
    out += f'startxref\n{off5}\n%%EOF\n'.encode()
    return bytes(out)


def cases():
    hitexman_pdf = open(os.path.join(DOC, 'hitexman.pdf'), 'rb').read()
    hiformat_pdf = open(os.path.join(DOC, 'hiformat.pdf'), 'rb').read()

    # PDF with SourceObject (FlateDecode), raw stream, ASCIIHexDecode stream, gen > 0 stream
    src_text = b'\\documentclass{article}\n\\begin{document}\nHello pdftosrc!\n\\end{document}\n'
    src_z = zlib.compress(src_text)
    raw_stream = b'Raw uncompressed bytes 0123456789\n'
    hex_stream = b'48656c6c6f2048657821>'
    gen_stream = b'Generation 3 stream contents\n'

    pdf_src = _build_pdf([
        (1, 0, b'<< /Type /Catalog /Pages 2 0 R /SourceObject 3 0 R >>'),
        (2, 0, b'<< /Type /Pages /Kids [] /Count 0 >>'),
        (3, 0, f'<< /Type /SourceFile /SourceName (extracted.tex) /Filter /FlateDecode /Length {len(src_z)} >>\nstream\n'.encode() + src_z + b'\nendstream'),
        (4, 0, f'<< /Length {len(raw_stream)} >>\nstream\n'.encode() + raw_stream + b'\nendstream'),
        (5, 0, f'<< /Filter /ASCIIHexDecode /Length {len(hex_stream)} >>\nstream\n'.encode() + hex_stream + b'\nendstream'),
        (6, 3, f'<< /Length {len(gen_stream)} >>\nstream\n'.encode() + gen_stream + b'\nendstream'),
    ])

    # PDF with SourceObject missing SourceName
    pdf_no_sname = _build_pdf([
        (1, 0, b'<< /Type /Catalog /Pages 2 0 R /SourceObject 3 0 R >>'),
        (2, 0, b'<< /Type /Pages /Kids [] /Count 0 >>'),
        (3, 0, b'<< /Type /SourceFile /Length 2 >>\nstream\nhi\nendstream'),
    ])

    # PDF with bad Catalog (/Type /NotCatalog, valid /Pages so PDFDoc opens it)
    pdf_bad_cat = _build_pdf([
        (1, 0, b'<< /Type /NotCatalog /Pages 2 0 R >>'),
        (2, 0, b'<< /Type /Pages /Kids [] /Count 0 >>'),
    ])

    pdf15 = _build_pdf15_objstm()

    # CLI / errors
    yield 'no-args', {}, [], {}
    yield 'missing-file', {}, ['nosuch.pdf'], {}
    yield 'bad-catalog', {'b.pdf': pdf_bad_cat}, ['b.pdf'], {}
    yield 'no-source-obj', {'h.pdf': hitexman_pdf}, ['h.pdf'], {}
    yield 'no-source-name', {'s.pdf': pdf_no_sname}, ['s.pdf'], {}
    yield 'not-a-stream', {'s.pdf': pdf_src}, ['s.pdf', '1'], {}
    yield 'nonexistent-obj', {'s.pdf': pdf_src}, ['s.pdf', '99'], {}
    yield 'wrong-gen', {'s.pdf': pdf_src}, ['s.pdf', '6', '0'], {}

    # SourceObject extraction
    yield 'source-extract', {'s.pdf': pdf_src}, ['s.pdf'], {}
    yield 'source-extract-0', {'s.pdf': pdf_src}, ['s.pdf', '0'], {}

    # Stream object extraction
    yield 'stream-flate', {'s.pdf': pdf_src}, ['s.pdf', '3'], {}
    yield 'stream-raw', {'s.pdf': pdf_src}, ['s.pdf', '4'], {}
    yield 'stream-asciihex', {'s.pdf': pdf_src}, ['s.pdf', '5'], {}
    yield 'stream-gen3', {'s.pdf': pdf_src}, ['s.pdf', '6', '3'], {}
    yield 'stream-no-ext', {'mypdf': pdf_src}, ['mypdf', '4'], {}

    # XRef extraction
    yield 'xref-simple', {'s.pdf': pdf_src}, ['s.pdf', '-1'], {}
    yield 'xref-no-ext', {'mypdf': pdf_src}, ['mypdf', '-1'], {}
    yield 'xref-pdf15-objstm', {'p15.pdf': pdf15}, ['p15.pdf', '-1'], {}
    yield 'stream-pdf15', {'p15.pdf': pdf15}, ['p15.pdf', '3'], {}

    # Real TeX Live PDFs
    yield 'hitexman-xref', {'hitexman.pdf': hitexman_pdf}, ['hitexman.pdf', '-1'], {}
    yield 'hitexman-stream7', {'hitexman.pdf': hitexman_pdf}, ['hitexman.pdf', '7'], {}
    yield 'hiformat-xref', {'hiformat.pdf': hiformat_pdf}, ['hiformat.pdf', '-1'], {}
    yield 'hiformat-stream10', {'hiformat.pdf': hiformat_pdf}, ['hiformat.pdf', '10'], {}

    # Damaged PDFs (xpdf diagnostics, xref reconstruction, eager filter validation, AcroForm page scan)
    yield 'damaged-not-pdf', {'bad.pdf': b'not a pdf at all\n'}, ['bad.pdf'], {}
    pdf_bad_xref = pdf_src.replace(b'startxref\n', b'startxreX\n')
    yield 'damaged-xref-rebuild', {'s.pdf': pdf_bad_xref}, ['s.pdf', '-1'], {}
    pdf_bad_filter = pdf_src.replace(b'/ASCIIHexDecode', b'/NoSuchFilter').replace(b'startxref\n', b'startxreX\n')
    yield 'damaged-unknown-filter', {'s.pdf': pdf_bad_filter}, ['s.pdf', '4'], {}
    pdf_missing_count = _build_pdf([
        (1, 0, b'<< /Type /Catalog /Pages 2 0 R >>'),
        (2, 0, b'<< /Type /Pages /Kids [] >>'),
        (3, 0, b'<< /Length 4 >>\nstream\ntest\nendstream'),
    ])
    yield 'damaged-missing-count', {'s.pdf': pdf_missing_count}, ['s.pdf', '3'], {}
