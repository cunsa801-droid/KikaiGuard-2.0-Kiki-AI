"""
Genera el informe del escaneo en dos formatos:
  - HTML: bonito, para abrir en el navegador o imprimir.
  - TXT : sencillo, para guardar o compartir.
También guarda un historial con los últimos escaneos.
"""
import os
import json
import html
from datetime import datetime

import config as C

COLORES = {"ALTO": "#e11d48", "MEDIO": "#d97706", "BAJO": "#2563eb"}
FONDOS = {"ALTO": "#ffe4e9", "MEDIO": "#fff3d6", "BAJO": "#e3eeff"}


def _asegurar_carpeta():
    os.makedirs(C.INFORMES_DIR, exist_ok=True)


def _e(texto):
    return html.escape(str(texto)) if texto is not None else ""


def _tamano(n):
    if n is None:
        return "N/D"
    for unidad in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.0f} {unidad}" if unidad == "B" else f"{n:.1f} {unidad}"
        n /= 1024
    return f"{n:.1f} TB"


def _informe_txt(r):
    am = r["amenazas"]
    L = ["=" * 72, f"  INFORME DE ESCANEO - {C.NOMBRE_APP} {C.VERSION}", "=" * 72,
         f"Fecha del escaneo   : {r['fecha']}",
         f"Archivos revisados  : {r['total']}",
         f"Amenazas detectadas : {len(am)}",
         f"Duración            : {r['duracion']} s"]
    if r.get("cancelado"):
        L.append("AVISO: el escaneo se detuvo antes de terminar.")
    L.append("-" * 72)
    if not am:
        L.append("RESULTADO: No se encontraron amenazas.")
    for i, a in enumerate(am, 1):
        o = a.get("origen") or {}
        L += ["", f"[{i}] RIESGO {a['riesgo']} ({a['puntaje']}/100) - {a['nombre']}",
              f"    Ubicación : {a['ruta']}",
              f"    Huella    : {a.get('hash') or 'N/D'}",
              "    Por qué es sospechoso:"]
        L += [f"      - {x['texto']}" for x in a["razones"]]
        L.append("    De dónde viene:")
        L.append(f"      - Canal   : {o.get('canal')} — {o.get('explicacion') or ''}")
        for etiqueta, clave in (("Sitio", "sitio"), ("Descarga", "url_descarga"),
                                ("Página", "pagina"), ("Navegador", "navegador"),
                                ("Fecha", "fecha_descarga")):
            if o.get(clave):
                L.append(f"      - {etiqueta:<8}: {o[clave]}")
        for al in o.get("alertas_sitio", []):
            L.append(f"      ! {al}")
        L.append("    Qué hacer:")
        L += [f"      {n}. {x['texto']}" for n, x in enumerate(
            [x for x in a.get("recomendaciones", []) if x["tipo"] != "si_ya_abriste"], 1)]
        ya = [x for x in a.get("recomendaciones", []) if x["tipo"] == "si_ya_abriste"]
        if ya:
            L.append("    Si ya lo abriste:")
            L += [f"      * {x['texto']}" for x in ya]
    L += ["", "=" * 72, "  FIN DEL INFORME", "=" * 72]
    return "\n".join(L)


_CSS = """
:root{--tinta:#0f172a;--suave:#64748b;--linea:#e2e8f0;--fondo:#f4f6fb;--acento:#0d9488}
*{box-sizing:border-box}
body{margin:0;background:var(--fondo);color:var(--tinta);font:15px/1.55 "Segoe UI",system-ui,sans-serif}
.envoltura{max-width:960px;margin:0 auto;padding:32px 20px 60px}
header{background:#0b1020;color:#e8edf7;border-radius:18px;padding:28px 30px;display:flex;
  justify-content:space-between;align-items:center;gap:20px;flex-wrap:wrap}
header h1{margin:0;font-size:24px;letter-spacing:.2px}
header p{margin:4px 0 0;color:#93a0bd;font-size:13px}
.marca{display:flex;align-items:center;gap:14px}
.escudo{width:44px;height:50px}
.estado{padding:8px 16px;border-radius:999px;font-weight:600;font-size:13px}
.resumen{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:14px;margin:20px 0 28px}
.dato{background:#fff;border:1px solid var(--linea);border-radius:14px;padding:16px 18px}
.dato b{display:block;font-size:26px;line-height:1.2}
.dato span{color:var(--suave);font-size:13px}
.amenaza{background:#fff;border:1px solid var(--linea);border-radius:16px;margin-bottom:18px;
  overflow:hidden;page-break-inside:avoid}
.cabeza{display:flex;gap:14px;align-items:flex-start;padding:18px 22px;border-bottom:1px solid var(--linea)}
.insignia{font-weight:700;font-size:12px;padding:5px 11px;border-radius:999px;white-space:nowrap}
.cabeza h2{margin:0;font-size:17px;word-break:break-all}
.ruta{font:12px/1.4 Consolas,monospace;color:var(--suave);word-break:break-all;margin-top:3px}
.barra{height:6px;background:var(--linea);border-radius:9px;margin-top:10px;overflow:hidden}
.barra i{display:block;height:100%}
.cuerpo{display:grid;grid-template-columns:1fr 1fr;gap:0}
.bloque{padding:16px 22px}
.bloque+.bloque{border-left:1px solid var(--linea)}
.bloque.ancho{grid-column:1/-1;border-left:none;border-top:1px solid var(--linea)}
h3{font-size:11px;letter-spacing:1.2px;text-transform:uppercase;color:var(--suave);margin:0 0 10px}
ul,ol{margin:0;padding-left:20px} li{margin:4px 0}
.kv{display:grid;grid-template-columns:110px 1fr;gap:4px 10px;font-size:14px}
.kv dt{color:var(--suave)} .kv dd{margin:0;word-break:break-all}
.alerta{background:#fff7ed;border:1px solid #fed7aa;color:#9a3412;padding:8px 12px;border-radius:10px;
  font-size:13px;margin-top:8px}
.ya{background:#fef2f2;border-radius:12px;padding:12px 16px;margin-top:12px}
.ya h4{margin:0 0 6px;font-size:13px;color:#b91c1c}
a{color:var(--acento)}
.vacio{background:#fff;border:1px solid var(--linea);border-radius:16px;padding:40px;text-align:center}
.vacio h2{color:var(--acento);margin:0 0 6px}
footer{color:var(--suave);font-size:12px;text-align:center;margin-top:30px}
@media(max-width:700px){.cuerpo{grid-template-columns:1fr}.bloque+.bloque{border-left:none;border-top:1px solid var(--linea)}}
@media print{body{background:#fff}header{-webkit-print-color-adjust:exact;print-color-adjust:exact}}
"""

_ESCUDO = ('<svg class="escudo" viewBox="0 0 44 50"><path d="M22 2 40 9v14c0 12-8 21-18 25C12 44 4 35 4 23V9z" '
           'fill="#38e0b5"/><path d="M14 25l6 6 11-12" stroke="#0b1020" stroke-width="4" fill="none" '
           'stroke-linecap="round" stroke-linejoin="round"/></svg>')


def _enlace(url, largo=70):
    if not url:
        return ""
    corto = url if len(url) <= largo else url[:largo - 1] + "…"
    if url.startswith(("http://", "https://")):
        return f'<a href="{_e(url)}" rel="noopener noreferrer">{_e(corto)}</a>'
    return _e(corto)


def _tarjeta_amenaza(a):
    o = a.get("origen") or {}
    color, fondo = COLORES[a["riesgo"]], FONDOS[a["riesgo"]]
    razones = "".join(f"<li>{_e(x['texto'])}</li>" for x in a["razones"])

    filas = [("Cómo llegó", f"<b>{_e(o.get('canal'))}</b><br>{_e(o.get('explicacion'))}")]
    if o.get("sitio"):
        tipo = f" <span style='color:#64748b'>({_e(o['tipo_sitio'])})</span>" if o.get("tipo_sitio") else ""
        filas.append(("Sitio", _e(o["sitio"]) + tipo))
    if o.get("url_descarga"):
        filas.append(("Descargado de", _enlace(o["url_descarga"])))
    if o.get("pagina"):
        filas.append(("Página", _enlace(o["pagina"])))
    if o.get("navegador"):
        filas.append(("Navegador", _e(o["navegador"])))
    if o.get("fecha_descarga"):
        filas.append(("Fecha", _e(o["fecha_descarga"])))
    if a.get("firma"):
        firma = a["firma"]
        filas.append(("Firma digital", _e(firma["estado_texto"]) +
                      (f" — {_e(firma['firmante'])}" if firma.get("firmante") else "")))
    filas.append(("Tamaño", _tamano(a.get("tamano"))))
    if a.get("creado"):
        filas.append(("Llegó al equipo", _e(a["creado"])))
    kv = "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in filas)
    alertas = "".join(f"<div class='alerta'>⚠ {_e(al)}</div>"
                      for al in o.get("alertas_sitio", []) + ([o["aviso_navegador"]] if o.get("aviso_navegador") else []))

    recs = [x for x in a.get("recomendaciones", []) if x["tipo"] != "si_ya_abriste"]
    ya = [x for x in a.get("recomendaciones", []) if x["tipo"] == "si_ya_abriste"]
    recs_html = "".join(f"<li>{_e(x['texto'])}</li>" for x in recs)
    ya_html = ""
    if ya:
        ya_html = ("<div class='ya'><h4>Si ya lo abriste</h4><ol>" +
                   "".join(f"<li>{_e(x['texto'])}</li>" for x in ya) + "</ol></div>")
    vt = ""
    if a.get("hash"):
        vt = (f"<div class='ruta' style='margin-top:10px'>SHA256: {_e(a['hash'])} · "
              f"<a href='https://www.virustotal.com/gui/file/{_e(a['hash'])}'>Ver en VirusTotal</a></div>")

    return f"""
<section class="amenaza">
  <div class="cabeza">
    <span class="insignia" style="background:{fondo};color:{color}">{a['riesgo']} · {a['puntaje']}/100</span>
    <div style="flex:1;min-width:0">
      <h2>{_e(a['nombre'])}</h2>
      <div class="ruta">{_e(a['ruta'])}</div>
      <div class="barra"><i style="width:{a['puntaje']}%;background:{color}"></i></div>
    </div>
  </div>
  <div class="cuerpo">
    <div class="bloque"><h3>Por qué es sospechoso</h3><ul>{razones}</ul></div>
    <div class="bloque"><h3>De dónde viene</h3><dl class="kv">{kv}</dl>{alertas}</div>
    <div class="bloque ancho"><h3>Qué hacer</h3><ol>{recs_html}</ol>{ya_html}{vt}</div>
  </div>
</section>"""


def _informe_html(r):
    am = r["amenazas"]
    n = {k: sum(1 for a in am if a["riesgo"] == k) for k in ("ALTO", "MEDIO", "BAJO")}
    if not am:
        estado = "<span class='estado' style='background:#123c33;color:#38e0b5'>Sin amenazas</span>"
        cuerpo = ("<div class='vacio'><h2>Todo en orden</h2><p>No se encontraron archivos "
                  "sospechosos en las carpetas revisadas.</p></div>")
    else:
        estado = (f"<span class='estado' style='background:#3b1020;color:#ff8aa0'>"
                  f"{len(am)} amenaza{'s' if len(am) != 1 else ''}</span>")
        cuerpo = "".join(_tarjeta_amenaza(a) for a in am)
    aviso = ("<p style='color:#b45309'><b>Aviso:</b> el escaneo se detuvo antes de terminar.</p>"
             if r.get("cancelado") else "")
    carpetas = "".join(f"<li>{_e(p)}</li>" for p in r.get("rutas", []))
    fuentes = ", ".join(r.get("fuentes_historial") or []) or "ninguno encontrado"
    total_txt = f"{r['total']:,}".replace(",", ".")

    return f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Informe {C.NOMBRE_APP} – {_e(r['fecha'])}</title>
<style>{_CSS}</style></head>
<body><div class="envoltura">
<header>
  <div class="marca">{_ESCUDO}<div><h1>Informe de escaneo</h1>
  <p>{C.NOMBRE_APP} {C.VERSION} · {_e(r['fecha'])}</p></div></div>
  {estado}
</header>
<div class="resumen">
  <div class="dato"><b>{total_txt}</b><span>archivos revisados</span></div>
  <div class="dato"><b style="color:{COLORES['ALTO']}">{n['ALTO']}</b><span>riesgo alto</span></div>
  <div class="dato"><b style="color:{COLORES['MEDIO']}">{n['MEDIO']}</b><span>riesgo medio</span></div>
  <div class="dato"><b style="color:{COLORES['BAJO']}">{n['BAJO']}</b><span>riesgo bajo</span></div>
  <div class="dato"><b>{r['duracion']} s</b><span>duración</span></div>
</div>
{aviso}
{cuerpo}
<footer>
  <p>Carpetas revisadas:</p><ul style="list-style:none;padding:0">{carpetas}</ul>
  <p>Historiales de descarga consultados: {_e(fuentes)}</p>
  <p>KikaiGuard detecta señales sospechosas; no reemplaza a un antivirus completo como Microsoft Defender.</p>
</footer>
</div></body></html>"""


def generar_informe(resultado):
    """Crea los informes HTML y TXT. Devuelve la ruta del HTML."""
    _asegurar_carpeta()
    marca = datetime.now().strftime("%Y%m%d_%H%M%S")
    ruta_html = os.path.join(C.INFORMES_DIR, f"informe_{marca}.html")
    ruta_txt = os.path.join(C.INFORMES_DIR, f"informe_{marca}.txt")
    with open(ruta_html, "w", encoding="utf-8") as f:
        f.write(_informe_html(resultado))
    with open(ruta_txt, "w", encoding="utf-8") as f:
        f.write(_informe_txt(resultado))
    return ruta_html


def cargar_historial():
    try:
        with open(C.HISTORIAL_ARCHIVO, encoding="utf-8") as f:
            datos = json.load(f)
        return datos if isinstance(datos, list) else []
    except (OSError, ValueError):
        return []


def guardar_en_historial(resultado, ruta_informe):
    historial = cargar_historial()
    am = resultado["amenazas"]
    historial.insert(0, {
        "fecha": resultado["fecha"],
        "total": resultado["total"],
        "amenazas": len(am),
        "alto": sum(1 for a in am if a["riesgo"] == "ALTO"),
        "medio": sum(1 for a in am if a["riesgo"] == "MEDIO"),
        "bajo": sum(1 for a in am if a["riesgo"] == "BAJO"),
        "duracion": resultado["duracion"],
        "cancelado": resultado.get("cancelado", False),
        "informe": ruta_informe,
    })
    os.makedirs(C.DATOS_DIR, exist_ok=True)
    with open(C.HISTORIAL_ARCHIVO, "w", encoding="utf-8") as f:
        json.dump(historial[:50], f, indent=2, ensure_ascii=False)
