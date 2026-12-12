"""
Averigua DE DÓNDE vino cada archivo sospechoso:
  1. La "marca de la web" de Windows (Zone.Identifier): zona, URL de descarga y página.
  2. El historial de descargas de Chrome, Edge, Brave, Opera, Vivaldi y Firefox.
  3. La carpeta donde está (WhatsApp, Telegram, Outlook, comprimido, USB, Inicio…).
  4. La firma digital (quién publicó el programa).
"""
import os
import re
import glob
import json
import shutil
import sqlite3
import tempfile
import subprocess
from pathlib import Path
from datetime import datetime
from urllib.parse import urlparse
from urllib.request import url2pathname

import config as C

ZONAS = {
    0: "Este equipo",
    1: "Red local",
    2: "Sitio de confianza",
    3: "Internet",
    4: "Sitio restringido (peligroso)",
}

SITIOS_ALOJAMIENTO = (
    "mediafire.com", "mega.nz", "mega.io", "drive.google.com", "drive.usercontent.google.com",
    "docs.google.com", "dropbox.com", "dropboxusercontent.com", "onedrive.live.com", "1drv.ms",
    "sharepoint.com", "wetransfer.com", "we.tl", "cdn.discordapp.com", "media.discordapp.net",
    "github.com", "githubusercontent.com", "gitlab.com", "sourceforge.net", "4shared.com",
    "gofile.io", "pixeldrain.com", "transfer.sh", "catbox.moe", "filebin.net", "sendspace.com",
    "uptobox.com", "1fichier.com", "terabox.com", "file.io", "anonfiles.com", "zippyshare.com",
)
ACORTADORES = ("bit.ly", "tinyurl.com", "cutt.ly", "t.co", "is.gd", "ow.ly", "rebrand.ly",
               "shorturl.at", "acortar.link", "rb.gy", "goo.su", "linktr.ee")
SITIOS_OFICIALES = (
    "microsoft.com", "windowsupdate.com", "dl.google.com", "apple.com", "adobe.com",
    "mozilla.org", "mozilla.net", "python.org", "oracle.com", "java.com", "nvidia.com",
    "amd.com", "intel.com", "hp.com", "dell.com", "lenovo.com", "epicgames.com",
    "steampowered.com", "zoom.us", "whatsapp.com", "videolan.org", "7-zip.org", "rarlab.com",
    "win-rar.com", "libreoffice.org", "gimp.org", "spotify.com", "discord.com", "brave.com",
    "opera.com", "telegram.org", "geogebra.org", "canva.com",
)
DOMINIOS_BARATOS = (".xyz", ".top", ".click", ".icu", ".cyou", ".buzz", ".tk", ".ml", ".ga",
                    ".cf", ".gq", ".rest", ".monster", ".zip", ".mov", ".lol")
PALABRAS_PIRATERIA = ("crack", "keygen", "patch", "activator", "activador", "kmspico",
                      "full-version", "fullversion", "gratis-full", "serial", "mod-apk",
                      "warez", "repack", "unlocker", "hack")

CANALES_POR_SITIO = [
    ("web.whatsapp.com", "WhatsApp Web"),
    ("whatsapp.net", "WhatsApp"),
    ("mail.google.com", "Correo (Gmail)"),
    ("mail-attachment.googleusercontent.com", "Correo (Gmail)"),
    ("outlook.live.com", "Correo (Outlook)"),
    ("outlook.office.com", "Correo (Outlook)"),
    ("outlook.office365.com", "Correo (Outlook)"),
    ("mail.yahoo.com", "Correo (Yahoo)"),
    ("web.telegram.org", "Telegram Web"),
    ("discord.com", "Discord"),
    ("cdn.discordapp.com", "Discord"),
    ("teams.microsoft.com", "Microsoft Teams"),
    ("classroom.google.com", "Google Classroom"),
    ("facebook.com", "Facebook"),
    ("messenger.com", "Messenger"),
    ("instagram.com", "Instagram"),
]

CANALES_POR_RUTA = [
    (r"whatsapp", "WhatsApp", "Está en una carpeta de WhatsApp: lo recibiste en un chat"),
    (r"telegram", "Telegram", "Está en la carpeta de descargas de Telegram"),
    (r"content\.outlook|[\\/]olk[0-9a-f]*[\\/]", "Correo (Outlook)",
     "Es un adjunto abierto desde Outlook"),
    (r"[\\/]discord[\\/]", "Discord", "Está en una carpeta de Discord"),
    (r"[\\/]rar\$ex[^\\/]*[\\/]", "Archivo comprimido",
     "Se abrió directamente desde un .rar/.zip con WinRAR"),
    (r"[\\/]7zo[^\\/]*[\\/]", "Archivo comprimido",
     "Se abrió directamente desde un comprimido con 7-Zip"),
    (r"[\\/]temp\d+_[^\\/]+\.zip[\\/]", "Archivo comprimido",
     "Se abrió directamente desde un .zip con el Explorador de Windows"),
    (r"start menu[\\/]programs[\\/]startup", "Inicio de Windows",
     "Está configurado para ejecutarse cada vez que inicias sesión"),
    (r"[\\/]inetcache[\\/]", "Caché del navegador",
     "Está en la caché de Internet (lo guardó un navegador o Outlook)"),
]

TEXTOS_PELIGRO_NAVEGADOR = {
    1: "El navegador avisó que este tipo de archivo es peligroso",
    2: "El navegador marcó la dirección de descarga como peligrosa",
    3: "El navegador detectó contenido peligroso",
    4: "El navegador advirtió que podía ser peligroso",
    5: "El navegador avisó que es un archivo poco común (casi nadie lo descarga)",
    6: "El navegador mostró una advertencia y se eligió conservarlo de todas formas",
    7: "El navegador marcó el sitio como peligroso",
    8: "El navegador lo marcó como software no deseado",
}

ESTADOS_FIRMA = {
    "Valid": "Válida",
    "NotSigned": "Sin firma",
    "HashMismatch": "Alterada (el archivo fue modificado después de firmarse)",
    "NotTrusted": "No confiable",
    "UnknownError": "No se pudo verificar",
    "NotSupportedFileFormat": "No aplica",
    "Incompatible": "No aplica",
}


def _coincide(host, dominios):
    return any(host == d or host.endswith("." + d) for d in dominios)


def dominio_de(url):
    if not url:
        return ""
    if url.startswith("blob:"):
        url = url[5:]
    try:
        host = (urlparse(url).hostname or "").lower()
    except ValueError:
        return ""
    return host[4:] if host.startswith("www.") else host


def _url_valida(url):
    if not url:
        return None
    url = url.strip()
    if url.lower() in ("about:internet", "about:blank", ""):
        return None
    return url


def formatear_fecha(ts):
    if not ts:
        return None
    try:
        return datetime.fromtimestamp(ts).strftime("%d/%m/%Y %H:%M")
    except (OverflowError, OSError, ValueError):
        return None


def leer_zona(ruta):
    """Lee el flujo Zone.Identifier que Windows agrega a los archivos descargados."""
    if not C.ES_WINDOWS:
        return None
    try:
        with open(ruta + ":Zone.Identifier", "rb") as f:
            crudo = f.read(8192)
    except OSError:
        return None
    if crudo.startswith(b"\xff\xfe"):
        texto = crudo.decode("utf-16", "ignore")
    else:
        texto = crudo.decode("utf-8", "ignore")
    datos = {}
    for linea in texto.splitlines():
        clave, sep, valor = linea.partition("=")
        if sep:
            datos[clave.strip().lower()] = valor.strip()
    try:
        zona = int(datos.get("zoneid", ""))
    except ValueError:
        zona = None
    return {
        "zona": zona,
        "zona_texto": ZONAS.get(zona, "Desconocida"),
        "host_url": _url_valida(datos.get("hosturl")),
        "referrer_url": _url_valida(datos.get("referrerurl")),
    }


def unidades_extraibles():
    """Lista las raíces de memorias USB / discos extraíbles conectados."""
    raices = []
    if C.ES_WINDOWS:
        try:
            import ctypes
            import string
            mascara = ctypes.windll.kernel32.GetLogicalDrives()
            for i, letra in enumerate(string.ascii_uppercase):
                if letra in "AB" or not mascara & (1 << i):
                    continue
                raiz = f"{letra}:\\"
                if ctypes.windll.kernel32.GetDriveTypeW(raiz) == 2:
                    raices.append(raiz)
        except Exception:
            pass
        return raices
    usuario = os.environ.get("USER", "")
    for base in (f"/media/{usuario}", f"/run/media/{usuario}", "/media"):
        if os.path.isdir(base):
            for nombre in os.listdir(base):
                ruta = os.path.join(base, nombre)
                if os.path.ismount(ruta) and ruta not in raices:
                    raices.append(ruta)
    return raices


def _abrir_copia(ruta_db, carpeta_tmp):
    """Copia la base de datos (el navegador la tiene bloqueada) y la abre en solo lectura."""
    destino = os.path.join(carpeta_tmp, f"db_{len(os.listdir(carpeta_tmp))}.sqlite")
    try:
        shutil.copy2(ruta_db, destino)
        for sufijo in ("-wal", "-journal"):
            if os.path.exists(ruta_db + sufijo):
                try:
                    shutil.copy2(ruta_db + sufijo, destino + sufijo)
                except OSError:
                    pass
        return sqlite3.connect(destino)
    except (OSError, sqlite3.Error):
        try:
            uri = Path(ruta_db).absolute().as_uri() + "?mode=ro&immutable=1"
            return sqlite3.connect(uri, uri=True)
        except (OSError, ValueError, sqlite3.Error):
            return None


def _bases_chromium():
    h, la, ad = C.HOME, C.LOCALAPPDATA, C.APPDATA
    if C.ES_WINDOWS:
        return [
            ("Google Chrome", os.path.join(la, "Google", "Chrome", "User Data")),
            ("Microsoft Edge", os.path.join(la, "Microsoft", "Edge", "User Data")),
            ("Brave", os.path.join(la, "BraveSoftware", "Brave-Browser", "User Data")),
            ("Vivaldi", os.path.join(la, "Vivaldi", "User Data")),
            ("Opera", os.path.join(ad, "Opera Software", "Opera Stable")),
            ("Opera GX", os.path.join(ad, "Opera Software", "Opera GX Stable")),
        ]
    cfg = os.path.join(h, ".config")
    return [
        ("Google Chrome", os.path.join(cfg, "google-chrome")),
        ("Chromium", os.path.join(cfg, "chromium")),
        ("Microsoft Edge", os.path.join(cfg, "microsoft-edge")),
        ("Brave", os.path.join(cfg, "BraveSoftware", "Brave-Browser")),
        ("Opera", os.path.join(cfg, "opera")),
    ]


def _perfiles_firefox():
    if C.ES_WINDOWS:
        bases = [os.path.join(C.APPDATA, "Mozilla", "Firefox", "Profiles")]
    else:
        bases = [os.path.join(C.HOME, ".mozilla", "firefox"),
                 os.path.join(C.HOME, "snap", "firefox", "common", ".mozilla", "firefox")]
    perfiles = []
    for b in bases:
        perfiles += [p for p in glob.glob(os.path.join(b, "*"))
                     if os.path.isfile(os.path.join(p, "places.sqlite"))]
    return perfiles


def _ts_chrome(t):
    return (t / 1_000_000 - 11_644_473_600) if t else None


def _uri_a_ruta(uri):
    try:
        p = urlparse(uri)
        return url2pathname(p.path) if p.scheme == "file" else None
    except (ValueError, OSError):
        return None


class HistorialDescargas:
    """Índice de todo lo que los navegadores registran como descargado."""

    def __init__(self):
        self._por_ruta = {}
        self._por_nombre = {}
        self.fuentes = []
        self._cargado = False

    def cargar(self):
        if self._cargado:
            return
        self._cargado = True
        tmp = tempfile.mkdtemp(prefix="kikai_")
        try:
            for navegador, base in _bases_chromium():
                if not os.path.isdir(base):
                    continue
                for db in glob.glob(os.path.join(base, "History")) + \
                        glob.glob(os.path.join(base, "*", "History")):
                    self._leer_chromium(navegador, db, tmp)
            for perfil in _perfiles_firefox():
                self._leer_firefox(perfil, tmp)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def _agregar(self, ruta, info):
        if not ruta:
            return
        clave = os.path.normcase(ruta)
        actual = self._por_ruta.get(clave)
        if actual is None or (info.get("fecha_ts") or 0) > (actual.get("fecha_ts") or 0):
            self._por_ruta[clave] = info
        self._por_nombre.setdefault(os.path.basename(ruta).lower(), []).append(info)

    def _leer_chromium(self, navegador, ruta_db, tmp):
        con = _abrir_copia(ruta_db, tmp)
        if con is None:
            return
        try:
            columnas = {fila[1] for fila in con.execute("PRAGMA table_info(downloads)")}
            if not columnas:
                return
            deseadas = ["id", "target_path", "current_path", "tab_url", "tab_referrer_url",
                        "referrer", "site_url", "start_time", "mime_type", "danger_type"]
            sel = [c for c in deseadas if c in columnas]
            filas = con.execute(f"SELECT {', '.join(sel)} FROM downloads").fetchall()
            cadenas = {}
            try:
                for id_, url in con.execute(
                        "SELECT id, url FROM downloads_url_chains ORDER BY id, chain_index"):
                    cadenas.setdefault(id_, []).append(url)
            except sqlite3.Error:
                pass
            perfil = os.path.basename(os.path.dirname(ruta_db))
            for fila in filas:
                d = dict(zip(sel, fila))
                cadena = cadenas.get(d.get("id"), [])
                url = cadena[-1] if cadena else None
                pagina = d.get("tab_url") or d.get("referrer") or d.get("site_url")
                if pagina == url:
                    pagina = d.get("referrer") or d.get("tab_referrer_url")
                info = {
                    "navegador": navegador,
                    "perfil": perfil,
                    "url_descarga": url,
                    "url_inicial": cadena[0] if len(cadena) > 1 and cadena[0] != url else None,
                    "pagina": _url_valida(pagina),
                    "fecha_ts": _ts_chrome(d.get("start_time")),
                    "aviso_navegador": TEXTOS_PELIGRO_NAVEGADOR.get(d.get("danger_type")),
                }
                self._agregar(d.get("target_path"), info)
                if d.get("current_path") != d.get("target_path"):
                    self._agregar(d.get("current_path"), info)
            self.fuentes.append(f"{navegador} ({perfil})")
        except sqlite3.Error:
            pass
        finally:
            con.close()

    def _leer_firefox(self, perfil, tmp):
        con = _abrir_copia(os.path.join(perfil, "places.sqlite"), tmp)
        if con is None:
            return
        try:
            consulta = """
                SELECT a.content, p.url, a.dateAdded
                FROM moz_annos a
                JOIN moz_anno_attributes n ON n.id = a.anno_attribute_id
                JOIN moz_places p ON p.id = a.place_id
                WHERE n.name = 'downloads/destinationFileURI'
            """
            for contenido, url, fecha in con.execute(consulta):
                info = {
                    "navegador": "Mozilla Firefox",
                    "perfil": os.path.basename(perfil),
                    "url_descarga": url,
                    "url_inicial": None,
                    "pagina": None,
                    "fecha_ts": fecha / 1_000_000 if fecha else None,
                    "aviso_navegador": None,
                }
                self._agregar(_uri_a_ruta(contenido or ""), info)
            self.fuentes.append(f"Mozilla Firefox ({os.path.basename(perfil)})")
        except sqlite3.Error:
            pass
        finally:
            con.close()

    def buscar(self, ruta):
        self.cargar()
        info = self._por_ruta.get(os.path.normcase(os.path.abspath(ruta)))
        if info:
            return dict(info, coincidencia="exacta")
        candidatos = self._por_nombre.get(os.path.basename(ruta).lower())
        if candidatos:
            mejor = max(candidatos, key=lambda i: i.get("fecha_ts") or 0)
            return dict(mejor, coincidencia="por nombre")
        return None


def _texto_ps(valor):
    """
    Windows PowerShell 5.1 a veces convierte un texto en un objeto JSON
    ({"value": "...", "PSPath": ...}). Esto siempre devuelve un str.
    """
    if isinstance(valor, dict):
        valor = valor.get("value") or valor.get("Value") or ""
    return valor if isinstance(valor, str) else ""


def verificar_firmas(rutas):
    """
    Revisa la firma digital (Authenticode) de varios archivos con una sola llamada
    a PowerShell. Devuelve {ruta_normalizada: {"estado", "estado_texto", "firmante"}}.
    """
    if not C.ES_WINDOWS or not rutas:
        return {}
    tmp = None
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False,
                                         encoding="utf-8") as f:
            f.write("\n".join(rutas))
            tmp = f.name
        lista = tmp.replace("'", "''")
        script = (
            "$ErrorActionPreference='SilentlyContinue';"
            "[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
            f"$rutas = Get-Content -LiteralPath '{lista}' -Encoding UTF8;"
            "$r = foreach($p in $rutas){ $s = Get-AuthenticodeSignature -LiteralPath $p;"
            " $f=''; if($s.SignerCertificate){ $f=$s.SignerCertificate.GetNameInfo('SimpleName',$false) };"
            " [pscustomobject]@{Ruta=[string]$p; Estado=[string]$s.Status; Firmante=[string]$f} };"
            "ConvertTo-Json -InputObject @($r) -Compress"
        )
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True, timeout=180,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        salida = proc.stdout.decode("utf-8", "ignore").strip()
        if not salida:
            return {}
        datos = json.loads(salida)
        if isinstance(datos, dict):
            datos = [datos]
        resultado = {}
        for d in datos:
            if not isinstance(d, dict):
                continue
            ruta = _texto_ps(d.get("Ruta"))
            if not ruta:
                continue
            estado = _texto_ps(d.get("Estado"))
            resultado[os.path.normcase(os.path.abspath(ruta))] = {
                "estado": estado,
                "estado_texto": ESTADOS_FIRMA.get(estado, estado or "Desconocido"),
                "firmante": _texto_ps(d.get("Firmante")),
            }
        return resultado
    except Exception:
        return {}
    finally:
        if tmp:
            try:
                os.remove(tmp)
            except OSError:
                pass


def clasificar_sitio(url, pagina=None):
    """
    Describe el sitio de descarga. Devuelve dominio, tipo, alertas (texto para la persona)
    y banderas (para el puntaje): pirata, ip, alojamiento, acortador, dominio_barato, oficial.
    """
    dominio = dominio_de(url) or dominio_de(pagina)
    tipo, alertas, banderas = None, [], []
    if not dominio:
        return {"dominio": None, "tipo": None, "alertas": alertas, "banderas": banderas}

    if re.fullmatch(r"[\d.]+|\[?[0-9a-f:]+\]?", dominio):
        tipo = "dirección IP directa"
        banderas.append("ip")
        alertas.append("Se descargó de una dirección IP sin nombre de sitio: es muy típico del malware")
    elif _coincide(dominio, SITIOS_ALOJAMIENTO):
        tipo = "sitio para compartir archivos"
        banderas.append("alojamiento")
        alertas.append("Es un sitio donde cualquier persona puede subir archivos: "
                       "no garantiza que sea seguro")
    elif _coincide(dominio, ACORTADORES):
        tipo = "acortador de enlaces"
        banderas.append("acortador")
        alertas.append("El enlace pasaba por un acortador que oculta el destino real")
    elif _coincide(dominio, SITIOS_OFICIALES):
        tipo = "sitio oficial conocido"
        banderas.append("oficial")
    if dominio.endswith(DOMINIOS_BARATOS):
        banderas.append("dominio_barato")
        alertas.append("El dominio usa una terminación barata muy usada en fraudes")

    texto_urls = " ".join(u.lower() for u in (url, pagina) if u)
    if any(p in texto_urls for p in PALABRAS_PIRATERIA):
        banderas.append("pirata")
        alertas.append("La página parece ofrecer programas piratas, cracks o hacks: "
                       "es la fuente número uno de virus")
    return {"dominio": dominio, "tipo": tipo, "alertas": alertas, "banderas": banderas}


def _canal_por_url(*urls):
    for url in urls:
        dom = dominio_de(url)
        if not dom:
            continue
        for sitio, canal in CANALES_POR_SITIO:
            if dom == sitio or dom.endswith("." + sitio):
                return canal
    return None


def _canal_por_ruta(ruta_low):
    for patron, canal, explicacion in CANALES_POR_RUTA:
        if re.search(patron, ruta_low):
            return canal, explicacion
    return None, None


def determinar_origen(amenaza, historial=None):
    ruta = amenaza["ruta"]
    ruta_low = ruta.lower()
    zona = amenaza.get("zona") or {}
    o = {
        "canal": "Desconocido",
        "explicacion": None,
        "navegador": None,
        "url_descarga": None,
        "url_inicial": None,
        "pagina": None,
        "fecha_descarga": None,
        "zona": zona.get("zona_texto"),
        "aviso_navegador": None,
        "confianza": None,
        "carpeta": os.path.dirname(ruta),
        "sitio": None,
        "tipo_sitio": None,
        "alertas_sitio": [],
        "banderas": [],
        "resumen": "",
    }

    registro = historial.buscar(ruta) if historial else None
    if registro:
        o.update({
            "navegador": registro["navegador"],
            "url_descarga": registro.get("url_descarga"),
            "url_inicial": registro.get("url_inicial"),
            "pagina": registro.get("pagina"),
            "fecha_descarga": formatear_fecha(registro.get("fecha_ts")),
            "aviso_navegador": registro.get("aviso_navegador"),
            "confianza": "confirmado" if registro["coincidencia"] == "exacta" else "probable",
        })
    o["url_descarga"] = o["url_descarga"] or zona.get("host_url")
    o["pagina"] = o["pagina"] or zona.get("referrer_url")
    if not o["confianza"] and (zona.get("host_url") or zona.get("referrer_url")):
        o["confianza"] = "confirmado"

    canal_web = _canal_por_url(o["pagina"], o["url_descarga"])
    canal_ruta, explicacion_ruta = _canal_por_ruta(ruta_low)
    if amenaza.get("extraible"):
        o["canal"] = "Memoria USB"
        o["explicacion"] = "Está en una memoria USB o disco extraíble"
    elif canal_web:
        o["canal"] = canal_web
        o["explicacion"] = f"Se descargó desde {canal_web}"
    elif canal_ruta:
        o["canal"] = canal_ruta
        o["explicacion"] = explicacion_ruta
    elif o["navegador"]:
        o["canal"] = "Navegador web"
        o["explicacion"] = f"Se descargó con {o['navegador']}"
    elif o["url_descarga"] or (zona.get("zona") or 0) >= 3:
        o["canal"] = "Internet"
        o["explicacion"] = "Windows lo marcó como descargado de internet"
    else:
        o["explicacion"] = ("No hay registro de descarga: pudo copiarse de una USB, crearlo otro "
                            "programa o descargarse con un navegador cuyo historial se borró")

    sitio = clasificar_sitio(o["url_descarga"], o["pagina"])
    o["sitio"], o["tipo_sitio"] = sitio["dominio"], sitio["tipo"]
    o["alertas_sitio"], o["banderas"] = sitio["alertas"], sitio["banderas"]

    partes = []
    if o["sitio"]:
        partes.append(f"desde {o['sitio']}")
    if o["navegador"]:
        partes.append(f"con {o['navegador']}")
    if o["fecha_descarga"]:
        partes.append(f"el {o['fecha_descarga']}")
    if partes:
        o["resumen"] = "Descargado " + " ".join(partes)
    else:
        o["resumen"] = o["canal"]
    return o
