#!/usr/bin/env python3
"""names.py OUT.json IN.json...: one list of the documents that fetch.py found, each with a short name; copies of others are left out."""
import json, re, sys
docs, met = {}, {}
for f in sys.argv[2:]:
    for v in json.load(open(f)).values():
        for x in v if isinstance(v, list) else []: docs.setdefault((x['repo'], x['main']), x)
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
