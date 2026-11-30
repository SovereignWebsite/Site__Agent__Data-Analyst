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
ap.add_argument('--session-links', action='store_true', help='add waiting_on_dinis[].agents[].session_url (the signed exception of 30 Nov); off by default, publish only with Dinis\'s confirmation')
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
people = set(); people_slugs = set()
for x in INV:
    if x['group'] in {'artist', 'cv', 'designer', 'founder', 'manager', 'author', 'sport'} and x['provider'] != 'dinis' and x['label'] not in ('padel', 'one-human-nine-agents'):
        t = (x['title'] or '').split(':')[0].split(',')[0].strip()
        if t: people.add(t)
        people.add(' '.join(w.capitalize() for w in x['label'].split('-'))); people_slugs.add(x['label'])
people -= {'Padel', 'Oscar'} | {'Oscar'}
people.add('Oscar')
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
        s, n = rx.subn('', s)
        if n: excl[kind] += n
    s = re.sub(r'@(?:SovereignWebsite|AgentiCCells|PrompTugal|CBR)\.dinis', '', s)
    for p in people:
        if p in s:
            s = s.replace(p, 'a private person'); excl['private person name'] += 1
    s = re.sub(r'\(\s*[,;:]?\s*\)', '', s)
    s = re.sub(r'\s+([,;:.)])', r'\1', s)
    s = re.sub(r'([,;:])(\s*[,;:])+', r'\1', s)
    s = re.sub(r'\s{2,}', ' ', s).strip(' ,;:')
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
AGENT_SESS = {}  # agent name -> (session text from its own agent.json, repo, path); used only for the signed exception on session links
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
    team = repo.replace('Site__Agent__', '') if repo.startswith('Site__Agent__') else 'Customer and tool sites'
    team = re.sub(r'__(Claude|ChatGPT|Mistral|Gemini)__\d+$', '', team)
    team = team if team == 'Customer and tool sites' else ' '.join(w if w in ('ABP', 'AWS', 'CRM', 'IaC', 'DevOps') else w.lower() for w in team.replace('-', ' ').split()).capitalize()
    ag = {'name': nm, 'account': acc, 'team': team, 'customer_site': team == 'Customer and tool sites', 'role': scrub(str(j.get('role') or '')[:240]),
          'state': scrub(st.split(':')[0].split(';')[0][:60]),
          'has_session': bool(j.get('session')), 'placeholder': bool(re.search(r'placeholder|not yet joined', st + str(j.get('role')), re.I)),
          'source': src(repo, rel)}
    seen[nm] = ag; agents.append(ag)
    AGENT_SESS[nm] = (str(j.get('session') or ''), repo, rel)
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
    vmap = {}
    def addv(v, st):
        v = re.sub(r'-(horizontal|vertical)$', '', str(v))
        if re.match(r'v\d+(\.\d+)*$', v) and (v not in vmap or (st and not vmap[v])): vmap[v] = st or vmap.get(v)
    for d in glob.glob(f'{SRC}/{repo}/site/video/v*'):
        if os.path.isdir(d): addv(os.path.basename(d), None)
    for pj in glob.glob(f'{studio}/{name}/production.json') + glob.glob(f'{studio}/*/{name}/production.json'):
        pjd = jl(pj) or {}
        for v in pjd.get('versions', []):
            if isinstance(v, dict): addv(v.get('version'), v.get('status'))
    if isinstance(j.get('versions'), list):
        for v in j['versions']:
            if isinstance(v, dict): addv(v.get('version'), v.get('status'))
            else: addv(v, None)
    if isinstance(j.get('current'), dict): addv(j['current'].get('version'), str(j['current'].get('state', '')).split(':')[0] or None)
    vers = sorted(vmap, key=lambda v: [int(x) for x in v[1:].split('.')])
    vstat = {v: (vmap[v] or "on the cell's site") for v in vers}
    cells.append({'repo': repo, 'title': j.get('title'), 'topic': j.get('topic'), 'lead': clean_name(j.get('lead', '')),
                  'status': j.get('status'), 'started': j.get('started') or None, 'ends': j.get('ends') or None,
                  'versions': vers, 'version_status': vstat, 'address': j.get('address'), 'description': scrub(j.get('description')),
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
# Full history in blobless bare clones: shallow clones undercount (they cut at the first old-dated commit), so the
# commit counts come from these, never from the working clones.
from concurrent.futures import ThreadPoolExecutor
LOGS = f'{SRC}/_logs'; os.makedirs(LOGS, exist_ok=True)
def get_log(r):
    p = f'{LOGS}/{r}.git'
    if os.path.isdir(p): sh(['git', 'fetch', '-q', '--prune', 'origin', '+refs/heads/*:refs/heads/*'], cwd=p) if A.fetch else None
    else: sh(['git', 'clone', '-q', '--bare', '--filter=blob:none', ORG + r, p])
    return r
with ThreadPoolExecutor(8) as ex_: list(ex_.map(get_log, dirs))
for r in dirs:
    p = f'{LOGS}/{r}.git'
    if not os.path.isdir(p): continue
    out = sh(['git', 'log', f'--since={since}T00:00:00Z', '--format=%ct%x1f%(trailers:key=Agent,valueonly,separator=;)'], cwd=p)
    for line in out.splitlines():
        ts, _, tr = line.partition('\x1f')
        if not ts: continue
        d = datetime.datetime.fromtimestamp(int(ts), datetime.timezone.utc).strftime('%Y-%m-%d')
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
            'method': 'git log of the default branch of a full-history blobless clone of each repository; committer date in UTC; Agent: trailer value with the host part removed.',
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

# ---------- assemble in the film lead's schema (estate-debrief/1) ----------
real = [a for a in agents if not a['placeholder']]
sid = {}
def S(repo, path=''):
    k = (repo, path)
    if k not in sid:
        note_src(repo); sid[k] = f's{len(sid)+1}'
    return sid[k]
MA, AGJ = 'site/factory/**/agent.json', None
def url_of(repo, path=''):
    return f'https://github.com/SovereignWebsite/{repo}/blob/dev/{path}' if path else f'https://github.com/SovereignWebsite/{repo}'

cell_acc = collections.Counter(account_of(c['lead']) for c in cells)
acc_commits = {a: sum(c.values()) for a, c in per_acc_day.items()}
hb = jl(f'{SRC}/Site__Agent__Maestro__Claude__1/site/heartbeat.json') or {}
team_names = collections.defaultdict(list)
for g in real: team_names[g['team']].append(g['name'])
def rhythm_family(r):
    r = r.lower()
    if re.search(r'disabled|none active|^$', r): return 'off or not set'
    if re.search(r'every 2 ?h|2-hourly|every two hours', r): return 'every 2 hours'
    if re.search(r'every 4 ?h|4-hourly|every four hours', r): return 'every 4 hours'
    if re.search(r'hourly', r): return 'hourly'
    if re.search(r'daily|\d\d:\d\d.*(and|,)', r): return 'a few times a day'
    return 'other'
by_rhythm = collections.Counter(); sched_acc = []
for a, lst in sched_by_acc.items():
    for x in lst: by_rhythm[rhythm_family(x['rhythm'])] += 1
# Families only (never-list: no agent ids, service names or what a vault holds), written from each account's focus text.
ROLE_FAMILIES = {'cl-1': 'Coordination, routing, infrastructure, development operations, CRM and sites',
                 'cl-2': 'Audio and media production, owner onboarding and CRM, decisions and the maestros\' collector',
                 'cl-3': 'Routing, decisions, studio and policy',
                 'cl-4': 'Design, decisions, bulletins, advice and strategy',
                 'cl-5': "Angelo's account; its maestro and router homes are requested",
                 'cl-6': 'Waiting for a repository; no wakes',
                 'cl-7': 'Not part of the swarm for now',
                 'cl-8': 'New; with a router home',
                 'mi-1': 'An outside agent reached through the router; one studio video job',
                 'gpt-1': 'An outside agent reached through the router',
                 'gem-1': 'None yet'}
def account_row(a):
    i = a['id']; mine = [g for g in real if g['account'] == i]
    top = collections.Counter(g['team'] for g in mine).most_common(1)
    hl = []
    if mine: hl.append({'text': f"{len(mine)} agents with their own areas" + (f", most in the {top[0][0]} team" if top else ''), 'src': [S('Site__Agent__Maestro', MA)]})
    if acc_commits.get(i): hl.append({'text': f"{acc_commits[i]} commits signed by its agents in the last {A.days} days", 'src': ['all']})
    if cell_acc.get(i): hl.append({'text': f"leads {cell_acc[i]} cell{'s' if cell_acc[i] > 1 else ''}", 'src': [S('SovereignWebsite__IaC', 'requests/')]})
    if a['schedule_count']: hl.append({'text': f"{a['schedule_count']} wake schedule{'s' if a['schedule_count'] > 1 else ''} written in its areas", 'src': [S('Site__Agent__Maestro', MA)]})
    if a.get('status') and len(hl) < 3: hl.append({'text': f"status as written by the maestros: {a['status']}", 'src': [S('Site__Agent__Maestro', 'site/accounts/accounts.json')]})
    return {'id': i, 'label': f"Account {a['was']}" if a.get('was') else i, 'platform': a['platform'], 'role': ROLE_FAMILIES.get(a['id'], 'Not yet described at family level'), 'maestro': (fullnames(a['maestro']) if a['maestro'] and a['maestro'] != 'none' else None),
            'agents': len(mine), 'cells': cell_acc.get(i, 0), 'sessions': sum(1 for g in mine if g['has_session']),
            'schedules': a['schedule_count'], 'last_heartbeat': hb.get('at') if i == hb.get('account') else None,
            'highlights': hl[:3], 'src': [S('Site__Agent__Maestro', 'site/accounts/accounts.json')]}
# film versions per day (first commit that added each version folder in the studio clone)
fv = collections.Counter()
for d in glob.glob(f'{studio}/*/v*') + glob.glob(f'{studio}/*/*/v*'):
    if os.path.isdir(d) and re.search(r'/v[\d.]+$', d):
        first = sh(['git', 'log', '--diff-filter=A', '--format=%cs', '--', d[len(f'{SRC}/Site__Agent__Studio/'):]], cwd=f'{SRC}/Site__Agent__Studio').split()
        if first: fv[first[-1]] += 1
act_days = [{'date': d['date'], 'commits': d['commits'], 'cells_started': next(x['cells'] for x in activity['cells_started_per_day'] if x['date'] == d['date']), 'film_versions': fv.get(d['date'], 0)} for d in activity['per_day']]
kinds = collections.Counter()
for x in INV:
    n = x['repo']
    kinds['cell' if x['group'] == 'cells' else 'account home' if re.match(r'Site__Agent__(Maestro|Router)__', n) else 'agent home' if x['group'] == 'agents' or x['home'] else 'iac' if n == 'SovereignWebsite__IaC' else 'site'] += 1
# waiting on Dinis: at most 10, newest areas first, spread across accounts
who = {a['id']: a['maestro'] for a in accounts}
FAMILIES = [('studio', r'design|studio|art director|creative director|audience|story editor|head of production|distribution|finance|productions|stories|slides|library'),
            ('sites and customers', r'customer|sites|onboarding|startups|factory|conductor|feedback'),
            ('maestros and routers', r'maestro|router|hub|helm|migration'),
            ('decisions and strategy', r'decisions|strategy|holacracy|counsel|sherpa|landscape|cartographer|synthetic'),
            ('CRM', r'crm|outreach|mail'),
            ('security and policy', r'abp|security|accountant|observability|iac|devops|dev$|aws|vault'),
            ('audio and social', r'suno|social|instagram|audio|elevenlabs|soundcloud')]
def family_of(t):
    for f, rx in FAMILIES:
        if re.search(rx, t.lower()): return f
    return 'other'
def phase_of(st):
    t = st.lower()
    if re.search(r'finished|case study', t): return 'finished'
    if re.search(r'dormant|stopped|archived', t): return 'dormant'
    if re.search(r'forming|lead named|treatment|idea', t): return 'forming'
    return 'active'
OVERRIDES = [("new per-account home", "Say yes to attaching b.maestro's new per-account home repository with push."),
             ("draft policies for account B's", "Decide which of b.abp's draft policies for account B's 22 agents to enforce, and in which mode."),
             ("setup-signing.sh instagram.b", "Tell instagram.b to run its signing setup, so it can make its key and first commit."),
             ("Site__Agent__Maestro__ChatGPT__1", "Merge the Productions and Maestro ChatGPT home repositories in factory.c's session."),
             ("c.agile-cells's session", "Say attach in c.agile-cells's session and confirm cl-3.agile-cells."),('FACTORY_APP_ID', "Set the factory app's variable and secret in the AgileCells IaC apply environment, then merge its PR.")]
def fullnames(t):
    t = re.sub(r'\b([a-g])\.(?!g\b)([a-z][\w-]*)', lambda m: f"{ACC_BY_LETTER[m.group(1)]}.{m.group(2)}", t)
    return re.sub(r"\b([a-z][\w-]*)\.([a-g])\b(?![.\w])", lambda m: f"{ACC_BY_LETTER[m.group(2)]}.{m.group(1)}", t)
def plain(t):
    if 'a private person' in t: return None
    for k, v in OVERRIDES:
        if k in t: return fullnames(v)
    if '=' in t or re.search(r'[A-Z][A-Z_]{5,}', t): return None
    t = re.sub(r'https?://\S+|\([^)]*\)', '', t)
    t = re.sub(r'\s+', ' ', t).strip(' -:;,.')
    t = re.split(r'(?<=[a-z0-9])[.;] ', t)[0]
    if len(t) > 117:
        t = t[:117].rsplit(' ', 1)[0].rstrip(' ,;:-')
    if len(t) < 12: return None
    t = re.sub(r'\s+([,;:.])', r'\1', t)
    t = fullnames(t)
    return (t if re.match(r'\w+\.\w', t) else t[0].upper() + t[1:]) + '.'
def link_ok(u):
    m = re.match(r'https://github\.com/([^/]+/[^/]+)/blob/dev/(.+)', u)
    if m: u = f'https://raw.githubusercontent.com/{m.group(1)}/dev/{m.group(2)}'
    return link_ok_raw(u)
def link_ok_raw(u):  # github.com pages 403 through the agent proxy, so the same file is checked on raw.githubusercontent.com
    r = subprocess.run(['curl', '-s', '-o', '/dev/null', '-m', '15', '-w', '%{http_code}', '-L', u], capture_output=True, text=True).stdout
    return r.startswith('2') or r == ''  # empty means no network: do not drop
def wsince(w):
    return sh(['git', 'log', '-1', '--format=%cs', '--', w['source']['path']], cwd=f"{SRC}/{w['source']['repo']}").strip()
for w in wait: w['since'] = wsince(w)
cut = (NOW - datetime.timedelta(days=3)).strftime('%Y-%m-%d')
pool = sorted([w for w in wait if 'moves.json' not in w['source']['path'] and w['since'] >= cut], key=lambda w: w['since'], reverse=True)
picked, peracc = [], collections.Counter()
for w in pool:
    if len(picked) >= 10 or peracc[w['account']] >= 3: continue
    w['plain'] = plain(w['text'])
    if w['plain'] and link_ok('https://raw.githubusercontent.com/SovereignWebsite/%s/dev/%s' % (w['source']['repo'], w['source']['path'])): picked.append(w); peracc[w['account']] += 1
wait10 = [{'what': w['plain'], 'who': who.get(w['account']) or w['account'], 'link': url_of(w['source']['repo'], w['source']['path']), 'from': 'maestro note', 'since': w['since'], 'current': w['since'] >= (NOW - datetime.timedelta(days=3)).strftime('%Y-%m-%d'), 'src': [S(w['source']['repo'], w['source']['path'])]} for w in picked]
PEOPLE_RX = re.compile('|'.join(re.escape(x) for x in sorted(people_slugs)), re.I) if people_slugs else None
def mask_repo(n):
    return 'a customer site' if PEOPLE_RX and PEOPLE_RX.search(n) or re.match(r'Site__(Artist|CV|Designer|Founder|Manager|Author|Talent|Sport)__', n) else n
def short(t, n):
    t = re.sub(r'https?://\S+|\([^)]*\)', '', t); t = re.sub(r'\s+', ' ', t).strip(' -:;,.')
    t = re.split(r'(?<=[a-z0-9])[.;:] ', t)[0]
    return t if len(t) <= n else t[:n].rsplit(' ', 1)[0].rstrip(' ,;:-')
PIPE_TEXT = {'newsreel': 'Newsreel: watch v0.2 and answer the five questions in its brief.',
             'social-posting': 'Social posting: watch v0.4 and its article, then sign the exact version.',
             'dev-debriefs/film-01': 'Dev debrief film 01: watch v0.3, sign the exact version, then record it.',
             'higgsfield-showreel': 'Higgsfield showreel: watch v0.4 and decide whether two internal infographic tests may be shown.',
             'abp-film': 'ABP film: send your notes on treatment v0.3, section 7.'}
extra = []
pl = jl(f'{SRC}/Site__Agent__Studio/site/productions/pipeline.json') or {}
pl_since = re.sub(r' .*', '', str(pl.get('updated', '')))
for it in pl.get('waiting_on_dinis', []):
    film = (it.get('film') or '').split('/')[-1].replace('-', ' ')
    pre = (film[:1].upper() + film[1:] + ': ') if film else ''
    body = short(it['ask'], 116 - len(pre))
    body = fullnames(body if not pre else body[:1].lower() + body[1:])
    key = (it.get('film') or '') or ('abp-film' if 'abp-film' in str(it.get('link')) else '')
    what = PIPE_TEXT.get(key) or re.sub(r'\s+([,;:.])', r'\1', (pre + body)[:118].rstrip()) + '.'
    link = ('https://studio.agents.sovereignweb.site/productions/' + it['link']) if it.get('link') else url_of('Site__Agent__Studio', 'site/productions/pipeline.json')
    extra.append({'what': what, 'who': 'cl-3.productions', 'link': link, 'from': 'studio pipeline', 'since': pl_since, 'current': pl_since >= cut, 'src': [S('Site__Agent__Studio', 'site/productions/pipeline.json')]})
sl = jl(f'{SRC}/AgileCell__Studio__Production-Office/slate.json') or {}
sl_since = str(sl.get('updated', ''))[:10]
for k, lst in sl.items():
    if isinstance(lst, list):
        for it in lst:
            if isinstance(it, dict) and re.search(r'waiting for Dinis|waits on Dinis', str(it.get('state', '')), re.I):
                extra.append({'what': f"Review the {it.get('title', it.get('id'))} films and sign the exact versions.", 'who': 'cl-1.head-of-production', 'link': url_of('AgileCell__Studio__Production-Office', 'slate.json'), 'from': 'production office', 'since': sl_since, 'current': sl_since >= cut, 'src': [S('AgileCell__Studio__Production-Office', 'slate.json')]})
# curated asks with context (tools/asks.json), kept only while their source still says so
def total_seconds(o):
    if isinstance(o, dict):
        return (o['seconds'] if isinstance(o.get('seconds'), (int, float)) else 0) + sum(total_seconds(v) for k, v in o.items() if k != 'seconds')
    return sum(total_seconds(x) for x in o) if isinstance(o, list) else 0
curated, dropped_asks = [], []
for ak in (jl(f'{HERE}/asks.json') or {}).get('asks', []):
    crepo, cpath, cmust = ak['check']
    try: still = cmust in open(f'{SRC}/{crepo}/{cpath}').read()
    except Exception: still = False
    if not still: dropped_asks.append(ak['id']); continue
    if not link_ok(ak['act_link']): dropped_asks.append(ak['id'] + ' (link)'); continue
    ta = None
    if ak.get('duration'):
        sec = total_seconds(jl(f"{SRC}/{ak['duration'][0]}/{ak['duration'][1]}"))
        if sec: ta = f"a {int(sec // 60)}:{int(round(sec % 60)):02d} watch, {re.search(r'/(v[\d.]+)/', ak['duration'][1]).group(1)}"
    if ak.get('dynamic') == 'abp_summary':
        pj = jl(f'{SRC}/Site__Agent__ABP/site/factory/dinis-cruz/account-b/policies/policies.json') or {}
        raw = json.dumps(pj).lower()
        ak = dict(ak, context=ak['context'] + f" The file holds {len(pj.get('roles', {}))} draft policies (one per agent role) under {len(pj.get('core', {}))} core rules that apply to every agent, plus a media section; it lists {'enforcement modes' if '\"mode' in raw else 'no enforcement modes'}.")
    since = ak['blocks']['since']
    srcids = [S(r, pth) for r, pth in ak['src']]
    out = {'id': ak['id'], 'title': ak['title'], 'kind': ak['kind'], 'what': ak['title'][:119], 'who': ak['blocks']['who'][0] if ak['blocks']['who'] else None,
           'from': ak['from'], 'context': ak['context'], 'why_dinis': ak['why_dinis'], 'options': ak['options'], 'recommendation': ak['recommendation'],
           'blocks': ak['blocks'], 'time_to_act': ta, 'act_link': ak['act_link'], 'link': ak['act_link'], 'unblocks': ak['unblocks'], 'since': since,
           'current': since >= (NOW - datetime.timedelta(days=3)).strftime('%Y-%m-%d'), 'note': ak.get('note'), 'src': srcids}
    curated.append(out)
# Signed exception (cl-1.maestro's record 915e3f0 in Site__Agent__Maestro__Claude__1, cl-1/decisions/2026-11-30-session-links-exception.md):
# session links of the agents named in the asks, in waiting_on_dinis[].agents[].session_url only, each from that agent's public area.
SESSION_RX = re.compile(r'(?:https://claude\.ai/code/)?(session_[0-9A-Za-z]{20,})')
def session_for(full):
    for nm, (sess, repo, rel) in AGENT_SESS.items():
        if fullnames(nm) != full: continue
        if seen[nm]['placeholder']: continue  # a placeholder's session field is not necessarily the incumbent's own
        m = SESSION_RX.search(sess)
        if m: return 'https://claude.ai/code/' + m.group(1), S(repo, rel)
        area = os.path.dirname(f'{SRC}/{repo}/{rel}')
        for fn in ('now.md', 'restart.md'):
            fp = f'{area}/{fn}'
            if os.path.exists(fp):
                for line in open(fp).read().splitlines()[:60]:
                    if nm in line or full in line:
                        m = SESSION_RX.search(line)
                        if m: return 'https://claude.ai/code/' + m.group(1), S(repo, os.path.relpath(fp, f'{SRC}/{repo}'))
        return None, S(repo, rel)
    return mention_session(full)
def mention_session(full):
    # fallback: the agent's own line in a public area file (a cell's now.md, a maestro's now.md or restart.md): its name followed within 60 characters by a session id
    old = re.sub(r'^cl-(\d)\.', lambda m: 'abcdef'[int(m.group(1)) - 1] + '.', full)
    cands = [(r, f) for r, f in [(c['repo'], 'now.md') for c in cells] + [('AgileCell__Studio__Production-Office', 'now.md')]] + \
            [('Site__Agent__Maestro', f'site/factory/dinis-cruz/account-{x}/{fn}') for x in 'abcf' for fn in ('now.md', 'restart.md')]
    for r, f in cands:
        fp = f'{SRC}/{r}/{f}'
        if not os.path.exists(fp): continue
        for line in open(fp).read().splitlines():
            for nm in (full, old):
                m = re.search(r'(?<![\w.-])' + re.escape(nm) + r'(?![\w-])[^\n]{0,60}?(session_[0-9A-Za-z]{20,})', line)
                if m: return 'https://claude.ai/code/' + m.group(1), S(r, f)
    return None, None
for c in (curated if A.session_links else []):
    names = []
    for n in list(c['blocks']['who']) + ([c['who']] if c['who'] else []) + ([c['recommendation']['by']] if c.get('recommendation') else []):
        if n and n not in names: names.append(n)
    c['agents'] = [dict(zip(('session_url', 'src'), session_for(n)), agent=n) for n in names]
    c['agents'] = [{'agent': a['agent'], 'session_url': a['session_url'], 'src': a['src']} for a in c['agents']]
curated.sort(key=lambda x: (-x['unblocks'], x['since']), reverse=False)
curated.sort(key=lambda x: (-x['unblocks'], -int(x['since'].replace('-', ''))))
wait10 = [dict(c) for c in curated][:10]
ex_list = [{'kind': k, 'count': n} for k, n in sorted(excl.items())]
est = {'schema': 'estate-debrief/1', 'read_at': READ_AT, 'window': {'from': activity['window']['from'], 'to': activity['window']['to']},
       'sources': [], 'accounts': [account_row(a) for a in accounts],
       'cells': [{'name': c['repo'], 'topic': c['topic'], 'title': c['title'], 'address': c['address'], 'lead': c['lead'], 'status': c['status'],
                  'started': c['started'], 'account': account_of(c['lead']), 'films': [{'title': c['title'], 'version': v, 'status': c['version_status'][v]} for v in c['versions']],
                  'phase': phase_of(c['status'] or ''), 'src': [S(c['repo'], 'cell.json')]} for c in cells],
       'agents': {'total': len(real), 'by_team': [{'team': t, 'family': family_of(t), 'count': len(n), 'names': []} for t, n in sorted(team_names.items(), key=lambda kv: -len(kv[1]))],
                  'by_account': [{'account': a['id'], 'count': sum(1 for g in real if g['account'] == a['id'])} for a in accounts] + ([{'account': 'unknown', 'count': sum(1 for g in real if g['account'] == 'unknown')}] if any(g['account'] == 'unknown' for g in real) else []),
                  'note': 'Agents with an agent.json in a public area, placeholders excluded; team is the seat repository; role text as written is in data/agents.json. Seats of customer and tool sites are folded into one team; counts and families only, no names.', 'src': [S('Site__Agent__Maestro', MA)]},
       'sessions': {'total': sum(1 for g in real if g['has_session']), 'active': sum(1 for g in real if g['has_session'] and re.match(r'working|active|waiting|setting|starting|live|cell running|set up', g['state'])),
                    'by_account': [{'account': aid, 'count': sum(1 for g in real if g['account'] == aid and g['has_session']), 'active': sum(1 for g in real if g['account'] == aid and g['has_session'] and re.match(r'working|active|waiting|setting|starting|live|cell running|set up', g['state']))} for aid in [a['id'] for a in accounts] + ['unknown']],
                    'how_counted': 'one session per agent area that names a session; written by the agents, not read from Claude, so a session that stopped without updating its area still counts', 'src': [S('Site__Agent__Maestro', MA)]},
       'schedules': {'total': schedules['total'], 'by_rhythm': [{'rhythm': k, 'count': v} for k, v in by_rhythm.most_common()],
                     'by_account': [{'account': k, 'count': len(v)} for k, v in sorted(sched_by_acc.items())],
                     'how_counted': 'wake or wakes fields in agents\' own areas; none or disabled counted under "off or not set"; ids removed; accounts where agents write no wake show 0', 'src': [S('Site__Agent__Maestro', MA)]},
       'repositories': {'total': len(INV), 'by_kind': [{'kind': k, 'count': v} for k, v in kinds.most_common()], 'by_group': repositories['by_group'], 'src': [S('SovereignWebsite__IaC', 'requests/'), S('SovereignWebsite__IaC', 'org/repos.json')]},
       'activity': {'days': act_days, 'top_repos': [{'repo': x['repo'], 'commits': x['commits']} for x in activity['per_repo_top'][:10] if not mask_repo(x['repo']).startswith('a customer')],
                    'top_agents': [{'agent': x['agent'], 'commits': x['commits']} for x in activity['per_agent_top'][:10]],
                    'by_account_per_day': activity['per_account_per_day'], 'total_commits': activity['total_commits'], 'repos_active': activity['repos_active'],
                    'note': 'git log of the default branch in a full-history clone, committer date in UTC; commits without an Agent: trailer (' + str(activity['commits_without_agent_trailer']) + ') count in days and repos but not in agents. Branches: default branch only. Basis change on 30 Nov, after 14:19 UTC: earlier versions counted from shallow clones, which cut history at the first old-dated commit and undercounted (and varied with when they were cloned); from this version the counts come from full-history clones, so 23 to 29 Nov reads higher and steadier than the 4,539 and 4,338 shown before.', 'src': ['all']},
       'waiting_on_dinis': wait10, 'waiting_order': 'ordered by how many things each answer names as waiting, not by priority (counts taken from what each source names: agents, films, questions or repositories); ties newest first', 'waiting_dropped_as_answered_or_unreachable': dropped_asks, 'excluded': ex_list}
for (repo, path), i in sorted(sid.items(), key=lambda t: t[1]):
    real_path = path and '*' not in path
    c = sh(['git', 'log', '-1', '--format=%h', '--', path], cwd=f'{SRC}/{repo}').strip() if real_path else ''
    est['sources'].append({'id': i, 'repo': 'SovereignWebsite/' + repo, 'path': path or '/', 'ref': 'dev', 'commit': c or sources.get(repo, {}).get('commit'), 'url': url_of(repo, path) if real_path and not path.endswith('/') else url_of(repo) + (f'/tree/dev/{path}' if path else '')})
est['sources'].append({'id': 'all', 'repo': 'all repositories listed in the IaC requests/', 'path': 'git log', 'ref': 'dev', 'commit': None, 'url': url_of('SovereignWebsite__IaC')})
side = {'agents': [{'team': g['team'], 'account': g['account'], 'state': g['state']} for g in agents], 'cells': cells, 'schedules': schedules, 'repositories_items': [dict(x, repo=mask_repo(x['repo'])) for x in repositories['items']]}
os.makedirs(OUT, exist_ok=True)
js = json.dumps(est, indent=1, ensure_ascii=False)
# final guard: nothing on the never list may survive in the output
jsg = re.sub(r'"session_url": "https://claude\.ai/code/session_[0-9A-Za-z]+"', '"session_url": "ok"', js)
for kind_, rx in RULES[:4]:
    if rx.search(jsg):
        m = rx.search(jsg); print('LEAK GUARD', kind_, m.group(0)[:20], file=sys.stderr)
for pat in ('[left out]', 'Site__Artist', 'Site__Designer', 'Site__Founder', 'Site__Talent') + tuple(people) + tuple(people_slugs):
    if pat.lower() in js.lower(): print('LEAK GUARD text', pat, file=sys.stderr)
open(f'{OUT}/estate.json', 'w').write(js + '\n'); open(f'{OUT}/agents.json', 'w').write(json.dumps(side, indent=1, ensure_ascii=False) + '\n')
ex = ['# What was left out of data/estate.json', '', f'Built {est["read_at"]} by tools/collect.py. Kinds of thing only, never the values. Counts are how many times a rule fired while reading the sources.', '']
for k, n in sorted(excl.items()): ex.append(f'- {k}: {n} left out')
ex += ['', '## Left out by design (never read into the data set)', '',
       '- login hints and email addresses for accounts; plan tiers and weekly-room figures; session, trigger and environment ids',
       '- connector, server and credential host names; network allowlists; every key, fingerprint, token or vault key and id',
       '- a per-agent map of what each agent can reach: only counts and families appear',
       '- private persons named in group-of-people sites (artists, CVs, founders, managers, authors, talent): names replaced by "a private person"',
       '- anything under sealed/ folders (encrypted) and any private repository', '']
open(f'{OUT}/excluded.md', 'w').write('\n'.join(ex))
print(len(js), 'bytes;', {k: (len(v) if hasattr(v,'__len__') else v) for k, v in est.items()})
