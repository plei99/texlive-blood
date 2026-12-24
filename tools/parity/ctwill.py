"""ctwill on every CWEB file of the sources, on small programs and on damaged files."""
import cwebcases


def cases():
    return cwebcases.cases(['', '-f', '-e', '-x', '+s', '+P', '-fe', '-t'], '')
