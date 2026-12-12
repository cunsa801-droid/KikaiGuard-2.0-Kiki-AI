"""
Cuarentena de KikaiGuard.
Los archivos se mueven a la carpeta "cuarentena" con la extensión .kikai, así
Windows ya no puede ejecutarlos. Se guarda un registro para poder restaurarlos
si resultó ser un falso positivo.
"""
import os
import json
import uuid
import shutil
from datetime import datetime

import config as C


def _asegurar_cuarentena():
    os.makedirs(C.CUARENTENA_DIR, exist_ok=True)


def cargar_registro():
    try:
        with open(C.REGISTRO_CUARENTENA, encoding="utf-8") as f:
            datos = json.load(f)
        return datos if isinstance(datos, list) else []
    except (OSError, ValueError):
        return []


def _guardar_registro(registro):
    _asegurar_cuarentena()
    tmp = C.REGISTRO_CUARENTENA + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(registro, f, indent=2, ensure_ascii=False)
    os.replace(tmp, C.REGISTRO_CUARENTENA)


def listar_cuarentena():
    """Elementos en cuarentena cuyo archivo sigue existiendo, del más reciente al más antiguo."""
    return [r for r in reversed(cargar_registro())
            if os.path.exists(os.path.join(C.CUARENTENA_DIR, r["archivo"]))]


def _nombre_unico(ruta_destino):
    """Si el archivo ya existe, agrega un sufijo (1), (2)…"""
    if not os.path.exists(ruta_destino):
        return ruta_destino
    base, ext = os.path.splitext(ruta_destino)
    i = 1
    while os.path.exists(f"{base} ({i}){ext}"):
        i += 1
    return f"{base} ({i}){ext}"


def poner_en_cuarentena(amenazas):
    """
    Mueve cada amenaza a la cuarentena.
    Devuelve una lista de dicts: {"origen", "destino", "ok", "error"}
    """
    _asegurar_cuarentena()
    registro = cargar_registro()
    resultados = []

    for a in amenazas:
        origen = a["ruta"]
        resultado = {"origen": origen, "destino": None, "ok": False, "error": None}
        try:
            identificador = uuid.uuid4().hex[:12]
            archivo = f"{identificador}.kikai"
            destino = os.path.join(C.CUARENTENA_DIR, archivo)
            shutil.move(origen, destino)
            try:
                os.chmod(destino, 0o600)
            except OSError:
                pass
            o = a.get("origen") or {}
            registro.append({
                "id": identificador,
                "archivo": archivo,
                "nombre": a.get("nombre") or os.path.basename(origen),
                "ruta_original": origen,
                "fecha": datetime.now().strftime("%d/%m/%Y %H:%M"),
                "riesgo": a.get("riesgo"),
                "puntaje": a.get("puntaje"),
                "hash": a.get("hash"),
                "razones": [r["texto"] for r in a.get("razones", [])],
                "origen": o.get("resumen") or o.get("canal"),
                "url_descarga": o.get("url_descarga"),
            })
            resultado.update(destino=destino, ok=True)
        except (PermissionError, FileNotFoundError, OSError) as e:
            resultado["error"] = _error_legible(e)
        resultados.append(resultado)

    _guardar_registro(registro)
    return resultados


def restaurar(ids):
    """Devuelve los archivos a su ubicación original. Retorna ([{id, ruta, hash}], errores)."""
    registro = cargar_registro()
    restaurados, errores = [], []
    quedan = []
    for r in registro:
        if r["id"] not in ids:
            quedan.append(r)
            continue
        try:
            destino = _nombre_unico(r["ruta_original"])
            os.makedirs(os.path.dirname(destino), exist_ok=True)
            shutil.move(os.path.join(C.CUARENTENA_DIR, r["archivo"]), destino)
            restaurados.append({"id": r["id"], "ruta": destino, "hash": r.get("hash")})
        except OSError as e:
            errores.append(f"{r['nombre']}: {_error_legible(e)}")
            quedan.append(r)
    _guardar_registro(quedan)
    return restaurados, errores


def eliminar_de_cuarentena(ids):
    """Borra para siempre los archivos en cuarentena indicados."""
    registro = cargar_registro()
    eliminados, quedan = 0, []
    for r in registro:
        if r["id"] in ids:
            try:
                os.remove(os.path.join(C.CUARENTENA_DIR, r["archivo"]))
                eliminados += 1
                continue
            except FileNotFoundError:
                continue
            except OSError:
                pass
        quedan.append(r)
    _guardar_registro(quedan)
    return eliminados


def eliminar_definitivo(amenazas):
    """Alternativa a la cuarentena: elimina directamente. Úsala con cuidado."""
    eliminados, errores = [], []
    for a in amenazas:
        try:
            os.remove(a["ruta"])
            eliminados.append(a["ruta"])
        except OSError as e:
            errores.append(f"{os.path.basename(a['ruta'])}: {_error_legible(e)}")
    return eliminados, errores


def _error_legible(e):
    if isinstance(e, PermissionError):
        return "Sin permiso (puede estar abierto o en uso; ciérralo o ejecuta como administrador)"
    if isinstance(e, FileNotFoundError):
        return "El archivo ya no existe"
    return str(e)
