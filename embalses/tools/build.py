#!/usr/bin/env python3
"""Genera embalses/data.json a partir de la base histórica oficial del MITECO
(BD-Embalses, Boletín Hidrológico semanal) para las cuencas del Júcar y del Segura.
Uso: build.py <BD-embalses.mdb> <salida.json>"""
import csv, io, json, subprocess, sys, datetime, unicodedata
from collections import defaultdict

mdb, out_path = sys.argv[1], sys.argv[2]
tables = subprocess.run(["mdb-tables", "-1", mdb], capture_output=True, text=True, check=True).stdout.splitlines()
table = next(t for t in tables if "datos" in t.lower())
raw = subprocess.run(["mdb-export", "-T", "%Y-%m-%d", mdb, table], capture_output=True, text=True, check=True).stdout
rows = list(csv.DictReader(io.StringIO(raw)))
print("tabla:", table, "filas:", len(rows), "columnas:", list(rows[0].keys()))

def norm(s): return "".join(c for c in unicodedata.normalize("NFD", s or "") if unicodedata.category(c) != "Mn").upper()
def num(s):
    s = (s or "").strip().replace(",", ".")
    return float(s) if s else None
def date(s):
    s = s.strip().split(" ")[0]
    if "/" in s:   # formato por defecto de mdbtools: MM/DD/YY
        m, d, y = (int(x) for x in s.split("/"))
        if y < 100: y += 1900 if y >= 50 else 2000
        return datetime.date(y, m, d)
    return datetime.date.fromisoformat(s[:10])

ambitos = sorted({r["AMBITO_NOMBRE"] for r in rows})
print("ámbitos:", ambitos)
CUENCAS = [("jucar", "Júcar", "JUCAR"), ("segura", "Segura", "SEGURA")]

def sub_years(d, n):
    try: return d.replace(year=d.year - n)
    except ValueError: return d.replace(year=d.year - n, day=28)

out = {"generado": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
       "fuente": "MITECO, Boletín Hidrológico semanal, base histórica BD-Embalses",
       "fuente_url": "https://www.miteco.gob.es/content/dam/miteco/es/agua/temas/evaluacion-de-los-recursos-hidricos/boletin-hidrologico/Historico-de-embalses/BD-Embalses.zip",
       "cuencas": []}
for cid, nombre, key in CUENCAS:
    rs = [r for r in rows if key in norm(r["AMBITO_NOMBRE"])]
    by_date = defaultdict(dict)   # fecha -> embalse -> (cap, vol)
    for r in rs:
        cap, vol = num(r["AGUA_TOTAL"]), num(r["AGUA_ACTUAL"])
        if cap and vol is not None:
            by_date[date(r["FECHA"])][r["EMBALSE_NOMBRE"].strip()] = (cap, vol)
    fechas = sorted(by_date)
    last = fechas[-1]
    def snap(target):
        c = [f for f in fechas if f <= target]
        if not c: return None
        f = c[-1]
        if (target - f).days > 14: return None
        d = by_date[f]; cap = sum(v[0] for v in d.values()); vol = sum(v[1] for v in d.values())
        return {"fecha": f.isoformat(), "capacidad": round(cap, 1), "volumen": round(vol, 1), "pct": round(100 * vol / cap, 1)}
    actual = snap(last)
    comp = {"semana": snap(last - datetime.timedelta(days=7)),
            "mes": snap(last - datetime.timedelta(days=28)),
            "anio1": snap(sub_years(last, 1)), "anio2": snap(sub_years(last, 2)), "anio10": snap(sub_years(last, 10))}
    prev_y = by_date.get(datetime.date.fromisoformat(comp["anio1"]["fecha"])) if comp["anio1"] else {}
    prev_m = by_date.get(datetime.date.fromisoformat(comp["mes"]["fecha"])) if comp["mes"] else {}
    emb = []
    for n, (cap, vol) in by_date[last].items():
        e = {"nombre": n.title() if n.isupper() else n, "capacidad": round(cap, 1), "volumen": round(vol, 1), "pct": round(100 * vol / cap, 1)}
        if prev_m and n in prev_m: e["pct_mes"] = round(100 * prev_m[n][1] / prev_m[n][0], 1)
        if prev_y and n in prev_y: e["pct_anio1"] = round(100 * prev_y[n][1] / prev_y[n][0], 1)
        emb.append(e)
    emb.sort(key=lambda e: -e["capacidad"])
    serie = [snap(f) for f in fechas if f >= sub_years(last, 10)]
    out["cuencas"].append({"id": cid, "nombre": nombre, "ambitos": sorted({r["AMBITO_NOMBRE"] for r in rs}),
                           "actual": actual, "comparativas": comp, "embalses": emb,
                           "serie": [[s["fecha"], s["pct"]] for s in serie if s]})
    print(nombre, actual, {k: (v and v["pct"]) for k, v in comp.items()})
json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
