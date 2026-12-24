"""Real and damaged fonts, which the parity cases of the font programs share."""
import glob, os, random, subprocess
from run import BINS, ROOT

DIST = os.path.join(ROOT, 'texlive-release/texmf-dist/fonts')
WEB = os.path.join(ROOT, 'vendor/texlive-20260301-source/texk/web2c')


def read(p):
    with open(p, 'rb') as f:
        return f.read()


def pick(pattern, n):
    """About `n` files that match, spread evenly over the distribution."""
    every = sorted(glob.glob(os.path.join(DIST, pattern), recursive=True))
    return every[::max(1, len(every) // n)]


def damaged(data, seed, n):
    """Copies of `data` with a few bytes changed, some cut short or made longer."""
    r = random.Random(seed)
    for i in range(n):
        b = bytearray(data)
        for _ in range(r.choice((1, 2, 5, 20))):
            b[r.randrange(len(b) if i % 3 else min(len(b), 200))] = r.choice((0, 1, 127, 128, 129, 255, r.randrange(256)))
        if i % 10 == 8:
            b = b[:r.randrange(len(b))]
        if i % 10 == 9:
            b += b'junk'
        yield bytes(b)


def release(program, files, args):
    """What the official program makes of `files`."""
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        for n, data in files.items():
            with open(os.path.join(d, n), 'wb') as f:
                f.write(data)
        e = dict(os.environ, PATH=BINS[0] + ':/usr/bin:/bin')
        return subprocess.run([os.path.join(BINS[0], program)] + args, cwd=d, env=e, capture_output=True).stdout
