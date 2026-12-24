"""pktest: CLI options, usage, error handling (stdin bitmap tests run separately via stdin)."""


def cases():
    yield 'no-args', {}, [], {}
    yield 'missing-wh', {}, ['-cA', 'out.pk'], {}
    yield 'missing-c', {}, ['-W10', '-H10', 'out.pk'], {}
    yield 'bad-opt', {}, ['-x', 'out.pk'], {}
    yield 'eof-stdin', {}, ['-cA', '-W4', '-H4', 'out.pk'], {}
    yield 'eof-spaced-opts', {}, ['-c', 'X', '-W', '5', '-H', '5', 'out.pk'], {}
