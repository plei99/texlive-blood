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
