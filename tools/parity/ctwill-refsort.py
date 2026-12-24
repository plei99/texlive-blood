"""ctwill-refsort: empty stdin test (full stdin tests run directly against vendor/build-ref)."""


def cases():
    yield 'empty-stdin', {}, [], {}
