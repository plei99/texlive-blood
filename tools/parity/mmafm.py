import os

AMFM_2AX = """StartMasterFontMetrics 4.0
Comment Test 2-axis MM font
FontName TestMM
FullName Test MM
FamilyName Test MM
Version 001.000
Notice Copyright Test
EncodingScheme AdobeStandardEncoding
Masters 4
Axes 2
BlendAxisTypes [/Weight /Width]
BlendDesignPositions [[0 0] [1 0] [0 1] [1 1]]
BlendDesignMap [[[200 0] [500 0.5] [800 1]] [[300 0] [700 1]]]
WeightVector [0.5 0.5 0 0]
StartAxis
AxisType Weight
AxisLabel Weight
EndAxis
StartAxis
AxisType Width
AxisLabel Width
EndAxis
StartPrimaryFonts 2
PC 200 300 ; PL (Lt) (Cn) ; PN (Light Condensed) ;
PC 800 700 ; PL (Bd) (Ex) ; PN (Bold Extended) ;
EndPrimaryFonts
StartMaster
FontName TestMM-M0
FullName Test MM M0
FamilyName Test MM
Version 001.000
WeightVector [1 0 0 0]
EndMaster
StartMaster
FontName TestMM-M1
FullName Test MM M1
FamilyName Test MM
Version 001.000
WeightVector [0 1 0 0]
EndMaster
StartMaster
FontName TestMM-M2
FullName Test MM M2
FamilyName Test MM
Version 001.000
WeightVector [0 0 1 0]
EndMaster
StartMaster
FontName TestMM-M3
FullName Test MM M3
FamilyName Test MM
Version 001.000
WeightVector [0 0 0 1]
EndMaster
EndMasterFontMetrics
"""


def make_master_afm(idx, wx_a, wx_v, kx_av, kx_va, cap, bb_r, stdvw):
    return f"""StartFontMetrics 4.1
Comment Master {idx}
FontName TestMM-M{idx}
FullName Test MM M{idx}
FamilyName Test MM
Weight Regular
ItalicAngle 0
IsFixedPitch false
FontBBox -50 -200 {bb_r} 900
UnderlinePosition -100
UnderlineThickness 50
Version 001.000
Notice Copyright Test
EncodingScheme AdobeStandardEncoding
CapHeight {cap}
XHeight 500
Ascender 720
Descender -210
StdHW 40
StdVW {stdvw}
StartCharMetrics 5
C 65 ; WX {wx_a} ; N A ; B 10 0 {wx_a - 10} {cap} ;
C 86 ; WX {wx_v} ; N V ; B 10 0 {wx_v - 10} {cap} ;
C 102 ; WX 300 ; N f ; B 20 0 280 720 ; L i fi ;
C 105 ; WX 250 ; N i ; B 30 0 220 700 ;
C -1 ; WX 520 ; N fi ; B 20 0 500 720 ;
EndCharMetrics
StartKernData
StartKernPairs 2
KPX A V {kx_av}
KPX V A {kx_va}
EndKernPairs
EndKernData
EndFontMetrics
"""


MASTER_FILES = {
    'TestMM.amfm': AMFM_2AX,
    'TestMM-M0.afm': make_master_afm(0, 600, 580, -40, -30, 700, 900, 60),
    'TestMM-M1.afm': make_master_afm(1, 680, 640, -60, -2, 710, 980, 140),
    'TestMM-M2.afm': make_master_afm(2, 760, 720, -20, -10, 700, 1060, 65),
    'TestMM-M3.afm': make_master_afm(3, 840, 800, -50, -1, 710, 1140, 150),
}


def cases():
    yield ('help', {}, ['--help'], {})
    yield ('version', {}, ['--version'], {})
    yield ('bad_opt', {}, ['-Z'], {})
    yield ('missing_arg', {}, [], {})
    yield ('missing_file', {}, ['no_such.amfm'], {})
    yield ('not_amfm', {'bad.amfm': 'hello\n'}, ['bad.amfm'], {})

    yield ('midpoint', MASTER_FILES, ['-w', '500', '-W', '500', 'TestMM.amfm'], {})
    yield ('primary_lt_cn', MASTER_FILES, ['-w', '200', '-W', '300', 'TestMM.amfm'], {})
    yield ('primary_bd_ex', MASTER_FILES, ['-w', '800', '-W', '700', 'TestMM.amfm'], {})
    yield ('axis_nums', MASTER_FILES, ['--1', '350', '--2', '600', 'TestMM.amfm'], {})
    yield ('precision_0', MASTER_FILES, ['-p', '0', '-w', '333', '-W', '444', 'TestMM.amfm'], {})
    yield ('precision_5', MASTER_FILES, ['-p', '5', '-w', '333', '-W', '444', 'TestMM.amfm'], {})
    yield ('min_kern_0', MASTER_FILES, ['-k', '0', '-w', '800', '-W', '700', 'TestMM.amfm'], {})
    yield ('min_kern_30', MASTER_FILES, ['-k', '30', '-w', '500', '-W', '500', 'TestMM.amfm'], {})
    yield ('clamp_low_high', MASTER_FILES, ['-w', '100', '-W', '999', 'TestMM.amfm'], {})
    yield ('bad_axis', MASTER_FILES, ['--style', '50', '-w', '500', '-W', '500', 'TestMM.amfm'], {})
    yield ('output_file', MASTER_FILES, ['-w', '400', '-W', '500', '-o', 'out.afm', 'TestMM.amfm'], {})
    yield ('explicit_afms', MASTER_FILES, ['-w', '500', '-W', '500', 'TestMM-M0.afm', 'TestMM-M1.afm', 'TestMM-M2.afm', 'TestMM-M3.afm', 'TestMM.amfm'], {})

    font = ['-w', '500', '-W', '500', 'TestMM.amfm']
    m1, amfm = MASTER_FILES['TestMM-M1.afm'], MASTER_FILES['TestMM.amfm']
    explicit = ['-w', '500', '-W', '500', 'TestMM-M1.afm', 'TestMM.amfm']

    def changed(name, *pairs):
        text = MASTER_FILES[name]
        for old, new in pairs:
            assert old in text
            text = text.replace(old, new)
        return {**MASTER_FILES, name: text}
    for name, pairs in (
            ('char_lines', [('C 65 ;', 'C 1 ; WX 5 ; N x ; B 1 2 3 ; Foo 1\nCH <42> ; W0X 7 ; N y ; L y V ; L y none ;\nC 9 ; WX 3 ;\nC 65 ;')]),
            ('y_widths', [('C 65 ; WX 680', '\n'.join('C %d ; W 5 1 ; N g%d ;' % (i, i) for i in range(1, 45)) + '\nC 65 ; W1X 3 ; WX 680')]),
            ('kern_lines', [('KPX A V', 'KPX A nope 3\nKP A f 5 0\nKPY A f 1\nKPH <41> <42> 1 2\nKPX A V x\nTrackKern 1 2 3 4 5\nKPX A V')]),
            ('composites', [('StartKernData', 'StartComposites 1\nCC Aacute 2 ; PCC A 0 0 ;\nBad\nEndComposites\nStartKernData')]),
            ('header_lines', [('CapHeight', 'IsBaseFont false\nIsFixedV maybe\nMetricsSets 2\nAscender\nZoo 1\nFontBBox 1 2 3\nCapHeight')]),
            ('many_strange', [('FontName', 'Strange line\n' * 40 + 'FontName')]),
            ('twice', [('C 86 ;', 'C 85 ; WX 1 ; N A ;\nC 86 ;')]),
            ('bytes', [('Notice Copyright', 'Notice \xa9\0 cut'), (' N V ;', ' N V\xff ;')]),
            ('returns', [('\n', '\r')])):
        files = changed('TestMM-M1.afm', *pairs)
        files = {k: v.encode('latin-1') for k, v in files.items()}
        yield ('afm_' + name, files, explicit, {})
        yield ('master_' + name, files, font, {})
    yield ('master_family', changed('TestMM-M1.afm', ('FamilyName Test MM', 'FamilyName Other')), font, {})
    yield ('no_kerns', {k: v.split('StartKernData')[0] if 'KPX' in v else v for k, v in MASTER_FILES.items()}, font, {})
    yield ('partly_unknown', changed('TestMM-M1.afm', ('CapHeight 710\n', '')), ['-w', '350', '-W', '500', 'TestMM.amfm'], {})
    for name, pairs in (
            ('positions', [('[[0 0] [1 0] [0 1] [1 1]]', '[[0 0] [1 0] [0 1]]')]),
            ('map', [('[300 0]', '[300 0 1]')]),
            ('few_masters', [('Masters 4', 'Masters 3')]),
            ('many_masters', [('Masters 4', 'Masters 6')]),
            ('late_weights', [('StartPrimaryFonts 2', 'WeightVector [1 0]\nStartPrimaryFonts 2')]),
            ('primary', [('PC 200 300', 'PC 500 500 ; PL ( Mi ) (Dl)\nPC 200 300')]),
            ('three_axes', [('StartPrimaryFonts', 'StartAxis\nAxisType Third\nEndAxis\nStartPrimaryFonts')]),
            ('intermediate', [('[0 1] [1 1]]', '[0 0.5] [1 1]]')]),
            ('strange', [('Masters 4', 'Mast\xe9rs 4\nMasters 4 5\nMasters 4')])):
        yield ('amfm_' + name, {k: v.encode('latin-1') for k, v in changed('TestMM.amfm', *pairs).items()}, font, {})
    # weights of 1/4 each: `0.5 0.5 0.5 0.5' into the vector of weights
    program = 'StartConversionPrograms 1 9\nNDV <0b>\nNDV <0>\nCDV <%s>\nEndConversionPrograms\n'
    middle = changed('TestMM.amfm', ('[0 1] [1 1]]', '[0 0.5] [1 1]]'))
    for name, text in (('cut', program % '8b'), ('none', 'Comment nothing\nFoo\n'), ('empty', '')):
        yield ('amcp_' + name, {**middle, 'TestMM.amcp': text}, font, {})

    upr = 'PS-Resources-1.0\nFontAMFM\nFontAFM\nFontOutline\n.\nFontAMFM\nTest\\MM=TestMM.a\\\nmfm % here\n.\nFontAFM\nOther=/none\nTestMM-M0==TestMM-M0.afm\n.\n'
    resources = {**{'fonts/' + k: v for k, v in MASTER_FILES.items()}, 'fonts/test.upr': upr}
    for name, args in (('font', ['-w', '500', '-W', '500', 'TestMM']), ('instance', ['TestMM_300_400_']), ('unknown', ['Other_1_2']),
                       ('master', ['TestMM-M0', '-w', '200', '-W', '300', 'TestMM'])):
        yield ('psres_' + name, resources, args, {'PSRESOURCEPATH': 'nothing::fonts'})
