import glob, os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def cases():
    yield ('version', {}, ['-v'], {})
    yield ('forbid_tex_src', {}, ['foo.tex'], {})
    yield ('forbid_dn_dst', {'a.dn': b'{\\dn a}\n'}, ['a.dn', 'b.dn'], {})
    yield ('missing_file', {}, ['nosuch'], {})
    yield ('missing_dn_file', {}, ['nosuch.dn'], {})

    tdir = os.path.join(ROOT, 'vendor/texlive-20260301-source/utils/devnag/tests')
    for path in sorted(glob.glob(os.path.join(tdir, '*.dn'))):
        name = os.path.basename(path)
        with open(path, 'rb') as f:
            data = f.read()
        base = name[:-3]
        yield ('upstream_' + base, {name: data}, [base], {})
        yield ('upstream_2arg_' + base, {name: data}, [name, base + '_out.tex'], {})

    # Modes: @hindi, @modernhindi, @sanskrit, @dollars, @hyphen, @tabs, @lig/@nolig, @vconjuncts, unknown @cmd, <...> verbatim, CRLF/CR
    yield ('modes_and_features', {
        'm.dn': b'@hindi\n{\\dn namaste k.sa j~na tra}\n@modernhindi\n{\\dn vidyaa ddhva ddva}\n@sanskrit\n@dollars\n@hyphen\n$sa.msk.rta.m <\\kern 1pt> 123$\n@dolmode2\n$eka$\n@dolmode3\n$dve$\n@nodollars\n@tabs\n{\\dn a & b}\n@vconjuncts\n{\\dn .sa.t"siraa.h}\n@badcmd\n'
    }, ['m.dn'], {})
    yield ('crlf_and_cr', {'c.dn': b'%&latex\r\n{\\dn a aa i ii u uu e ai o au ~a ~o ~m}\r{\\dn ka kha ga gha "na}\n'}, ['c.dn'], {})
    yield ('err_illegal', {'e.dn': b'{\\dn .z}\n'}, ['e.dn'], {})
    yield ('err_missing_brace', {'u.dn': b'{\\dn namaste\n'}, ['u.dn'], {})
