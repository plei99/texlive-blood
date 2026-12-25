import os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
T1TEST = os.path.join(ROOT, 'vendor/texlive-20260301-source/utils/t1utils/tests')
T1MAC = os.path.join(ROOT, 'texlive-release/bin/ref/t1mac')


def make_mac(fmt_args, src_path):
    r = subprocess.run([T1MAC] + fmt_args + [src_path], capture_output=True, check=True)
    return r.stdout


def cases():
    yield ('help', {}, ['--help'], {})
    yield ('version', {}, ['--version'], {})
    yield ('bad_opt', {}, ['-Z'], {})
    yield ('missing_file', {}, ['no_such.bin'], {})
    yield ('empty_file', {'empty.bin': b''}, ['empty.bin'], {})

    sym_pfb = os.path.join(T1TEST, 'Symbol.pfb')
    mac_bin = make_mac(['--macbinary'], sym_pfb)
    mac_raw = make_mac(['--raw'], sym_pfb)
    mac_as = make_mac(['--applesingle'], sym_pfb)
    mac_ad = make_mac(['--appledouble'], sym_pfb)
    mac_bh = make_mac(['--binhex'], sym_pfb)

    yield ('macbinary_auto_pfb', {'sym.bin': mac_bin}, ['sym.bin', 'out.pfb'], {})
    yield ('macbinary_auto_pfa', {'sym.bin': mac_bin}, ['-a', 'sym.bin', 'out.pfa'], {})
    yield ('macbinary_explicit', {'sym.bin': mac_bin}, ['--macbinary', '-a', '-l', '40', 'sym.bin', 'out.pfa'], {})
    yield ('raw_pfb', {'sym.rsrc': mac_raw}, ['-r', 'sym.rsrc', 'out.pfb'], {})
    yield ('raw_pfa', {'sym.rsrc': mac_raw}, ['--raw', '-a', 'sym.rsrc', 'out.pfa'], {})
    yield ('applesingle_auto', {'sym.as': mac_as}, ['sym.as', 'out.pfb'], {})
    yield ('appledouble_auto', {'sym.ad': mac_ad}, ['sym.ad', 'out.pfb'], {})
    yield ('binhex_auto_pfb', {'sym.hqx': mac_bh}, ['sym.hqx', 'out.pfb'], {})
    yield ('binhex_auto_pfa', {'sym.hqx': mac_bh}, ['--binhex', '-a', 'sym.hqx', 'out.pfa'], {})
    yield ('pfb_blocklen', {'sym.bin': mac_bin}, ['-b', '--block-length=1024', 'sym.bin', 'out.pfb'], {})

    # Broken inputs
    yield ('unknown_type', {'bad.bin': b'\xff\xff\xff\xff'}, ['bad.bin'], {})
    yield ('bad_macbin', {'bad.bin': b'\x01' + b'\x00' * 127}, ['--macbinary', 'bad.bin'], {})
    yield ('bad_binhex', {'bad.hqx': b'hello world\n'}, ['--binhex', 'bad.hqx'], {})
    yield ('bad_appledouble', {'bad.ad': b'12345678'}, ['--appledouble', 'bad.ad'], {})
    yield ('three_bytes', {'bad.bin': b'abc'}, ['bad.bin'], {})
