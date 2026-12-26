"""trace_asm.py [-check]: the numbers of the machine code in the files below, from the text beside them.

A line `    0x..., // label: instruction` is one word; `// ...` marks the second word of a `.quad`. Constants of the package have their values.
"""
import os, re, struct, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = ['lib/lua/trace/helpers.blood', 'lib/ccall/slots.blood']
LINE = re.compile(r'^    (\w+), // (.*)$')


def constants(where):
    k = {}
    for d in [where, os.path.dirname(where)] if where != 'lib/ccall' else [where]:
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


def renew(name, check):
    k, out, group = constants(os.path.dirname(name)), [], []
    old = open(os.path.join(ROOT, name)).read().split('\n')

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
    if out != old and check: print(name + ': numbers are out of date')
    elif out != old: open(os.path.join(ROOT, name), 'w').write('\n'.join(out))
    return out != old


if __name__ == '__main__':
    check = '-check' in sys.argv
    changed = [f for f in FILES if renew(f, check)]
    sys.exit(check and bool(changed))
