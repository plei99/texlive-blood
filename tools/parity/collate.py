#!/usr/bin/env python3
"""Parity tests for lib/collate (and lib/recode) against Perl's Unicode::Collate 1.31 / Biber.

usage: tools/parity/collate.py [--bin DIR] [--quick]
"""
import glob, os, random, re, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
COLLATE_SRC = os.path.join(ROOT, 'vendor/biber-runtime/Unicode/Collate')
PERL_LIB = os.path.join(ROOT, 'build/instant/collate/perl/lib/perl5')


def ensure_perl_lib():
    if os.path.exists(os.path.join(PERL_LIB, 'darwin-thread-multi-2level/Unicode/Collate.pm')):
        return
    sys.exit(f'Perl Unicode::Collate 1.31 not installed in {PERL_LIB}')


PERL_DRIVER = r'''
use strict;
use warnings;
use utf8;
use Encode qw(decode);
use Unicode::Collate;
use Unicode::Collate::Locale;
use Unicode::Collate::CJK::Big5;
use Unicode::Collate::CJK::GB2312;
use Unicode::Collate::CJK::JISX0208;
use Unicode::Collate::CJK::Korean;
use Unicode::Collate::CJK::Pinyin;
use Unicode::Collate::CJK::Stroke;
use Unicode::Collate::CJK::Zhuyin;

binmode(STDOUT, ':raw');

my %CJK = (
    big5   => \&Unicode::Collate::CJK::Big5::weightBig5,
    gb2312 => \&Unicode::Collate::CJK::GB2312::weightGB2312,
    jis    => \&Unicode::Collate::CJK::JISX0208::weightJISX0208,
    korean => \&Unicode::Collate::CJK::Korean::weightKorean,
    pinyin => \&Unicode::Collate::CJK::Pinyin::weightPinyin,
    stroke => \&Unicode::Collate::CJK::Stroke::weightStroke,
    zhuyin => \&Unicode::Collate::CJK::Zhuyin::weightZhuyin,
    ignore => sub { () },
    none   => 0,
    disabled => undef,
);

my %NORM = (
    nfd  => 'NFD',
    nfc  => 'NFC',
    nfkd => 'NFKD',
    nfkc => 'NFKC',
    pre  => 'prenormalized',
    none => undef,
);

sub dec_hex {
    my ($h) = @_;
    return '' if !defined($h) || $h eq '' || $h eq '-';
    return decode('utf8', pack('H*', $h));
}

sub parse_opts {
    my @toks = @_;
    my %new_opts;
    my %chg_opts;
    my $biber = 0;
    my $has_table = 0;
    for my $tok (@toks) {
        my ($k, $v) = split /=/, $tok, 2;
        if ($k eq 'biber') { $biber = ($v eq '1'); }
        elsif ($k eq 'level') { $chg_opts{level} = int($v); }
        elsif ($k eq 'var') { $chg_opts{variable} = $v; }
        elsif ($k eq 'upper') { $chg_opts{upper_before_lower} = ($v eq '1' ? 1 : 0); }
        elsif ($k eq 'kata') { $chg_opts{katakana_before_hiragana} = ($v eq '1' ? 1 : 0); }
        elsif ($k eq 'igl2') { $chg_opts{ignore_level2} = ($v eq '1' ? 1 : 0); }
        elsif ($k eq 'back') {
            my $mask = int($v);
            my @lv = grep { $mask & (1 << $_) } 1..4;
            $chg_opts{backwards} = \@lv;
        }
        elsif ($k eq 'norm') { $chg_opts{normalization} = $NORM{$v}; }
        elsif ($k eq 'uca') { $chg_opts{UCA_Version} = int($v); }
        elsif ($k eq 'ident') { $chg_opts{identical} = ($v eq '1' ? 1 : 0); }
        elsif ($k eq 'hffff') { $chg_opts{highestFFFF} = ($v eq '1' ? 1 : 0); }
        elsif ($k eq 'mfffe') { $chg_opts{minimalFFFE} = ($v eq '1' ? 1 : 0); }
        elsif ($k eq 'hterm') { $chg_opts{hangul_terminator} = hex($v); }
        elsif ($k eq 'long') { $chg_opts{long_contraction} = ($v eq '1' ? 1 : 0); }
        elsif ($k eq 'cjk') { $chg_opts{overrideCJK} = $CJK{$v} if $v ne 'default'; }
        elsif ($k eq 'hangul') {
            $chg_opts{overrideHangul} = ($v eq 'derived' ? undef : $v eq 'ignore' ? sub { () } : 0);
        }
        elsif ($k eq 'entry') { $new_opts{entry} = dec_hex($v); }
        elsif ($k eq 'table') {
            $has_table = 1;
            $new_opts{table} = ($v eq 'empty' ? undef : $v);
        }
        elsif ($k eq 'suppress') {
            $new_opts{suppress} = [ map { hex($_) } grep { length } split /,/, $v ];
        }
        elsif ($k eq 'rearrange') {
            $chg_opts{rearrange} = [ map { hex($_) } grep { length } split /,/, $v ];
        }
    }
    return (\%new_opts, \%chg_opts, $biber, $has_table);
}

my $cmd_file = $ARGV[0];
open my $fh, '<', $cmd_file or die "open $cmd_file: $!";
my $c = Unicode::Collate::Locale->new(locale => '');

while (my $line = <$fh>) {
    chomp $line;
    next if $line eq '';
    my $op = substr($line, 0, 1);
    if ($op eq 'C') {
        my @parts = split / /, $line;
        my $loc = (@parts > 1 && $parts[1] ne '-') ? $parts[1] : '';
        my ($new_opts, $chg_opts, $biber, $has_table) = parse_opts(@parts[2..$#parts]);
        if ($biber && $loc) {
            my ($lang) = lc($loc) =~ m/\A([a-z]+)/;
            if (($lang // '') eq 'fy') {
                my $root = Unicode::Collate::Locale->new(locale => $loc);
                if ($root->getlocale eq 'default') {
                    my ($i) = $root->viewSortKey('i') =~ m/\[([0-9A-F]+)/;
                    my $bt = sprintf("0079 ; [.%s.0021.0002]\n0059 ; [.%s.0021.0008]\n", $i, $i);
                    $new_opts->{entry} = $bt . ($new_opts->{entry} // '');
                }
            }
        }
        if ($has_table) {
            if (defined $new_opts->{table} && $new_opts->{table} ne 'keys.txt') {
                # Custom table text is hex-encoded in our protocol; write to temp file in @INC?
                # Instead handle via empty table + entry for inline tables, or pass path.
                my $txt = dec_hex($new_opts->{table});
                my $tmp = $ENV{COLLATE_CUSTOM_TBL_DIR};
                open my $tf, '>:raw', "$tmp/Unicode/Collate/custom.txt" or die $!;
                print $tf $txt;
                close $tf;
                $new_opts->{table} = 'custom.txt';
            }
            $c = Unicode::Collate->new(%$new_opts);
            $c->change(%$chg_opts) if %$chg_opts;
        } else {
            # Pass uca/long/etc that affect defaults in new() if not reserved by locale
            my %init = %$new_opts;
            for my $k (qw(UCA_Version long_contraction)) {
                $init{$k} = delete $chg_opts->{$k} if exists $chg_opts->{$k};
            }
            $c = Unicode::Collate::Locale->new(locale => $loc, %init);
            $c->change(%$chg_opts) if %$chg_opts;
        }
    } elsif ($op eq 'M') {
        my @parts = split / /, $line;
        my (undef, $chg_opts) = parse_opts(@parts[1..$#parts]);
        $c->change(%$chg_opts);
    } elsif ($op eq 'L') {
        print $c->getlocale, "\n";
    } elsif ($op eq 'K') {
        my $s = dec_hex(length($line) > 2 ? substr($line, 2) : '');
        print unpack('H*', $c->getSortKey($s)), "\n";
    } elsif ($op eq 'V') {
        my $s = dec_hex(length($line) > 2 ? substr($line, 2) : '');
        print $c->viewSortKey($s), "\n";
    } elsif ($op eq 'B') {
        my $s = dec_hex(length($line) > 2 ? substr($line, 2) : '');
        my $k = $c->getSortKey($s);
        print unpack('H*', $k), ' ', $c->visualizeSortKey($k), "\n";
    } elsif ($op eq 'P') {
        my @parts = split / /, $line;
        my $a = dec_hex($parts[1]);
        my $b = dec_hex($parts[2]);
        print $c->cmp($a, $b), "\n";
    }
}
'''


def hex_utf8(s: str) -> str:
    b = s.encode('utf-8')
    return b.hex() if b else '-'


def parse_allkeys():
    singles = []
    multis = []
    with open(os.path.join(COLLATE_SRC, 'allkeys.txt'), encoding='utf-8') as f:
        for line in f:
            line = re.sub(r'[#%].*', '', line).strip()
            if not line or line.startswith('@') or ';' not in line:
                continue
            lhs = line.split(';', 1)[0]
            cps = [int(x, 16) for x in re.findall(r'[0-9A-Fa-f]+', lhs)]
            if len(cps) == 1:
                singles.append(cps[0])
            elif len(cps) > 1:
                multis.append(cps)
    return singles, multis


def parse_locale_exemplars(pl_path):
    txt = open(pl_path, encoding='utf-8').read()
    m = re.search(r"entry\s*=>\s*<<'ENTRY'[^\n]*\n(.*?)\nENTRY", txt, re.S)
    items = []
    if not m:
        return items
    for line in m.group(1).splitlines():
        line = re.sub(r'[#%].*', '', line).strip()
        if not line or ';' not in line:
            continue
        lhs = line.split(';', 1)[0]
        cps = [int(x, 16) for x in re.findall(r'[0-9A-Fa-f]+', lhs)]
        if cps:
            items.append(''.join(chr(c) for c in cps))
    return items


def parse_cjk_samples(pm_name, limit=400):
    txt = open(os.path.join(COLLATE_SRC, 'CJK', pm_name), encoding='utf-8').read()
    data = txt.split('__DATA__\n', 1)[1].split('__END__', 1)[0]
    cps = []
    for line in data.splitlines():
        toks = line.split()
        if not toks:
            continue
        if pm_name == 'Korean.pm' and len(toks) == 1 and ':' in toks[0]:
            continue
        for t in toks:
            if '-' in t:
                continue
            cps.append(int(t, 16))
    # Always include first 50, last 50, all non-BMP, and strided samples
    chosen = set(cps[:50]) | set(cps[-50:]) | {c for c in cps if c > 0xFFFF}
    step = max(1, len(cps) // limit)
    for i in range(0, len(cps), step):
        chosen.add(cps[i])
    return sorted(chosen)


def build_test_commands(quick=False):
    cmds = []
    labels = []

    def add(cmd, label=None):
        cmds.append(cmd)
        if label is not None:
            labels.append(label)

    # 1. Locale resolution tests
    test_locales = [
        '', 'default', 'en', 'en_US', 'en-US', 'en.US', 'de', 'de_DE', 'de-phone', 'de__phonebook',
        'de_AT_phonebook', 'de-AT-phonebk', 'de-at-phone', 'de_Latn_AT_phonebook', 'de_Latn__phonebook',
        'es', 'es_ES', 'es-trad', 'es_ES_traditional', 'es__traditional',
        'fi', 'fi-phone', 'fi_FI_phonebook', 'fr', 'fr_FR', 'fr_CA', 'fr-ca', 'fr_Latn_CA',
        'si', 'si-dict', 'si_LK_dictionary', 'sv', 'sv-reform', 'sv_SE_reformed',
        'bs', 'bs_BA', 'bs_Cyrl', 'bs-cyrl-BA', 'bs_Latn', 'sr', 'sr_Cyrl', 'sr_Latn', 'sr-latn-RS',
        'ug', 'ug_Cyrl', 'ug-cyrl-CN', 'ug_Arab',
        'zh', 'zh_CN', 'zh-big5', 'zh_TW_big5han', 'zh-gb2312', 'zh_CN_gb2312han',
        'zh__pinyin', 'zh_Hans_CN_pinyin', 'zh__stroke', 'zh__zhuyin',
        'da', 'da_DK', 'nb', 'nb_NO', 'nn', 'nn_NO', 'cu', 'mk', 'mt', 'th', 'ja', 'ko',
        'fy', 'fy_NL', 'xx_Yyyy_ZZ_foo', '___', 'en_', 'DE__PHONEBK',
    ]
    for loc in test_locales:
        add(f'C {loc if loc else "-"}')
        add('L', f'locale_resolve({loc!r})')

    # 2. ALL DUCET entries (singles + contractions) in default locale!
    singles, multis = parse_allkeys()
    add('C -')
    ducet_singles = singles[::5] if quick else singles
    for cp in ducet_singles:
        s = chr(cp)
        add(f'B {hex_utf8(s)}', f'ducet_single(U+{cp:04X})')
    for cps in multis:
        s = ''.join(chr(c) for c in cps)
        add(f'B {hex_utf8(s)}', f'ducet_contr({"+".join(f"U+{c:04X}" for c in cps)})')

    # 3. Derived / implicit weights (CJK Unified, Compat, Ext A..G, Tangut, Nushu, Khitan, unassigned, nonchars)
    derived_cps = [
        0x3400, 0x3401, 0x4DB5, 0x4DB6, 0x4DBF, 0x4DC0,
        0x4E00, 0x4E01, 0x9FA5, 0x9FBB, 0x9FC3, 0x9FCB, 0x9FCC, 0x9FD5, 0x9FEA, 0x9FEF, 0x9FFC, 0x9FFD, 0x9FFF,
        0xFA0E, 0xFA0F, 0xFA10, 0xFA11, 0xFA13, 0xFA14, 0xFA1F, 0xFA21, 0xFA23, 0xFA24, 0xFA27, 0xFA28, 0xFA29,
        0xFDD0, 0xFDEF, 0xFFFE, 0xFFFF,
        0x17000, 0x187EC, 0x187F1, 0x187F7, 0x18800, 0x18AF2, 0x18AFF, 0x18B00, 0x18CD5, 0x18D00, 0x18D08,
        0x1B170, 0x1B2FB,
        0x20000, 0x2A6D6, 0x2A6DD, 0x2A700, 0x2B734, 0x2B740, 0x2B81D, 0x2B820, 0x2CEA1, 0x2CEB0, 0x2EBE0,
        0x30000, 0x3134A, 0x3134B, 0xE000, 0xF8FF, 0x10FFFE, 0x10FFFF,
    ]
    for uca in (43, 40, 38, 36, 34, 32, 26, 24, 22, 20, 18, 14, 11, 9, 8):
        add(f'C - uca={uca} norm=none')
        for cp in derived_cps:
            add(f'B {hex_utf8(chr(cp))}', f'derived(uca={uca}, U+{cp:04X})')

    # 4. Hangul syllables, jamo, hangul_terminator, overrideHangul, jamo contractions
    hangul_samples = [
        '\uAC00', '\uAC01', '\uAC1C', '\uD7A3', '\u1100\u1161', '\u1100\u1161\u11A8',
        'A\uAC00\uAC01B', '\u1100\u11A8\u1161', '\u1161\u1100\u11A8', '\uAC00\u1100\u1161',
        '\uA960\uD7B0\uD7CB',
    ]
    for opt in (
        'norm=nfd', 'norm=nfc', 'norm=none',
        'norm=none hangul=derived', 'norm=none hangul=ignore',
        'norm=nfd hterm=4100', 'norm=none hterm=4100', 'norm=nfd hterm=4100 uca=18',
    ):
        add(f'C - {opt}')
        for s in hangul_samples:
            add(f'B {hex_utf8(s)}', f'hangul({opt}, {s!r})')
    # Hangul jamo contractions under norm=none (tests _decompHangul contraction paths!)
    hangul_entry = '1100 1161 ; [.4175.0025.0002]\n1100 1161 11A8 ; [.4175.0026.0002]\n1162 11A8 ; [.41F4.0025.0002]\n'
    add(f'C - norm=none entry={hex_utf8(hangul_entry)}')
    for s in ('\uAC00', '\uAC01', '\uAC02', '\uAC1D', '\uAC1E', '\uAC1C'):
        add(f'B {hex_utf8(s)}', f'hangul_contr({s!r})')

    # 5. ALL 87 locales + aliases (bs, bs_Cyrl, sr_Latn) + Biber fy
    all_loc_keys = [
        'af', 'ar', 'as', 'az', 'be', 'bn', 'bs', 'bs_Cyrl', 'ca', 'cs', 'cu', 'cy',
        'da', 'de_AT_phonebook', 'de__phonebook', 'dsb', 'ee', 'eo', 'es', 'es__traditional',
        'et', 'fa', 'fi', 'fi__phonebook', 'fil', 'fo', 'fr_CA', 'gu', 'ha', 'haw', 'he',
        'hi', 'hr', 'hu', 'hy', 'ig', 'is', 'ja', 'kk', 'kl', 'kn', 'ko', 'kok',
        'lkt', 'ln', 'lt', 'lv', 'mk', 'ml', 'mr', 'mt', 'nb', 'nn', 'nso', 'om',
        'or', 'pa', 'pl', 'ro', 'sa', 'se', 'si', 'si__dictionary', 'sk', 'sl', 'sq',
        'sr', 'sr_Latn', 'sv', 'sv__reformed', 'ta', 'te', 'th', 'tn', 'to', 'tr',
        'ug_Cyrl', 'uk', 'ur', 'vi', 'vo', 'wae', 'wo', 'yo', 'zh',
        'zh__big5han', 'zh__gb2312han', 'zh__pinyin', 'zh__stroke', 'zh__zhuyin',
    ]
    loc_to_file = {
        'bs': 'hr', 'bs_Cyrl': 'sr', 'sr_Latn': 'hr',
        'de__phonebook': 'de_phone', 'de_AT_phonebook': 'de_at_ph',
        'es__traditional': 'es_trad', 'fr_CA': 'fr_ca', 'fi__phonebook': 'fi_phone',
        'si__dictionary': 'si_dict', 'sv__reformed': 'sv_refo', 'ug_Cyrl': 'ug_cyrl',
        'zh__big5han': 'zh_big5', 'zh__gb2312han': 'zh_gb', 'zh__pinyin': 'zh_pin',
        'zh__stroke': 'zh_strk', 'zh__zhuyin': 'zh_zhu',
    }
    common_mix = ['', 'a', 'A', 'ab', 'a-b', 'Äpfel', 'ch', 'll', 'é', 'e\u0301', 'cote', 'côte', 'coté', 'côté', 'Й', 'И\u0306', 'a\u0308', 'y', 'Y', 'i', 'I']
    for lk in all_loc_keys:
        add(f'C {lk}')
        add('L', f'loc_name({lk})')
        pl = os.path.join(COLLATE_SRC, 'Locale', loc_to_file.get(lk, lk) + '.pl')
        ex = parse_locale_exemplars(pl)
        if quick and len(ex) > 40:
            ex = ex[:20] + ex[-20:]
        for s in ex + common_mix:
            add(f'B {hex_utf8(s)}', f'locale({lk}, {s!r})')

    # Biber `fy` tailoring
    add('C fy biber=1')
    for s in ('i', 'I', 'y', 'Y', 'in', 'yn', 'Dykstra', 'Doele', 'z'):
        add(f'B {hex_utf8(s)}', f'biber_fy({s!r})')

    # 6. CJK overrides thoroughly
    cjk_specs = [
        ('ja', 'JISX0208.pm'),
        ('ko', 'Korean.pm'),
        ('zh__big5han', 'Big5.pm'),
        ('zh__gb2312han', 'GB2312.pm'),
        ('zh__pinyin', 'Pinyin.pm'),
        ('zh__stroke', 'Stroke.pm'),
        ('zh__zhuyin', 'Zhuyin.pm'),
    ]
    for loc, pm in cjk_specs:
        add(f'C {loc}')
        samples = parse_cjk_samples(pm, limit=80 if quick else 500)
        for cp in samples:
            add(f'B {hex_utf8(chr(cp))}', f'cjk({loc}, U+{cp:04X})')
        # Also test non-mapped CJK ideograph fallback
        for cp in (0x4E00, 0x9FFC, 0x3400, 0x20000, 0x30000):
            add(f'B {hex_utf8(chr(cp))}', f'cjk_fallback({loc}, U+{cp:04X})')
    # Explicit overrideCJK modes
    for mode in ('none', 'disabled', 'ignore'):
        add(f'C ja cjk={mode}')
        for cp in (0x4E9C, 0x4E00, 0x30A2, 0x65E5):
            add(f'B {hex_utf8(chr(cp))}', f'cjk_override({mode}, U+{cp:04X})')

    # 7. Contractions across combining marks & long_contraction
    discontig_cases = [
        # Tibetan long contraction (0FB2 0F71 0F80) with intervening mark U+0344 / U+0334
        '\u0FB2\u0F71\u0F80',
        '\u0FB2\u0334\u0F71\u0F80',
        '\u0FB2\u0301\u0F71\u0F80',
        # Latin A + combining marks in different orders (ring=230, cedilla=202, grave=230, dotbelow=220)
        'a\u0327\u030A',
        'a\u030A\u0327',
        'a\u0323\u0308',
        'a\u0301\u0308',
        'a\u0308\u0301',
        'A\u0327\u0308',
        'c\u0323h',
        'L\u0327\u00B7',
        'l\u0301\u00B7',
        # Cyrillic short i with intervening mark
        '\u0418\u0323\u0306',
        '\u0438\u0323\u0306',
        '\u0418\u0301\u0306',
    ]
    for loc in ('-', 'da', 'de__phonebook', 'sv', 'cu', 'sr'):
        for opt in ('norm=nfd long=0', 'norm=nfd long=1', 'norm=pre long=0', 'norm=pre long=1', 'norm=none long=0'):
            add(f'C {loc} {opt}')
            for s in discontig_cases:
                add(f'B {hex_utf8(s)}', f'discontig({loc}, {opt}, {s!r})')

    # 8. All options & combinations + change()
    opt_strings = [
        '', ' ', '-', '---', 'a', 'A', 'ab', 'a-b', 'a b', 'a\u0301', 'a-\u0301',
        '-\u0301', '-\u0301a', 'a\u200Bb', '\u200B', '\u3042', '\u30A2', '\u3041', '\u30A1',
        'cote', 'c\u00F4te', 'cot\u00E9', 'c\u00F4t\u00E9',
        'abc\uFFFF', 'abc\uFFFEdef', 'ab\uFFFEa', 'Ab\uFFFEa',
        '\u3300', '\u3371', '\u0E40\u0E01', '\u0EC0\u0E81',
        'Hello, World! 123', 'Mu\u1E25ammad ibn M\u016Bs\u0101 al-Khw\u0101rizm\u012B',
    ]
    opt_configs = [
        '- level=1', '- level=2', '- level=3', '- level=4',
        '- var=shifted', '- var=non-ignorable', '- var=blanked', '- var=shift-trimmed',
        '- upper=1', '- upper=0', 'da upper=0', 'da upper=1',
        '- kata=1', '- kata=0', 'ja kata=1',
        '- igl2=1 var=shifted', '- igl2=1 var=non-ignorable', '- igl2=1 var=blanked',
        '- back=4', '- back=2', '- back=6', '- back=30', 'fr_CA back=0', 'cu back=0 upper=0',
        '- norm=nfd', '- norm=nfc', '- norm=nfkd', '- norm=nfkc', '- norm=pre', '- norm=none',
        '- ident=1', '- ident=1 level=1', '- ident=1 level=2', '- ident=1 norm=none',
        '- hffff=1 mfffe=1 var=shifted', '- hffff=1 mfffe=1 var=non-ignorable',
        '- rearrange=0E40,0EC0', '- uca=11', '- uca=9', '- uca=8',
        '- table=empty',
        '- suppress=004C,006C',
    ]
    for cfg in opt_configs:
        add(f'C {cfg}')
        for s in opt_strings:
            add(f'B {hex_utf8(s)}', f'opts({cfg}, {s!r})')

    # Custom table (keys.txt from vendor/biber-runtime)
    keys_txt = open(os.path.join(COLLATE_SRC, 'keys.txt'), encoding='utf-8').read()
    add(f'C - table={hex_utf8(keys_txt)}')
    for s in ('', 'a', 'A', 'ab', 'Ä', 'ch', '123', 'a-b', '\u0E40\u0E01'):
        add(f'B {hex_utf8(s)}', f'custom_table(keys.txt, {s!r})')

    # Test M (change()) on existing collator, as Biber does per sort field
    add('C de__phonebook var=non-ignorable norm=pre')
    for m_cmd in ('M level=2 upper=1', 'M level=4 upper=0', 'M level=4 upper=1', 'M level=1 var=shifted'):
        add(m_cmd)
        for s in ('Äpfel', 'Apfel', 'ae', 'AE', 'a-b', 'ab', 'Öl', 'Oel'):
            add(f'B {hex_utf8(s)}', f'change({m_cmd}, {s!r})')

    # 9. Random multi-script strings across several locales & options
    rng = random.Random(20261226)
    pool = (
        list('abcdeghijklmnoqrstuvwxyzABCDEGHLMNOSTUVWXYZ0123456789 -.,;:\'\"') +
        ['\u00E0', '\u00E1', '\u00E4', '\u00E5', '\u00E6', '\u00E7', '\u00E9', '\u00F1', '\u00F6', '\u00F8', '\u00FC', '\u00DF',
         '\u010D', '\u0111', '\u0142', '\u015B', '\u017E', '\u0300', '\u0301', '\u0302', '\u0308', '\u030A', '\u0323', '\u0327',
         '\u03B1', '\u03C3', '\u0418', '\u0438', '\u0439', '\u0451', '\u05D0', '\u0627', '\u0E01', '\u0E40', '\u0E4D', '\u0E32',
         '\u200B', '\u200C', '\u3042', '\u30A2', '\u4E00', '\u4E9C', '\u5B89', '\uAC00', '\uAC01', '\u1100', '\u1161', '\u11A8',
         '\U0001F600', '\U00020000']
    )
    rand_count = 150 if quick else 1000
    for cfg in ('-', 'da', 'de__phonebook', 'es__traditional', 'fr_CA', 'cu', 'th', 'ja', 'ko', 'zh__pinyin', '- var=non-ignorable norm=pre upper=1'):
        add(f'C {cfg}')
        for idx in range(rand_count):
            n = rng.randint(0, 14)
            s = ''.join(rng.choice(pool) for _ in range(n))
            add(f'B {hex_utf8(s)}', f'rand({cfg}, #{idx})')

    return cmds, labels


def run_bench(bin_path):
    samples = [
        ('ASCII 30 chars (default)', 'C -', 'Knuth, Donald E. Art of Comp.'),
        ('ASCII 30 chars (biber opts)', 'C - var=non-ignorable norm=pre', 'Knuth, Donald E. Art of Comp.'),
        ('ASCII 100 chars (biber opts)', 'C - var=non-ignorable norm=pre', 'The TeXbook and Concrete Mathematics: A Foundation for Computer Science by Graham Knuth Patashnik!!'),
        ('Latin+accents NFD (biber opts)', 'C de__phonebook var=non-ignorable norm=pre', 'Mu\u1E25ammad ibn M\u016Bs\u0101 al-Khw\u0101rizm\u012B'),
        ('Latin+accents NFD (default)', 'C -', 'Mu\u1E25ammad ibn M\u016Bs\u0101 al-Khw\u0101rizm\u012B'),
    ]
    rounds = 50000
    with tempfile.TemporaryDirectory(dir=os.path.join(ROOT, 'build/instant/collate')) as tmp:
        cmd_file = os.path.join(tmp, 'bench.txt')
        with open(cmd_file, 'w') as f:
            for _, cfg, s in samples:
                f.write(cfg + '\n')
                f.write(f'T {rounds} {hex_utf8(s)}\n')
        p = subprocess.run([bin_path, cmd_file], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True)
        times = [int(x) for x in p.stdout.strip().splitlines()]
    print('\n--- Performance benchmarks ---')
    for (name, _, s), ns in zip(samples, times):
        per_call = ns / rounds
        per_char = per_call / max(1, len(s))
        print(f'  {name:35s}: {per_call:7.1f} ns/key  ({per_char:6.1f} ns/char)')


def main():
    ensure_perl_lib()
    where = 'collate'
    quick = '--quick' in sys.argv
    if '--bin' in sys.argv:
        where = sys.argv[sys.argv.index('--bin') + 1]
    bin_path = os.path.join(ROOT, 'texlive-release/bin', where, 'collate_test')
    if not os.path.exists(bin_path):
        sys.exit(f'Binary not found: {bin_path} (run tools/make.py --quick --bin {where} collate_test)')

    t0 = time.time()
    cmds, labels = build_test_commands(quick=quick)
    print(f'Generated {len(labels)} collation checks ({len(cmds)} commands) in {time.time() - t0:.2f}s')

    scratch = os.path.join(ROOT, 'build/instant/collate')
    os.makedirs(scratch, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=scratch) as tmp:
        cmd_file = os.path.join(tmp, 'cmds.txt')
        with open(cmd_file, 'w') as f:
            f.write('\n'.join(cmds) + '\n')
        driver_pl = os.path.join(tmp, 'driver.pl')
        with open(driver_pl, 'w') as f:
            f.write(PERL_DRIVER)
        custom_inc = os.path.join(tmp, 'inc')
        os.makedirs(os.path.join(custom_inc, 'Unicode/Collate'), exist_ok=True)

        t_b = time.time()
        pb = subprocess.run([bin_path, cmd_file], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        tb = time.time() - t_b
        if pb.returncode != 0:
            sys.exit(f'collate_test failed ({pb.returncode}):\n{pb.stderr}')
        blood_out = pb.stdout.splitlines()

        t_p = time.time()
        env = dict(os.environ, COLLATE_CUSTOM_TBL_DIR=custom_inc)
        pp = subprocess.run(
            ['perl', '-I', PERL_LIB, '-I', custom_inc, driver_pl, cmd_file],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env,
        )
        tp = time.time() - t_p
        if pp.returncode != 0:
            sys.exit(f'perl oracle failed ({pp.returncode}):\n{pp.stderr}')
        perl_out = pp.stdout.splitlines()

    if len(blood_out) != len(perl_out) or len(blood_out) != len(labels):
        sys.exit(f'line count mismatch: blood={len(blood_out)}, perl={len(perl_out)}, expected={len(labels)}')

    diffs = 0
    for i, (b, p, lbl) in enumerate(zip(blood_out, perl_out, labels)):
        if b != p:
            diffs += 1
            if diffs <= 25:
                print(f'DIFF #{diffs} [{lbl}]:\n  blood: {b}\n  perl:  {p}')
    print(f'Collate parity: {len(labels) - diffs}/{len(labels)} exact matches ({diffs} diffs) | blood={tb:.3f}s perl={tp:.3f}s ({tp/max(tb,1e-6):.1f}x faster)')
    run_bench(bin_path)
    return 1 if diffs else 0


if __name__ == '__main__':
    sys.exit(main())
