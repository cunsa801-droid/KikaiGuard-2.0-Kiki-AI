"""
Crea archivos de prueba INOFENSIVOS para ver cómo funciona KikaiGuard.
Ninguno hace nada si se abre: solo tienen nombres y contenidos que imitan
los trucos que usa el malware real. También se crean unos archivos normales
para ver la luz verde del semáforo.
"""
import os
import shutil

import config as C

AVISO = "Archivo de PRUEBA de KikaiGuard. Es inofensivo y no hace nada.\r\n"

ZONAS_DEMO = {
    "Factura_Octubre.pdf.exe": ("https://descargas-gratis.example/files/Factura_Octubre.pdf.exe",
                                "https://correo-premios.example/reclamar"),
    "Minecraft_crack_full.exe": ("https://cdn.discordapp.com/attachments/000/111/Minecraft_crack_full.exe",
                                 "https://juegos-full-crack.example/minecraft-gratis"),
    "Notas_de_clase.docm": ("https://mail-attachment.googleusercontent.com/attachment/u/0/",
                            "https://mail.google.com/mail/u/0/"),
}


def _zona(ruta, host, referente):
    if not C.ES_WINDOWS:
        return
    try:
        with open(ruta + ":Zone.Identifier", "w", encoding="utf-8") as f:
            f.write(f"[ZoneTransfer]\nZoneId=3\nReferrerUrl={referente}\nHostUrl={host}\n")
    except OSError:
        pass


def crear_archivos_prueba():
    """Crea (o recrea) la carpeta de pruebas y devuelve su ruta."""
    shutil.rmtree(C.PRUEBAS_DIR, ignore_errors=True)
    os.makedirs(C.PRUEBAS_DIR, exist_ok=True)
    usb = os.path.join(C.PRUEBAS_DIR, "Memoria_USB")
    os.makedirs(usb, exist_ok=True)

    archivos = {
        "Factura_Octubre.pdf.exe": AVISO.encode(),
        "foto_vacaciones.jpg": b"MZ" + b"\x00" * 30 + AVISO.encode(),
        "svchost.exe": AVISO.encode(),
        "Minecraft_crack_full.exe": AVISO.encode(),
        "instalar_juego.bat": (
            "@echo off\r\n"
            "REM " + AVISO +
            "REM powershell -WindowStyle Hidden -ExecutionPolicy Bypass -Command \"IEX (texto de ejemplo)\"\r\n"
            "REM Invoke-WebRequest https://ejemplo.invalid/nada\r\n"
            "REM attrib +h +s carpeta_de_ejemplo\r\n"
            "echo Este es un archivo de prueba inofensivo de KikaiGuard.\r\n"
            "pause\r\n"
        ).encode(),
        "Notas_de_clase.docm": b"PK\x03\x04" + AVISO.encode(),
    }
    archivos.update({
        "Tarea_de_sociales.txt": ("Tarea de Ciencias Sociales\r\n"
                                  "Leer el capítulo 3 y responder las preguntas.\r\n").encode(),
        "Horario_de_clases.csv": "Hora;Lunes;Martes\r\n7:00;Filosofía;Sociales\r\n".encode(),
        "Logo_del_colegio.png": b"\x89PNG\r\n\x1a\n" + b"\x00" * 24,
    })
    for nombre, contenido in archivos.items():
        ruta = os.path.join(C.PRUEBAS_DIR, nombre)
        with open(ruta, "wb") as f:
            f.write(contenido)
        if nombre in ZONAS_DEMO:
            _zona(ruta, *ZONAS_DEMO[nombre])

    lnk = ("C:\\Windows\\System32\\cmd.exe /c start ejemplo.invalid").encode("utf-16-le")
    with open(os.path.join(usb, "Mis Fotos.lnk"), "wb") as f:
        f.write(b"L\x00\x00\x00" + b"\x00" * 72 + lnk)
    with open(os.path.join(usb, "autorun.inf"), "w", encoding="utf-8") as f:
        f.write("; " + AVISO + "[autorun]\r\n; open=ejemplo.exe\r\n")
    return C.PRUEBAS_DIR


if __name__ == "__main__":
    print("Archivos de prueba creados en:", crear_archivos_prueba())
