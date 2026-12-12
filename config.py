"""
Configuración central de KikaiGuard.
Aquí están las carpetas que se revisan, las reglas de detección y los
umbrales de riesgo. Puedes ajustar todo desde este archivo.
"""
import os
import sys

NOMBRE_APP = "KikaiGuard"
VERSION = "2.0"
ES_WINDOWS = sys.platform.startswith("win")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CUARENTENA_DIR = os.path.join(BASE_DIR, "cuarentena")
INFORMES_DIR = os.path.join(BASE_DIR, "informes")
DATOS_DIR = os.path.join(BASE_DIR, "datos")
PRUEBAS_DIR = os.path.join(BASE_DIR, "pruebas")

REGISTRO_CUARENTENA = os.path.join(CUARENTENA_DIR, "registro.json")
LISTA_BLANCA_ARCHIVO = os.path.join(DATOS_DIR, "lista_blanca.json")
HISTORIAL_ARCHIVO = os.path.join(DATOS_DIR, "historial.json")
HASHES_ARCHIVO = os.path.join(DATOS_DIR, "hashes_maliciosos.txt")

HOME = os.path.expanduser("~")
LOCALAPPDATA = os.environ.get("LOCALAPPDATA", "")
APPDATA = os.environ.get("APPDATA", "")
PROGRAMDATA = os.environ.get("PROGRAMDATA", "")
TEMP = os.environ.get("TEMP", "") or os.environ.get("TMP", "")
SYSTEMROOT = os.environ.get("SystemRoot", r"C:\Windows")


def _unir(base, *partes):
    """os.path.join que devuelve '' si la variable de entorno no existe."""
    return os.path.join(base, *partes) if base else ""


def _carpeta_conocida(guid):
    """Ruta real de Descargas/Escritorio/Documentos en Windows (aunque estén en OneDrive)."""
    if not ES_WINDOWS:
        return ""
    try:
        import ctypes
        import uuid
        from ctypes import wintypes

        class GUID(ctypes.Structure):
            _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD),
                        ("Data3", wintypes.WORD), ("Data4", ctypes.c_ubyte * 8)]

        u = uuid.UUID(guid)
        g = GUID(u.time_low, u.time_mid, u.time_hi_version,
                 (ctypes.c_ubyte * 8).from_buffer_copy(u.bytes[8:]))
        ptr = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(g), 0, None,
                                                       ctypes.byref(ptr)) != 0:
            return ""
        ruta = ptr.value or ""
        ctypes.windll.ole32.CoTaskMemFree(ptr)
        return ruta
    except Exception:
        return ""


CARPETA_DESCARGAS = (_carpeta_conocida("{374DE290-123F-4565-9164-39C4925E467B}")
                     or os.path.join(HOME, "Downloads"))
CARPETA_ESCRITORIO = (_carpeta_conocida("{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}")
                      or os.path.join(HOME, "Desktop"))
CARPETA_DOCUMENTOS = (_carpeta_conocida("{FDD39AD0-238F-46AF-ADB4-6C85480369C7}")
                      or os.path.join(HOME, "Documents"))

CARPETAS_INICIO = [
    _unir(APPDATA, "Microsoft", "Windows", "Start Menu", "Programs", "Startup"),
    _unir(PROGRAMDATA, "Microsoft", "Windows", "Start Menu", "Programs", "StartUp"),
]

RUTAS_ESCANEO_RAPIDO = [
    CARPETA_DESCARGAS,
    CARPETA_ESCRITORIO,
    CARPETA_DOCUMENTOS,
    TEMP,
    *CARPETAS_INICIO,
]

CARPETAS_EXCLUIDAS = {
    "node_modules", ".git", "__pycache__", "site-packages", ".venv", "venv",
    "$recycle.bin", "system volume information",
}

EXTENSIONES_PELIGROSAS = {
    ".exe", ".scr", ".bat", ".cmd", ".com", ".pif", ".cpl",
    ".vbs", ".vbe", ".js", ".jse", ".wsf", ".wsh",
    ".ps1", ".psm1", ".hta", ".jar", ".msi", ".msp", ".reg",
}
EXTENSIONES_PE = {".exe", ".scr", ".com", ".pif", ".cpl", ".dll", ".sys"}
EXTENSIONES_SCRIPT = {".bat", ".cmd", ".vbs", ".vbe", ".js", ".jse", ".wsf",
                      ".wsh", ".ps1", ".psm1", ".hta"}
EXTENSIONES_FIRMABLES = {".exe", ".dll", ".msi", ".msp", ".scr", ".cpl", ".sys",
                         ".ps1", ".psm1", ".vbs", ".js"}
EXTENSIONES_ACCESO_DIRECTO = {".lnk", ".url"}
EXTENSIONES_MACRO = {".docm", ".dotm", ".xlsm", ".xltm", ".xlam", ".pptm",
                     ".potm", ".ppam", ".ppsm"}
EXTENSIONES_IMAGEN_DISCO = {".iso", ".img", ".vhd", ".vhdx"}
EXTENSIONES_COMPRIMIDOS = {".zip", ".rar", ".7z", ".gz", ".tar", ".cab"}

EXTENSIONES_DOCUMENTO = {
    ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".txt", ".csv",
    ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".mp3", ".mp4", ".avi", ".mkv",
    ".zip", ".rar", ".7z",
}

NOMBRES_SOSPECHOSOS = {
    "autorun.inf",
    "new_folder.exe",
    "factura_pendiente.exe",
    "windows_installer.exe",
    "update.exe",
    "setup.tmp.exe",
    "recycler.exe",
    "usbdriver.exe",
}

PROCESOS_SISTEMA = {
    "svchost.exe", "lsass.exe", "csrss.exe", "winlogon.exe", "services.exe",
    "smss.exe", "explorer.exe", "rundll32.exe", "taskhostw.exe", "dllhost.exe",
    "conhost.exe", "spoolsv.exe", "wininit.exe", "dwm.exe", "ctfmon.exe",
}
IMITACIONES_SISTEMA = {
    "scvhost.exe", "svch0st.exe", "svchosts.exe", "svhost.exe", "svchost32.exe",
    "lsas.exe", "isass.exe", "lsasss.exe", "csrs.exe", "cssrs.exe",
    "expl0rer.exe", "explorer32.exe", "explore.exe", "winlogin.exe",
    "winiogon.exe", "rundl32.exe", "rundll.exe", "taskhost32.exe",
    "spoolsvc.exe", "servises.exe",
}

COMANDOS_LNK = ["powershell", "cmd.exe", "mshta", "wscript", "cscript",
                "rundll32", "regsvr32", "bitsadmin", "certutil", "/c start"]

PATRONES_SCRIPT = [
    (r"-e(?:nc|ncodedcommand)?\s+[a-z0-9+/=]{40,}", 35,
     "Ejecuta un comando de PowerShell codificado (escondido) en Base64"),
    (r"frombase64string", 15, "Decodifica contenido escondido en Base64"),
    (r"downloadstring|downloadfile|downloaddata|invoke-webrequest|\biwr\b|"
     r"start-bitstransfer|net\.webclient|msxml2\.xmlhttp|winhttprequest|urldownloadtofile",
     20, "Descarga archivos o código desde internet"),
    (r"invoke-expression|\biex\b\s*[\(\$]", 25,
     "Ejecuta código que arma en el momento (Invoke-Expression)"),
    (r"-w(?:in(?:dow)?(?:style)?)?\s+hidden", 20, "Se ejecuta en una ventana oculta"),
    (r"wscript\.shell|shell\.application", 10, "Usa WScript.Shell para lanzar programas"),
    (r"certutil(?:\.exe)?\s+[^\n]*-urlcache|bitsadmin(?:\.exe)?\s+/transfer", 35,
     "Usa herramientas de Windows para descargar programas a escondidas"),
    (r"mshta(?:\.exe)?\s+[\"']?(?:https?:|javascript:|vbscript:)", 35,
     "Usa mshta para ejecutar código remoto"),
    (r"regsvr32(?:\.exe)?\s+[^\n]*/i:\s*https?:", 35, "Usa regsvr32 para ejecutar código remoto"),
    (r"set-mppreference[^\n]*disable|add-mppreference[^\n]*exclusion", 45,
     "Intenta desactivar o engañar a Microsoft Defender"),
    (r"vssadmin(?:\.exe)?\s+delete\s+shadows|wbadmin\s+delete\s+catalog|"
     r"bcdedit[^\n]*recoveryenabled\s+no", 50,
     "Borra las copias de seguridad de Windows (típico de ransomware)"),
    (r"schtasks(?:\.exe)?\s+/create", 15, "Crea tareas programadas para volver a ejecutarse"),
    (r"currentversion\\run", 20, "Se agrega al inicio de Windows desde el registro"),
    (r"attrib(?:\.exe)?\s+[^\n]*\+[hs]", 15, "Oculta archivos (técnica de virus de USB)"),
    (r"(?:chrw?\(\s*\d+\s*\)\s*[&+]\s*){8,}", 20, "Código ofuscado para que no se pueda leer"),
    (r"-(?:ep|exec|executionpolicy)\s+bypass", 15,
     "Se salta la protección de ejecución de PowerShell"),
]

HASHES_MALICIOSOS = {
    "275a021bbfb6489e54d471899f7db9d1663fc695ec2fe2a2c4538aabf651fd0f": "Archivo de prueba EICAR",
}

MAX_TAMANO_HASH = 50 * 1024 * 1024
MAX_TAMANO_SCRIPT = 2 * 1024 * 1024
MAX_FIRMAS = 300

UMBRAL_ALTO = 70
UMBRAL_MEDIO = 45
UMBRAL_REPORTE = 25

ARDUINO_ACTIVO = True
ARDUINO_PUERTO = ""
ARDUINO_BAUDIOS = 9600

ARDUINO_COMANDOS = {
    "VERDE": "V",
    "AMARILLO": "A",
    "ROJO": "R",
    "APAGADO": "N",
}
ARDUINO_FIN_DE_LINEA = "\n"

ARDUINO_COLOR_RIESGO_BAJO = "AMARILLO"

ARDUINO_PASO_A_PASO_MAX = 30
ARDUINO_SEGUNDOS_POR_ARCHIVO = 1.2
ARDUINO_SEGUNDOS_AVISO = 1.5
ARDUINO_ESPERA_REINICIO = 2.0
