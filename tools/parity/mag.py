"""mag: font sizes, magsteps, inverse mode, custom DPI, edge cases, and invalid options."""


def cases():
    yield 'basic-default', {}, ['-2', '0', '0.5', '1', '2', '3', '4', '5'], {}
    yield 'basic-r240', {}, ['-R240', '-2', '0', '0.5', '1'], {}
    yield 'basic-r-space', {}, ['-R', '600', '0', '0.5', '1', '2'], {}
    yield 'inv-240', {}, ['-r', '-R240', '167', '240', '263', '288'], {}
    yield 'inv-300', {}, ['-r', '300', '329', '360', '432', '518', '622', '746', '150', '250'], {}
    yield 'inv-combined', {}, ['-rR240', '167', '240', '263', '288', '345', '500', '1000'], {}
    yield 'inv-fractional', {}, ['-r', '310', '315', '320', '325', '335', '340', '350', '200', '100'], {}
    yield 'neg-and-frac', {}, ['-3.5', '-1.5', '-0.5', '0.0', '0.25', '1.75', '10'], {}
    yield 'large-list', {}, [str(i * 0.5) for i in range(-10, 21)], {}
    yield 'inv-large-list', {}, ['-r'] + [str(100 + i * 17) for i in range(50)], {}
    for a in ([], ['-x'], ['-R'], ['--help']):
        yield 'err-' + '_'.join(a), {}, a, {}
