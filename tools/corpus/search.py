#!/usr/bin/env python3
"""Searches GitHub for repositories with long TeX documents, by the bytes of TeX in them.

search.py [-o OUT.json] [--least KB]        needs `gh`, logged in
Every query is asked in several slices, as GitHub gives no more than 1000 answers to one.
"""
import argparse, json, subprocess, sys, time

WHAT = ['phd thesis', 'phd dissertation', 'doctoral thesis', 'doctoral dissertation', 'thesis latex', 'dissertation', 'habilitation', 'these doctorat', 'tesis doctoral', 'tese doutorado', 'dissertation promotion', 'proefschrift', 'tesi dottorato',
        'master thesis', 'bachelor thesis', 'textbook', 'open textbook', 'book latex', 'lecture notes', 'course notes', 'monograph', 'reference manual', 'handbook', 'user guide latex', 'specification latex',
        'mathematics notes', 'algebra notes', 'analysis notes', 'physics notes', 'quantum lecture notes', 'topology', 'category theory', 'machine learning notes', 'linear algebra book', 'calculus book', 'statistics book', 'probability notes',
        'algorithms notes', 'programming book', 'xelatex book', 'lualatex book', 'luatex', 'memoir latex', 'tufte book', 'koma-script thesis', 'biblatex thesis', 'diplomarbeit', 'skript vorlesung', 'polycopié', 'libro latex', 'livro latex', 'apuntes', 'dispense',
        '讲义', '笔记 latex', '教程 latex', '博士论文', '毕业论文', '講義ノート', '박사 논문', 'диссертация', 'конспект лекций', 'учебник', 'skripta', 'solutions manual', 'exercises solutions', 'compendium', 'cookbook latex', 'cheatsheet collection']
SLICES = {'': ['stars:>=20', 'stars:5..19', 'stars:1..4', 'stars:0 size:>8000']}
TOPICS = ['phd-thesis', 'thesis', 'dissertation', 'latex-book', 'textbook', 'lecture-notes', 'book', 'notes', 'open-textbook', 'oer', 'latex-document', 'xelatex', 'lualatex', 'luatex', 'mathematics', 'physics', 'latex-thesis', 'phd', 'ebook', 'tutorial']
Q = '''query($q:String!,$c:String){search(type:REPOSITORY,query:$q,first:50,after:$c){repositoryCount pageInfo{hasNextPage endCursor}
nodes{...on Repository{nameWithOwner stargazerCount diskUsage isFork isArchived description pushedAt licenseInfo{spdxId} defaultBranchRef{target{oid}} languages(first:12,orderBy:{field:SIZE,direction:DESC}){edges{size node{name}}}}}} rateLimit{remaining resetAt}}'''


def ask(q, cursor):
    for i in range(6):
        a = ['gh', 'api', 'graphql', '-f', 'query=' + Q, '-f', 'q=' + q] + (['-f', 'c=' + cursor] if cursor else [])
        p = subprocess.run(a, capture_output=True, text=True)
        if p.returncode == 0: return json.loads(p.stdout)['data']
        time.sleep(15 * (i + 1) if 'limit' in p.stderr.lower() else 3)
    print('gave up on', q, p.stderr[:200], file=sys.stderr)


def main():
    a = argparse.ArgumentParser(); a.add_argument('-o', default='build/corpus/found.json'); a.add_argument('--least', type=int, default=300); a.add_argument('--pages', type=int, default=6)
    a = a.parse_args(); all_ = {}
    queries = ['%s in:name,description,readme language:TeX %s' % (w, s) for w in WHAT for s in SLICES['']] + ['topic:%s language:TeX %s' % (t, s) for t in TOPICS for s in SLICES['']] + ['language:TeX stars:>=%d size:>%d' % (n, m) for n, m in ((300, 500), (100, 1000), (50, 3000))]
    queries += ['language:TeX size:>5000 stars:>=2 pushed:%d-01-01..%d-12-31' % (y, y) for y in range(2013, 2027)]
    for i, q in enumerate(queries):
        cursor, count = None, 0
        for _ in range(a.pages):
            d = ask(q, cursor)
            if not d: break
            s = d['search']; count = s['repositoryCount']
            for n in s['nodes']:
                if not n or n['isFork'] or not n['defaultBranchRef']: continue
                tex = sum(e['size'] for e in n['languages']['edges'] if e['node']['name'] == 'TeX')
                all_[n['nameWithOwner']] = {'tex': tex, 'stars': n['stargazerCount'], 'disk': n['diskUsage'], 'about': n['description'], 'pushed': n['pushedAt'][:10], 'licence': (n['licenseInfo'] or {}).get('spdxId'), 'commit': n['defaultBranchRef']['target']['oid']}
            if d['rateLimit']['remaining'] < 50: time.sleep(600)
            if not s['pageInfo']['hasNextPage']: break
            cursor = s['pageInfo']['endCursor']; time.sleep(0.5)
        good = sum(v['tex'] >= a.least * 1000 for v in all_.values())
        print('%d/%d %s: %d, now %d repositories, %d long' % (i + 1, len(queries), q, count, len(all_), good), flush=True)
        json.dump(all_, open(a.o, 'w'), indent=0, ensure_ascii=False)


main()
