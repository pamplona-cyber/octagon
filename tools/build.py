#!/usr/bin/env python3
"""Gera as versões públicas (3D, Planta, Luz e Dimensões) de todos os eventos.

Uso:
  python3 tools/build.py SNAP DL --missing   # lista ids de arquivos que faltam (um por linha)
  python3 tools/build.py SNAP DL             # gera <evento>/index.html e a página inicial

SNAP: pasta exportada do banco do app (events/, events/<id>/slots/, events/<id>/x/, brands/, lib/). Nunca inclui deals.
DL:   pasta com arquivos baixados do app (<id>.<ext>).
"""
import glob, html, json, os, re, shutil, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
snap, dl = sys.argv[1], sys.argv[2]
missing_mode = '--missing' in sys.argv
ok_id = re.compile(r'[0-9a-f]{32}').fullmatch
ok_eid = re.compile(r'[a-z0-9][a-z0-9-]{0,39}').fullmatch

def load(p):
    d = json.load(open(p))
    return d.get('data', d) if isinstance(d, dict) else {}

def find_file(i):
    for p in glob.glob(os.path.join(dl, i + '.*')) + glob.glob(os.path.join(ROOT, '*', 'files', i + '.*')):
        return p
    return None

events = {os.path.basename(p)[:-5]: load(p) for p in glob.glob(os.path.join(snap, 'events', '*.json'))}
events = {k: v for k, v in events.items() if ok_eid(k)}
allbrands = {os.path.basename(p)[:-5]: load(p) for p in glob.glob(os.path.join(snap, 'brands', '*.json'))}
lib = {os.path.basename(p)[:-5]: load(p) for p in glob.glob(os.path.join(snap, 'lib', '*.json'))}

def xdocs(eid):
    out = {}
    for n in ('planta', 'luz'):
        p = os.path.join(snap, 'events', eid, 'x', n + '.json')
        if os.path.exists(p):
            v = load(p)
            if isinstance(v, dict): out[n] = v
    return out

def arena_of(eid):
    a = xdocs(eid).get('planta', {}).get('arena')
    v = lib.get(a) if isinstance(a, str) else None
    return (a, v) if isinstance(v, dict) and v.get('kind') == 'arena' else (None, None)

def needed(ev):
    ids = set()
    for bid in ev.get('brands') or []:
        for x in (allbrands.get(bid, {}).get('logos') or []):
            if ok_id(str(x.get('id', ''))): ids.add(x['id'])
    if ok_id(str(ev.get('lona') or '')): ids.add(ev['lona'])
    return ids

def needed_ev(eid, ev):
    ids = needed(ev)
    a, v = arena_of(eid)
    if v and ok_id(str(v.get('img') or '')): ids.add(v['img'])
    return ids

if missing_mode:
    miss = sorted({i for eid, ev in events.items() for i in needed_ev(eid, ev) if not find_file(i)})
    print('\n'.join(miss))
    sys.exit(0)

tpl = open(os.path.join(ROOT, 'tools', 'app.html')).read()
tpl = re.sub(r'^<title>.*?</title>\s*', '', tpl)
for eid, ev in events.items():
    out = os.path.join(ROOT, eid)
    stage = os.path.join(ROOT, '.' + eid + '-novo')
    shutil.rmtree(stage, ignore_errors=True)
    os.makedirs(os.path.join(stage, 'files'))
    files = {}
    for i in sorted(needed_ev(eid, ev)):
        src = find_file(i)
        if not src:
            print('faltando arquivo', eid, i); continue
        shutil.copy(src, os.path.join(stage, 'files', os.path.basename(src)))
        files[i] = 'files/' + os.path.basename(src)
    slots = {os.path.basename(p)[:-5]: {'brand': load(p).get('brand')} for p in glob.glob(os.path.join(snap, 'events', eid, 'slots', '*.json'))}
    brands = {b: {k: allbrands[b].get(k) for k in ('name', 'mode', 'fg', 'bg', 'logos', 'logo')} for b in (ev.get('brands') or []) if b in allbrands}
    x = xdocs(eid)
    elib = {}
    oid = ev.get('octo') or 'octo-cagetech-720'
    if isinstance(lib.get(oid), dict) and lib[oid].get('kind') == 'octo':
        elib[oid] = {k: lib[oid].get(k) for k in ('kind', 'name', 'ponta', 'area', 'aresta', 'h', 'colH', 'colW', 'walk', 'created')}
    a, v = arena_of(eid)
    if v:
        elib[a] = {k: v.get(k) for k in ('kind', 'name', 'img', 'wpx', 'hpx', 'mpp', 'cal', 'created')}
    f = x.get('luz', {}).get('forn')
    if isinstance(f, str) and isinstance(lib.get(f), dict) and lib[f].get('kind') == 'forn':
        elib[f] = {'kind': 'forn', 'name': lib[f].get('name'), 'items': []}
    data = {'eid': eid, 'event': {k: ev.get(k) for k in ('name', 'date', 'local', 'lona', 'lonaRot', 'brands', 'lonaMap', 'status', 'octo')}, 'slots': slots, 'brands': brands, 'files': files, 'x': x, 'lib': elib}
    blob = json.dumps(data, ensure_ascii=False).replace('<', '\\u003c')
    name = html.escape(ev.get('name') or 'Octógono')
    head = ('<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
            f'<meta name="robots" content="noindex,nofollow"><title>{name} · Octógono</title><style>body{{margin:0}}[hidden]{{display:none!important}}</style>'
            f'<script>window.__STATIC__={blob};</script>')
    open(os.path.join(stage, 'index.html'), 'w').write(head + '</head><body>' + tpl + '</body></html>')
    shutil.rmtree(out, ignore_errors=True)
    os.rename(stage, out)
    print('ok', eid, len(files), 'arquivos', len(slots), 'posições')

def fdate(d):
    return '/'.join(reversed(d.split('-'))) if re.fullmatch(r'\d{4}-\d{2}-\d{2}', d or '') else ''
items = sorted(events.items(), key=lambda kv: kv[1].get('created') or 0, reverse=True)
cards = ''.join(f'<a href="{eid}/"><span><b>{html.escape(ev.get("name") or eid)}</b><br><small>{html.escape(" · ".join(x for x in (fdate(ev.get("date")), ev.get("local") or "") if x))}</small></span><span>Abrir →</span></a>' for eid, ev in items)
page = open(os.path.join(ROOT, 'tools', 'home.html')).read().replace('<!--EVENTOS-->', cards)
open(os.path.join(ROOT, 'index.html'), 'w').write(page)
print('ok página inicial', len(items), 'eventos')
