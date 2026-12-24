"""patgen: CLI options and error handling (full interactive stdin tests run directly against ref)."""


def cases():
    for a in ([], ['a', 'b'], ['a', 'b', 'c', 'd', 'e'], ['--help'], ['--version'], ['-bogus']):
        yield 'args-' + '_'.join(a), {}, a, {}
