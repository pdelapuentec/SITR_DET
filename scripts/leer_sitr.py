# -*- coding: utf-8 -*-
"""
Lee el tablero público "Disponibilidad OnLine de SITR" del Coordinador Eléctrico
Nacional y guarda el estado de las señales de Codelco El Teniente en docs/data/.

Pensado para correr en GitHub Actions (ver .github/workflows/sitr.yml), pero
funciona igual en cualquier PC:  pip install playwright && playwright install chromium
                                 python scripts/leer_sitr.py
"""
import asyncio
import csv
import datetime as dt
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DATA = RAIZ / "docs" / "data"
MASHUP = "https://qap-prd.coordinador.cl/ext/extensions/mashup_Dashboard_Scada_Disponibilidad/mashup_Dashboard_Scada_Disponibilidad.html"
DIAS_HISTORIAL = 120  # cuántos días de lecturas se guardan

GRUPOS = [
    {"grupo": "COTEN", "descripcion": "Enlace CODELCOTEN (Cobre, Sewell, Traful)", "filtros": {"ENLACE_ICCP_RTU": ["CODELCOTEN"]}},
    {"grupo": "COTE", "descripcion": "Enlace CODELCOTE_DNPI (EDAC Teniente y CEX)", "filtros": {"ENLACE_ICCP_RTU": ["CODELCOTE_DNPI"]}},
    {"grupo": "MINERO", "descripcion": "S/E Minero de Codelco (vía CELEO_REDES)", "filtros": {"SUBSTN": ["MINERO"], "COORDINADO": ["CODELCO"]}},
]

# Se ejecuta dentro del tablero (Qlik Sense). Usa la API "Capability" del propio
# tablero: app.field().selectValues y app.clearAll (la variante enigma getField se cuelga).
JS = r"""
async ({grupos}) => {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const qlik = window.qlik || await new Promise((res, rej) => window.require(['js/qlik'], res, rej));
  const app = qlik.currApp();
  for (let i = 0; i < 120 && !(app.model && app.model.enigmaModel); i++) await sleep(500);
  if (!(app.model && app.model.enigmaModel)) return {ok: false, motivo: 'El tablero no cargó datos (sin conexión al motor Qlik)'};
  const doc = app.model.enigmaModel;

  const tabla = await doc.getObject('CmmUfRB');    // detalle de señales
  const torta = await doc.getObject('HHgPQ');      // conteo Válido / Inválido
  const resumen = await doc.getObject('ktDnS');    // % mensual por coordinado

  async function filtrar(f) {
    await app.clearAll();
    for (const [campo, vals] of Object.entries(f)) await app.field(campo).selectValues(vals, false, true);
  }
  async function filasDetalle() {
    const l = await tabla.getLayout();
    const n = l.qHyperCube.qSize.qcy, w = l.qHyperCube.qSize.qcx;
    const cols = [...l.qHyperCube.qDimensionInfo, ...l.qHyperCube.qMeasureInfo].map((x) => x.qFallbackTitle);
    const filas = [];
    for (let top = 0; top < n; top += 1000) {
      const p = await tabla.getHyperCubeData('/qHyperCubeDef', [{qTop: top, qLeft: 0, qWidth: w, qHeight: Math.min(1000, n - top)}]);
      for (const r of p[0].qMatrix) filas.push(r.map((c) => c.qText));
    }
    return {cols, filas};
  }
  async function calidad(f) {
    await filtrar(f);
    const p = await torta.getHyperCubeData('/qHyperCubeDef', [{qTop: 0, qLeft: 0, qWidth: 2, qHeight: 10}]);
    const out = {};
    for (const r of p[0].qMatrix) out[r[0].qText] = r[1].qNum;
    return out;
  }

  const res = {ok: true, grupos: {}};
  for (const g of grupos) { await filtrar(g.filtros); res.grupos[g.grupo] = await filasDetalle(); }
  res.codelco = await calidad({COORDINADO: ['CODELCO']});
  res.sistema = await calidad({});
  await filtrar({COORDINADO: ['CODELCO']});
  const lr = await resumen.getLayout();
  const pr = await resumen.getHyperCubeData('/qHyperCubeDef', [{qTop: 0, qLeft: 0, qWidth: lr.qHyperCube.qSize.qcx, qHeight: 5}]);
  res.mensual = {cols: [...lr.qHyperCube.qDimensionInfo, ...lr.qHyperCube.qMeasureInfo].map((x) => x.qFallbackTitle),
                 fila: (pr[0].qMatrix[0] || []).map((c) => c.qText)};
  await app.clearAll();
  return res;
}
"""


async def leer():
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        nav = await p.chromium.launch()
        try:
            pag = await nav.new_page(viewport={"width": 1400, "height": 900}, locale="es-CL")
            await pag.goto(MASHUP, wait_until="domcontentloaded", timeout=120_000)
            for _ in range(120):
                if await pag.evaluate("() => typeof window.require === 'function' && !!(window.require.defined && window.require.defined('js/qlik'))"):
                    break
                await pag.wait_for_timeout(500)
            await pag.wait_for_timeout(3000)
            return await pag.evaluate(JS, {"grupos": GRUPOS})
        finally:
            await nav.close()


def pct(v, n):
    return round(100 * v / n, 2) if n else None


def idx(cols, *claves):
    for i, c in enumerate(cols):
        if any(k in c.upper() for k in claves):
            return i
    return None


def procesar(crudo, ahora):
    grupos = {}
    tot = val = 0
    for g in GRUPOS:
        d = crudo["grupos"][g["grupo"]]
        c = d["cols"]
        i = {k: idx(c, *v) for k, v in {"irn": ["IRN"], "ssee": ["SSEE"], "valor": ["VALOR"], "tipo": ["TIPO"],
                                         "senal": ["ID_TEXT"], "calidad": ["CALIDAD"], "enlace": ["ENLACE"], "tag": ["TAG"]}.items()}
        senales = []
        for f in d["filas"]:
            s = {k: (" ".join((f[j] or "").split()) if j is not None and j < len(f) else None) for k, j in i.items()}
            s["valida"] = (s["calidad"] or "").upper().startswith("V")
            senales.append(s)
        por_ssee = {}
        for s in senales:
            e = por_ssee.setdefault(s["ssee"] or "-", {"total": 0, "validas": 0})
            e["total"] += 1
            e["validas"] += s["valida"]
        n, v = len(senales), sum(s["valida"] for s in senales)
        tot, val = tot + n, val + v
        grupos[g["grupo"]] = {"descripcion": g["descripcion"], "total": n, "validas": v, "invalidas": n - v,
                              "pct": pct(v, n), "por_ssee": por_ssee, "senales": senales}

    def ref(q):
        v, i = int(q.get("Válido", 0)), int(q.get("Inválido", 0))
        return {"total": v + i, "validas": v, "invalidas": i, "pct": pct(v, v + i)}

    m = crudo.get("mensual", {})
    mensual = []
    for col, valor in zip(m.get("cols", [])[1:], m.get("fila", [])[1:]):
        try:
            mensual.append({"periodo": col, "pct": float(valor.replace("%", "").replace(",", "."))})
        except ValueError:
            pass
    fuente = mensual[-1]["periodo"] if mensual and any(ch.isdigit() for ch in mensual[-1]["periodo"][:2]) else None

    return {
        "leido": ahora.isoformat(timespec="seconds"),
        "fuente_actualizado": fuente,
        "el_teniente": {"total": tot, "validas": val, "invalidas": tot - val, "pct": pct(val, tot)},
        "grupos": grupos,
        "referencias": {"Codelco": ref(crudo["codelco"]), "Sistema": ref(crudo["sistema"])},
        "mensual_codelco": mensual,
        "error": None,
    }


def guardar(ruta, obj):
    tmp = ruta.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(ruta)


def main():
    DATA.mkdir(parents=True, exist_ok=True)
    ahora = dt.datetime.now(dt.timezone.utc)
    try:
        crudo = asyncio.run(leer())
        if not crudo.get("ok"):
            raise RuntimeError(crudo.get("motivo", "respuesta inesperada del tablero"))
        estado = procesar(crudo, ahora)
    except Exception as e:  # deja el último estado bueno y marca el error
        ruta = DATA / "estado.json"
        estado = json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}
        estado["error"] = {"mensaje": str(e), "cuando": ahora.isoformat(timespec="seconds")}
        guardar(ruta, estado)
        print("ERROR:", e)
        sys.exit(1)

    guardar(DATA / "estado.json", estado)

    ruta_h = DATA / "historial.json"
    hist = json.loads(ruta_h.read_text(encoding="utf-8")) if ruta_h.exists() else []
    punto = {"t": estado["leido"], "el_teniente": estado["el_teniente"]["pct"],
             "inv_teniente": estado["el_teniente"]["invalidas"],
             "codelco": estado["referencias"]["Codelco"]["pct"], "sistema": estado["referencias"]["Sistema"]["pct"]}
    for g, d in estado["grupos"].items():
        punto[g] = d["pct"]
    hist.append(punto)
    limite = ahora - dt.timedelta(days=DIAS_HISTORIAL)
    hist = [p for p in hist if dt.datetime.fromisoformat(p["t"]) >= limite]
    guardar(ruta_h, hist)

    with open(DATA / "historial.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh, delimiter=";")
        cols = ["t", "el_teniente", "COTEN", "COTE", "MINERO", "inv_teniente", "codelco", "sistema"]
        w.writerow(cols)
        for p in hist:
            w.writerow([p["t"]] + ["" if p.get(c) is None else str(p[c]).replace(".", ",") for c in cols[1:]])

    e = estado["el_teniente"]
    print(f"OK {estado['leido']}: El Teniente {e['validas']}/{e['total']} ({e['pct']} %), "
          f"Codelco {estado['referencias']['Codelco']['pct']} %, Sistema {estado['referencias']['Sistema']['pct']} %")


if __name__ == "__main__":
    main()
