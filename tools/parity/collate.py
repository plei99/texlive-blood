#!/usr/bin/env python3
"""Parity tests for lib/collate (and lib/recode) against Perl's Unicode::Collate 1.31 / Biber.

usage: tools/parity/collate.py [--bin DIR] [--quick]
"""
import glob, os, random, re, subprocess, sys, tempfile, time, unicodedata
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
COLLATE_SRC = os.path.join(ROOT, 'vendor/biber-runtime/Unicode/Collate')
RECODE_XML = os.path.join(ROOT, 'vendor/biber/lib/Biber/LaTeX/recode_data.xml')
BIBER_LIB = os.path.join(ROOT, 'vendor/biber/lib')
PERL_LIB = os.path.join(ROOT, 'build/instant/collate/perl/lib/perl5')


def ensure_perl_lib():
    if os.path.exists(os.path.join(PERL_LIB, 'darwin-thread-multi-2level/Unicode/Collate.pm')):
        return
    sys.exit(f'Perl Unicode::Collate 1.31 not installed in {PERL_LIB}')


PERL_DRIVER = r'''
use strict;
use warnings;
use utf8;
use Encode qw(decode encode);
use List::Util qw(first);
BEGIN {
    $INC{"Biber/Config.pm"} = 1;
    $INC{"Log/Log4perl.pm"} = 1;
    $INC{"List/AllUtils.pm"} = 1;
    $INC{"File/Slurper.pm"} = 1;
    $INC{"IPC/Run3.pm"} = 1;
    $INC{"XML/LibXML/Simple.pm"} = 1;
    $INC{"autovivification.pm"} = 1;
    package autovivification; sub unimport {}
    package Biber::Config; sub getoption { undef }
    package Biber::Utils;
    sub slurp_switchr { my ($p) = @_; open my $fh, "<:raw", $p or die $!; local $/; my $d = <$fh>; return \$d; }
    sub biber_error { die @_ }
    package Log::Log4perl;
    sub import {}
    sub get_logger { bless {}, "Log::Log4perl" }
    sub is_trace { 0 } sub trace {} sub info {}
    package List::AllUtils;
    sub import { no strict "refs"; my $c = caller; *{"${c}::first"} = \&List::Util::first; }
    package IPC::Run3;
    sub import { no strict "refs"; my $c = caller; *{"${c}::run3"} = sub {}; }
    package XML::LibXML::Simple;
    use XML::LibXML;
}
use Biber::LaTeX::Recode ();
BEGIN {
    # Emulate `no autovivification` in Biber::LaTeX::Recode::init_sets when XS autovivification is absent.
    my $p = $INC{"Biber/LaTeX/Recode.pm"};
    open my $fh, "<:utf8", $p or die "open $p: $!";
    local $/; my $src = <$fh>; close $fh;
    $src =~ s/delete\(\$remap_d->\{\$type\}\{map\}\{NFD\(\$d->textContent\(\)\)\}\);/delete(\$remap_d->{\$type}{map}{NFD(\$d->textContent())}) if exists \$remap_d->{\$type};/g;
    $src =~ s/delete\(\$remap_e->\{\$type\}\{map\}\{NFD\(\$e->textContent\(\)\)\}\);/delete(\$remap_e->{\$type}{map}{NFD(\$e->textContent())}) if exists \$remap_e->{\$type};/g;
    no warnings 'redefine';
    eval $src; die $@ if $@;
}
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

my $cur_dset = '';
my $cur_eset = '';
sub ensure_recode_set {
    my ($ds, $es) = @_;
    if ($ds ne $cur_dset || $es ne $cur_eset) {
        $cur_dset = $ds;
        $cur_eset = $es;
        Biber::LaTeX::Recode->init_sets($ds, $es);
    }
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
    } elsif ($op eq 'D') {
        my @parts = split / /, $line;
        my ($set, $norm, $hex) = ($parts[1], $parts[2], $parts[3] // '');
        ensure_recode_set($set, $cur_eset || 'base');
        my $s = dec_hex($hex);
        my $res;
        if ($norm eq 'none') {
            $res = Biber::LaTeX::Recode::latex_decode($s, normalize => 0);
        } else {
            $res = Biber::LaTeX::Recode::latex_decode($s, normalize => 1, normalization => uc($norm));
        }
        print unpack('H*', encode('utf8', $res)), "\n";
    } elsif ($op eq 'E') {
        my @parts = split / /, $line;
        my ($set, $hex) = ($parts[1], $parts[2] // '');
        ensure_recode_set($cur_dset || 'base', $set);
        my $s = dec_hex($hex);
        my $res = Biber::LaTeX::Recode::latex_encode($s);
        print unpack('H*', encode('utf8', $res)), "\n";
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

    # Custom entries: comments, CRLF, 4-cp contractions, overriding to ignorable/variable/L4
    custom_entry = (
        "# comment\r\n"
        "0061 ; [.0000.0000.0000] % make 'a' completely ignorable\r\n"
        "0062 ; [*0205.0020.0002.1234] # make 'b' variable with L4\r\n"
        "0063 0301 0308 0327 ; [.2500.0020.0002] # 4-cp contraction\r\n"
    )
    for var_opt in ('shifted', 'non-ignorable', 'blanked', 'shift-trimmed'):
        for lc in ('0', '1'):
            add(f'C - var={var_opt} long={lc} entry={hex_utf8(custom_entry)}')
            for s in ('abc', 'a', 'b', 'b\u0301', 'c\u0301\u0308\u0327', 'c\u0323\u0301\u0308\u0327', 'c\u0301\u0323\u0308\u0327'):
                add(f'B {hex_utf8(s)}', f'custom_entry({var_opt},long={lc},{s!r})')

    # Pairwise compare() tests
    cmp_pairs = [
        ('a', 'b'), ('a', 'A'), ('A', 'a'), ('a-b', 'ab'), ('cote', 'côte'), ('côte', 'coté'),
        ('coté', 'côté'), ('Äpfel', 'Apfel'), ('Äpfel', 'Aepfel'), ('ch', 'd'), ('ch', 'c'),
        ('in', 'yn'), ('Dykstra', 'Doele'), ('', ''), ('', ' '), ('\uAC00', '\u1100\u1161'),
    ]
    for cfg in ('-', 'da', 'de__phonebook', 'es__traditional', 'fr_CA', 'fy biber=1'):
        add(f'C {cfg}')
        for a, b in cmp_pairs:
            add(f'P {hex_utf8(a)} {hex_utf8(b)}', f'cmp({cfg},{a!r},{b!r})')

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


def build_recode_commands(quick=False):
    cmds = []
    labels = []

    def add_d(s, set_name='full', norm='nfd', label=None):
        cmds.append(f'D {set_name} {norm} {hex_utf8(s)}')
        labels.append(label or f'decode({set_name},{norm},{s!r})')

    def add_e(s, set_name='full', label=None):
        cmds.append(f'E {set_name} {hex_utf8(s)}')
        labels.append(label or f'encode({set_name},{s!r})')

    root = ET.parse(RECODE_XML).getroot()
    all_froms = {}
    all_tos = []
    for m in root.findall('maps'):
        t = m.attrib['type']
        all_froms.setdefault(t, [])
        for mp in m.findall('map'):
            ft = mp.find('from').text or ''
            tt = mp.find('to').text or ''
            all_froms[t].append(ft)
            all_tos.append((t, tt))

    # 1. Every entry of recode_data.xml in all argument forms (decode)
    for set_name in ('null', 'base', 'full'):
        for ft in all_froms['letters']:
            forms = [f'\\{ft}', f'\\{ft}{{}}', f'\\{ft} x', f'\\{ft},', f'\\{ft}1', f'\\{ft}_', f'{{\\{ft}}}', f'x\\{ft},', f'\\{ft}\\ x']
            if quick:
                forms = forms[:3]
            for s in forms:
                add_d(s, set_name, 'nfd')
        for ft in all_froms['diacritics']:
            forms = [f'\\{ft}{{a}}', f'\\{ft} a', f'\\{ft}a', f'{{\\{ft}{{a}}}}', f'{{\\{ft} a}}', f'\\{ft}  {{e\u0301}}', f'\\{ft}-', f'\\{ft}{{ab}}', f'\\{ft}{{\\i}}', f'\\{ft}\\i']
            if quick:
                forms = forms[:4]
            for s in forms:
                add_d(s, set_name, 'nfd')
        for t in ('punctuation', 'symbols', 'greek'):
            for ft in all_froms[t]:
                forms = [f'\\{ft}', f'\\{ft}{{}}', f'\\{ft} x', f'\\{ft}1', f'\\{ft}a', f'{{\\{ft}}}']
                if quick:
                    forms = forms[:2]
                for s in forms:
                    add_d(s, set_name, 'nfd')
        for ft in all_froms['negatedsymbols']:
            for s in (f'\\not\\{ft}', f'\\not\\{ft} x', f'\\not\\{ft}x'):
                add_d(s, set_name, 'nfd')
        for ft in all_froms['superscripts']:
            for s in (f'\\textsuperscript{{{ft}}}', f'\\textsuperscript{{{ft}}}x'):
                add_d(s, set_name, 'nfd')
        for ft in all_froms['cmdsuperscripts']:
            for s in (f'\\textsuperscript{{\\{ft}}}', f'\\textsuperscript{{\\{ft}}}x'):
                add_d(s, set_name, 'nfd')
        for ft in all_froms['dings']:
            dec = int(ft, 16)
            for s in (f'\\ding{{{dec}}}', f'\\ding{{00{dec}}}'):
                add_d(s, set_name, 'nfd')

    # 2. Odd inputs, special cases, protected areas, \char, \hbox, \t, dotless i/j, normalization
    odd_decode = [
        '', 'plain ASCII text 123!', 'no backslash {braces} here',
        r'\hbox {a}', r'\box {x}', '\\hbox  {\u00E9}', '\\hbox {a\u0301}', r'\hbox {ab}', r'\hbox{a}',
        r'\char"41', r'\char"00E9', r'\char"7B', r'\char"7D', r'\char"5C', r'\char"1F', r'\char"7F',
        r'\char"D800', r'\char"110000', r'\char"00000041', r'\char"000000041', r'\char"1F600',
        r"\char'173", r"\char'101", r"\char'040", r'\char123', r'\char65', r'\char00065', r'\char99999999',
        r'\foo\ bar', r'\foo\   bar', r'\foo\bar', r'Aaaa\o,', r'{\o,}', r'a\o,\o.', r'x\o;y\o:z\o%w',
        r'\t{oo}', r'\t {oo}', '\\t{o\u0301a\u0308}', r'\t{o}', r'\t{ooo}', r'\t{12}',
        r'Part {I}', r'{A}', r'{{A}}', r"{\'e}", r"{\'{e}}", r"Andr\'e", r"Andr\'{e}",
        r'\textupper{é}', r'\frac{a}{b}', r'\frac{a}{b}{c}', r'\cmd{ab}{c}', r'\foo{a}b}{c}',
        r"{\'{a}b}", r"{\'{a}\'{b}}", r'{}', r'{}}', r'{{}', r"\'{a}\'{b}", r"\\'{a}",
        'x\x1fa\x1ey', 'x\x0fa\x0ey', 'x\x1f\x1ey', '{a\x1e}', '{\x1f}',
        r"\'{\i}", r"\'\i", r"\'{\j}", r"\'\j", r"\={\i}", 'ı\u0301', '\u0131\u0301',
        r'Mu\d{h}ammad ibn M\=us\=a al-Khw\=arizm\={\i}',
        r'\ding{999999}', r'\ding{0}', r'\ding{abc}', r'\ding{-1}',
        r'\---', r'\---{}', r'\--- x', r'\--a', r'\--{}', r'\-a', r'\textsuperscript{-}',
        r'\c{c}', r'\c c', r'\c  -', r'\c-', r'\c{ab}', '\\c\u00E9', r'\c\d{a}',
        r'\o1', r'\o_', '\\o\u0301', r'\alpha1', r'\alpha_',
        # Adversarial nested braces, Unicode spaces, non-ASCII \w, prefix diacritics, \char bounds
        r'{\hbox {\'{e}}}', r'\hbox  {\'{e}}', r'{{\'{e}}}', r'\foo{a}{\'{e}}', r'\foo{a}{b}{\'{e}}',
        r'\foo{}{a}', r'\foo{a{b}}{c}', r'\textupper{\'{e}}', r'\frac{\alpha}{\beta}', r'\frac{\'{a}}{\'{b}}',
        '\\hbox\u00A0{a}', '\\hbox\t\n{a}', '\\foo\\\u00A0bar', '\\foo\\\t\nbar',
        'a\\\u03B1,', 'a\\\u00E9.', 'a\\1;', 'a\\_%', '\\foo\u03B1{x}',
        '{é}', '{a\u0301}', '{ab}', '{{é}}', r'{\t{oo}}', r'\t  {oo}',
        r'\char0', r'\char31', r'\char32', r'\char126', r'\char127', r'\char128',
        r'\char"7A', r'\char"7C', r'\char"5B', r'\char"5D', r'\char"D7FF', r'\char"DFFF', r'\char"E000', r'\char"10FFFF',
        r"\char'377", r"\char'400", r"\char'777", r'\char"000000000041',
        r'\crtilde{a}', r'\crtilde a', r'\c rtilde', r'\dottedtilde{a}', r'\textsubbar{a}', r'\textsubbar a', r'\textsubbara',
        r'\\o', r'\\\alpha', r"{\'{a}", r"\'{a}}", r"{{{\'{a}}}}",
    ]
    for set_name in ('null', 'base', 'full'):
        for norm in ('none', 'nfd', 'nfc', 'nfkd', 'nfkc'):
            for s in odd_decode:
                add_d(s, set_name, norm)

    # 3. Every <to> entry of recode_data.xml (encode) in NFD and NFC, plus encode_exclude & diacritic stacks
    seen_to = []
    seen_set = set()
    for _, tt in all_tos:
        for form in (unicodedata.normalize('NFD', tt), unicodedata.normalize('NFC', tt)):
            if form not in seen_set:
                seen_set.add(form)
                seen_to.append(form)
    for set_name in ('null', 'base', 'full'):
        for form in seen_to:
            add_e(form, set_name)

    odd_encode = [
        '', 'plain ASCII 123', '"#$%&\'*<=>[\\]^_`g{|}~\xa0£±¶',
        'i\u0301', 'i\u0304', 'i\u0301\u0308', 'i\u0301\u0308\u0304',
        '{a}\u0301', '{a\u0308}\u0301', '{ab}\u0301',
        'a\u0301', 'a\u0301\u0308', 'a\u0301\u0308\u0304', 'a\u0301\u0308\u0304\u0302',
        'a\u0305\u0301', 'a\u0301\u0305', 'a\u0305\u0301\u0305',
        '1\u0301', '1\u0301\u0308', '1\u0301\u0308\u0304', '1\u0301\u0308\u0304\u0302',
        '\u2203\u0338', '=\u0338', '<\u0338', '>\u0338', '\u2203', '\u2208\u0338',
        'A\u030A', 'a\u030A', 'O\u031B', 'u\u031B',
        unicodedata.normalize('NFD', 'Muḥammad ibn Mūsā al-Khwārizmī'),
        'Muḥammad ibn Mūsā al-Khwārizmī',
        '\u03B1\u03B2\u03B3 \u2701 \u2070\u2071 \u2260 \u2248\u0338 \u00E6\u00F8\u00E5 \u2013\u2014',
        '{i}\u0301', 'i\u0301\u0302\u0303\u0304', '\u0301a', '\u0301\u0302\u0303',
        'g\u0301', '£\u0301', '{\u0301}', '\\\u0301', '\u00A0\u0301',
    ]
    for set_name in ('null', 'base', 'full'):
        for s in odd_encode:
            add_e(s, set_name)

    # 4. Random mixes for both decode and encode
    rng = random.Random(20261227)
    dec_frags = [
        'a', 'e', 'i', 'o', 'u', 'A', 'I', ' ', ',', '.', ';', ':', '%', '-', '1', '_',
        '{', '}', '\\', r"\'", r'\"', r'\=', r'\c', r'\d', r'\t', r'\o', r'\i', r'\j',
        r'\ae', r'\ss', r'\alpha', r'\beta', r'\not\subset', r'\ding{33}', r'\textsuperscript{2}',
        r'\textsuperscript{\alpha}', r'\hbox ', r'\char"41', r'\---', r'\--', r'\foo',
        '\u00E9', '\u0301', '\u0308', '\u0131', '\x1f', '\x1e',
    ]
    enc_frags = [
        'a', 'e', 'i', 'o', 'u', '1', '{', '}', ' ', '-', '=', '<', '>', 'g',
        '\u0300', '\u0301', '\u0304', '\u0305', '\u0308', '\u030A', '\u031B', '\u0327', '\u0338',
        '\u00DF', '\u00E6', '\u00F8', '\u0131', '\u0142', '\u03B1', '\u2013', '\u2014',
        '\u2070', '\u207A', '\u2203', '\u2208', '\u2248', '\u2261', '\u2701', '\u2713',
    ]
    n_rand = 200 if quick else 1500
    for set_name in ('base', 'full'):
        for idx in range(n_rand):
            s = ''.join(rng.choice(dec_frags) for _ in range(rng.randint(1, 10)))
            add_d(s, set_name, 'nfd', f'rand_decode({set_name},#{idx})')
        for idx in range(n_rand):
            s = ''.join(rng.choice(enc_frags) for _ in range(rng.randint(1, 10)))
            add_e(s, set_name, f'rand_encode({set_name},#{idx})')

    return cmds, labels


def run_bench(bin_path):
    samples = [
        ('collate ASCII 30 chars (default)', 'C -', 'T', 'Knuth, Donald E. Art of Comp.'),
        ('collate ASCII 30 chars (biber)', 'C - var=non-ignorable norm=pre', 'T', 'Knuth, Donald E. Art of Comp.'),
        ('collate ASCII 100 chars (biber)', 'C - var=non-ignorable norm=pre', 'T', 'The TeXbook and Concrete Mathematics: A Foundation for Computer Science by Graham Knuth Patashnik!!'),
        ('collate Latin NFD (biber)', 'C de__phonebook var=non-ignorable norm=pre', 'T', 'Mu\u1E25ammad ibn M\u016Bs\u0101 al-Khw\u0101rizm\u012B'),
        ('collate Latin NFD (default)', 'C -', 'T', 'Mu\u1E25ammad ibn M\u016Bs\u0101 al-Khw\u0101rizm\u012B'),
    ]
    recode_samples = [
        ('recode decode plain ASCII (100B)', 'D', 'full', 'The TeXbook and Concrete Mathematics: A Foundation for Computer Science by Graham Knuth Patashnik!!'),
        ('recode encode plain ASCII (100B)', 'E', 'full', 'The TeXbook and Concrete Mathematics: A Foundation for Computer Science by Graham Knuth Patashnik!!'),
        ('recode decode LaTeX macros', 'D', 'full', r'Mu\d{h}ammad ibn M\=us\=a al-Khw\=arizm\={\i}'),
        ('recode encode Unicode NFD', 'E', 'full', unicodedata.normalize('NFD', 'Muḥammad ibn Mūsā al-Khwārizmī')),
    ]
    rounds = 50000
    with tempfile.TemporaryDirectory(dir=os.path.join(ROOT, 'build/instant/collate')) as tmp:
        cmd_file = os.path.join(tmp, 'bench.txt')
        with open(cmd_file, 'w') as f:
            for _, cfg, _, s in samples:
                f.write(cfg + '\n')
                f.write(f'T {rounds} {hex_utf8(s)}\n')
            for _, mode, sn, s in recode_samples:
                f.write(f'R {mode} {rounds} {sn} {hex_utf8(s)}\n')
        p = subprocess.run([bin_path, cmd_file], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True)
        times = [int(x) for x in p.stdout.strip().splitlines()]
    print('\n--- Performance benchmarks ---')
    for (name, _, _, s), ns in zip(samples, times[:len(samples)]):
        per_call = ns / rounds
        per_char = per_call / max(1, len(s))
        print(f'  {name:35s}: {per_call:7.1f} ns/op  ({per_char:6.1f} ns/char)')
    for (name, _, _, s), ns in zip(recode_samples, times[len(samples):]):
        per_call = ns / rounds
        per_char = per_call / max(1, len(s))
        print(f'  {name:35s}: {per_call:7.1f} ns/op  ({per_char:6.1f} ns/char)')


def run_suite(name, bin_path, cmds, labels, custom_inc, driver_pl, tmp):
    cmd_file = os.path.join(tmp, f'{name}_cmds.txt')
    with open(cmd_file, 'w') as f:
        f.write('\n'.join(cmds) + '\n')

    t_b = time.time()
    pb = subprocess.run([bin_path, cmd_file], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    tb = time.time() - t_b
    if pb.returncode != 0:
        sys.exit(f'{name}: collate_test failed ({pb.returncode}):\n{pb.stderr}')
    blood_out = pb.stdout.splitlines()

    t_p = time.time()
    env = dict(os.environ, COLLATE_CUSTOM_TBL_DIR=custom_inc)
    pp = subprocess.run(
        ['perl', '-I', PERL_LIB, '-I', BIBER_LIB, '-I', custom_inc, driver_pl, cmd_file],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env,
    )
    tp = time.time() - t_p
    if pp.returncode != 0:
        sys.exit(f'{name}: perl oracle failed ({pp.returncode}):\n{pp.stderr}')
    perl_out = pp.stdout.splitlines()

    if len(blood_out) != len(perl_out) or len(blood_out) != len(labels):
        sys.exit(f'{name}: line count mismatch: blood={len(blood_out)}, perl={len(perl_out)}, expected={len(labels)}')

    diffs = 0
    for b, p, lbl in zip(blood_out, perl_out, labels):
        if b != p:
            diffs += 1
            if diffs <= 25:
                if name == 'recode':
                    bs = bytes.fromhex(b).decode('utf-8', 'replace') if b else ''
                    ps = bytes.fromhex(p).decode('utf-8', 'replace') if p else ''
                    print(f'DIFF #{diffs} [{lbl}]:\n  blood: {bs!r} ({b})\n  perl:  {ps!r} ({p})')
                else:
                    print(f'DIFF #{diffs} [{lbl}]:\n  blood: {b}\n  perl:  {p}')
    print(f'{name.capitalize()} parity: {len(labels) - diffs}/{len(labels)} exact matches ({diffs} diffs) | blood={tb:.3f}s perl={tp:.3f}s ({tp/max(tb,1e-6):.1f}x faster)')
    return diffs


def main():
    ensure_perl_lib()
    where = 'collate'
    quick = '--quick' in sys.argv
    only_recode = '--recode' in sys.argv
    if '--bin' in sys.argv:
        where = sys.argv[sys.argv.index('--bin') + 1]
    bin_path = os.path.join(ROOT, 'texlive-release/bin', where, 'collate_test')
    if not os.path.exists(bin_path):
        sys.exit(f'Binary not found: {bin_path} (run tools/make.py --quick --bin {where} collate_test)')

    scratch = os.path.join(ROOT, 'build/instant/collate')
    os.makedirs(scratch, exist_ok=True)
    diffs = 0
    with tempfile.TemporaryDirectory(dir=scratch) as tmp:
        driver_pl = os.path.join(tmp, 'driver.pl')
        with open(driver_pl, 'w') as f:
            f.write(PERL_DRIVER)
        custom_inc = os.path.join(tmp, 'inc')
        os.makedirs(os.path.join(custom_inc, 'Unicode/Collate'), exist_ok=True)

        if not only_recode:
            cmds, labels = build_test_commands(quick=quick)
            diffs += run_suite('collate', bin_path, cmds, labels, custom_inc, driver_pl, tmp)

        rcmds, rlabels = build_recode_commands(quick=quick)
        diffs += run_suite('recode', bin_path, rcmds, rlabels, custom_inc, driver_pl, tmp)

    run_bench(bin_path)
    return 1 if diffs else 0


if __name__ == '__main__':
    sys.exit(main())
