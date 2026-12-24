"""C front end: run clang, slim its JSON AST, parse C types and compute record layouts.

A translation unit (TU) becomes a picklable `Unit`. Nothing here knows about Blood.
"""
import json
import os
import re
import subprocess

# clang's JSON omits the member path of offsetof(), so spell it as address arithmetic instead.
EXTRA_FLAGS = [
    '-D_FORTIFY_SOURCE=0', '-w', '-O0', '-Wno-everything',
    # Portable C paths instead of intrinsics and inline assembly.
    '-U__ARM_NEON', '-U__ARM_NEON__', '-U__ARM_FEATURE_CRC32', '-DPNG_ARM_NEON_OPT=0', '-DNO_ASM', '-U__SIZEOF_INT128__',
    '-D__builtin_offsetof(t,d)=((__SIZE_TYPE__)&((t*)0)->d)',
]

VOID = ('void',)
BOOL = ('bool',)
CHAR = ('int', 8, True)
INT = ('int', 32, True)
UINT = ('int', 32, False)
LONG = ('int', 64, True)
ULONG = ('int', 64, False)
DOUBLE = ('flt', 64)

BASE = {
    'void': VOID, '_Bool': BOOL, 'bool': BOOL,
    'char': CHAR, 'signed char': CHAR, 'unsigned char': ('int', 8, False),
    'short': ('int', 16, True), 'unsigned short': ('int', 16, False),
    'int': INT, 'unsigned int': UINT, 'long': LONG, 'unsigned long': ULONG,
    'long long': LONG, 'unsigned long long': ULONG,
    'float': ('flt', 32), 'double': DOUBLE, 'long double': DOUBLE,
    '__int128': ('int', 128, True), 'unsigned __int128': ('int', 128, False),
    '__builtin_va_list': ('ptr', CHAR), 'wchar_t': INT,
    'char16_t': ('int', 16, False), 'char32_t': UINT,
}
WORDS = {'void', '_Bool', 'bool', 'char', 'signed', 'unsigned', 'short', 'int', 'long', 'float',
         'double', '__int128'}
QUALS = {'const', 'volatile', 'restrict', '__restrict', '_Nonnull', '_Nullable', '_Null_unspecified',
         '__unaligned', '_Atomic', 'register', '_Noreturn', 'noexcept'}

TOKEN = re.compile(r'\s*(?:(\((?:unnamed|anonymous)[^()]*\))|([A-Za-z_$][\w$]*(?:::\((?:unnamed|anonymous)[^()]*\))?)|(\d+)|(\.\.\.)|(.))')


class Err(Exception):
    pass


def tokenize(s):
    out, i = [], 0
    s = s.strip()
    while i < len(s):
        m = TOKEN.match(s, i)
        if not m:
            break
        out.append(m.group(1) or m.group(2) or m.group(3) or m.group(4) or m.group(5))
        i = m.end()
    return out


class Types:
    """Type names and layouts of one TU."""

    def __init__(self):
        self.typedefs = {}   # name -> type string (or resolved tuple)
        self.tags = {}       # tag name -> record/enum id
        self.locs = {}       # "file:line:col" -> record/enum id
        self.records = {}    # id -> dict(kind, name, fields=[dict], complete)
        self.enums = {}      # id -> underlying type
        self.alias = {}      # id of a forward declaration -> id of the definition
        self.cache = {}
        self.layouts = {}
        self.fields = {}     # field decl id -> (record id, index)

    # ---- type strings -------------------------------------------------------------------------
    def parse(self, s):
        t = self.cache.get(s)
        if t is None:
            toks = tokenize(s)
            t, i = self._type(toks, 0)
            if i != len(toks):
                raise Err('type %r: leftover %r' % (s, toks[i:]))
            self.cache[s] = t
        return t

    def _skip_attr(self, tk, i):
        while i < len(tk):
            if tk[i] in QUALS:
                i += 1
            elif tk[i] == '__attribute__':
                i, depth = i + 1, 0
                while True:
                    depth += (tk[i] == '(') - (tk[i] == ')')
                    i += 1
                    if depth == 0:
                        break
            else:
                break
        return i

    def _type(self, tk, i):
        base, i = self._base(tk, i)
        wrap, i = self._declarator(tk, i)
        return wrap(base), i

    def _base(self, tk, i):
        words, res = [], None
        while i < len(tk):
            i = self._skip_attr(tk, i)
            if i >= len(tk):
                break
            t = tk[i]
            if t in WORDS:
                words.append(t)
                i += 1
            elif words or res is not None:
                break
            elif t in ('struct', 'union', 'enum'):
                res = self._tag(tk[i + 1])
                i += 2
            elif t.startswith('(unnamed') or t.startswith('(anonymous'):
                res = self._tag(t)
                i += 1
            elif t in ('typeof', '__typeof__', '__typeof'):
                depth, i = 0, i + 1          # clang resolves it everywhere but behind a pointer
                while True:
                    depth += (tk[i] == '(') - (tk[i] == ')')
                    i += 1
                    if depth == 0:
                        break
                res = ('opaque',)
            elif re.match(r'[A-Za-z_$]', t):
                res = self._named(t)
                i += 1
            else:
                break
        if words:
            return self._words(words), i
        if res is None:
            raise Err('no base type in %r' % (tk,))
        return res, i

    def _words(self, w):
        uns = 'unsigned' in w
        if '__int128' in w:
            return ('int', 128, not uns)
        if 'char' in w:
            return ('int', 8, not uns)
        if 'short' in w:
            return ('int', 16, not uns)
        if 'double' in w:
            return DOUBLE
        if 'float' in w:
            return ('flt', 32)
        if 'void' in w:
            return VOID
        if '_Bool' in w or 'bool' in w:
            return BOOL
        return ('int', 64 if 'long' in w else 32, not uns)

    def _tag(self, name):
        m = re.search(r' at (.*):(\d+):(\d+)\)', name)
        if m:
            key = '%s:%s:%s' % m.groups()
            rid = self.locs.get(key)
        else:
            rid = self.tags.get(name)
        if rid is None:
            return ('rec', 'incomplete ' + name)
        return self.enums[rid] if rid in self.enums else ('rec', rid)

    def _named(self, name):
        if name in BASE:
            return BASE[name]
        if '::' in name or '(' in name:
            return self._tag(name)
        td = self.typedefs.get(name)
        if td is None:
            if name in self.tags:
                return self._tag(name)
            raise Err('unknown type name %r' % name)
        if isinstance(td, str):
            td = self.parse(td)
            self.typedefs[name] = td
        return td

    def _declarator(self, tk, i):
        """Parse an abstract declarator; return a function from base type to full type."""
        ptrs = 0
        while i < len(tk):
            j = self._skip_attr(tk, i)
            if j < len(tk) and tk[j] in ('*', '^'):
                ptrs += 1
                i = j + 1
            else:
                i = j
                break
        inner = None
        if i < len(tk) and tk[i] == '(' and i + 1 < len(tk):
            j = self._skip_attr(tk, i + 1)
            if j < len(tk) and tk[j] in ('*', '^', '(') or (j < len(tk) and tk[j] == '['):
                inner, i = self._declarator(tk, i + 1)
                if tk[i] != ')':
                    raise Err('expected ) in %r' % (tk,))
                i += 1
        suffix = []
        while i < len(tk):
            i = self._skip_attr(tk, i)
            if i >= len(tk):
                break
            if tk[i] == '[':
                j = i + 1
                while tk[j] in QUALS or tk[j] == 'static':
                    j += 1
                if tk[j] == ']':
                    suffix.append(('arr', None))
                    i = j + 1
                elif tk[j].isdigit() and tk[j + 1] == ']':
                    suffix.append(('arr', int(tk[j])))
                    i = j + 2
                else:
                    while tk[j] != ']':
                        j += 1
                    suffix.append(('arr', 'vla'))
                    i = j + 1
            elif tk[i] == '(':
                params, variadic, i = self._params(tk, i + 1)
                suffix.append(('fn', params, variadic))
            else:
                break

        def wrap(t):
            for _ in range(ptrs):
                t = ('ptr', t)
            for s in reversed(suffix):
                t = ('arr', t, s[1]) if s[0] == 'arr' else ('fn', t, s[1], s[2])
            return inner(t) if inner else t
        return wrap, i

    def _params(self, tk, i):
        ps, variadic = [], False
        i = self._skip_attr(tk, i)
        if tk[i] == ')':
            return None, False, i + 1        # no prototype
        while True:
            i = self._skip_attr(tk, i)
            if tk[i] == '...':
                variadic = True
                i += 1
            else:
                t, i = self._type(tk, i)
                if t != VOID:
                    if t[0] == 'arr':
                        t = ('ptr', t[1])
                    elif t[0] == 'fn':
                        t = ('ptr', t)
                    ps.append(t)
            if tk[i] == ')':
                return tuple(ps), variadic, i + 1
            if tk[i] != ',':
                raise Err('params %r at %d' % (tk, i))
            i += 1

    # ---- layout -------------------------------------------------------------------------------
    def size(self, t):
        return self.size_align(t)[0]

    def size_align(self, t):
        k = t[0]
        if k == 'int':
            return t[1] // 8, t[1] // 8
        if k == 'bool' or k == 'void' or k == 'fn':
            return 1, 1
        if k == 'flt':
            return t[1] // 8, t[1] // 8
        if k == 'ptr':
            return 8, 8
        if k == 'arr':
            s, a = self.size_align(t[1])
            if t[2] == 'vla':
                raise Err('vla size')
            return s * (t[2] or 0), a
        if k == 'rec':
            lay = self.layout(t[1])
            return lay['size'], lay['align']
        raise Err('size of %r' % (t,))

    def record(self, rid):
        while rid in self.alias:
            rid = self.alias[rid]
        return self.records[rid]

    def layout(self, rid):
        while rid in self.alias:
            rid = self.alias[rid]
        lay = self.layouts.get(rid)
        if lay:
            return lay
        r = self.records.get(rid)
        if r is None or not r['complete']:
            raise Err('incomplete record %s' % rid)
        bitpos, align, size, out = 0, 1, 0, []
        union = r['kind'] == 'union'
        for f in r['fields']:
            t = self.parse(f['type'])
            s, a = self.size_align(t)
            if r['packed']:
                a = 1
            a = max(a, f.get('align', 1))
            if union:
                bitpos = 0
            w = f.get('width')
            if w is None:
                bitpos = (bitpos + 7) // 8 * 8
                off = (bitpos // 8 + a - 1) // a * a
                out.append((off, t, None))
                bitpos = (off + s) * 8
                align = max(align, a)
            elif w == 0:
                bitpos = (bitpos + s * 8 - 1) // (s * 8) * (s * 8)
                out.append((0, t, (0, 0)))
            else:
                unit = s * 8
                if not r['packed'] and bitpos // unit != (bitpos + w - 1) // unit:
                    bitpos = (bitpos + unit - 1) // unit * unit
                off = bitpos // unit * s
                out.append((off, t, (bitpos - off * 8, w)))
                bitpos += w
                align = max(align, a)
            size = max(size, (bitpos + 7) // 8)
        align = max(align, r.get('align', 1))
        lay = {'size': (size + align - 1) // align * align, 'align': align, 'fields': out}
        self.layouts[rid] = lay
        return lay


class Unit:
    """One parsed TU: slim declarations plus its type tables."""

    def __init__(self, path):
        self.path = path
        self.types = Types()
        self.funcs = {}      # name -> function dict (definitions)
        self.protos = {}     # name -> type string of any declaration
        self.vars = {}       # name -> dict(type, init, static, extern)
        self.enumvals = {}   # enum constant id -> value
        self.cwd = ''
        self.maps = {}       # file -> [(line after a #line directive, its number, its file)]

    def presumed(self, file, line):
        """The position clang prints in type names, which honours #line directives."""
        m = self.maps.get(file)
        if m is None:
            m = self.maps[file] = []
            try:
                with open(os.path.join(self.cwd, file), encoding='latin-1') as f:
                    for i, ln in enumerate(f, 1):
                        g = re.match(r'\s*#\s*(?:line\s+)?(\d+)(?:\s+"(.*?)")?', ln) if '#' in ln else None
                        if g:
                            name = g.group(2) if g.group(2) is not None else m[-1][2] if m else file
                            m.append((i + 1, int(g.group(1)), name))
            except OSError:
                pass
        best = None
        for e in m:
            if e[0] > line:
                break
            best = e
        return (file, line) if best is None else (best[2], best[1] + line - best[0])


LOC_KEYS = ('spellingLoc', 'expansionLoc')
KEEP = ('kind', 'name', 'opcode', 'castKind', 'value', 'storageClass', 'init', 'isPostfix', 'hasElse',
        'hasInit', 'hasVar', 'isArrow', 'inline', 'tagUsed', 'completeDefinition', 'isBitfield',
        'targetLabelDeclId', 'declId', 'referencedMemberDecl', 'id', 'variadic', 'explicitlyDefaulted')


def slim(n, state):
    """Copy the fields we use, tracking clang's delta-encoded locations."""
    if not isinstance(n, dict):
        return n
    out = {}

    def see(loc):
        for k in LOC_KEYS:
            if k in loc:
                see(loc[k])
        if 'file' in loc:
            state[0] = loc['file']
        if 'line' in loc:
            state[1] = loc['line']
        return (state[0], state[1], loc.get('col')) if 'col' in loc else None
    for k, v in n.items():
        if k == 'loc':
            exp = v.get('expansionLoc')
            pos = see(v)
            if exp and pos is None:
                pos = (state[0], state[1], exp.get('col'))
            out['pos'] = pos
        elif k == 'range':
            b = v.get('begin', {})
            p = see(b)
            if p is None and 'expansionLoc' in b:
                p = (state[0], state[1], b['expansionLoc'].get('col'))
            out['beg'] = p
            see(v.get('end', {}))
        elif k == 'type' or k == 'argType' or k == 'computeLHSType' or k == 'computeResultType':
            out[k] = v.get('desugaredQualType') or v.get('qualType')
            if k == 'type' and 'desugaredQualType' in v:
                out['sugar'] = v.get('qualType')
        elif k == 'referencedDecl':
            out['ref'] = {'id': v['id'], 'kind': v['kind'], 'name': v.get('name'),
                          'type': (v.get('type') or {}).get('desugaredQualType') or (v.get('type') or {}).get('qualType')}
        elif k == 'decl' or k == 'ownedTagDecl':
            out[k] = v['id']
        elif k == 'inner':
            out['inner'] = [slim(c, state) for c in v]
            out['inner'] = [c for c in out['inner'] if not c.get('kind', '').endswith('Comment')]
        elif k == 'array_filler':
            out['array_filler'] = [slim(c, state) for c in v]
        elif k == 'field' and isinstance(v, dict):
            out['field'] = v['id']
        elif k in KEEP:
            out[k] = v
    if out.get('kind') in ('ExprWithCleanups', 'MaterializeTemporaryExpr'):
        return out['inner'][0]
    return out


def const_int(n):
    """Integer value clang already folded, or a tiny evaluator for field widths and enum values."""
    k = n['kind']
    if k == 'ConstantExpr' and 'value' in n:
        return int(n['value'])
    if k in ('IntegerLiteral', 'CharacterLiteral'):
        return int(n['value'])
    if k in ('ParenExpr', 'ConstantExpr', 'ImplicitCastExpr', 'CStyleCastExpr'):
        return const_int(n['inner'][0])
    if k == 'UnaryOperator' and n['opcode'] == '-':
        return -const_int(n['inner'][0])
    raise Err('constant %s' % k)


def add_record(u, n):
    ty = u.types
    if n['kind'] == 'EnumDecl':
        val, neg, big = -1, False, False
        for c in n.get('inner', []):
            if c['kind'] != 'EnumConstantDecl':
                continue
            init = [x for x in c.get('inner', []) if 'Comment' not in x['kind'] and 'Attr' not in x['kind']]
            val = const_int(init[0]) if init else val + 1
            u.enumvals[c['id']] = val
            neg |= val < 0
            big |= val > 0xffffffff or val < -0x80000000
        ty.enums[n['id']] = ('int', 64 if big else 32, neg)
        ident = n['id']
    else:
        for c in n.get('inner', []):
            if c['kind'] in ('RecordDecl', 'EnumDecl'):
                add_record(u, c)
        old = ty.tags.get(n.get('name'))
        prev = ty.records.get(old)
        if not n.get('completeDefinition') and prev:
            return
        rec = {'kind': n.get('tagUsed'), 'name': n.get('name'), 'fields': [], 'packed': False,
               'complete': bool(n.get('completeDefinition')), 'align': 1}
        for c in n.get('inner', []):
            if c['kind'] == 'PackedAttr':
                rec['packed'] = True
            elif c['kind'] == 'AlignedAttr' and c.get('inner'):
                rec['align'] = const_int(c['inner'][0]) if 'kind' in c['inner'][0] else 16      # bare `aligned`
            elif c['kind'] == 'MaxFieldAlignmentAttr':
                rec['packed'] = True
            elif c['kind'] == 'FieldDecl':
                f = {'id': c['id'], 'name': c.get('name', ''), 'type': c['type']}
                kids = [x for x in c.get('inner', []) if 'Comment' not in x['kind']]
                if c.get('isBitfield'):
                    f['width'] = const_int(kids[0])
                for x in kids:
                    if x['kind'] == 'AlignedAttr' and x.get('inner'):
                        f['align'] = const_int(x['inner'][0])
                ty.fields[c['id']] = (n['id'], len(rec['fields']))
                rec['fields'].append(f)
        ty.records[n['id']] = rec
        if prev and not prev['complete']:
            ty.alias[old] = n['id']         # typedefs made from the forward declaration
        ident = n['id']
    if n.get('name'):
        ty.tags[n['name']] = ident
    for at in (n.get('pos'), n.get('beg')):
        if at:
            ty.locs.setdefault('%s:%s:%s' % (u.presumed(at[0], at[1]) + (at[2],)), ident)


def find_decl(n):
    if 'ownedTagDecl' in n:
        return n['ownedTagDecl']
    if n['kind'] in ('RecordType', 'EnumType'):
        return n.get('decl')
    for c in n.get('inner', []):
        if c['kind'] in ('ElaboratedType', 'RecordType', 'EnumType'):
            r = find_decl(c)
            if r:
                return r
    return None


def add_typedef(u, n):
    ty = u.types
    name = n['name']
    s = n['type']
    rid = find_decl(n)
    if rid and (rid in ty.records or rid in ty.enums) and '*' not in s and '[' not in s and '(*' not in s:
        rec = ty.records.get(rid)
        if rec is not None and not rec['name']:
            rec['name'] = name
        ty.typedefs[name] = ty.enums[rid] if rid in ty.enums else ('rec', rid)
        if name not in ty.tags and (rec is None or rec['name'] == name):
            ty.tags[name] = rid
        return
    if s == name:
        return
    ty.typedefs[name] = s


def local_types(u, n):
    """Register records, enums and typedefs declared inside a function body."""
    for c in n.get('inner', []):
        k = c.get('kind')
        if k in ('RecordDecl', 'EnumDecl'):
            add_record(u, c)
        elif k == 'TypedefDecl':
            add_typedef(u, c)
        elif k is not None and 'inner' in c:
            local_types(u, c)


def parse_unit(cwd, args, path):
    """`args` is the original compile command minus the compiler, -c and -o."""
    cmd = ['clang'] + args + EXTRA_FLAGS + ['-fsyntax-only', '-Xclang', '-ast-dump=json', path]
    p = subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if p.returncode != 0:
        raise Err('clang failed on %s:\n%s' % (path, p.stderr.decode()[-3000:]))
    raw = json.loads(p.stdout)
    u = Unit(os.path.normpath(os.path.join(cwd, path)))
    u.cwd = cwd
    state = ['', 0]
    local = set()               # functions some declaration calls static: later ones need not repeat it
    for r in raw['inner']:
        n = slim(r, state)
        r.clear()
        k = n['kind']
        if k in ('RecordDecl', 'EnumDecl'):
            add_record(u, n)
        elif k == 'TypedefDecl':
            add_typedef(u, n)
        elif k == 'FunctionDecl':
            name = n['name']
            if n.get('storageClass') == 'static':
                local.add(name)
            body = [c for c in n.get('inner', []) if c['kind'] == 'CompoundStmt']
            asm = [c for c in n.get('inner', []) if c['kind'] == 'AsmLabelAttr']
            if name not in u.protos or '()' in u.protos[name] or body:
                u.protos[name] = n['type']
            if body:
                local_types(u, body[0])
                u.funcs[name] = {
                    'name': name, 'type': n['type'], 'static': name in local,
                    'inline': bool(n.get('inline')), 'body': body[0], 'pos': n.get('pos'),
                    'params': [c for c in n['inner'] if c['kind'] == 'ParmVarDecl'],
                    'noreturn': any('NoReturn' in c['kind'] for c in n['inner'])}
        elif k == 'VarDecl':
            name = n['name']
            init = [c for c in n.get('inner', []) if 'Attr' not in c['kind'] and 'Comment' not in c['kind']] if 'init' in n else []
            v = u.vars.get(name)
            nv = {'name': name, 'type': n['type'], 'init': init[0] if init else None,
                  'static': n.get('storageClass') == 'static' or (v or {}).get('static', False),
                  'extern': n.get('storageClass') == 'extern' and not init}
            if v is None:
                u.vars[name] = nv
            else:
                if nv['init'] or (v['extern'] and not nv['extern']) or '[]' in v['type']:
                    if v['init'] and not nv['init']:
                        nv['init'] = v['init']
                    nv['extern'] = v['extern'] and nv['extern']
                    if '[]' in nv['type']:
                        nv['type'] = v['type']
                    u.vars[name] = nv
    return u
