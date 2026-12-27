#!/usr/bin/env python3
"""Whether two PDF files are the same but for the numbers and places of their objects, and the numbers in names of fonts and of what pgf makes.

samepdf.py A B: tells the first difference, met on the way from the trailer. As a module: `differs(a, b)` gives it, or None.
"""
import re, sys, zlib

SPACE = b' \t\r\n\0\f'
WORD = re.compile(rb'[^\s\0()<>\[\]{}/%]+')
NAME = re.compile(rb'/[^\s\0()<>\[\]{}/%]*')
FONT = re.compile(rb'(/(?:F|pgfsmask|pgfpat)\d+)(?!\d)')
PGF = re.compile(rb'/pgf(?:smask|pat)\d+')      # these have the number of an object in their names
REF = re.compile(rb'(\d+)[ \r\n]+(\d+)[ \r\n]+R(?![A-Za-z0-9])')


class Ref(int):
    pass


class Pdf:
    def __init__(self, data):
        self.d, self.at, self.packs, self.known = data, {}, {}, {}
        self.trailer = self.table(int(re.findall(rb'startxref\s+(\d+)', data)[-1]))

    def value(self, d, i):
        """The value at i, and where it ends."""
        while True:
            while i < len(d) and d[i] in SPACE: i += 1
            if d[i:i + 1] != b'%': break
            i = d.index(b'\n', i)
        c = d[i:i + 1]
        if d[i:i + 2] == b'<<':
            out, i = {}, i + 2
            while True:
                while d[i] in SPACE: i += 1
                if d[i:i + 2] == b'>>': return out, i + 2
                k, i = self.value(d, i)
                if not isinstance(k, bytes): continue       # a document can write anything into /Info
                out[k], i = self.value(d, i)
        if c == b'[':
            out, i = [], i + 1
            while True:
                while d[i] in SPACE: i += 1
                if d[i:i + 1] == b']': return out, i + 1
                v, i = self.value(d, i)
                out.append(v)
        if c == b'(':
            depth, j = 1, i + 1
            while depth:
                x = d[j]
                if x == 92: j += 1
                elif x == 40: depth += 1
                elif x == 41: depth -= 1
                j += 1
            return ('string', d[i:j]), j
        if c == b'<':
            j = d.index(b'>', i) + 1
            return ('string', d[i:j]), j
        if c == b'/':
            m = NAME.match(d, i)
            return m.group(), m.end()
        m = REF.match(d, i)
        if m: return Ref(m.group(1)), m.end()
        m = WORD.match(d, i)
        if not m: raise ValueError(f'nothing at {i}: {d[i:i + 40]!r}')
        return ('word', m.group()), m.end()

    def stream(self, dic, i):
        """The bytes of the stream that begins after i."""
        i = self.d.index(b'stream', i) + 6
        i += 2 if self.d[i:i + 2] == b'\r\n' else 1
        n = dic[b'/Length']
        n = int((self.object(n)[0] if isinstance(n, Ref) else n)[1])
        if self.d[i + n:i + n + 11].lstrip()[:9] != b'endstream':
            # pdfTeX copies streams of damaged files with the length that they claim
            n = self.d.find(b'endstream', i) - i
            if n < 0: raise ValueError(f'a stream at {i} does not end')
        return self.d[i:i + n]

    def table(self, at):
        d = self.d
        if d[at:at + 4] == b'xref':
            i = at + 4
            while True:
                m = re.compile(rb'\s*(\d+) (\d+)\s*\n').match(d, i)
                if not m: break
                i = m.end()
                for k in range(int(m.group(2))):
                    e = d[i:i + 20]
                    i += 20
                    if e[17:18] == b'n': self.at.setdefault(int(m.group(1)) + k, (1, int(e[:10])))
            return self.value(d, d.index(b'trailer', i) + 7)[0]
        m = re.compile(rb'(\d+) 0 obj').match(d, at)
        dic, i = self.value(d, m.end())
        s = zlib.decompress(self.stream(dic, i)) if b'/Filter' in dic else self.stream(dic, i)
        w = [int(x[1]) for x in dic[b'/W']]
        index = [int(x[1]) for x in dic.get(b'/Index', [('', 0), dic[b'/Size']])]
        p = 0
        for first, count in zip(index[::2], index[1::2]):
            for k in range(count):
                f = []
                for n in w: f.append(int.from_bytes(s[p:p + n], 'big')); p += n
                if f[0]: self.at.setdefault(first + k, tuple(f))
        return dic

    def object(self, n):
        """An object, and its stream if it has one."""
        if n in self.known: return self.known[n]
        if n not in self.at: return (None, None)
        e = self.at[n]
        if e[0] == 1:
            m = re.compile(rb'\s*(\d+) \d+ obj').match(self.d, e[1])
            if not m or int(m.group(1)) != n: raise ValueError(f'object {n} is not at {e[1]}: {self.d[e[1]:e[1] + 30]!r}')
            v, i = self.value(self.d, m.end())
            r = (v, self.stream(v, i) if isinstance(v, dict) and self.d[i:i + 20].lstrip()[:6] == b'stream' else None)
        else:
            if e[1] not in self.packs:
                dic, s = self.object(e[1])
                s = zlib.decompress(s) if b'/Filter' in dic else s
                head = [int(x) for x in s[:int(dic[b'/First'][1])].split()]
                if len(head) != 2 * int(dic[b'/N'][1]): raise ValueError(f'object stream {e[1]} has another head')
                self.packs[e[1]] = (s, int(dic[b'/First'][1]), head)
            s, first, head = self.packs[e[1]]
            if e[2] * 2 >= len(head) or head[2 * e[2]] != n: raise ValueError(f'object {n} is not number {e[2]} in stream {e[1]}')
            r = (self.value(s, first + head[2 * e[2] + 1])[0], None)
        self.known[n] = r
        return r


def same_text(s, t, names):
    """Whether two streams are the same but for the names of fonts, which `names` maps, both ways."""
    try: s, t = zlib.decompress(s), zlib.decompress(t)
    except zlib.error: pass         # not compressed
    s, t = FONT.split(s), FONT.split(t)
    if s[::2] != t[::2]: return False
    return all(names[0].setdefault(k, l) == l and names[1].setdefault(l, k) == k for k, l in zip(s[1::2], t[1::2]))


def same_rows(dic, s, t):
    """Whether two pictures are the same but for the bits after the end of each row, which xdvipdfmx takes from memory."""
    n = lambda k: int(dic[k][1]) if isinstance(dic.get(k), tuple) else 0
    wide, bits = n(b'/Width') * n(b'/BitsPerComponent'), n(b'/BitsPerComponent')
    if dic.get(b'/Subtype') != b'/Image' or not 0 < bits < 8 or not wide % 8 or b'/DecodeParms' in dic: return False
    if dic.get(b'/ColorSpace') != b'/DeviceGray' and not (isinstance(dic.get(b'/ColorSpace'), list) and dic[b'/ColorSpace'][0] == b'/Indexed'): return False
    try: s, t = zlib.decompress(s), zlib.decompress(t)
    except zlib.error: return False
    row, last = (wide + 7) // 8, 255 << (-wide % 8) & 255
    if len(s) != len(t) or len(s) != row * n(b'/Height'): return False
    return all(s[i:i + row - 1] == t[i:i + row - 1] and s[i + row - 1] & last == t[i + row - 1] & last for i in range(0, len(s), row))


def differs(a, b, moved=False):
    """The first difference. `moved`: the places of destinations may be others."""
    try: x, y = Pdf(a), Pdf(b)
    except Exception as e: return f'cannot be read: {e!r}'
    keep = lambda t: {k: v for k, v in t.items() if k in (b'/Root', b'/Info', b'/ID')}
    todo, met, back = [('trailer', keep(x.trailer), keep(y.trailer))], {}, {}
    names, fonts = ({}, {}), []
    while todo or fonts:
        if not todo:
            # the pages have told which names go together
            path, v, w = fonts.pop()
            if len(v) != len(w): return f'{path}: {list(v)} and {list(w)}'
            for k in v:
                if names[0].get(k, k) not in w: return f'{path}: {list(v)} and {list(w)}, {k} is {names[0].get(k)}'
                todo.append((path[-300:] + k.decode('latin1'), v[k], w[names[0].get(k, k)]))
            continue
        path, v, w = todo.pop()
        if isinstance(v, Ref) and isinstance(w, Ref):
            if v in met or w in back:
                if met.get(v) != w: return f'{path}: object {v} was met as {met.get(v)}, now as {w}'
                continue
            met[v], back[w] = w, v
            try: (p, s), (q, t) = x.object(v), y.object(w)
            except Exception as e: return f'{path}: {e}'
            if s != t:
                if s is None or t is None or not (same_text(s, t, names) or same_rows(p, s, t)): return f'{path} ({v} and {w}): other streams'
                p, q = {k: e for k, e in p.items() if k != b'/Length'}, {k: e for k, e in q.items() if k != b'/Length'}
            todo.append((f'{path}({v}/{w})', p, q))
        elif type(v) is not type(w): return f'{path}: {str(v)[:200]} and {str(w)[:200]}'
        elif isinstance(v, dict) and path.endswith('/Font') and v and all(FONT.fullmatch(k) for k in v) and not ('/XObject/Im' in path and list(v) == list(w)) or isinstance(v, dict) and any(PGF.fullmatch(k) for k in v): fonts.append((path, v, w))
        elif isinstance(v, dict):
            if list(v) != list(w): return f'{path}: {list(v)} and {list(w)}'
            for k in v: todo.append((path[-300:] + k.decode('latin1'), v[k], w[k]))
        elif isinstance(v, list):
            if len(v) != len(w): return f'{path}: {len(v)} and {len(w)} items'
            for i in range(len(v)): todo.append((f'{path[-300:]}[{i}]', v[i], w[i]))
        elif isinstance(v, bytes) and isinstance(w, bytes) and path.endswith('/Name') and FONT.fullmatch(v) and FONT.fullmatch(w):
            # the name of a bitmap font, or in an included file its own name, which says nothing about ours
            if v == w and '/XObject/' in path: continue
            if names[0].setdefault(v, w) != w or names[1].setdefault(w, v) != v: return f'{path}: {v} and {w}'
        elif moved and re.search(r'/D\[[2-5]\]$', path): continue
        elif v != w: return f'{path}: {str(v)[:200]} and {str(w)[:200]}'
    return None


if __name__ == '__main__':
    r = differs(*(open(f, 'rb').read() for f in sys.argv[1:3]))
    print(r or 'the same')
    sys.exit(r is not None)
