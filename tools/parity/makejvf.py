import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TDIR = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/makejvf/tests')


def rd(name):
    with open(os.path.join(TDIR, name), 'rb') as f:
        return f.read()


def cases():
    yield ('no_args_utf8', {}, [], {'LANG': 'en_US.UTF-8'})
    yield ('no_args_c', {}, [], {'LC_ALL': 'C'})
    yield ('bad_opt', {}, ['-Z'], {'LANG': 'en_US.UTF-8'})
    yield ('missing_afm', {}, ['-k0', '-a', 'no_such_afm_file'], {})
    yield ('kanatume_no_afm', {}, ['-k10', 'min10', 'rml'], {})
    yield ('same_tfm', {'min10.tfm': rd('min10.tfm')}, ['min10.tfm', 'min10.tfm'], {})
    yield ('conflict_O_t', {'uni10.cnf': rd('uni10.cnf'), 'skipjfmp.tfm': rd('skipjfmp.tfm')}, ['-t', 'uni10.cnf', '-O', 'skipjfmp', 'rml'], {})
    yield ('conflict_J_U', {'min10.tfm': rd('min10.tfm')}, ['-u', 'jis', '-J', 'j', '-U', 'u', 'min10', 'rml'], {})
    yield ('custom_no_table', {'min10.tfm': rd('min10.tfm')}, ['-u', 'custom', 'min10', 'rml'], {})
    yield ('missing_tfm', {}, ['nope', 'rml'], {})
    yield ('non_jfm', {'bad.tfm': b'\x00\x05' + b'\x00' * 40}, ['bad', 'rml'], {})
    yield ('non_ucs_warnings', {'min10.tfm': rd('min10.tfm')}, ['-J', 'a', '-U', 'b', '-3', '-H', 'min10', 'rml'], {})

    # All upstream makejvf.test cases
    min10 = rd('min10.tfm')
    tmin10 = rd('tmin10.tfm')
    testnewu = rd('testnewu.tfm')
    gkhugeok = rd('gkhugeok.tfm')
    gk256g = rd('gk256g.tfm')
    gk256k = rd('gk256k.tfm')
    skipjfmp = rd('skipjfmp.tfm')
    uni10 = rd('uni10.cnf')

    yield ('min10_basic', {'min10.tfm': min10}, ['min10.tfm', 'rml'], {})
    yield ('tmin10_minute', {'tmin10.tfm': tmin10}, ['-m', 'tmin10', 'rmlv'], {})
    yield ('testnewu_custom', {'testnewu.tfm': testnewu, 'uni10.cnf': uni10}, ['-e', '-i', '-u', 'custom', '-t', 'uni10.cnf', 'testnewu', 'urml'], {})
    yield ('gkhugeok', {'gkhugeok.tfm': gkhugeok, 'uni10.cnf': uni10}, ['-e', '-i', '-u', 'custom', '-t', 'uni10.cnf', 'gkhugeok', 'urml'], {})
    yield ('gk256g', {'gk256g.tfm': gk256g, 'uni10.cnf': uni10}, ['-e', '-i', '-u', 'custom', '-t', 'uni10.cnf', 'gk256g', 'urml'], {})
    yield ('gk256k', {'gk256k.tfm': gk256k, 'uni10.cnf': uni10}, ['-e', '-i', '-u', 'custom', '-t', 'uni10.cnf', 'gk256k', 'urml'], {})
    yield ('skipjfmp_e', {'skipjfmp.tfm': skipjfmp}, ['-e', 'skipjfmp', 'rml'], {})
    yield ('skipjfmp_eO', {'skipjfmp.tfm': skipjfmp}, ['-e', '-O', 'skipjfmp', 'rml'], {})

    # Additional option combinations
    yield ('chotai_baseshift_K', {'min10.tfm': min10}, ['-C', '-b', '50', '-K', 'kana', 'min10', 'rml'], {})
    yield ('baseshift_neg', {'tmin10.tfm': tmin10}, ['-b', '-120', '-i', 'tmin10', 'rmlv'], {})
    yield ('ucs_jis', {'testnewu.tfm': testnewu}, ['-u', 'jis', 'testnewu', 'urml'], {})
    yield ('ucs_jisq_J', {'testnewu.tfm': testnewu}, ['-u', 'jisq', '-J', 'jquote', 'testnewu', 'urml'], {})
    yield ('ucs_jisq_U', {'testnewu.tfm': testnewu}, ['-u', 'jisq', '-U', 'uquote', 'testnewu', 'urml'], {})
    yield ('ucs_gb', {'testnewu.tfm': testnewu}, ['-u', 'gb', '-O', 'testnewu', 'urml'], {})
    yield ('ucs_cns', {'testnewu.tfm': testnewu}, ['-u', 'cns', '-O', 'testnewu', 'urml'], {})
    yield ('ucs_ks', {'testnewu.tfm': testnewu}, ['-u', 'ks', '-O', 'testnewu', 'urml'], {})
    yield ('ucs_bad_charset', {'testnewu.tfm': testnewu}, ['-u', 'unknown', '-O', 'testnewu', 'urml'], {})
    yield ('ucs_hankana', {'testnewu.tfm': testnewu}, ['-u', 'jis', '-H', '-K', 'hkana', 'testnewu', 'urml'], {})
    yield ('ucs_set3_O', {'testnewu.tfm': testnewu}, ['-u', 'jis', '-3', '-O', 'testnewu', 'urml'], {})
    yield ('ucs_vert_minute', {'tmin10.tfm': tmin10}, ['-u', 'jisq', '-m', 'tmin10', 'urmlv'], {})

    # Synthetic usertable with REPLACE and MOVE
    ut_rm = b'% comment\nREPLACE\t2146\t216C\nMOVE\t214A\t-0.25\t0.1\n'
    yield ('usertable_replace_move', {'min10.tfm': min10, 'rm.cnf': ut_rm}, ['-t', 'rm.cnf', 'min10', 'rml'], {})

    # Synthetic AFM with kanatume
    afm = b'StartFontMetrics 2.0\nFontBBox 0 -120 1000 880\nCH <2421> ; B 100 50 700 650\nCH <2422> ; B 120 80 880 820\nCH <213C> ; B 50 400 950 500\nCH <216C> ; B 100 600 300 850\nCH <216D> ; B 100 600 450 850\nEndFontMetrics\n'
    yield ('afm_kanatume_h', {'min10.tfm': min10, 'test.afm': afm}, ['-a', 'test.afm', '-k', '50', 'min10', 'rml'], {})
    yield ('afm_kanatume_v', {'tmin10.tfm': tmin10, 'test.afm': afm}, ['-a', 'test.afm', '-k', '50', '-m', 'tmin10', 'rmlv'], {})
    yield ('trunc_jfm_eof_ff', {'min10.tfm': min10[:40]}, ['min10', 'rml'], {})
    yield ('usertable_bad_setting_nl', {'min10.tfm': min10, 'rm.cnf': b'BADLINE\n'}, ['-t', 'rm.cnf', 'min10', 'rml'], {})
    yield ('usertable_bad_setting_raw', {'min10.tfm': min10, 'rm.cnf': b'REPLAC\x88\t1\t2\n'}, ['-t', 'rm.cnf', 'min10', 'rml'], {})
