#!/usr/bin/env python3
"""Clones what search.py found and looks for the long documents in it.

fetch.py [--found FILE] [-o OUT.json] [--least KB] [-j N]
A document is a .tex file with \\documentclass; its length is that of all .tex files it reads, without comments. Two of each
repository are taken at most (--most), and none that shares much with one before. Nothing of what is cloned is run.
"""
import argparse, concurrent.futures, json, os, re, shutil, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WHERE = os.path.join(ROOT, 'vendor/documents')
ENV = dict(os.environ, GIT_LFS_SKIP_SMUDGE='1', GIT_TERMINAL_PROMPT='0', GIT_CONFIG_NOSYSTEM='1')
READS = re.compile(r'\\(?:input|include|subfile|subfileinclude|InputIfFileExists|loadchapter)\s*\{\s*([^}#\\]+?)\s*\}|\\input\s+([^\s{}\\]+)|\\(?:sub)?(?:import|inputfrom|includefrom)\*?\{([^}]*)\}\{([^}]*)\}')
OLD = re.compile(r'(^|/)(old|backup|bak|archive|template|templates|examples?|drafts?|\.git)(/|$)', re.I)


def text(path, known):
    if path not in known:
        try: s = open(path, 'rb').read().decode('utf-8', 'replace') if os.path.getsize(path) < 2e7 else ''
        except OSError: s = ''
        known[path] = re.sub(r'(?<!\\)%.*', '', s)
    return known[path]


def reaches(main, known):
    """The .tex files a document reads."""
    top, met, todo = os.path.dirname(main), [], [(main, os.path.dirname(main))]
    while todo:
        f, here = todo.pop()
        f = os.path.normpath(f)
        if f in met: continue
        met.append(f)
        for a, b, c, d in READS.findall(text(f, known)):
            name = a or b or os.path.join(c, d)
            for base in dict.fromkeys((here, top, os.path.dirname(f))):
                p = next((q for q in (os.path.join(base, name + '.tex'), os.path.join(base, name)) if os.path.isfile(q)), None)
                if p: todo.append((p, os.path.dirname(p) if c else here)); break
    return met


def engine(main, files, known):
    raw = open(main, 'rb').read(3000).decode('utf-8', 'replace')
    m = re.search(r'%\s*!\s*TEX\s+(?:TS-)?program\s*=\s*(\w+)', raw, re.I)
    if m and m.group(1).lower() in ('xelatex', 'lualatex', 'pdflatex'): return m.group(1).lower()
    d = os.path.dirname(main)
    local = ''.join(text(os.path.join(d, f), known) for f in os.listdir(d) if f.endswith(('.cls', '.sty')) and os.path.splitext(f)[0] in text(main, known))
    s = text(main, known) + local + ''.join(text(f, known)[:20000] for f in files[:40])
    if re.search(r'\\(directlua|luaexec|setmainjfont)|\{(luacode|luatexja[^}]*|luatextra)\}', s): return 'lualatex'
    if re.search(r'\{[^}]*\b(fontspec|xeCJK|polyglossia|unicode-math|xltxtra|mathspec|ctex|xunicode)\b[^}]*\}|\\documentclass[^{]*\{(ctex\w*|elegantbook)\}|\\setmainfont', s):
        make = ''.join(text(os.path.join(d, f), {}) for f in os.listdir(d) if f in ('Makefile', 'makefile', 'latexmkrc', '.latexmkrc', 'README.md'))
        return 'lualatex' if re.search(r'lualatex|pdf_mode\s*=\s*4', make) and 'xelatex' not in make else 'xelatex'
    return 'pdflatex'


def again(name, commit):
    """The folder of a repository as it was at a commit; cloned if it isn't there."""
    d = os.path.join(WHERE, name.replace('/', '__'))
    if os.path.isdir(d): return d
    new = '%s.%d' % (d, os.getpid())
    git = lambda *a: subprocess.run(['git', '-c', 'core.hooksPath=/dev/null', '-c', 'core.symlinks=false', '-C', new, *a], env=ENV, check=True, capture_output=True, timeout=900)
    os.makedirs(new)
    try:
        git('init', '-q')
        git('fetch', '-q', '--depth', '1', 'https://github.com/%s.git' % name, commit)
        git('checkout', '-q', 'FETCH_HEAD')
        shutil.rmtree(new + '/.git')
        if not os.path.isdir(d): os.rename(new, d)
    finally: shutil.rmtree(new, True)
    open(d + '.commit', 'w').write(commit)
    return d


def look(name, info, least, most=2):
    d = os.path.join(WHERE, name.replace('/', '__'))
    if not os.path.isdir(d):
        p = subprocess.run(['git', '-c', 'core.hooksPath=/dev/null', '-c', 'core.symlinks=false', 'clone', '-q', '--depth', '1', 'https://github.com/%s.git' % name, d], env=ENV, capture_output=True, text=True, timeout=900)
        if p.returncode: shutil.rmtree(d, True); return name, p.stderr.strip()[-200:]
        commit = subprocess.run(['git', '-C', d, 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
        open(d + '.commit', 'w').write(commit)
        shutil.rmtree(os.path.join(d, '.git'))
    commit = open(d + '.commit').read()
    known, mains = {}, []
    for top, dirs, files in os.walk(d):
        dirs[:] = [x for x in dirs if x != '.git']
        for f in files:
            p = os.path.join(top, f)
            if f.endswith('.tex') and '\\begin{document}' in text(p, known) and ('\\documentclass' in text(p, known) or any('\\documentclass' in text(q, known) for q in reaches(p, known)[1:])): mains.append(p)
    found = []
    for m in mains:
        r = reaches(m, known)
        found.append((sum(len(known[f].encode()) for f in r) * (0.5 if OLD.search(os.path.relpath(m, d)) else 1), m, r))
    found.sort(key=lambda x: (-x[0], len(x[1]), x[1]))
    out, out_files = [], set()
    for size, m, r in found:
        if size < least * 1000 or len(out) == most: break
        if len(out_files & set(r)) > 0.2 * len(r) or any(x['kb'] == round(size / 1000) for x in out): continue
        out_files |= set(r)
        out.append({'repo': name, 'commit': commit, 'main': os.path.relpath(m, d), 'engine': engine(m, r, known), 'kb': round(size / 1000), 'files': len(r), 'stars': info['stars'], 'licence': info['licence'], 'about': info['about']})
    if not out: shutil.rmtree(d, True); os.remove(d + '.commit')
    return name, out


def main():
    a = argparse.ArgumentParser(); a.add_argument('--found', default=ROOT + '/build/corpus/found.json'); a.add_argument('-o', default=ROOT + '/build/corpus/documents.json')
    a.add_argument('--least', type=int, default=250); a.add_argument('--disk', type=int, default=400, help='the most MB of a repository'); a.add_argument('-j', type=int, default=12); a.add_argument('--most', type=int, default=2, help='documents of one repository')
    a = a.parse_args()
    found = json.load(open(a.found))
    done = json.load(open(a.o)) if os.path.exists(a.o) else {}
    want = sorted((k for k, v in found.items() if v['tex'] >= a.least * 1000 and v['disk'] < a.disk * 1000 and k not in done), key=lambda k: (-min(found[k]['stars'], 50), k))
    print(len(want), 'to look at', flush=True)
    with concurrent.futures.ThreadPoolExecutor(a.j) as pool:
        jobs = {pool.submit(look, k, found[k], a.least, a.most): k for k in want}
        for i, j in enumerate(concurrent.futures.as_completed(jobs)):
            try: name, out = j.result()
            except Exception as e: name, out = jobs[j], repr(e)[:200]
            done[name] = out
            if i % 20 == 0 or i + 1 == len(want):
                json.dump(done, open(a.o, 'w'), indent=0, ensure_ascii=False)
                print('%d of %d, %d documents' % (i + 1, len(want), sum(len(v) for v in done.values() if isinstance(v, list))), flush=True)


if __name__ == '__main__': main()
