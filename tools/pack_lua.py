#!/usr/bin/env python3
"""Writes lib/lualibs/socket_lua.blood from tools/luasocket: LuaSocket's modules as LuaTeX contains them, compressed."""
from pathlib import Path
import zlib

ROOT = Path(__file__).resolve().parent.parent
# in the order in which they run
MODULES = 'mbox headers socket ltn12 mime url tp smtp http ftp'.split()


def array(name, data):
    """A constant with these bytes."""
    lines = ['']
    for b in data:
        if len(lines[-1]) > 145:
            lines.append('')
        lines[-1] += '%d, ' % b
    return 'const %s: [u8; %d] = [\n%s\n]\n' % (name, len(data), '\n'.join('    ' + l.rstrip() for l in lines))


def main():
    texts = [(ROOT / 'tools/luasocket' / (m + '.lua')).read_bytes() for m in MODULES]
    (ROOT / 'lib/lualibs/socket_lua.blood').write_text('''/// LuaSocket's modules in Lua, as LuaTeX contains them: Copyright 2004-2013 Diego Nehab. Written by tools/pack_lua.py from
/// tools/luasocket. Error messages show their lines, so the text is unchanged.
namespace lualibs

/// The texts of %s, in this order, with a zero after each, as a zlib stream.
%s''' % (', '.join(MODULES), array('SCRIPTS', zlib.compress(b''.join(t + b'\0' for t in texts), 9))))


if __name__ == '__main__':
    main()
