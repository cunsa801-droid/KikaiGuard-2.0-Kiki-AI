"""
Convierte las señales de cada amenaza (y su origen) en pasos concretos
que una persona sin conocimientos técnicos pueda seguir.

Cada recomendación es un dict: {"texto": str, "tipo": "accion" | "si_ya_abriste" | "prevencion" | "info"}
"""


def _agregar(lista, texto, tipo="accion"):
    if texto and all(r["texto"] != texto for r in lista):
        lista.append({"texto": texto, "tipo": tipo})


def generar_recomendaciones(a):
    recs = []
    tipos = {r["tipo"] for r in a.get("razones", [])}
    o = a.get("origen") or {}
    firma = a.get("firma") or {}
    riesgo = a.get("riesgo")
    ext = a.get("extension", "")
    canal = o.get("canal") or ""

    if "firma_valida" in tipos and riesgo != "ALTO":
        _agregar(recs, f"Tiene una firma digital válida de «{firma.get('firmante')}». "
                       "Si tú instalaste ese programa, probablemente es legítimo: "
                       "márcalo como seguro.")
    elif riesgo == "ALTO":
        _agregar(recs, "No lo abras. Ponlo en cuarentena ahora con el botón "
                       "«Poner en cuarentena».")
    elif riesgo == "MEDIO":
        _agregar(recs, "No lo ejecutes todavía. Si no recuerdas haberlo descargado o creado, "
                       "ponlo en cuarentena.")
    else:
        _agregar(recs, "Revísalo con calma: si lo reconoces y viene de la página oficial del "
                       "fabricante, márcalo como seguro; si no, ponlo en cuarentena.")

    if "hash_conocido" in tipos:
        _agregar(recs, "Coincide exactamente con un virus conocido: no hay duda de que es "
                       "malicioso. Ponlo en cuarentena y luego elimínalo.")
    if tipos & {"doble_extension", "rlo", "relleno", "disfraz"}:
        _agregar(recs, "Es un programa disfrazado de documento o foto. Un PDF o una imagen "
                       "de verdad nunca terminan en .exe, .scr o .bat.")
        _agregar(recs, "Activa en el Explorador de archivos: Ver › Mostrar › «Extensiones de "
                       "nombre de archivo», así siempre verás la extensión real.", "prevencion")
    if "imita_sistema" in tipos:
        _agregar(recs, "Windows guarda sus procesos solo en C:\\Windows\\System32. Un archivo con "
                       "ese nombre en otra carpeta casi siempre es un virus que se esconde.")
    if "inicio" in tipos:
        _agregar(recs, "Se ejecuta solo cada vez que inicias sesión. Abre el Administrador de "
                       "tareas (Ctrl+Shift+Esc) › «Aplicaciones de arranque» y desactiva lo que "
                       "no reconozcas.")
    if "script" in tipos:
        _agregar(recs, "El script contiene órdenes para descargar o ejecutar cosas a escondidas. "
                       "No le hagas doble clic. Si quieres ver qué hace, ábrelo con el Bloc de "
                       "notas (clic derecho › Abrir con).")
    if tipos & {"acceso_directo", "autorun", "usb"}:
        _agregar(recs, "Parece el «virus de accesos directos» de las USB. Copia de la memoria solo "
                       "tus documentos (no copies .exe ni accesos directos) y luego formatéala.")
        _agregar(recs, "Tus carpetas reales pueden estar ocultas en la USB: en el Explorador activa "
                       "Ver › Mostrar › «Elementos ocultos» para recuperarlas.")
        _agregar(recs, "Desactiva la reproducción automática: Configuración › Bluetooth y "
                       "dispositivos › Reproducción automática.", "prevencion")
    if "macro" in tipos and ext:
        _agregar(recs, "Si lo abres, NO pulses «Habilitar contenido» ni «Habilitar macros». "
                       "Para solo leerlo, súbelo a Google Drive y ábrelo allí (no ejecuta macros).")
    if "imagen_disco" in tipos:
        _agregar(recs, "No hagas doble clic para montar la imagen ni ejecutes nada de adentro, "
                       "a menos que venga de una página oficial.")
    if "oculto" in tipos:
        _agregar(recs, "Está oculto a propósito: los programas legítimos casi nunca se esconden "
                       "en tus carpetas personales.")
    if "temporal" in tipos and len(tipos - {"temporal", "internet", "sin_firma"}) == 0:
        _agregar(recs, "Los programas en Temp suelen ser restos de instaladores. Si no estás "
                       "instalando nada ahora, puedes ponerlo en cuarentena sin problema.", "info")
    if "firma_alterada" in tipos:
        _agregar(recs, "La firma digital está rota: alguien modificó el programa original. "
                       "Trátalo como malicioso.")

    sitio = o.get("sitio")
    if canal.startswith("Correo"):
        _agregar(recs, "Llegó como adjunto de correo. No respondas el mensaje y márcalo como "
                       "phishing o spam. Si el remitente es conocido, avísale por otro medio: "
                       "su cuenta pudo ser hackeada.", "prevencion")
    elif canal.startswith(("WhatsApp", "Telegram", "Messenger", "Discord", "Facebook", "Instagram")):
        _agregar(recs, f"Llegó por {canal}. Avísale a quien te lo envió: muchos virus se reenvían "
                       "solos desde cuentas o celulares infectados.", "prevencion")
    elif canal == "Google Classroom":
        _agregar(recs, "Llegó por Google Classroom. Avisa al docente o estudiante que lo publicó "
                       "para que lo retire del curso.", "prevencion")
    elif canal == "Archivo comprimido":
        _agregar(recs, "Salió de un archivo comprimido (.zip/.rar). Busca ese comprimido en "
                       "Descargas y elimínalo también.", "prevencion")
    if sitio and o.get("tipo_sitio") != "sitio oficial conocido" and riesgo in ("ALTO", "MEDIO"):
        _agregar(recs, f"No vuelvas a descargar programas de {sitio}. Descarga siempre desde "
                       "la página oficial del fabricante.", "prevencion")
    if any("pirata" in al for al in o.get("alertas_sitio", [])):
        _agregar(recs, "Los programas «crackeados» o «full gratis» son la principal fuente de "
                       "virus. Busca una alternativa gratuita y legal.", "prevencion")
    if o.get("aviso_navegador"):
        _agregar(recs, "El navegador ya había advertido sobre este archivo. Cuando el navegador "
                       "avise, lo más seguro es descartar la descarga.", "prevencion")

    if riesgo == "ALTO" or "hash_conocido" in tipos:
        _agregar(recs, "Desconecta el equipo de internet (Wi-Fi o cable).", "si_ya_abriste")
        _agregar(recs, "Abre Seguridad de Windows › Protección antivirus › Opciones de examen › "
                       "«Examen sin conexión de Microsoft Defender».", "si_ya_abriste")
        _agregar(recs, "Desde otro dispositivo, cambia las contraseñas de tu correo, redes "
                       "sociales y banco, y activa la verificación en dos pasos.", "si_ya_abriste")

    if a.get("hash"):
        _agregar(recs, "Para una segunda opinión usa «Buscar en VirusTotal»: busca la huella del "
                       "archivo en más de 70 antivirus sin subir el archivo.", "info")
    return recs
