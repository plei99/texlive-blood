def cases():
    # Basic errors / usage
    yield ('no_args', {}, [], {})
    yield ('bad_opt', {}, ['-Z', 'doc'], {})
    yield ('missing_lg', {'my.env': b'<default>\n</default>\n'}, ['doc', '-emy.env'], {})

    # Harmless commands only (true, touch, cp, mv, chmod) inside run.py's isolated tempdir
    env_basic = b"""<default>
Gtrue pic %%1 %%2 %%3 %%4
Ftrue glyph %%1 %%2 %%3
Etrue empty %%1 %%2
Mmv %%1 %%2
Ccp %%1 %%2
Achmod %%1 %%2%%3
.html true ext %%1 %%2
Xtrue xfile %%1 %%2 %%3
Stouch
</default>
<alt>
.html true alt %%1 %%2
</alt>
"""
    lg_full = b"""htfcss: cmr font-family: serif;
htfcss: cmtt @media print font-family: monospace;
htfcss: cmbx font-weight: bold;
Font_Size: 10
Font("cmr","10","10","100")
Font("cmtt","10","10","100")
Font("cmbx","12","12","120")
Font("cmmi","8","8","100")
Font_Class(1,"2"): big
Font_Css("2"): .big { font-size: 200%; }
Css: p.indent { text-indent: 1em; }
--- empty picture --- doc.idv[2] ---
--- needs --- doc.idv[1] ==> fig1.png ---
--- needs --- doc.idv[2] ==> fig2.png ---
--- ignore ---
--- needs --- doc.idv[3] ==> fig3.png ---
--- end ignore ---
--- characters ---
--- needs --- doc.idv[4] ==> ch1.png ---
--- needs --- doc.idv[5] ==> existing.png ---
File: doc.html
File: doc.css
l. 10 --- needs --- "touch touched.ok" ---
l. 11 --- needs --- "true denied_cmd" ---
"""
    css_in = b"/* css.sty */\nbody { margin: 1em; }\n"

    yield (
        'full_pipeline',
        {'my.env': env_basic, 'doc.lg': lg_full, 'doc.css': css_in, 'doc.html': b'<p>hi</p>', 'existing.png': b'old'},
        ['doc', '-emy.env', '-.dotarg', '-Xxarg'],
        {},
    )
    yield (
        'debug_mode',
        {'my.env': env_basic, 'doc.lg': lg_full, 'doc.css': css_in, 'doc.html': b'<p>hi</p>', 'existing.png': b'old'},
        ['doc', '-emy.env', '-i'],
        {},
    )
    yield (
        'alt_segment',
        {'my.env': env_basic, 'doc.lg': b'File: doc.html\n', 'doc.html': b'hi'},
        ['doc', '-emy.env', '-calt'],
        {},
    )
    yield (
        'nopict_and_reuse',
        {'my.env': env_basic, 'doc.lg': lg_full, 'doc.html': b'hi', 'existing.png': b'old'},
        ['doc', '-emy.env', '-p', '-r'],
        {},
    )
    yield (
        'dir_and_chmod',
        {'my.env': env_basic, 'doc.lg': b'File: doc.html\n', 'doc.html': b'hi', 'out': None},
        ['doc', '-emy.env', '-dout/', '-m644'],
        {},
    )
    yield (
        'S_star_permit',
        {'my.env': b'<default>\n</default>\n', 'doc.lg': b'l. 1 --- needs --- "touch ok.txt" ---\n'},
        ['doc', '-emy.env', '-S*'],
        {},
    )
    yield (
        'Q_error_stop',
        {'my.env': b'<default>\n</default>\n', 'doc.lg': b'tex4ht.c error: boom\nFile: doc.html\n'},
        ['doc', '-emy.env', '-Q'],
        {},
    )
    yield (
        'f_prefix',
        {'my.env': env_basic, 'doc.lg': b'File: doc.html\n', 'doc.html': b'hi'},
        ['-f/some/path/doc', '-emy.env'],
        {},
    )
    # CopyTo with From/Skip/Cont/Until and Set/Addr
    lg_copy = b"""CopyTo: out.txt From g1 0 src.txt
CopyTo: out.txt Skip g1 5 src.txt
CopyTo: out.txt Cont g1 10 src.txt
CopyTo: out.txt Until g1 15 src.txt
CopyTo: out.txt From g2 0 src.txt
CopyTo: out.txt Set1 g2 0 src.txt
CopyTo: out.txt Until g2 0 src.txt
CopyTo: out.txt Addr1 g2 4 src.txt
"""
    yield (
        'copy_to_ranges',
        {'my.env': b'<default>\n</default>\n', 'doc.lg': lg_copy, 'src.txt': b'0123456789ABCDEFGH'},
        ['doc', '-emy.env'],
        {},
    )
    # Filtered extension G script (`.png` / `.`)
    env_ext_g = b"""<default>
G.svg
Gtrue svg_cmd %%1 %%2 %%3
G.png
Gtrue png_cmd %%1 %%2 %%3
G.
Gtrue fallback_cmd %%1 %%2 %%3
</default>
"""
    lg_ext_g = b"""--- needs --- doc.idv[1] ==> a.png ---
--- needs --- doc.idv[2] ==> b.svg ---
--- needs --- doc.idv[3] ==> c.gif ---
"""
    yield (
        'gif_ext_filter',
        {'my.env': env_ext_g, 'doc.lg': lg_ext_g},
        ['doc', '-emy.env'],
        {},
    )
    # System call failure with and without -g
    env_fail = b"<default>\n.html false\n.html true after\n</default>\n"
    yield ('sys_fail_stop', {'my.env': env_fail, 'doc.lg': b'File: doc.html\n', 'doc.html': b'x'}, ['doc', '-emy.env'], {})
    yield ('sys_fail_ignore_g', {'my.env': env_fail, 'doc.lg': b'File: doc.html\n', 'doc.html': b'x'}, ['doc', '-emy.env', '-g'], {})
    # Kpathsea tex4ht.env discovery (no -e flag)
    yield ('kpse_env_lookup', {'doc.lg': b'Css: body{}\n', 'doc.css': b'/* css.sty */\n'}, ['doc'], {})
    # Regression: non-UTF-8 raw bytes in .lg/.env/.css, CopyTo past EOF, missing CopyTo From on bad file, CSS without trailing newline, NUL truncation, env skip mismatched closing tag
    yield ('raw_bytes_and_css_no_nl', {
        'doc.lg': b'Css: .a{content:"\xe1"}\nFile: doc.html\n',
        'doc.css': b'/* css.sty */',
        'doc.html': b'',
        'my.env': b'\xe3\x81\x82<default>\n<default>\nXtrue \xc0 %%1\n<alt>\n</default>\n</alt>\n</default>\n',
    }, ['doc', '-emy.env', '-i'], {})
    yield ('copy_to_past_eof_and_missing', {
        'doc.lg': b'CopyTo: out.txt From g1 0 src.txt\nCopyTo: out.txt Until g1 25 src.txt\nCopyTo: out.txt Until g2 5 missing.txt\n',
        'src.txt': b'0123456789',
        'my.env': b'<default>\n</default>\n',
    }, ['doc', '-emy.env'], {})
