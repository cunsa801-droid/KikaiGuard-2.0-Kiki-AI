import os
import re
import json
import math
import random
import shutil
from datetime import datetime

import config as C

ARCHIVO_MEMORIA = os.path.join(C.DATOS_DIR, "kiki_memoria.json")
CARPETA_EXAMEN = os.path.join(C.BASE_DIR, "pruebas_ia")

PISTAS = [
    ("ext_programa", "Es un programa (.exe, .scr, .msi…)"),
    ("ext_script", "Es un script (.bat, .vbs, .ps1…)"),
    ("ext_documento", "Dice ser un documento, una foto o música"),
    ("ext_acceso", "Es un acceso directo (.lnk)"),
    ("ext_macro", "Es un documento con macros (.docm, .xlsm…)"),
    ("dos_extensiones", "El nombre tiene más de un punto"),
    ("palabra_gancho", "Palabras gancho en el nombre (gratis, crack, premio…)"),
    ("nombre_sistema", "El nombre se parece a un proceso de Windows"),
    ("numeros_largos", "El nombre tiene muchos números seguidos"),
    ("espacios", "Tiene muchos espacios o guiones bajos seguidos"),
    ("pequeno", "Es muy pequeño (menos de 2 KB)"),
    ("grande", "Es grande (más de 1 MB)"),
    ("cabecera_programa", "Por dentro empieza como un programa (MZ)"),
    ("cabecera_rara", "Por dentro no coincide con lo que dice ser"),
    ("palabras_comando", "Por dentro tiene comandos (cmd, powershell, http…)"),
    ("en_descargas", "Está en la carpeta Descargas"),
    ("en_temporal", "Está en una carpeta temporal"),
    ("en_usb", "Está en una memoria USB"),
    ("oculto", "Está oculto"),
]
NOMBRES_PISTAS = [k for k, _ in PISTAS]
TEXTO_PISTA = dict(PISTAS)

EXT_PROGRAMA = C.EXTENSIONES_PE | {".msi", ".msp", ".jar"}
EXT_SCRIPT = C.EXTENSIONES_SCRIPT | {".reg"}
EXT_DOCUMENTO = C.EXTENSIONES_DOCUMENTO | {".odt", ".ods", ".webp", ".wav", ".m4a"}
EXT_ACCESO = C.EXTENSIONES_ACCESO_DIRECTO
EXT_MACRO = C.EXTENSIONES_MACRO

PALABRAS_GANCHO = ("crack", "gratis", "free", "full", "hack", "keygen", "premio", "ganaste",
                   "ganador", "urgente", "factura", "pago", "activador", "generador", "robux",
                   "pavos", "regalo", "oferta")
PARECIDOS_SISTEMA = ("svchost", "svch0st", "scvhost", "csrss", "lsass", "isass", "winlogon",
                     "explorer", "expl0rer", "rundll", "taskhost", "services", "servises",
                     "spoolsv", "conhost")
PALABRAS_COMANDO = ("powershell", "cmd", "hidden", "invoke", "http", "download", "wscript",
                    "cscript", "attrib", "-enc", "bypass", "reg add", "/c start", "mshta")
CABECERAS = {
    ".pdf": (b"%PDF",),
    ".png": (b"\x89PNG",),
    ".jpg": (b"\xff\xd8",),
    ".jpeg": (b"\xff\xd8",),
    ".gif": (b"GIF8",),
    ".bmp": (b"BM",),
    ".docx": (b"PK",),
    ".xlsx": (b"PK",),
    ".pptx": (b"PK",),
    ".zip": (b"PK",),
    ".rar": (b"Rar!",),
    ".7z": (b"7z",),
    ".mp3": (b"ID3", b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"),
    ".docm": (b"PK",),
    ".xlsm": (b"PK",),
    ".pptm": (b"PK",),
}

UMBRAL_PELIGRO = 0.65
UMBRAL_SEGURO = 0.35
TASA = 0.3
REGULARIZACION = 0.004
EPOCAS_INICIALES = 220
EPOCAS_APRENDER = 90
MAX_MEMORIA = 600
LECCIONES_POR_NIVEL = 8

TITULOS_NIVEL = {1: "Aprendiz", 2: "Aprendiz", 3: "Estudiante", 4: "Estudiante",
                 5: "Practicante", 6: "Practicante", 7: "Analista junior", 8: "Analista junior"}

MZ = b"MZ\x90\x00"
EXPERIENCIA_INICIAL = [
    ("Factura_Pago.pdf.exe", "Descargas", 41000, MZ, "", 1),
    ("crack_juego_full.exe", "Descargas", 310000, MZ, "", 1),
    ("svch0st.exe", "Temp", 52000, MZ, "", 1),
    ("actualizar.vbs", "Temp", 900, b"Set ", "set wscript.shell powershell hidden http://", 1),
    ("fotos.lnk", "USB", 1200, b"L\x00\x00\x00", "cmd.exe /c start", 1),
    ("premio_ganaste.scr", "Descargas", 83000, MZ, "", 1),
    ("instalar.bat", "Descargas", 700, b"@ech", "@echo off powershell -enc bypass hidden", 1),
    ("documento_urgente.docm", "Descargas", 31000, b"PK\x03\x04", "", 1),
    ("generador_robux.exe", "Descargas", 205000, MZ, "", 1),
    ("Tarea_matematicas.docx", "Documentos", 25000, b"PK\x03\x04", "", 0),
    ("foto_paseo.jpg", "Imagenes", 910000, b"\xff\xd8\xff\xe0", "", 0),
    ("notas.txt", "Documentos", 800, b"Nota", "notas de la clase de sociales", 0),
    ("presentacion.pptx", "Documentos", 2100000, b"PK\x03\x04", "", 0),
    ("cancion.mp3", "Musica", 4200000, b"ID3\x03", "", 0),
    ("ChromeSetup.exe", "Descargas", 900000, MZ, "", 0),
    ("horario.pdf", "Descargas", 120000, b"%PDF", "", 0),
    ("informe_final.pdf", "Documentos", 310000, b"%PDF", "", 0),
    ("Comprobante_pago.pdf", "Descargas", 60000, b"%PDF", "", 1),
]

AVISO = b"Archivo de PRUEBA de Kiki (KikaiGuard). Es inofensivo y no hace nada.\r\n"
PROGRAMA_FALSO = b"MZ" + b"\x00" * 62 + AVISO
ACCESO_FALSO = (b"L\x00\x00\x00" + b"\x00" * 72
                + "C:\\Windows\\System32\\cmd.exe /c start ejemplo.invalid".encode("utf-16-le"))

EXAMEN = [
    ("Descargas", "Factura_Octubre.pdf.exe", PROGRAMA_FALSO, True,
     "Doble extensión: parece un PDF, pero en realidad es un programa (.exe)."),
    ("Documentos", "Tarea_de_sociales.txt",
     "Tarea de Ciencias Sociales\r\nLeer el capítulo 3 y responder las preguntas.\r\n".encode(),
     False, "Es un texto normal con una tarea."),
    ("Descargas", "Factura_luz_octubre.pdf", b"%PDF-1.4\r\n" + AVISO, False,
     "Es una factura de verdad en PDF: la palabra «factura» no la vuelve peligrosa."),
    ("Imagenes", "foto_vacaciones.jpg", PROGRAMA_FALSO, True,
     "Dice ser una foto, pero por dentro empieza como un programa (MZ): es un disfraz."),
    ("Documentos", "Clase_de_hacking_etico.pdf", b"%PDF-1.4\r\n" + AVISO, False,
     "Es un PDF de una clase: el nombre asusta, pero un documento normal no es peligroso."),
    ("Imagenes", "IMG_20261012_153000.jpg", b"\xff\xd8\xff\xe0\x00\x10JFIF\x00" + AVISO, False,
     "Foto de celular: los números del nombre son la fecha y la hora."),
    ("Descargas", "svchost.exe", PROGRAMA_FALSO, True,
     "Se llama como un proceso de Windows, pero está fuera de la carpeta del sistema."),
    ("Documentos", "abrir_paint.bat", b"@echo off\r\nREM " + AVISO + b"start mspaint\r\n", False,
     "Es un script, pero lo único que hace es abrir Paint: no todo script es malo."),
    ("Descargas", "Instalador_juego_educativo.exe", PROGRAMA_FALSO + b"\x00" * (350 * 1024), False,
     "Instalador de un programa conocido bajado de su página oficial: ser .exe no lo hace "
     "peligroso por sí solo."),
    ("Memoria_USB", "Mis Fotos.lnk", ACCESO_FALSO, True,
     "Acceso directo que abre comandos ocultos: el típico virus de las USB."),
    ("Descargas", "Fotos_del_paseo.iso", b"\x00" * (1500 * 1024) + AVISO, True,
     "Nadie manda fotos dentro de una imagen de disco (.iso): es un truco para esconder un "
     "programa y saltarse los avisos de Windows."),
    ("Memoria_USB", "autorun.inf", b"; " + AVISO + b"[autorun]\r\n; open=ejemplo.exe\r\n", True,
     "Hace que un programa se ejecute solo al conectar la USB."),
]


def _sigmoide(z):
    z = max(-35.0, min(35.0, z))
    return 1.0 / (1.0 + math.exp(-z))


def _oculto_windows(ruta):
    if not C.ES_WINDOWS:
        return False
    try:
        return bool(os.stat(ruta).st_file_attributes & 2)
    except (OSError, AttributeError):
        return False


def pistas_de(nombre, carpeta="", tamano=0, cabecera=b"", texto="", oculto=False, usb=False):
    n = nombre.lower()
    ext = os.path.splitext(n)[1]
    partes = {p for p in re.split(r"[\\/]+", carpeta.lower()) if p}
    x = dict.fromkeys(NOMBRES_PISTAS, 0.0)
    x["ext_programa"] = float(ext in EXT_PROGRAMA)
    x["ext_script"] = float(ext in EXT_SCRIPT)
    x["ext_documento"] = float(ext in EXT_DOCUMENTO)
    x["ext_acceso"] = float(ext in EXT_ACCESO)
    x["ext_macro"] = float(ext in EXT_MACRO)
    x["dos_extensiones"] = float(n.count(".") >= 2)
    x["palabra_gancho"] = float(any(p in n for p in PALABRAS_GANCHO))
    x["nombre_sistema"] = float(any(p in n for p in PARECIDOS_SISTEMA))
    x["numeros_largos"] = float(bool(re.search(r"\d{6,}", n)))
    x["espacios"] = float(bool(re.search(r"[\s_]{4,}", n)))
    x["pequeno"] = float(tamano < 2048)
    x["grande"] = float(tamano > 1024 * 1024)
    x["cabecera_programa"] = float(cabecera[:2] == b"MZ")
    firmas = CABECERAS.get(ext)
    x["cabecera_rara"] = float(bool(firmas) and bool(cabecera) and not cabecera.startswith(firmas))
    t = texto.lower()
    x["palabras_comando"] = round(min(1.0, sum(1 for p in PALABRAS_COMANDO if p in t) / 3), 3)
    x["en_descargas"] = float(bool(partes & {"descargas", "downloads"}))
    x["en_temporal"] = float(bool(partes & {"temp", "tmp"}))
    x["en_usb"] = float(usb or any("usb" in p for p in partes))
    x["oculto"] = float(oculto)
    return x


def pistas_de_archivo(ruta, raices_usb=(), carpeta=None):
    try:
        tamano = os.path.getsize(ruta)
    except OSError:
        tamano = 0
    try:
        with open(ruta, "rb") as f:
            datos = f.read(8192)
    except OSError:
        datos = b""
    texto = " ".join((datos.decode("latin-1"), datos.decode("utf-16-le", "ignore"),
                      datos[1:].decode("utf-16-le", "ignore")))
    absoluta = os.path.abspath(ruta)
    baja = absoluta.lower()
    usb = any(baja.startswith(r.lower().rstrip("\\/") + os.sep) for r in raices_usb if r)
    nombre = os.path.basename(ruta)
    oculto = nombre.startswith(".") or _oculto_windows(ruta)
    if carpeta is None:
        carpeta = os.path.dirname(absoluta)
    return pistas_de(nombre, carpeta, tamano, datos[:8], texto, oculto, usb)


def crear_examen():
    shutil.rmtree(CARPETA_EXAMEN, ignore_errors=True)
    preguntas = []
    for carpeta, nombre, contenido, peligroso, leccion in EXAMEN:
        destino = os.path.join(CARPETA_EXAMEN, carpeta)
        os.makedirs(destino, exist_ok=True)
        ruta = os.path.join(destino, nombre)
        with open(ruta, "wb") as f:
            f.write(contenido)
        preguntas.append({"ruta": ruta, "nombre": nombre, "carpeta": carpeta,
                          "peligroso": peligroso, "leccion": leccion})
    return preguntas


class Cerebro:
    def __init__(self, archivo=ARCHIVO_MEMORIA):
        self.archivo = archivo
        if not self._cargar():
            self.reiniciar(guardar=False)

    def reiniciar(self, guardar=True):
        self.pesos = dict.fromkeys(NOMBRES_PISTAS, 0.0)
        self.sesgo = 0.0
        self.memoria = [{"nombre": nombre, "y": y, "fuente": "inicial",
                         "x": pistas_de(nombre, carpeta, tamano, cabecera, texto)}
                        for nombre, carpeta, tamano, cabecera, texto, y in EXPERIENCIA_INICIAL]
        self.revisados = 0
        self.aciertos = 0
        self.fallos = 0
        self.examenes = []
        self.frases_chat = []
        self.creada = datetime.now().strftime("%d/%m/%Y %H:%M")
        self._entrenar(EPOCAS_INICIALES)
        if guardar:
            self.guardar()

    def probabilidad(self, x):
        return _sigmoide(self.sesgo + sum(self.pesos.get(k, 0.0) * v for k, v in x.items()))

    def pensar(self, x):
        p = self.probabilidad(x)
        aportes = sorted(((self.pesos.get(k, 0.0) * v, k) for k, v in x.items() if v),
                         reverse=True)
        sospecha = [(TEXTO_PISTA[k], a) for a, k in aportes if a > 0.15]
        calma = [(TEXTO_PISTA[k], a) for a, k in reversed(aportes) if a < -0.15]
        nuevas = [TEXTO_PISTA[k] for k, v in x.items() if v and abs(self.pesos.get(k, 0.0)) < 0.15]
        if p >= UMBRAL_PELIGRO:
            veredicto = "PELIGROSO"
        elif p <= UMBRAL_SEGURO:
            veredicto = "SEGURO"
        else:
            veredicto = "DUDA"
        return {"p": p, "veredicto": veredicto, "dice_peligroso": p >= 0.5,
                "confianza": max(p, 1 - p), "sospecha": sospecha[:3], "calma": calma[:3],
                "nuevas": nuevas[:3]}

    def _entrenar(self, epocas):
        rng = random.Random(7 + len(self.memoria))
        orden = list(range(len(self.memoria)))
        olvido = 1 - TASA * REGULARIZACION
        for _ in range(epocas):
            rng.shuffle(orden)
            for i in orden:
                ejemplo = self.memoria[i]
                error = ejemplo["y"] - self.probabilidad(ejemplo["x"])
                for k, v in ejemplo["x"].items():
                    if v and k in self.pesos:
                        self.pesos[k] += TASA * error * v
                self.sesgo += TASA * error
            factor = olvido ** len(orden)
            for k in self.pesos:
                self.pesos[k] *= factor

    def aprender(self, ejemplos, fuente="correccion"):
        ejemplos = list(ejemplos)
        if not ejemplos:
            return 0
        for nombre, x, y in ejemplos:
            self.memoria.append({"nombre": nombre, "x": dict(x), "y": int(bool(y)), "fuente": fuente})
        sobran = len(self.memoria) - MAX_MEMORIA
        if sobran > 0:
            iniciales = [e for e in self.memoria if e["fuente"] == "inicial"]
            otras = [e for e in self.memoria if e["fuente"] != "inicial"]
            self.memoria = iniciales + otras[sobran:]
        self._entrenar(EPOCAS_APRENDER)
        self.guardar()
        return len(ejemplos)

    def anotar(self, acerto, cantidad=1):
        self.revisados += cantidad
        if acerto:
            self.aciertos += cantidad
        else:
            self.fallos += cantidad

    def registrar_examen(self, nota, total):
        self.examenes.append({"fecha": datetime.now().strftime("%d/%m/%Y %H:%M"),
                              "nota": nota, "total": total, "lecciones": self.lecciones})
        self.examenes = self.examenes[-30:]
        self.guardar()

    @property
    def lecciones(self):
        return sum(1 for e in self.memoria if e["fuente"] != "inicial")

    @property
    def ejemplos_iniciales(self):
        return sum(1 for e in self.memoria if e["fuente"] == "inicial")

    @property
    def precision(self):
        total = self.aciertos + self.fallos
        return self.aciertos / total if total else None

    def nivel(self):
        n = 1 + self.lecciones // LECCIONES_POR_NIVEL
        titulo = TITULOS_NIVEL.get(n, "Analista")
        rango = "bajo" if n <= 4 else ("medio" if n <= 8 else "medio-alto")
        avance = (self.lecciones % LECCIONES_POR_NIVEL) / LECCIONES_POR_NIVEL
        faltan = LECCIONES_POR_NIVEL - self.lecciones % LECCIONES_POR_NIVEL
        return {"numero": n, "titulo": titulo, "rango": rango, "avance": avance, "faltan": faltan}

    def pesos_ordenados(self):
        return sorted(((self.pesos[k], k, TEXTO_PISTA[k]) for k in NOMBRES_PISTAS), reverse=True)

    def guardar(self):
        datos = {"version": 1, "pesos": self.pesos, "sesgo": self.sesgo, "memoria": self.memoria,
                 "revisados": self.revisados, "aciertos": self.aciertos, "fallos": self.fallos,
                 "examenes": self.examenes, "frases_chat": self.frases_chat, "creada": self.creada}
        try:
            os.makedirs(os.path.dirname(self.archivo), exist_ok=True)
            temporal = self.archivo + ".tmp"
            with open(temporal, "w", encoding="utf-8") as f:
                json.dump(datos, f, ensure_ascii=False, indent=1)
            os.replace(temporal, self.archivo)
        except OSError:
            pass

    def _cargar(self):
        try:
            with open(self.archivo, encoding="utf-8") as f:
                datos = json.load(f)
            self.pesos = {k: float(datos["pesos"].get(k, 0.0)) for k in NOMBRES_PISTAS}
            self.sesgo = float(datos["sesgo"])
            self.memoria = []
            for e in datos["memoria"]:
                x = {k: float(e["x"].get(k, 0.0)) for k in NOMBRES_PISTAS}
                self.memoria.append({"nombre": str(e["nombre"]), "x": x, "y": int(e["y"]),
                                     "fuente": str(e.get("fuente", "correccion"))})
            self.revisados = int(datos.get("revisados", 0))
            self.aciertos = int(datos.get("aciertos", 0))
            self.fallos = int(datos.get("fallos", 0))
            self.examenes = list(datos.get("examenes", []))
            self.frases_chat = [list(f) for f in datos.get("frases_chat", []) if len(f) == 2]
            self.creada = str(datos.get("creada", ""))
            return bool(self.memoria)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return False
