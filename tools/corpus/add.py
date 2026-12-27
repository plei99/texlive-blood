#!/usr/bin/env python3
"""add.py FILE [FOUND.json]: adds the repositories named in FILE, one a line, to what search.py found; those that do not exist are left out."""
import json, subprocess, sys
out = sys.argv[2] if len(sys.argv) > 2 else 'build/corpus/extra.json'
names, all_ = [l.strip() for l in open(sys.argv[1]) if '/' in l], {}
for i in range(0, len(names), 40):
    q = 'query{' + ' '.join('r%d:repository(owner:"%s",name:"%s"){nameWithOwner stargazerCount diskUsage description pushedAt licenseInfo{spdxId} defaultBranchRef{target{oid}} languages(first:12,orderBy:{field:SIZE,direction:DESC}){edges{size node{name}}}}' % (k, *n.split('/')) for k, n in enumerate(names[i:i + 40])) + '}'
    p = subprocess.run(['gh', 'api', 'graphql', '-f', 'query=' + q], capture_output=True, text=True)
    for n in json.loads(p.stdout)['data'].values():
        if not n or not n['defaultBranchRef']: continue
        tex = sum(e['size'] for e in n['languages']['edges'] if e['node']['name'] == 'TeX')
        all_[n['nameWithOwner']] = {'tex': tex, 'stars': n['stargazerCount'], 'disk': n['diskUsage'], 'about': n['description'], 'pushed': n['pushedAt'][:10], 'licence': (n['licenseInfo'] or {}).get('spdxId'), 'commit': n['defaultBranchRef']['target']['oid']}
json.dump(all_, open(out, 'w'), indent=0, ensure_ascii=False)
for k, v in sorted(all_.items(), key=lambda x: -x[1]['tex']): print(k, v['tex'] // 1000, 'KB,', v['disk'] // 1000, 'MB', v['stars'])
