"""ctangle on every CWEB file of the sources, on small programs and on damaged files."""
import cwebcases


def cases():
    return cwebcases.cases(['', '-b', '-h', '-p', '-s', '-bhp', '+s', '-l', '+c', '-c'], '')
