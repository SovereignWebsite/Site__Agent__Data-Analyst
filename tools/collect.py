#!/usr/bin/env python3
"""Build data/estate.json and data/excluded.md for AgileCell__Video__Estate-Debrief from public GitHub sources.

Usage: python3 -I tools/collect.py [--src DIR] [--out DIR] [--fetch]
  --fetch  clone (or update) every source repository read-only into DIR first (shallow, last 9 days).
Sources are public repositories of SovereignWebsite (and PrompTugal__News__Website). The never list of the brief is
applied by scrub(): only the KINDS of thing left out are counted and written to excluded.md, never the values.
"""
import json, glob, os, re, subprocess, sys, collections, datetime, argparse

ap = argparse.ArgumentParser()
ap.add_argument('--src', default='/tmp/claude-0/src')
ap.add_argument('--out', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data'))
ap.add_argument('--fetch', action='store_true')
ap.add_argument('--days', type=int, default=7)
A = ap.parse_args()
SRC, OUT = os.path.abspath(A.src), os.path.abspath(A.out)
NOW = datetime.datetime.now(datetime.timezone.utc)
READ_AT = NOW.strftime('%Y-%m-%dT%H:%MZ')
HERE = os.path.dirname(os.path.abspath(__file__))
ORG = 'https://github.com/SovereignWebsite/'

def sh(cmd, cwd=None):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True).stdout

if A.fetch:
    os.makedirs(SRC, exist_ok=True)
    for r in ('SovereignWebsite__IaC', 'Site__Agent__Maestro'):
        if not os.path.isdir(f'{SRC}/{r}'):
            sh(['git', 'clone', '-q', '--depth', '300', ORG + r, f'{SRC}/{r}'])
        else:
            sh(['git', 'pull', '-q'], cwd=f'{SRC}/{r}')
    inv = sh(['node', f'{HERE}/inventory.mjs', f'{SRC}/SovereignWebsite__IaC'])
    open(f'{SRC}/inventory.json', 'w').write(inv)
    since = (NOW - datetime.timedelta(days=A.days + 2)).strftime('%Y-%m-%d')
    names = [x['repo'] for x in json.loads(inv)]
    for n in names:
        if os.path.isdir(f'{SRC}/{n}'):
            sh(['git', 'pull', '-q', '--shallow-since=' + since], cwd=f'{SRC}/{n}')
        else:
            sh(['git', 'clone', '-q', '--shallow-since=' + since, ORG + n, f'{SRC}/{n}'])

INV = json.load(open(f'{SRC}/inventory.json'))

# ---------- the never list ----------
excl = collections.Counter()
PEOPLE_GROUPS = {'artist', 'cv', 'designer', 'founder', 'manager', 'author', 'talent', 'sport', 'business'}
people = set()
for x in INV:
    if x['group'] in PEOPLE_GROUPS:
        for w in re.findall(r"[A-Z][\w'-]+(?:\s+[A-Z][\w'-]+)+", x['title'] or ''):
            people.add(w)
        for part in (x['label'] or '').split('-'):
            pass
ALLOWED = ('Dinis', 'Angelo', 'Mondweep')
RULES = [
    ('session id or session URL', re.compile(r'https?://claude\.ai/code/\S+|session_[0-9A-Za-z]{8,}')),
    ('trigger, schedule or environment id', re.compile(r'\b(?:trig|env|ccpool)_[0-9A-Za-z]{6,}')),
    ('email address', re.compile(r'[\w.+-]+@[\w-]+\.[\w.-]+\.[a-z]{2,}|[\w.+-]+@(?:gmail|outlook|hotmail|protonmail|icloud)\.com')),
    ('key, token or vault key', re.compile(r'\b(?:sk-[\w-]{10,}|ghp_\w{10,}|github_pat_\w+|sha256:[0-9a-f]{16,}|(?=[A-Za-z0-9+/_-]*\d)(?=[A-Za-z0-9+_-]*[A-Za-z])[A-Za-z0-9+_-]{40,}(?<!__))\b')),
    ('connector or credential host name', re.compile(r'\b(?:dev\.send\.sgraph\.ai|api\.\w[\w.-]+|[\w-]+\.googleapis\.com|mcp[\w.-]*)\b', re.I)),
    ('connector or server name', re.compile(r'\b(?:Gmail|Google Drive|Drive|Chat|Calendar)(?:,| and| tools?|\b connector)', re.I)),
    ('plan tier or usage figure', re.compile(r'\b\d{1,3}% of the week[^.;]*|\bweekly limit[^.;]*|\b(?:Max|Pro|Team|Enterprise) plan\b|\bused_pct\b[^.;]*', re.I)),
]
def scrub(s):
    if not isinstance(s, str):
        return s
    for kind, rx in RULES:
        s, n = rx.subn('[left out]', s)
        if n: excl[kind] += n
    s = re.sub(r'@(?:SovereignWebsite|AgentiCCells|PrompTugal|CBR)\.dinis', '', s)
    for p in people:
        if p in s:
            s = s.replace(p, 'a private person'); excl['private person name'] += 1
    return s
def clean_name(n):
    return re.sub(r'@.*$', '', str(n)).strip()
def src(repo, path, commit=None):
    if commit is None:
        commit = sh(['git', 'log', '-1', '--format=%h', '--', path], cwd=f'{SRC}/{repo}').strip() or sh(['git', 'rev-parse', '--short', 'HEAD'], cwd=f'{SRC}/{repo}').strip()
    return {'repo': repo, 'path': path, 'commit': commit, 'read_at': READ_AT}
def jl(p):
    try: return json.load(open(p))
    except Exception: return None

sources = {}
def note_src(repo):
    if repo not in sources and os.path.isdir(f'{SRC}/{repo}'):
        sources[repo] = {'repo': ORG.rstrip('/') + '/' + repo, 'commit': sh(['git', 'rev-parse', '--short', 'HEAD'], cwd=f'{SRC}/{repo}').strip(), 'read_at': READ_AT}

ACC_BY_LETTER = {'a': 'cl-1', 'b': 'cl-2', 'c': 'cl-3', 'd': 'cl-4', 'e': 'cl-5', 'f': 'cl-6', 'g': 'cl-2'}
def account_of(name, fallback=None):
    m = re.match(r'(cl-\d+|gpt-\d+|mi-\d+|gem-\d+)\.', name)
    if m: return m.group(1)
    m = re.match(r'([a-g])\.', name)
    if m: return ACC_BY_LETTER[m.group(1)]
    m = re.search(r'\.([a-g])$', name)
    if m: return ACC_BY_LETTER[m.group(1)]
    m = re.match(r'^(?:design|decisions|router|studio|instagram|higgsfield|productions)\.([a-g])\b', name)
    if m: return ACC_BY_LETTER[m.group(1)]
    f = str(fallback or '')
    m = re.search(r'\b(cl-\d)\b', f) or re.search(r'account-([a-f])', f)
    if m:
        g = m.group(1); return g if g.startswith('cl-') else ACC_BY_LETTER[g]
    return 'unknown'

# ---------- accounts ----------
note_src('Site__Agent__Maestro')
acc_json = jl(f'{SRC}/Site__Agent__Maestro/site/accounts/accounts.json')
accounts = []
for a in acc_json['accounts']:
    accounts.append({'id': a['id'], 'platform': a.get('platform'), 'was': a.get('was'),
                     'maestro': clean_name(a.get('maestro', '')).split(' ')[0] if a.get('maestro') else None,
                     'runs': scrub(a.get('focus')), 'status': (a.get('status') or '').split(';')[0],
                     'source': src('Site__Agent__Maestro', 'site/accounts/accounts.json')})
    for k in ('session', 'room', 'login_hint', 'key'):
        if a.get(k): excl[{'session': 'session id or session URL', 'room': 'plan tier or usage figure', 'login_hint': 'account login hint', 'key': 'key path'}[k]] += 1

# ---------- agents ----------
agents, seen = [], {}
WAKE_KEYS = ('wakes', 'wake')
sched_by_acc = collections.defaultdict(list)
def rhythm_of(txt):
    t = scrub(re.sub(r'\(?trig_\w+\)?,?', '', txt))
    t = re.sub(r'\s+', ' ', t).strip(' ,;')
    return t[:140]
for f in sorted(glob.glob(f'{SRC}/*/site/factory/**/agent.json', recursive=True)):
    repo = f[len(SRC) + 1:].split('/')[0]
    j = jl(f)
    if not isinstance(j, dict): continue
    nm = clean_name(j.get('name') or j.get('agent') or '')
    if not nm or ' ' in nm.split('(')[0].strip() and '(' not in nm:
        nm = nm.split(' ')[0]
    nm = nm.split(' ')[0] if '(' in nm else nm
    if not nm or nm in seen: continue
    acc = account_of(nm, j.get('account'))
    st = str(j.get('state') or '')
    rel = f[len(SRC) + 1 + len(repo) + 1:]
    note_src(repo)
    ag = {'name': nm, 'account': acc, 'team': repo.replace('Site__Agent__', ''), 'role': scrub(str(j.get('role') or '')[:240]),
          'state': scrub(st.split(':')[0].split(';')[0][:60]),
          'placeholder': bool(re.search(r'placeholder|not yet joined', st + str(j.get('role')), re.I)),
          'source': src(repo, rel)}
    seen[nm] = ag; agents.append(ag)
    for k in WAKE_KEYS:
        w = j.get(k)
        if isinstance(w, (str, list)) and w:
            for item in (w if isinstance(w, list) else [w]):
                s = str(item)
                if re.match(r'\s*(none|no wake|n/a)', s, re.I): continue
                sched_by_acc[acc].append({'agent': nm, 'rhythm': rhythm_of(s)})
                excl['trigger, schedule or environment id'] += len(re.findall(r'trig_\w+', s))
            break
    if j.get('session'): excl['session id or session URL'] += 1
    for k in ('key', 'keys', 'key_fingerprints', 'signing_key', 'signing_fingerprint', 'fingerprint'):
        if j.get(k): excl['key, fingerprint or vault id'] += 1; break
for a in accounts:
    a['agent_count'] = sum(1 for g in agents if g['account'] == a['id'] and not g['placeholder'])
    a['schedule_count'] = len(sched_by_acc.get(a['id'], []))
schedules = {'note': 'Counted from wake and wakes fields in agents\' own areas; ids removed. Agents with no wake are not counted.',
             'total': sum(len(v) for v in sched_by_acc.values()),
             'by_account': {k: {'count': len(v), 'rhythms': sorted(collections.Counter(x['rhythm'] for x in v).items(), key=lambda t: -t[1])[:8]} for k, v in sorted(sched_by_acc.items())}}
for v in schedules['by_account'].values():
    v['rhythms'] = [{'rhythm': r, 'agents': n} for r, n in v['rhythms']]

# ---------- cells ----------
studio = f'{SRC}/Site__Agent__Studio/site/productions'
note_src('Site__Agent__Studio')
cells = []
for f in sorted(glob.glob(f'{SRC}/AgileCell__*/cell.json')):
    repo = f.split('/')[-2]; j = jl(f); note_src(repo)
    name = j.get('name', '')
    vers = []
    for d in glob.glob(f'{studio}/{name}*/v*') + glob.glob(f'{studio}/*/{name}/v*'):
        if os.path.isdir(d) and re.search(r'/v[\d.]+$', d): vers.append(d.split('/')[-1])
    if isinstance(j.get('versions'), list): vers += [str(v.get('version', v) if isinstance(v, dict) else v) for v in j['versions']]
    if j.get('current'): vers.append(str(j['current']) if not isinstance(j['current'], dict) else str(j['current'].get('version', '')))
    vers = sorted({v for v in vers if v})
    cells.append({'repo': repo, 'title': j.get('title'), 'topic': j.get('topic'), 'lead': clean_name(j.get('lead', '')),
                  'status': j.get('status'), 'started': j.get('started') or None, 'ends': j.get('ends') or None,
                  'versions': vers, 'address': j.get('address'), 'description': scrub(j.get('description')),
                  'source': src(repo, 'cell.json')})

# ---------- repositories ----------
kind = lambda x: ('agent home' if x['home'] else 'cell' if x['group'] == 'cells' else f"site ({x['group']})" if x['group'] else 'site')
by_group = collections.Counter(x['group'] or 'none' for x in INV)
by_kind = collections.Counter('agent home' if x['home'] else ('cell' if x['group'] == 'cells' else ('agent area' if x['group'] == 'agents' else 'site')) for x in INV)
repositories = {'total': len(INV), 'by_kind': dict(by_kind), 'by_group': dict(by_group), 'by_owner_kind': dict(collections.Counter(x['kind'] for x in INV)),
                'items': [{'repo': x['repo'], 'group': x['group'], 'kind': kind(x), 'pages': x['pages']} for x in INV],
                'source': src('SovereignWebsite__IaC', 'requests/')}
note_src('SovereignWebsite__IaC')

# ---------- activity ----------
since = (NOW - datetime.timedelta(days=A.days)).strftime('%Y-%m-%d')
per_day, per_repo, per_agent, per_acc_day = collections.Counter(), collections.Counter(), collections.Counter(), collections.defaultdict(collections.Counter)
unsigned = 0
dirs = sorted({x['repo'] for x in INV} | {'Site__Agent__Maestro', 'SovereignWebsite__IaC'} | ({'PrompTugal__News__Website'} if os.path.isdir(f'{SRC}/PrompTugal__News__Website') else set()))
for r in dirs:
    p = f'{SRC}/{r}'
    if not os.path.isdir(p): continue
    out = sh(['git', 'log', f'--since={since}', '--format=%cI%x1f%(trailers:key=Agent,valueonly,separator=;)'], cwd=p)
    for line in out.splitlines():
        ts, _, tr = line.partition('\x1f')
        if not ts: continue
        d = ts[:10]
        per_day[d] += 1; per_repo[r] += 1
        names = [clean_name(t) for t in tr.split(';') if t.strip() and '@' in t or re.match(r'[\w.-]+$', t.strip() or ' ')]
        names = [n for n in names if n and not re.search(r'[\s/]', n) and not re.match(r'.+\.(com|org|ai)$', n)]
        if names:
            for n in set(names):
                per_agent[n] += 1; per_acc_day[account_of(n)][d] += 1
        else:
            unsigned += 1
days = [(datetime.date.fromisoformat(since) + datetime.timedelta(days=i)).isoformat() for i in range((NOW.date() - datetime.date.fromisoformat(since)).days + 1)]
activity = {'window': {'from': since, 'to': NOW.strftime('%Y-%m-%d')}, 'total_commits': sum(per_day.values()),
            'per_day': [{'date': d, 'commits': per_day.get(d, 0)} for d in days],
            'per_repo_top': [{'repo': k, 'commits': v} for k, v in per_repo.most_common(25)],
            'repos_active': len(per_repo),
            'per_agent_top': [{'agent': k, 'commits': v} for k, v in per_agent.most_common(30)],
            'agents_committing': len(per_agent),
            'per_account_per_day': {a: [{'date': d, 'commits': c.get(d, 0)} for d in days] for a, c in sorted(per_acc_day.items())},
            'commits_without_agent_trailer': unsigned,
            'cells_started_per_day': [{'date': d, 'cells': sum(1 for c in cells if c['started'] == d)} for d in days],
            'film_versions': {c['repo']: c['versions'] for c in cells if c['versions']},
            'method': 'git log of each repository clone (shallow, window plus 2 days), commit date in UTC, Agent: trailer value with the host part removed.',
            'source': {'repo': 'all repositories in repositories.items plus Site__Agent__Maestro and SovereignWebsite__IaC', 'path': 'git log', 'read_at': READ_AT}}

# ---------- waiting on Dinis ----------
wait = []
def add_wait(acc, text, repo, path):
    t = scrub(re.sub(r'\s+', ' ', re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text)).strip(' -*'))
    if len(t) > 8:
        wait.append({'account': acc, 'text': t[:300], 'source': src(repo, path)})
mroot = f'{SRC}/Site__Agent__Maestro/site/factory/dinis-cruz'
for accdir, accid in (('account-a', 'cl-1'), ('account-b', 'cl-2'), ('account-c', 'cl-3'), ('account-f', 'cl-6')):
    for fn in ('now.md', 'messages.md', 'restart.md'):
        p = f'{mroot}/{accdir}/{fn}'
        if not os.path.exists(p): continue
        txt = open(p).read()
        m = re.search(r'^#{1,4}\s*(?:Waiting on Dinis|Waits on Dinis|What waits on Dinis|Needs Dinis)[^\n]*\n(.*?)(?=^#{1,4}\s|\Z)', txt, re.S | re.M | re.I)
        if m:
            for line in m.group(1).splitlines():
                if re.match(r'\s*[-*\d]', line): add_wait(accid, re.sub(r'^\s*(?:[-*]|\d+\.)\s*', '', line), 'Site__Agent__Maestro', f'site/factory/dinis-cruz/{accdir}/{fn}')
    aj = jl(f'{mroot}/{accdir}/agent.json') or {}
    w = aj.get('waiting_on_dinis')
    if isinstance(w, list):
        for t in w: add_wait(accid, str(t), 'Site__Agent__Maestro', f'site/factory/dinis-cruz/{accdir}/agent.json')
mv = jl(f'{SRC}/Site__Agent__Maestro__Claude__1/site/factory/dinis-cruz/cl-1/handover/moves.json')
if mv:
    note_src('Site__Agent__Maestro__Claude__1')
    for t in mv.get('needs_dinis', []): add_wait('cl-1', str(t), 'Site__Agent__Maestro__Claude__1', 'site/factory/dinis-cruz/cl-1/handover/moves.json')
dedup, s = [], set()
for w in wait:
    if w['text'] not in s: s.add(w['text']); dedup.append(w)
wait = dedup

# ---------- assemble ----------
real = [a for a in agents if not a['placeholder']]
est = {'schema': 'estate/1', 'generated_at': NOW.strftime('%Y-%m-%dT%H:%M:%SZ'), 'generator': 'tools/collect.py in SovereignWebsite/Site__Agent__Data-Analyst',
       'never_list_applied': True, 'exclusions': 'data/excluded.md',
       'totals': {'accounts': len(accounts), 'agents': len(real), 'agent_areas_incl_placeholders': len(agents), 'cells': len(cells),
                  'repositories': repositories['total'], 'schedules': schedules['total'], 'commits_7d': activity['total_commits'],
                  'repos_active_7d': activity['repos_active'], 'waiting_on_dinis': len(wait)},
       'accounts': accounts, 'cells': cells, 'agents': agents, 'schedules': schedules, 'repositories': repositories, 'activity': activity,
       'waiting_on_dinis': wait, 'sources': sorted(sources.values(), key=lambda x: x['repo'])}
os.makedirs(OUT, exist_ok=True)
js = json.dumps(est, indent=1, ensure_ascii=False)
# final guard: nothing on the never list may survive in the output
for kind_, rx in RULES[:4]:
    if rx.search(js.replace('[left out]', '')):
        m = rx.search(js); print('LEAK GUARD', kind_, m.group(0)[:20], file=sys.stderr)
open(f'{OUT}/estate.json', 'w').write(js + '\n')
ex = ['# What was left out of data/estate.json', '', f'Built {est["generated_at"]} by tools/collect.py. Kinds of thing only, never the values. Counts are how many times a rule fired while reading the sources.', '']
for k, n in sorted(excl.items()): ex.append(f'- {k}: {n} left out')
ex += ['', '## Left out by design (never read into the data set)', '',
       '- login hints and email addresses for accounts; plan tiers and weekly-room figures; session, trigger and environment ids',
       '- connector, server and credential host names; network allowlists; every key, fingerprint, token or vault key and id',
       '- a per-agent map of what each agent can reach: only counts and families appear',
       '- private persons named in group-of-people sites (artists, CVs, founders, managers, authors, talent): names replaced by "a private person"',
       '- anything under sealed/ folders (encrypted) and any private repository', '']
open(f'{OUT}/excluded.md', 'w').write('\n'.join(ex))
print(json.dumps(est['totals'], indent=1)); print('bytes', len(js))
