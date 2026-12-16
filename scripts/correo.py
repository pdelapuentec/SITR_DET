# -*- coding: utf-8 -*-
"""
Envía por correo el resumen diario de las señales SITR de El Teniente.
Lo llama el workflow una vez al día (después de las 12:00 de Chile) si
configuraste los secretos SMTP_* y CORREO_PARA en GitHub.
"""
import datetime as dt
import json
import os
import smtplib
import sys
from email.message import EmailMessage
from pathlib import Path
from zoneinfo import ZoneInfo

DATA = Path(__file__).resolve().parent.parent / "docs" / "data"
CL = ZoneInfo("America/Santiago")
VERDE, ROJO, GRIS = "#0aac23", "#dc3c3d", "#666666"


def f(v):
    return "–" if v is None else f"{v:.1f}".replace(".", ",") + " %"


def lectura_de_ayer(hist, hoy):
    ayer = hoy - dt.timedelta(days=1)
    pts = [p for p in hist if dt.datetime.fromisoformat(p["t"]).astimezone(CL).date() == ayer]
    return pts[-1] if pts else None


def armar(estado, hist, url):
    e = estado["el_teniente"]
    g = estado["grupos"]
    ref = estado["referencias"]
    leido = dt.datetime.fromisoformat(estado["leido"]).astimezone(CL)
    ant = lectura_de_ayer(hist, leido.date())
    inval = [dict(s, grupo=k) for k, d in g.items() for s in d["senales"] if not s["valida"]]

    def cambio(clave, actual):
        if not ant or ant.get(clave) is None or actual is None:
            return ""
        d = actual - ant[clave]
        if abs(d) < 0.05:
            return f' <span style="color:{GRIS}">(igual que ayer)</span>'
        return f' <span style="color:{GRIS}">({"▲" if d > 0 else "▼"} {abs(d):.1f} pp vs. ayer)</span>'.replace(".", ",", 1)

    if inval:
        titular = f'<span style="color:{ROJO}">✕</span> {len(inval)} señal(es) inválida(s) en El Teniente'
    else:
        titular = f'<span style="color:{VERDE}">✓</span> Todas las señales de El Teniente están válidas'

    filas = "".join(
        f"<tr><td style='padding:4px 10px 4px 0'><b>{k}</b></td><td style='padding:4px 10px'>{d['validas']} de {d['total']}</td>"
        f"<td style='padding:4px 0'>{f(d['pct'])}</td></tr>" for k, d in g.items())
    tabla_inv = ""
    if inval:
        tabla_inv = "<h3 style='font-size:14px;margin:16px 0 6px'>Señales inválidas</h3><table style='border-collapse:collapse;font-size:13px'>" + "".join(
            f"<tr><td style='padding:3px 10px 3px 0'>{s['grupo']}</td><td style='padding:3px 10px'>{s['ssee']}</td>"
            f"<td style='padding:3px 10px'>{s['senal']}</td><td style='padding:3px 0;color:{ROJO}'>{s['calidad']}</td></tr>" for s in inval[:40]) + "</table>"

    html = f"""<div style="font-family:Segoe UI,Arial,sans-serif;color:#191919;max-width:640px">
<p style="font-size:12px;color:{GRIS};margin:0">Disponibilidad SITR · lectura del {leido:%d-%m-%Y %H:%M} (hora de Chile)</p>
<h2 style="font-size:18px;margin:4px 0 12px">{titular}</h2>
<p style="font-size:15px;margin:0 0 10px">El Teniente: <b>{f(e['pct'])}</b> ({e['validas']} de {e['total']}){cambio('el_teniente', e['pct'])}</p>
<table style="border-collapse:collapse;font-size:14px">{filas}</table>
<p style="font-size:14px;margin:14px 0 4px">Codelco completo: <b>{f(ref['Codelco']['pct'])}</b> ({ref['Codelco']['invalidas']} inválidas){cambio('codelco', ref['Codelco']['pct'])}</p>
<p style="font-size:14px;margin:0">Sistema eléctrico nacional: <b>{f(ref['Sistema']['pct'])}</b>{cambio('sistema', ref['Sistema']['pct'])}</p>
{tabla_inv}
<p style="font-size:13px;margin:18px 0 0"><a href="{url}">Ver la página con los gráficos</a></p>
<p style="font-size:11px;color:{GRIS}">Fuente: tablero «Disponibilidad OnLine de SITR», Coordinador Eléctrico Nacional.</p></div>"""
    estado_txt = "OK" if not inval else f"{len(inval)} inválidas"
    asunto = f"SITR El Teniente {leido:%d-%m} · {estado_txt} · {f(e['pct'])} · Codelco {f(ref['Codelco']['pct'])}"
    return asunto, html


def main():
    srv, para = os.environ.get("SMTP_SERVIDOR"), os.environ.get("CORREO_PARA")
    if not srv or not para:
        print("Correo no configurado: se omite.")
        return
    estado = json.loads((DATA / "estado.json").read_text(encoding="utf-8"))
    hist = json.loads((DATA / "historial.json").read_text(encoding="utf-8")) if (DATA / "historial.json").exists() else []
    if estado.get("error"):
        print("La última lectura falló; se envía igual con los últimos datos buenos.")
    asunto, html = armar(estado, hist, os.environ.get("URL_PAGINA", ""))
    msg = EmailMessage()
    msg["Subject"] = asunto
    msg["From"] = os.environ.get("SMTP_REMITENTE") or os.environ["SMTP_USUARIO"]
    msg["To"] = para
    msg.set_content("Este resumen se ve en formato HTML.")
    msg.add_alternative(html, subtype="html")
    with smtplib.SMTP(srv, int(os.environ.get("SMTP_PUERTO", "587")), timeout=60) as s:
        s.starttls()
        s.login(os.environ["SMTP_USUARIO"], os.environ["SMTP_CLAVE"])
        s.send_message(msg)
    print("Correo enviado a", para)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("ERROR al enviar correo:", e)
        sys.exit(1)
