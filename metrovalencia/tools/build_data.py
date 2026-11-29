#!/usr/bin/env python3
"""Compacta el GTFS estático de Metrovalencia en metrovalencia/data.json.

Fuente: GTFS de Metro Valencia (FGV) vía Mobility Database, feed mdb-2830
        https://files.mobilitydatabase.org/mdb-2830/latest.zip
Uso:    python3 build_data.py <carpeta_gtfs_descomprimido> <salida.json>
"""
import csv, json, math, sys, os
from collections import defaultdict

src, out = sys.argv[1], sys.argv[2]
def rd(name):
    with open(os.path.join(src, name), newline='', encoding='utf-8-sig') as f:
        for r in csv.DictReader(f):
            yield {k.strip(): (v or '').strip() for k, v in r.items()}

def hms(t):
    h, m, s = t.split(':'); return int(h)*3600 + int(m)*60 + int(s)

stops = {r['stop_id']: r for r in rd('stops.txt')}
routes = {r['route_id']: r for r in rd('routes.txt')}
shapes = defaultdict(list)
for r in rd('shapes.txt'):
    shapes[r['shape_id']].append((int(r['shape_pt_sequence']), float(r['shape_pt_lat']), float(r['shape_pt_lon'])))
for k in shapes: shapes[k].sort()

LAT0 = 39.47
KX = 111320*math.cos(math.radians(LAT0)); KY = 110540
def xy(lat, lon): return (lon*KX, lat*KY)

def shape_cum(pts):
    cum = [0.0]
    for a, b in zip(pts, pts[1:]):
        ax, ay = xy(a[1], a[2]); bx, by = xy(b[1], b[2])
        cum.append(cum[-1] + math.hypot(bx-ax, by-ay))
    return cum

def project(pts, cum, lat, lon, start):
    """Distancia a lo largo del trazado del punto más cercano, sin retroceder de 'start'."""
    px, py = xy(lat, lon); best = (1e18, start)
    for i in range(len(pts)-1):
        if cum[i+1] < start - 1: continue
        ax, ay = xy(pts[i][1], pts[i][2]); bx, by = xy(pts[i+1][1], pts[i+1][2])
        dx, dy = bx-ax, by-ay; L2 = dx*dx + dy*dy
        t = 0 if L2 == 0 else max(0, min(1, ((px-ax)*dx + (py-ay)*dy)/L2))
        d = math.hypot(px-(ax+t*dx), py-(ay+t*dy))
        s = max(start, cum[i] + t*math.sqrt(L2))
        if d < best[0]: best = (d, s)
    return best[1]

trips = {}
for r in rd('trips.txt'): trips[r['trip_id']] = r
st = defaultdict(list)
for r in rd('stop_times.txt'):
    st[r['trip_id']].append((int(r['stop_sequence']), r['stop_id'], hms(r['arrival_time']), hms(r['departure_time'])))

shape_ids = sorted(shapes, key=int)
shape_cums = {k: shape_cum(shapes[k]) for k in shape_ids}
stop_ids = sorted(stops, key=int); stop_idx = {s: i for i, s in enumerate(stop_ids)}
route_ids = sorted(routes); route_idx = {r: i for i, r in enumerate(route_ids)}
services = sorted({t['service_id'] for t in trips.values()}); svc_idx = {s: i for i, s in enumerate(services)}

patterns, pat_idx, pat_cache = [], {}, {}
tlist = []
for tid, t in trips.items():
    seq = sorted(st[tid])
    if len(seq) < 2 or t['shape_id'] not in shapes: continue
    t0 = seq[0][2]
    key = (t['shape_id'], tuple((s[1], s[2]-t0, s[3]-t0) for s in seq))
    if key not in pat_idx:
        pts, cum = shapes[t['shape_id']], shape_cums[t['shape_id']]
        dist, cur = [], 0.0
        for _, sid, _, _ in seq:
            cur = project(pts, cum, float(stops[sid]['stop_lat']), float(stops[sid]['stop_lon']), cur)
            dist.append(round(cur))
        pat_idx[key] = len(patterns)
        patterns.append({'sh': shape_ids.index(t['shape_id']),
                         's': [stop_idx[s[1]] for s in seq],
                         'a': [s[2]-t0 for s in seq], 'd': [s[3]-t0 for s in seq],
                         'm': dist})
    tlist.append([int(tid), route_idx[t['route_id']], svc_idx[t['service_id']], pat_idx[key], t0, t['trip_headsign']])

# calendario: servicios activos por fecha (YYYYMMDD)
import datetime
active = defaultdict(set)
for r in rd('calendar.txt'):
    d0 = datetime.datetime.strptime(r['start_date'], '%Y%m%d').date()
    d1 = datetime.datetime.strptime(r['end_date'], '%Y%m%d').date()
    days = [r[k] == '1' for k in ('monday','tuesday','wednesday','thursday','friday','saturday','sunday')]
    d = d0
    while d <= d1:
        if days[d.weekday()]: active[d.strftime('%Y%m%d')].add(svc_idx[r['service_id']])
        d += datetime.timedelta(days=1)
for r in rd('calendar_dates.txt'):
    s = svc_idx.get(r['service_id'])
    if s is None: continue
    (active[r['date']].add if r['exception_type'] == '1' else active[r['date']].discard)(s)

data = {
  'source': 'GTFS Metro Valencia (FGV) · Mobility Database mdb-2830',
  'stops': [[stops[s]['stop_name'], round(float(stops[s]['stop_lat']), 5), round(float(stops[s]['stop_lon']), 5)] for s in stop_ids],
  'routes': [[routes[r]['route_short_name'], routes[r]['route_long_name'], '#'+routes[r]['route_color']] for r in route_ids],
  'shapes': [[[round(p[1], 5), round(p[2], 5)] for p in shapes[k]] for k in shape_ids],
  'patterns': patterns,
  'trips': tlist,
  'calendar': {d: sorted(v) for d, v in sorted(active.items())},
}
with open(out, 'w', encoding='utf-8') as f: json.dump(data, f, ensure_ascii=False, separators=(',', ':'))
print('trips', len(tlist), 'patterns', len(patterns), 'shapes', len(shape_ids), 'dates', len(active), 'bytes', os.path.getsize(out))
