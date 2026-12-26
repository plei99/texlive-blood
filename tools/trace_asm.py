"""trace_asm.py [-check]: the numbers of the machine code in lib/lua/trace/helpers.blood, from the text beside them.

A line `    0x..., // label: instruction` is one word; `// ...` marks the second word of a `.quad`. Constants of the package have their values.
"""
import os, re, struct, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILE = os.path.join(ROOT, 'lib/lua/trace/helpers.blood')
LINE = re.compile(r'^    (\w+), // (.*)$')


def constants():
    k = {}
    for d in ('lib/lua', 'lib/lua/trace'):
        for f in sorted(os.listdir(os.path.join(ROOT, d))):
            if f.endswith('.blood'):
                for m in re.finditer(r'^(?:pub )?const ([A-Z]\w*): \w+ = (\w+)$', open(os.path.join(ROOT, d, f)).read(), re.M):
                    if m[2][0].isdigit(): k[m[1]] = m[2].replace('_', '')
    return k


def assemble(lines, k):
    text = '.text\n'
    for t in lines:
        if t == '...': continue
        # a label belongs to this list
        t = re.sub(r'\b[A-Z][A-Z0-9_]+\b', lambda m: k.get(m[0], m[0]), t)
        text += re.sub(r'^(\w+): ', r'\1:\n', t) + '\n'
    with tempfile.TemporaryDirectory() as d:
        s, o = os.path.join(d, 'a.s'), os.path.join(d, 'a.o')
        open(s, 'w').write(text)
        subprocess.run(['clang', '-arch', 'arm64', '-c', s, '-o', o], check=True)
        out = subprocess.run(['otool', '-X', '-t', o], check=True, capture_output=True, text=True).stdout
    return [int(w, 16) for l in out.splitlines() for w in l.split()[1:]]


def main(argv):
    k, out, group = constants(), [], []
    old = open(FILE).read().split('\n')

    def close():
        if not group: return
        words = assemble([t for _, t in group], k)
        if len(words) != len(group): sys.exit('%d words for %d lines, from line %d on' % (len(words), len(group), group[0][0] + 1))
        for (i, t), w in zip(group, words): out[i] = '    0x%08X, // %s' % (w, t)
        head = max(i for i in range(group[0][0]) if '[u32; ' in out[i])
        out[head] = re.sub(r'\[u32; \d+\]', '[u32; %d]' % len(words), out[head])
        group.clear()

    for i, l in enumerate(old):
        out.append(l)
        m = LINE.match(l)
        if m: group.append((i, m[2]))
        elif l == ']': close()
    if '-check' in argv: return out != old and print('helpers.blood: numbers are out of date') is None
    open(FILE, 'w').write('\n'.join(out))


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
