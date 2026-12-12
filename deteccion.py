"""
Motor de detección de KikaiGuard.

Cada archivo recibe un PUNTAJE de 0 a 100 sumando señales sospechosas:
  - Nombre engañoso: doble extensión, carácter invisible RLO, relleno de espacios,
    nombre de proceso de Windows fuera de su carpeta, lista negra.
  - Contenido que no coincide con la extensión (un ".jpg" que en realidad es un .exe).
  - Ubicación peligrosa: carpeta de Inicio, Temp, raíz de una USB.
  - Scripts con instrucciones típicas de malware (descargas ocultas, PowerShell codificado…).
  - Accesos directos que lanzan comandos (virus de accesos directos de USB).
  - Huella SHA256 de malware conocido.
  - Marca de descarga de internet y firma digital del archivo.

Después se investiga el origen de cada amenaza y se generan recomendaciones.
"""
import os
import re
import json
import time
import hashlib
from datetime import datetime

import config as C
import origen
from recomendaciones import generar_recomendaciones

PATRONES = [(re.compile(p), pts, txt) for p, pts, txt in C.PATRONES_SCRIPT]


def calcular_sha256(ruta, bloque=1024 * 1024):
    """Devuelve el hash SHA256 de un archivo, o None si falla o es muy grande."""
    try:
        if os.path.getsize(ruta) > C.MAX_TAMANO_HASH:
            return None
        h = hashlib.sha256()
        with open(ruta, "rb") as f:
            for bloque_datos in iter(lambda: f.read(bloque), b""):
                h.update(bloque_datos)
        return h.hexdigest()
    except OSError:
        return None


def nivel_riesgo(puntaje):
    if puntaje >= C.UMBRAL_ALTO:
        return "ALTO"
    if puntaje >= C.UMBRAL_MEDIO:
        return "MEDIO"
    if puntaje >= C.UMBRAL_REPORTE:
        return "BAJO"
    return None


def _low(ruta):
    return os.path.abspath(ruta).lower()


def _leer_cabecera(ruta, n=4):
    try:
        with open(ruta, "rb") as f:
            return f.read(n)
    except OSError:
        return b""


def _es_oculto(ruta):
    if not C.ES_WINDOWS:
        return False
    try:
        return bool(os.stat(ruta).st_file_attributes & 2)
    except (OSError, AttributeError):
        return False


def _fecha_creacion(st):
    ts = getattr(st, "st_birthtime", None)
    if ts is None:
        ts = st.st_ctime if C.ES_WINDOWS else st.st_mtime
    return ts


def cargar_hashes():
    hashes = {k.lower(): v for k, v in C.HASHES_MALICIOSOS.items()}
    try:
        with open(C.HASHES_ARCHIVO, encoding="utf-8") as f:
            for linea in f:
                linea = linea.strip()
                if not linea or linea.startswith("#"):
                    continue
                h, _, nombre = linea.partition(";")
                h = h.strip().lower()
                if re.fullmatch(r"[0-9a-f]{64}", h):
                    hashes[h] = nombre.strip() or "Malware conocido"
    except OSError:
        pass
    return hashes


def cargar_lista_blanca():
    try:
        with open(C.LISTA_BLANCA_ARCHIVO, encoding="utf-8") as f:
            datos = json.load(f)
        return {"rutas": set(datos.get("rutas", [])), "hashes": set(datos.get("hashes", []))}
    except (OSError, ValueError):
        return {"rutas": set(), "hashes": set()}


def agregar_a_lista_blanca(amenazas):
    """Marca archivos como seguros para que no vuelvan a aparecer."""
    lista = cargar_lista_blanca()
    for a in amenazas:
        lista["rutas"].add(_low(a["ruta"]))
        if a.get("hash"):
            lista["hashes"].add(a["hash"])
    os.makedirs(C.DATOS_DIR, exist_ok=True)
    with open(C.LISTA_BLANCA_ARCHIVO, "w", encoding="utf-8") as f:
        json.dump({"rutas": sorted(lista["rutas"]), "hashes": sorted(lista["hashes"])},
                  f, indent=2, ensure_ascii=False)


class _Contexto:
    """Datos que se preparan una sola vez antes de recorrer los archivos."""

    def __init__(self):
        self.hashes = cargar_hashes()
        self.blanca = cargar_lista_blanca()
        self.inicio = [_low(p) + os.sep for p in C.CARPETAS_INICIO if p]
        raiz_sistema = _low(C.SYSTEMROOT)
        self.carpetas_sistema = {raiz_sistema,
                                 os.path.join(raiz_sistema, "system32"),
                                 os.path.join(raiz_sistema, "syswow64")}
        self.extraibles = [_low(r).rstrip("\\/") for r in origen.unidades_extraibles()]

    def raiz_extraible(self, ruta_low):
        for raiz in self.extraibles:
            if ruta_low.startswith(raiz + os.sep) or ruta_low.startswith(raiz + "/"):
                return raiz
        return None


def _comandos_en_lnk(ruta):
    """Busca comandos peligrosos dentro de un acceso directo (.lnk / .url)."""
    try:
        if os.path.getsize(ruta) > 256 * 1024:
            return []
        with open(ruta, "rb") as f:
            datos = f.read()
    except OSError:
        return []
    texto = " ".join([
        datos.decode("latin-1").lower(),
        datos.decode("utf-16-le", "ignore").lower(),
        datos[1:].decode("utf-16-le", "ignore").lower(),
    ])
    return [c for c in C.COMANDOS_LNK if c in texto]


def _analizar_script(ruta):
    try:
        if os.path.getsize(ruta) > C.MAX_TAMANO_SCRIPT:
            return []
        with open(ruta, "rb") as f:
            datos = f.read()
    except OSError:
        return []
    if datos.startswith((b"\xff\xfe", b"\xfe\xff")):
        texto = datos.decode("utf-16", "ignore")
    else:
        texto = datos.decode("utf-8", "ignore")
    texto = texto.lower()
    return [(pts, txt) for patron, pts, txt in PATRONES if patron.search(texto)]


def analizar_archivo(ruta, ctx=None):
    """
    Analiza un archivo. Devuelve un dict con sus señales sospechosas,
    o None si no tiene ninguna.
    """
    ctx = ctx or _Contexto()
    nombre_real = os.path.basename(ruta)
    nombre = nombre_real.lower()
    ext = os.path.splitext(nombre)[1]
    ruta_low = _low(ruta)
    if ruta_low in ctx.blanca["rutas"]:
        return None
    carpeta_low = os.path.dirname(ruta_low)
    partes_ruta = set(re.split(r"[\\/]", ruta_low))

    es_peligroso = ext in C.EXTENSIONES_PELIGROSAS
    es_script = ext in C.EXTENSIONES_SCRIPT
    es_pe = ext in C.EXTENSIONES_PE
    es_lnk = ext in C.EXTENSIONES_ACCESO_DIRECTO
    razones = []

    def sumar(puntos, tipo, texto):
        razones.append({"puntos": puntos, "tipo": tipo, "texto": texto})

    raiz_usb = ctx.raiz_extraible(ruta_low)
    en_raiz_usb = bool(raiz_usb) and carpeta_low.rstrip("\\/") == raiz_usb

    if any(c in nombre_real for c in ("‮", "‭", "‏", "‎")):
        sumar(90, "rlo", "El nombre usa un carácter invisible que da vuelta al texto "
                         "para esconder la extensión real")

    partes = nombre.split(".")
    if es_peligroso and len(partes) >= 3:
        penultima = "." + partes[-2].strip()
        if penultima in C.EXTENSIONES_DOCUMENTO:
            sumar(85, "doble_extension",
                  f"Doble extensión: aparenta ser «{penultima}» pero en realidad es «{ext}»")

    if es_peligroso and re.search(r"[\s_]{5,}\.[a-z0-9]+$", nombre):
        sumar(60, "relleno", "Tiene muchos espacios antes de la extensión para esconderla")

    if nombre in C.NOMBRES_SOSPECHOSOS:
        if nombre == "autorun.inf":
            sumar(80 if en_raiz_usb else 45, "autorun",
                  "Archivo autorun.inf: hace que un programa se ejecute solo al conectar la USB")
        else:
            sumar(75, "lista_negra", f"Nombre conocido de malware: {nombre}")

    if nombre in C.PROCESOS_SISTEMA and carpeta_low not in ctx.carpetas_sistema:
        sumar(80, "imita_sistema",
              f"Se llama «{nombre_real}» como un proceso de Windows, pero está fuera de "
              f"la carpeta del sistema")
    elif nombre in C.IMITACIONES_SISTEMA:
        sumar(85, "imita_sistema",
              f"«{nombre_real}» imita el nombre de un proceso de Windows con una letra cambiada")

    en_inicio = any(ruta_low.startswith(p) for p in ctx.inicio) or "startup" in partes_ruta
    if en_inicio and es_peligroso:
        sumar(70 if es_script else 50, "inicio",
              "Está en la carpeta de Inicio: se ejecuta solo cada vez que entras a Windows")
    elif es_peligroso and partes_ruta & {"temp", "tmp"}:
        if es_script:
            sumar(30, "temporal", "Script guardado en una carpeta temporal")
        elif es_pe:
            sumar(20, "temporal", "Programa guardado en una carpeta temporal")

    if en_raiz_usb and es_peligroso:
        sumar(35, "usb", "Programa en la raíz de una memoria USB (forma típica de contagio)")

    if ext in C.EXTENSIONES_DOCUMENTO and _leer_cabecera(ruta, 2) == b"MZ":
        sumar(85, "disfraz",
              f"Dice ser «{ext}» pero por dentro es un programa ejecutable de Windows")

    if es_lnk:
        comandos = _comandos_en_lnk(ruta)
        if comandos:
            sumar(60 + (20 if raiz_usb else 0), "acceso_directo",
                  "Acceso directo que ejecuta comandos ocultos (" + ", ".join(comandos) + ")")

    if es_script:
        for pts, txt in _analizar_script(ruta):
            sumar(pts, "script", txt)

    zona = None
    if es_peligroso or es_lnk or ext in (C.EXTENSIONES_MACRO | C.EXTENSIONES_IMAGEN_DISCO
                                         | C.EXTENSIONES_COMPRIMIDOS):
        zona = origen.leer_zona(ruta)
    descargado = bool(zona) and (zona.get("zona") or 0) >= 3
    if ext in C.EXTENSIONES_MACRO:
        if descargado:
            sumar(45, "macro", "Documento con macros (código) descargado de internet")
        else:
            sumar(15, "macro", "Documento que puede contener macros (código)")
    if descargado:
        if es_peligroso:
            sumar(15, "internet", "Programa descargado de internet")
        if ext in C.EXTENSIONES_IMAGEN_DISCO:
            sumar(30, "imagen_disco", "Imagen de disco descargada (truco para esquivar los "
                                      "avisos de seguridad de Windows)")

    if (es_peligroso or es_lnk) and _es_oculto(ruta):
        sumar(25, "oculto", "El archivo está oculto a propósito")

    h = None
    if razones or (ctx.hashes and (es_peligroso or es_lnk or ext in C.EXTENSIONES_DOCUMENTO
                                   or ext in C.EXTENSIONES_MACRO)):
        h = calcular_sha256(ruta)
        if h and h in ctx.blanca["hashes"]:
            return None
        if h and h in ctx.hashes:
            sumar(100, "hash_conocido", f"Su huella es idéntica a malware conocido: {ctx.hashes[h]}")

    if not razones:
        return None

    try:
        st = os.stat(ruta)
        tamano, creado, modificado = st.st_size, _fecha_creacion(st), st.st_mtime
    except OSError:
        tamano = creado = modificado = None

    resultado = {
        "ruta": ruta,
        "nombre": nombre_real,
        "extension": ext,
        "razones": razones,
        "hash": h,
        "tamano": tamano,
        "creado": origen.formatear_fecha(creado),
        "modificado": origen.formatear_fecha(modificado),
        "zona": zona,
        "extraible": bool(raiz_usb),
        "firma": None,
    }
    recalcular(resultado)
    return resultado


def recalcular(a):
    total = sum(r["puntos"] for r in a["razones"])
    a["puntaje"] = max(0, min(100, total))
    a["riesgo"] = nivel_riesgo(a["puntaje"])
    return a


def _aplicar_firma(a, firma):
    if not firma:
        return
    a["firma"] = firma
    estado = firma.get("estado")
    if any(r["tipo"] == "hash_conocido" for r in a["razones"]):
        return
    if estado == "Valid":
        a["razones"].append({"puntos": -45, "tipo": "firma_valida",
                             "texto": f"Tiene firma digital válida de «{firma.get('firmante') or 'un editor verificado'}»"})
    elif estado == "HashMismatch":
        a["razones"].append({"puntos": 40, "tipo": "firma_alterada",
                             "texto": "Su firma digital está rota: el archivo fue modificado después de firmarse"})
    elif estado == "NotSigned" and a["extension"] in C.EXTENSIONES_PE:
        a["razones"].append({"puntos": 10, "tipo": "sin_firma",
                             "texto": "Programa sin firma digital (no se sabe quién lo creó)"})


def _aplicar_origen(a):
    """Suma o resta puntos según el sitio desde donde se descargó."""
    ext = a["extension"]
    if not (ext in C.EXTENSIONES_PELIGROSAS or ext in C.EXTENSIONES_MACRO
            or ext in C.EXTENSIONES_IMAGEN_DISCO or ext in C.EXTENSIONES_ACCESO_DIRECTO):
        return
    o = a.get("origen") or {}
    tipos = {r["tipo"] for r in a["razones"]}
    banderas = set(o.get("banderas") or [])

    def sumar(puntos, tipo, texto):
        if tipo not in tipos:
            a["razones"].append({"puntos": puntos, "tipo": tipo, "texto": texto})
            tipos.add(tipo)

    descargado = bool(o.get("url_descarga") or o.get("navegador"))
    if descargado and ext in C.EXTENSIONES_PELIGROSAS:
        sumar(15, "internet", "Programa descargado de internet")
    if descargado and ext in C.EXTENSIONES_MACRO:
        for r in a["razones"]:
            if r["tipo"] == "macro" and r["puntos"] < 45:
                r.update(puntos=45, texto="Documento con macros (código) descargado de internet")
    if "pirata" in banderas:
        sumar(30, "sitio_pirata", "Se descargó de una página de programas piratas, cracks o hacks")
    if "ip" in banderas:
        sumar(25, "sitio_ip", "Se descargó de una dirección IP directa, sin nombre de sitio")
    if "dominio_barato" in banderas:
        sumar(15, "sitio_barato", "El sitio de descarga usa un dominio muy usado en fraudes")
    if "alojamiento" in banderas:
        sumar(10, "sitio_alojamiento", f"Viene de {o.get('sitio')}, donde cualquiera puede subir archivos")
    if "acortador" in banderas:
        sumar(10, "sitio_acortador", "Llegó a través de un enlace acortado que oculta el destino")
    if o.get("aviso_navegador"):
        sumar(20, "aviso_navegador", o["aviso_navegador"])
    if "oficial" in banderas and "hash_conocido" not in tipos:
        sumar(-15, "sitio_oficial", f"Se descargó del sitio oficial {o.get('sitio')}")


def listar_archivos(rutas, cancelar=None, avisar=None):
    """Recorre las carpetas y devuelve la lista de archivos a revisar."""
    excluidas = {_low(C.CUARENTENA_DIR), _low(C.INFORMES_DIR), _low(C.DATOS_DIR)}
    archivos, vistas = [], set()
    ultimo = 0.0
    for base in rutas:
        if not base or not os.path.exists(base):
            continue
        if os.path.isfile(base):
            archivos.append(base)
            continue
        real = os.path.realpath(base).lower()
        if real in vistas:
            continue
        vistas.add(real)
        for raiz, dirs, nombres in os.walk(base):
            if cancelar is not None and cancelar.is_set():
                return list(dict.fromkeys(archivos))
            dirs[:] = [d for d in dirs if d.lower() not in C.CARPETAS_EXCLUIDAS
                       and _low(os.path.join(raiz, d)) not in excluidas]
            archivos.extend(os.path.join(raiz, n) for n in nombres)
            ahora = time.monotonic()
            if avisar and ahora - ultimo > 0.1:
                avisar(len(archivos))
                ultimo = ahora
    return list(dict.fromkeys(archivos))


def escanear(rutas=None, progreso=None, fase=None, cancelar=None, por_archivo=None,
             lista_completa_max=0):
    """
    Escaneo completo. Devuelve un dict con:
      fecha, rutas, total, amenazas (lista ordenada por puntaje), duracion, cancelado, fuentes_historial
      archivos: [{ruta, riesgo}] de TODOS los archivos revisados (riesgo None = seguro),
                solo si se revisaron `lista_completa_max` archivos o menos.
    Callbacks opcionales:
      progreso(i, total, ruta_actual, amenazas_hasta_ahora)
      fase(texto)
      por_archivo(ruta, riesgo, i, total)   (riesgo preliminar, antes de firmas y origen)
    """
    inicio = time.time()
    rutas = [r for r in (rutas or C.RUTAS_ESCANEO_RAPIDO) if r]
    avisar_fase = fase or (lambda texto: None)

    avisar_fase("Buscando archivos…")
    archivos = listar_archivos(rutas, cancelar,
                               lambda n: avisar_fase(f"Buscando archivos… {n:,}".replace(",", ".")))
    total = len(archivos)

    avisar_fase("Analizando archivos…")
    ctx = _Contexto()
    candidatos, revisados, ultimo, sospechosos = [], 0, 0.0, 0
    for ruta in archivos:
        if cancelar is not None and cancelar.is_set():
            break
        try:
            r = analizar_archivo(ruta, ctx)
        except Exception:
            r = None
        revisados += 1
        if r:
            candidatos.append(r)
            if r["riesgo"]:
                sospechosos += 1
        if por_archivo:
            try:
                por_archivo(ruta, r["riesgo"] if r else None, revisados, total)
            except Exception:
                pass
        ahora = time.monotonic()
        if progreso and (ahora - ultimo > 0.05 or revisados == total):
            progreso(revisados, total, ruta, sospechosos)
            ultimo = ahora

    firmables = sorted((c for c in candidatos if c["extension"] in C.EXTENSIONES_FIRMABLES
                        and c["puntaje"] >= 10), key=lambda c: -c["puntaje"])[:C.MAX_FIRMAS]
    if firmables and C.ES_WINDOWS:
        avisar_fase("Verificando firmas digitales…")
        try:
            firmas = origen.verificar_firmas([c["ruta"] for c in firmables])
        except Exception:
            firmas = {}
        for c in firmables:
            try:
                _aplicar_firma(c, firmas.get(os.path.normcase(os.path.abspath(c["ruta"]))))
            except Exception:
                pass
            recalcular(c)

    historial = origen.HistorialDescargas()
    if candidatos:
        avisar_fase("Investigando de dónde vienen…")
        for c in candidatos:
            try:
                c["origen"] = origen.determinar_origen(c, historial)
                _aplicar_origen(c)
            except Exception:
                c.setdefault("origen", {"canal": "Desconocido", "carpeta": os.path.dirname(c["ruta"])})
            recalcular(c)

    amenazas = [c for c in candidatos if c["riesgo"]]
    for a in amenazas:
        try:
            a["recomendaciones"] = generar_recomendaciones(a)
        except Exception:
            a["recomendaciones"] = [{"texto": "Revisa este archivo y, si no lo reconoces, "
                                              "ponlo en cuarentena.", "tipo": "accion"}]
    amenazas.sort(key=lambda a: (-a["puntaje"], a["nombre"].lower()))

    resultado = {
        "fecha": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "fecha_iso": datetime.now().isoformat(timespec="seconds"),
        "rutas": rutas,
        "total": revisados,
        "encontrados": total,
        "amenazas": amenazas,
        "duracion": round(time.time() - inicio, 1),
        "cancelado": bool(cancelar is not None and cancelar.is_set()),
        "fuentes_historial": historial.fuentes,
    }
    if revisados <= lista_completa_max:
        niveles = {c["ruta"]: c["riesgo"] for c in candidatos}
        resultado["archivos"] = [{"ruta": r, "riesgo": niveles.get(r)}
                                 for r in archivos[:revisados]]
    return resultado
