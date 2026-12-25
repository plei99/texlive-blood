#!/usr/bin/env python3
"""Graphite font parity tests for XeTeX against the release binary.

Requires GRAPHITE_FONTS in the environment pointing to a directory containing SIL Graphite fonts:
  padauk/Padauk-Regular.ttf, padauk/Deemawso-Regular.ttf
  charis/CharisSIL-Regular.ttf, charis/CharisSIL-Italic.ttf
  awami/AwamiNastaliq-Regular.ttf, awami/AwamiNastaliq-Bold.ttf
  scheherazade/ScheherazadeNew-Regular.ttf
  annapurna/AnnapurnaSIL-Regular.ttf

When GRAPHITE_FONTS is unset, all cases are skipped with a message.
"""
import argparse, difflib, os, random, re, struct, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
# When run from a git worktree (e.g. build/gr/tools/parity), locate texlive-release at the repo root.
if not os.path.isdir(os.path.join(ROOT, 'texlive-release')):
    alt = os.path.dirname(os.path.dirname(ROOT))
    if os.path.isdir(os.path.join(alt, 'texlive-release')):
        ROOT = alt
BIN = os.path.join(ROOT, 'texlive-release/bin')
RELEASE = os.path.join(BIN, 'universal-darwin')
FORMATS = os.path.join(tempfile.gettempdir(), 'xetex-formats')
ENV = {
    'SOURCE_DATE_EPOCH': '1700000000',
    'FORCE_SOURCE_DATE': '1',
    'LC_ALL': 'C',
    'TEXFORMATS': FORMATS + '$SELFAUTOLOC',
    'max_print_line': '2000',
    'VARTEXFONTS': './made',
}


def make_formats(bin_dir):
    d = FORMATS + bin_dir
    os.makedirs(d, exist_ok=True)
    out = os.path.join(d, 'xetex.fmt')
    if not os.path.exists(out) or os.path.getmtime(out) < os.path.getmtime(os.path.join(bin_dir, 'xetex')):
        subprocess.run(
            [os.path.join(bin_dir, 'xetex'), '-ini', '-interaction=batchmode', '-jobname=xetex', '-progname=xetex', '*xetex.ini'],
            cwd=d, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, check=True,
            env=dict(os.environ, SOURCE_DATE_EPOCH='1700000000', FORCE_SOURCE_DATE='1'),
        )


def run_one(bin_dir, tex, extra_files=None, pdf=False):
    with tempfile.TemporaryDirectory() as top:
        d = os.path.realpath(top)
        if extra_files:
            for name, data in extra_files.items():
                with open(os.path.join(d, name), 'wb') as f:
                    f.write(data)
        with open(os.path.join(d, 'doc.tex'), 'wb') as f:
            f.write(tex.encode('utf-8'))
        e = {k: v for k, v in os.environ.items() if not k.startswith(('TEX', 'BIB', 'BST'))}
        e.update(ENV, PATH=RELEASE + ':/usr/bin:/bin')
        args = [os.path.join(bin_dir, 'xetex'), '-fmt=xetex', '-interaction=nonstopmode']
        if not pdf:
            args.append('-no-pdf')
        args.append('doc.tex')
        r = subprocess.run(args, cwd=d, env=e, capture_output=True, timeout=120)
        got = {'terminal': r.stdout + b'\n-- status %d --\n' % r.returncode + r.stderr}
        for n in os.listdir(d):
            if n.endswith(('.log', '.xdv', '.pdf')):
                with open(os.path.join(d, n), 'rb') as f:
                    got[n] = f.read()
        got = {k: v.replace(d.encode(), b'WORK').replace(bin_dir.encode(), b'BIN').replace(RELEASE.encode(), b'BIN') for k, v in got.items()}
        return {
            k: re.sub(rb'(still untouched: )\d+', rb'\1N', re.sub(rb'(?m)^ \d+ words of memory out of', b' N words of memory out of', v))
            if k.endswith('.log') or k == 'terminal' else v
            for k, v in got.items()
        }


def gen_words(rng, pool, marks, n_words, min_len, max_len):
    words = []
    for _ in range(n_words):
        n = rng.randint(min_len, max_len)
        w = []
        for _ in range(n):
            w.append(rng.choice(pool))
            if marks and rng.random() < 0.45:
                w.append(rng.choice(marks))
                if rng.random() < 0.25:
                    w.append(rng.choice(marks))
        words.append(''.join(w))
    return ' '.join(words)


def mutate_table(ttf_path, table_name, mode):
    with open(ttf_path, 'rb') as f:
        data = bytearray(f.read())
    nt = struct.unpack('>H', data[4:6])[0]
    for i in range(nt):
        off = 12 + i * 16
        if data[off:off + 4] == table_name.encode('latin1'):
            to, tl = struct.unpack('>II', data[off + 8:off + 16])
            if mode == 'zero_len':
                data[off + 12:off + 16] = struct.pack('>I', 0)
            elif mode == 'short':
                data[off + 12:off + 16] = struct.pack('>I', min(8, tl))
            elif mode == 'bad_ver':
                data[to:to + 4] = struct.pack('>I', 0x00090000)
            elif mode == 'bad_lz4':
                data[to + 4:to + 8] = struct.pack('>I', 0x08001000)
                for k in range(8, min(64, tl)):
                    data[to + k] = 0xFF
            elif mode == 'bad_scheme':
                data[to + 4:to + 8] = struct.pack('>I', 0x28001000)
            break
    return bytes(data)


def cases(fonts_dir):
    padauk = os.path.join(fonts_dir, 'padauk/Padauk-Regular.ttf')
    deemawso = os.path.join(fonts_dir, 'padauk/Deemawso-Regular.ttf')
    charis = os.path.join(fonts_dir, 'charis/CharisSIL-Regular.ttf')
    charis_i = os.path.join(fonts_dir, 'charis/CharisSIL-Italic.ttf')
    awami = os.path.join(fonts_dir, 'awami/AwamiNastaliq-Regular.ttf')
    awami_b = os.path.join(fonts_dir, 'awami/AwamiNastaliq-Bold.ttf')
    scheh = os.path.join(fonts_dir, 'scheherazade/ScheherazadeNew-Regular.ttf')
    anna = os.path.join(fonts_dir, 'annapurna/AnnapurnaSIL-Regular.ttf')
    georgia = '/System/Library/Fonts/Supplemental/Georgia.ttf'

    rng = random.Random(20261225)
    out = []

    out.append(('charis-real-and-features', r"""
\font\gr="[%s]/GR" at 11pt
\font\sc="[%s]/GR:Small Caps=True" at 11pt
\font\lit="[%s]/GR:Literacy alternates=True" at 11pt
\font\num="[%s]/GR:1936548720=1" at 11pt
\font\tag="[%s]/GR:+smcp" at 11pt
\font\sh="[%s]:shaper=graphite2:+smcp" at 11pt
\font\ot="[%s]" at 11pt
\font\vi="[%s]/GR:language=vi" at 11pt
\font\itgr="[%s]/GR:Slant italic specials=True" at 11pt
\gr Hello World! fi fl ffi ffl a\char"0301\char"0323\ e\char"0302\char"0323\ ɑɡŋɲʃʒθð
\par\sc Small Caps Test 12345
\par\lit a g Literacy alternates
\par\num Numeric Feature 1936548720
\par\tag Tag Feature +smcp
\par\sh Shaper Graphite2
\par\ot OpenType Default
\par\vi Tiếng Việt: ế ề ể ễ ệ ố ồ ổ ỗ ộ
\par\itgr f i l v w z
\bye
""" % (charis, charis, charis, charis, charis, charis, charis, charis, charis_i), None, False))

    out.append(('queries-and-errors', r"""
\font\gr="[%s]/GR" at 10pt
\font\grlang="[%s]/GR:language=vi" at 10pt
\font\ot="[%s]" at 10pt
\font\nogr="[%s]/GR" at 10pt
\font\sysnogr="Georgia/GR" at 10pt
\font\badopt="[%s]/GR:Bogus=1:Small Caps=Nope" at 10pt
\message{TYPES=\the\XeTeXfonttype\gr,\the\XeTeXfonttype\ot,\the\XeTeXfonttype\nogr,\the\XeTeXfonttype\sysnogr}
\message{NF=\the\XeTeXcountfeatures\gr,\the\XeTeXcountfeatures\ot,\the\XeTeXcountfeatures\nogr}
\count0=\XeTeXfeaturecode\gr 0
\count1=\XeTeXselectorcode\gr\count0 0
\count2=\XeTeXselectorcode\gr\count0 1
\message{F0=\the\count0,EX=\the\XeTeXisexclusivefeature\gr\count0,NS=\the\XeTeXcountselectors\gr\count0,S0=\the\count1,S1=\the\count2,D0=\the\XeTeXisdefaultselector\grlang\count0\count1,D1=\the\XeTeXisdefaultselector\grlang\count0\count2}
\message{FIND=\the\XeTeXfindfeaturebyname\gr {Small Caps},\the\XeTeXfindselectorbyname\gr\count0 {True},\the\XeTeXfindfeaturebyname\gr {Missing}}
\message{NAMES=[\XeTeXfeaturename\gr\count0][\XeTeXselectorname\gr\count0\count1]}
\message{OTONGR=\the\XeTeXOTcountscripts\gr}
\message{ERR1=\the\XeTeXfeaturecode\nogr 0}
\message{ERR2=\the\XeTeXOTscripttag\gr 0}
\message{RANGE=\the\XeTeXfirstfontchar\gr,\the\XeTeXlastfontchar\gr}
\gr Hello \nogr World \sysnogr Test
\bye
""" % (charis, charis, charis, georgia, charis), None, False))

    out.append(('padauk-myanmar-real', r"""
\font\gr="[%s]/GR" at 12pt
\font\fa="[%s]/GR:Filled dots=True" at 12pt
\font\fb="[%s]/GR:language=ksw" at 12pt
\font\fc="[%s]/GR:language=kht" at 12pt
\font\fd="[%s]/GR:language=shn" at 12pt
\XeTeXlinebreaklocale "G"
\XeTeXlinebreakskip=0pt plus 1pt
\hsize=4in
\gr မြန်မာဘာသာစကားသည် မြန်မာနိုင်ငံ၏ ရုံးသုံးဘာသာစကားဖြစ်သည်။ ကောင်းမွန်သောနေ့ဖြစ်ပါစေ။ ကျေးဇူးတင်ပါတယ်။
\par\fa ကျောင်းသားများ ကြိုးစားကြပါ။
\par\fb ကညီကျိာ် ဟံၣ်ဃီ
\par\fc ၵႂၢမ်းတႆး ၶမ်းတီႈ
\par\fd ၵႂၢမ်းတႆး မိူင်းတႆး
\bye
""" % (padauk, padauk, padauk, padauk, padauk), None, False))

    out.append(('awami-nastaliq-real', r"""
\font\gr="[%s]/GR" at 14pt
\font\sh="[%s]/GR:Short forms=All" at 14pt
\font\ur="[%s]/GR:language=ur" at 14pt
\font\sd="[%s]/GR:language=sd" at 14pt
\gr پاکستان ایک خوبصورت ملک ہے۔ اردو زبان کی خطاطی نستعلیق میں بہت دلکش لگتی ہے۔
\par\gr بسم اللہ الرحمن الرحیم
\par\gr مختلف حروف اور نقطوں کی ترتیب: پٹثجچحخدڈذرڑزژسشصضطظعغفقکگلمنوہھءیے
\par\gr پیچیدگی، خوبصورتی، مستقبل، تہذیب، معاشرت، ثقافت، جمہوریت، سائنس، ٹیکنالوجی
\par\sh پاکستان کی تاریخ اور ثقافت
\par\ur گفتگو، خوشخبری، دستخط، شکرگزاری
\par\sd سنڌي ٻولي تمام قديم آهي
\par\gr Mixed RTL and LTR: اردو 12345 English پاکستان!
\bye
""" % (awami, awami, awami, awami), None, False))

    out.append(('scheherazade-arabic-real', r"""
\font\gr="[%s]/GR" at 14pt
\font\ur="[%s]/GR:language=ur" at 14pt
\font\sd="[%s]/GR:language=sd" at 14pt
\gr السَّلَامُ عَلَيْكُمْ وَرَحْمَةُ اللَّهِ وَبَرَكَاتُهُ
\par\gr بِسْمِ اللَّهِ الرَّحْمَنِ الرَّحِيمِ، الْحَمْدُ لِلَّهِ رَبِّ الْعَالَمِينَ
\par\gr ١٢٣٤٥٦٧٨٩٠ لا لأ لإ لآ صلى الله عليه وسلم
\par\ur یہ اردو عبارت ہے: ۱۲۳۴۵۶۷۸۹۰
\par\sd سنڌي زبان: ۱۲۳۴۵
\bye
""" % (scheh, scheh, scheh), None, False))

    out.append(('annapurna-devanagari-real', r"""
\font\gr="[%s]/GR" at 12pt
\font\ne="[%s]/GR:language=ne" at 12pt
\gr नमस्ते! हिन्दी और नेपाली देवनागरी लिपि में लिखी जाती हैं।
\par\gr क्ष त्र ज्ञ श्र द्य द्व द्ध प्र क्र त्र्य र्का र्की र्कु र्कू र्के र्को
\par\ne नेपालको राजधानी काठमाडौँ हो। संस्कृति र परम्परा।
\bye
""" % (anna, anna), None, False))

    urdu_base = list('ابپتٹثجچحخدڈذرڑزژسشصضطظعغفقکگلمنںوہھءیئے')
    urdu_marks = ['\u064E', '\u064F', '\u0650', '\u0651', '\u0652', '\u0670', '\u0654', '\u0657']
    w_awami = gen_words(rng, urdu_base, urdu_marks, 100, 2, 10)
    w_awami_plain = gen_words(rng, urdu_base, [], 80, 3, 12)
    awami_hboxes = '\n'.join(r'\hbox{\fa %s}' % ' '.join(w_awami.split(' ')[i:i + 4]) for i in range(0, 32, 4))
    out.append(('generated-awami-collisions', r"""
\font\fa="[%s]/GR" at 13pt
\font\fb="[%s]/GR:language=ur" at 13pt
\font\fc="[%s]/GR:Short forms=All" at 13pt
\XeTeXuseglyphmetrics=1
\fa %s
\par\fb %s
\par\fc %s
\par\XeTeXinterwordspaceshaping=2
%s
\bye
""" % (awami, awami_b, awami, w_awami, w_awami_plain, w_awami[:400], awami_hboxes), None, False))

    my_cons = [chr(c) for c in range(0x1000, 0x1022)]
    my_marks = ['\u102B', '\u102C', '\u102D', '\u102E', '\u102F', '\u1030', '\u1031', '\u1032', '\u1036', '\u1037', '\u1038', '\u1039', '\u103A', '\u103B', '\u103C', '\u103D', '\u103E']
    w_my = gen_words(rng, my_cons, my_marks, 100, 2, 9)
    out.append(('generated-padauk-myanmar', r"""
\font\fa="[%s]/GR" at 11pt
\font\fb="[%s]/GR" at 11pt
\font\fc="[%s]/GR:+cv01:+cv02:+cv03:+cv04" at 11pt
\XeTeXuseglyphmetrics=1
\fa %s
\par\fb %s
\par\fc %s
\bye
""" % (padauk, deemawso, padauk, w_my, w_my[:400], w_my[:400]), None, False))

    ar_base = list('ابتثجحخدذرزسشصضطظعغفقكلمنهويأإآةىئؤءپچژگک')
    ar_marks = ['\u064B', '\u064C', '\u064D', '\u064E', '\u064F', '\u0650', '\u0651', '\u0652', '\u0653', '\u0670']
    w_ar = gen_words(rng, ar_base, ar_marks, 100, 2, 9)
    out.append(('generated-scheherazade-arabic', r"""
\font\fa="[%s]/GR" at 13pt
\font\fb="[%s]/GR:language=ur" at 13pt
\font\fc="[%s]/GR:language=sd" at 13pt
\font\fd="[%s]/GR:language=ku" at 13pt
\fa %s
\par\fb %s
\par\fc %s
\par\fd %s
\bye
""" % (scheh, scheh, scheh, scheh, w_ar, w_ar[:300], w_ar[:300], w_ar[:300]), None, False))

    dv_base = [chr(c) for c in range(0x0915, 0x093A)] + [chr(c) for c in range(0x0905, 0x0915)]
    dv_marks = ['\u093C', '\u093E', '\u093F', '\u0940', '\u0941', '\u0942', '\u0943', '\u0947', '\u0948', '\u094B', '\u094C', '\u094D', '\u0901', '\u0902', '\u0903']
    w_dv = gen_words(rng, dv_base, dv_marks, 100, 2, 9)
    out.append(('generated-annapurna-devanagari', r"""
\font\fa="[%s]/GR" at 11pt
\font\fb="[%s]/GR:language=ne" at 11pt
\fa %s
\par\fb %s
\bye
""" % (anna, anna, w_dv, w_dv[:400]), None, False))

    lat_base = list('abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZɑɛɔəɪʊŋɲʃʒθðʔʕ0123456789')
    lat_marks = ['\u0300', '\u0301', '\u0302', '\u0303', '\u0304', '\u0308', '\u030C', '\u0323', '\u0327', '\u0328', '\u0361']
    w_lat = gen_words(rng, lat_base, lat_marks, 100, 2, 9)
    out.append(('generated-charis-transforms', r"""
\font\fa="[%s]/GR" at 11pt
\font\fb="[%s]/GR:extend=1.2:slant=0.15:letterspace=4:color=112233" at 11pt
\font\fc="[%s]/GR:embolden=2:Small Caps=True" at 11pt
\font\fd="[%s]/GR:vertical" at 11pt
\font\fe="[%s]/GR:shaper=ot" at 11pt
\font\ff="[%s]:shaper=ot:shaper=graphite2" at 11pt
\font\fg="[%s]:shaper=graphite2:shaper=ot" at 11pt
\XeTeXgenerateactualtext=1
\message{SHAPERS=\the\XeTeXfonttype\fe,\the\XeTeXfonttype\ff,\the\XeTeXfonttype\fg}
\fa %s
\par\fb %s
\par\fc %s
\par\fd vertical test
\bye
""" % (charis, charis, charis, charis, charis, charis, charis, w_lat, w_lat[:400], w_lat[:400]), None, False))

    for tbl, mode in [('Silf', 'zero_len'), ('Silf', 'short'), ('Silf', 'bad_ver'), ('Silf', 'bad_lz4'), ('Silf', 'bad_scheme'),
                      ('Glat', 'short'), ('Glat', 'bad_lz4'), ('Gloc', 'short'), ('Feat', 'short'), ('Sill', 'short')]:
        src = awami if 'lz4' in mode or 'scheme' in mode else charis
        out.append(('malformed-%s-%s' % (tbl, mode), r"""
\font\bad="[bad.ttf]/GR" at 10pt
\message{RES=\the\XeTeXfonttype\bad,\the\XeTeXcountfeatures\bad}
\bad Hello World
\bye
""", {'bad.ttf': mutate_table(src, tbl, mode)}, False))

    out.append(('pdf-all-scripts', r"""
\font\ch="[%s]/GR:Small Caps=True" at 11pt
\font\pa="[%s]/GR" at 11pt
\font\aw="[%s]/GR" at 14pt
\font\sc="[%s]/GR" at 14pt
\font\an="[%s]/GR" at 12pt
\ch Graphite PDF test: fi fl a\char"0301\char"0323
\par\pa မြန်မာဘာသာစကား
\par\aw پاکستان ایک خوبصورت ملک ہے
\par\sc السَّلَامُ عَلَيْكُمْ وَرَحْمَةُ اللَّهِ
\par\an नमस्ते! देवनागरी लिपि।
\bye
""" % (charis, padauk, awami, scheh, anna), None, True))

    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('-k', default='')
    ap.add_argument('-v', action='store_true')
    ap.add_argument('--bin', default='new', help='the directory in texlive-release/bin to test')
    o = ap.parse_args()

    fonts_dir = os.environ.get('GRAPHITE_FONTS', '')
    if not fonts_dir:
        print('SKIPPED xetex_graphite: GRAPHITE_FONTS is not set')
        return 0
    if not os.path.isdir(fonts_dir):
        print('SKIPPED xetex_graphite: GRAPHITE_FONTS directory does not exist: %s' % fonts_dir)
        return 0

    bins = [RELEASE, os.path.join(BIN, o.bin)]
    for d in bins:
        make_formats(d)
    todo = [c for c in cases(fonts_dir) if o.k in c[0]]
    bad = 0
    for name, tex, extra, pdf in todo:
        a = run_one(bins[0], tex, extra, pdf)
        b = run_one(bins[1], tex, extra, pdf)
        wrong = [k for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]
        if not wrong:
            continue
        bad += 1
        print('DIFFERS %s: %s' % (name, ', '.join(wrong)))
        for k in wrong:
            x, y = a.get(k, b'(no file)'), b.get(k, b'(no file)')
            if k.endswith(('.xdv', '.pdf')):
                at = next((i for i, (p, q) in enumerate(zip(x, y)) if p != q), min(len(x), len(y)))
                print('    %s: %d and %d bytes, first difference at %d: %s | %s' % (k, len(x), len(y), at, x[max(0, at - 4):at + 24].hex(), y[max(0, at - 4):at + 24].hex()))
            else:
                xl, yl = (r.decode('utf-8', 'backslashreplace').split('\n') for r in (x, y))
                lines = list(difflib.unified_diff(xl, yl, 'release ' + k, 'blood ' + k, n=1, lineterm=''))
                print('\n'.join('    ' + s[:200] for s in (lines if o.v else lines[:12])))
    print('%d cases, %d differ' % (len(todo), bad))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
