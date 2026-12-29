#!/usr/bin/env python3
"""names.py OUT.json IN.json...: one list of the documents that fetch.py found, each with a short name; copies of others
are left out, and what fixes.json tells is put in the place of what was found in a repository."""
import json, os, re, sys
docs, met = {}, {}
fixes = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixes.json')))
for f in sys.argv[2:]:
    for v in json.load(open(f)).values():
        for i, x in enumerate(v if isinstance(v, list) else []):
            if x['repo'] not in fixes: docs.setdefault((x['repo'], x['main']), x)
            elif i == 0:
                for k, y in enumerate(fixes[x['repo']]): docs[x['repo'], y['main']] = dict(x, kb=x['kb'] + k, **y)
out, names = [], set()
for (repo, main), x in sorted(docs.items(), key=lambda y: (-y[1]['stars'], y[0])):
    key = (x['kb'], x['files'])
    if key in met: print('left out:', repo, main, 'is like', met[key]); continue
    met[key] = repo
    n = b = re.sub(r'[^\w-]+', '-', repo.split('/')[1] if len(repo.split('/')[1]) > 9 else repo).strip('-')
    if n in names: n = b = re.sub(r'[^\w-]+', '-', repo)
    i = 2
    while n in names: n = '%s-%d' % (b, i); i += 1
    names.add(n); out.append(dict(x, name=n))
json.dump(out, open(sys.argv[1], 'w'), indent=0, ensure_ascii=False)
print(len(out), 'documents')
