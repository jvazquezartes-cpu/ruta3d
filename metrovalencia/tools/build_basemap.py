#!/usr/bin/env python3
"""Genera metrovalencia/basemap.json (mapa base dibujado) a partir de respuestas Overpass (JSON, `out geom`).

Datos: © colaboradores de OpenStreetMap (ODbL), vía Overpass API.
Uso:   python3 build_basemap.py <carpeta_con_json> <salida.json>
Archivos esperados en la carpeta: places, coast, majorN, majorS, minor, res (.json)
Consultas usadas (bbox sur,oeste,norte,este):
  places: node[place~"^(city|town|village|suburb)$"](39.07,-0.62,39.64,-0.30)
  coast : way[natural=coastline](39.07,-0.45,39.64,-0.20)
  major : way[highway~"^(motorway|trunk|primary)$"] (toda la red, en dos bloques N/S)
  minor : way[highway~"^(secondary|tertiary)$"](39.42,-0.43,39.51,-0.32)
  res   : way[highway=residential](39.445,-0.41,39.49,-0.345)
"""
import json, math, os, sys
src, out = sys.argv[1], sys.argv[2]
KX = 111320*math.cos(math.radians(39.47)); KY = 110540

def load(n):
    f = os.path.join(src, n+'.json')
    if not os.path.exists(f) or os.path.getsize(f) == 0: return []
    try: return json.load(open(f, encoding='utf-8')).get('elements', [])
    except Exception: return []

def dp(pts, tol):
    if len(pts) < 3: return pts
    ax, ay = pts[0][1]*KX, pts[0][0]*KY; bx, by = pts[-1][1]*KX, pts[-1][0]*KY
    dx, dy = bx-ax, by-ay; L = math.hypot(dx, dy); best, idx = -1, 0
    for i in range(1, len(pts)-1):
        px, py = pts[i][1]*KX, pts[i][0]*KY
        d = math.hypot(px-ax, py-ay) if L == 0 else abs(dy*(px-ax)-dx*(py-ay))/L
        if d > best: best, idx = d, i
    if best <= tol: return [pts[0], pts[-1]]
    return dp(pts[:idx+1], tol)[:-1] + dp(pts[idx:], tol)

def ways(names, tol):
    res = []
    for n in names:
        for e in load(n):
            g = e.get('geometry')
            if not g: continue
            pts = [[round(p['lat'], 5), round(p['lon'], 5)] for p in g]
            pts = dp(pts, tol)
            if len(pts) >= 2: res.append(pts)
    return res

rank = {'city': 3, 'town': 2, 'village': 1, 'suburb': 1}
places = [[e['tags'].get('name'), round(e['lat'], 5), round(e['lon'], 5), rank.get(e['tags'].get('place'), 1)]
          for e in load('places') if e.get('tags', {}).get('name')]
data = {'places': places, 'coast': ways(['coast'], 8), 'major': ways(['majorN', 'majorS'], 6),
        'minor': ways(['minor'], 4), 'res': ways(['res'], 3)}
json.dump(data, open(out, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print({k: len(v) for k, v in data.items()}, os.path.getsize(out), 'bytes')
