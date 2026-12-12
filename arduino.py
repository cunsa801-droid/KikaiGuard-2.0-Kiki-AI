"""
Semáforo de LEDs con Arduino para KikaiGuard.

KikaiGuard le envía al Arduino, por el cable USB (puerto serial), una letra según
el nivel de riesgo de cada archivo:

    V  ->  LED verde      (archivo seguro)
    A  ->  LED amarillo   (amenaza media)
    R  ->  LED rojo       (amenaza alta)
    N  ->  apagar las tres luces

Las letras, el puerto y la velocidad se cambian en config.py. El sketch que las
entiende está en sketch_arduino/KikaiGuard_semaforo/KikaiGuard_semaforo.ino.

Todo el trabajo con el puerto se hace en un hilo aparte: ni la ventana ni el escaneo
se frenan esperando al Arduino. Si no hay Arduino (o falta pyserial), KikaiGuard
funciona igual y el semáforo se ve solo en la pantalla.
"""
import threading
import time

import config as C

try:
    import serial
    from serial.tools import list_ports
except ImportError:
    serial = None
    list_ports = None

VERDE, AMARILLO, ROJO, APAGADO = "VERDE", "AMARILLO", "ROJO", "APAGADO"
PRIORIDAD = {APAGADO: 0, VERDE: 1, AMARILLO: 2, ROJO: 3}
NOMBRE_COLOR = {VERDE: "Seguro", AMARILLO: "Amenaza media", ROJO: "Amenaza alta",
                APAGADO: "Apagado"}

VIDS_ARDUINO = {0x2341, 0x2A03, 0x1A86, 0x0403, 0x10C4, 0x239A, 0x1B4F}
PALABRAS_ARDUINO = ("arduino", "ch340", "ch341", "ch910", "cp210", "ftdi", "wch",
                    "usb-serial", "usb serial", "usb2.0-serial")
REINTENTO = 3.0


def color_para(riesgo):
    """Nivel de riesgo de un archivo ('ALTO', 'MEDIO', 'BAJO' o None) -> luz del semáforo."""
    if riesgo == "ALTO":
        return ROJO
    if riesgo == "MEDIO":
        return AMARILLO
    if riesgo == "BAJO":
        bajo = str(C.ARDUINO_COLOR_RIESGO_BAJO).upper()
        return bajo if bajo in (VERDE, AMARILLO, ROJO) else AMARILLO
    return VERDE


def color_general(amenazas):
    """La luz más grave de una lista de amenazas (verde si no hay ninguna)."""
    return max((color_para(a.get("riesgo")) for a in amenazas),
               key=PRIORIDAD.get, default=VERDE)


def hay_pyserial():
    return serial is not None


def puertos_disponibles():
    """Lista de (puerto, descripción, parece_arduino), primero los que parecen Arduino."""
    if list_ports is None:
        return []
    lista = []
    try:
        for p in list_ports.comports():
            texto = " ".join(str(x or "") for x in
                             (p.description, p.manufacturer, p.product, p.hwid)).lower()
            parece = p.vid in VIDS_ARDUINO or any(k in texto for k in PALABRAS_ARDUINO)
            desc = p.description if p.description and p.description != "n/a" else p.device
            lista.append((p.device, desc, parece))
    except Exception:
        pass
    lista.sort(key=lambda x: (not x[2], x[0]))
    return lista


def detectar_puerto():
    """El primer puerto que parece un Arduino, o None."""
    for dispositivo, _desc, parece in puertos_disponibles():
        if parece:
            return dispositivo
    return None


def _explicar_error(error, puerto):
    texto = str(error).lower()
    if any(k in texto for k in ("access", "acceso", "denied", "denegado", "busy",
                                "permission", "permiso", "in use")):
        return f"{puerto} está ocupado: cierra el Monitor Serie del IDE de Arduino"
    if any(k in texto for k in ("could not open", "no such file", "cannot find",
                                "no se puede encontrar", "not found", "filenotfound")):
        return f"No se encontró {puerto}"
    return f"No se pudo abrir {puerto}"


class Semaforo:
    """
    Guarda la luz que se debe mostrar y la envía al Arduino.

    mostrar(color)                    -> cambia la luz ya.
    mostrar_en_vivo(color, retener)   -> para el escaneo: una amenaza se queda prendida
                                         `retener` segundos aunque sigan llegando seguros.
    conectar(puerto) / desconectar() / probar() / cerrar()

    La ventana lee `color`, `estado`, `mensaje` y `version` (sube con cada cambio).
    """

    def __init__(self):
        self.color = APAGADO
        self.estado = "desconectado"
        self.mensaje = "Sin conectar"
        self.puerto = None
        self.version = 0
        self.enviados = 0

        self._lock = threading.Lock()
        self._despertar = threading.Event()
        self._serial = None
        self._enviado = None
        self._listo_desde = 0.0
        self._ultimo_intento = 0.0
        self._ultima_revision = 0.0
        self._retener_hasta = 0.0
        self._despues = None
        self._prueba = 0
        self._auto = bool(C.ARDUINO_ACTIVO)
        self._puerto_pedido = C.ARDUINO_PUERTO or None
        self._quiere_desconectar = False
        self._cerrando = False

        if serial is None:
            self._poner_estado("sin_pyserial", "Falta instalar pyserial")
        elif not self._auto:
            self._poner_estado("desconectado", "Sin conectar")
        self._hilo = threading.Thread(target=self._bucle, name="arduino", daemon=True)
        self._hilo.start()

    def _poner_color(self, color):
        if color != self.color:
            self.color = color
            self.version += 1
            self._despertar.set()

    def mostrar(self, color):
        """Muestra una luz de inmediato (cancela cualquier aviso sostenido o prueba)."""
        with self._lock:
            self._prueba += 1
            self._retener_hasta = 0.0
            self._despues = None
            self._poner_color(color)

    def mostrar_en_vivo(self, color, retener=0.0):
        """Durante el escaneo: si se está sosteniendo una luz más grave, espera su turno."""
        with self._lock:
            self._prueba += 1
            ahora = time.monotonic()
            if ahora < self._retener_hasta and PRIORIDAD[color] < PRIORIDAD[self.color]:
                pendiente = self._despues
                if pendiente is None or PRIORIDAD[color] >= PRIORIDAD[pendiente[0]]:
                    self._despues = (color, retener)
                return
            if retener:
                self._retener_hasta = max(self._retener_hasta, ahora + retener)
            self._despues = None
            self._poner_color(color)

    def probar(self, segundos=0.6):
        """Prende verde, amarillo y rojo uno tras otro y vuelve a la luz que había."""
        with self._lock:
            self._prueba += 1
            mi_prueba = self._prueba
            anterior = self.color

        def secuencia():
            for color in (VERDE, AMARILLO, ROJO, VERDE, AMARILLO, ROJO):
                with self._lock:
                    if self._prueba != mi_prueba:
                        return
                    self._poner_color(color)
                time.sleep(segundos)
            with self._lock:
                if self._prueba == mi_prueba:
                    self._poner_color(anterior)

        threading.Thread(target=secuencia, daemon=True).start()

    def conectar(self, puerto=None):
        """Conecta al puerto indicado (o lo busca solo) y sigue intentándolo si falla."""
        if serial is None:
            return
        with self._lock:
            pedido = puerto or C.ARDUINO_PUERTO or None
            if self._serial is not None and pedido and pedido != self.puerto:
                self._quiere_desconectar = True
            self._puerto_pedido = pedido
            self._auto = True
            self._ultimo_intento = 0.0
        self._despertar.set()

    def desconectar(self):
        with self._lock:
            self._auto = False
            self._quiere_desconectar = True
        self._despertar.set()

    @property
    def conectado(self):
        return self.estado == "conectado"

    def cerrar(self, espera=1.5):
        """Apaga las luces y libera el puerto (al salir del programa)."""
        self._cerrando = True
        self._despertar.set()
        self._hilo.join(espera)

    def _poner_estado(self, estado, mensaje):
        if (estado, mensaje) != (self.estado, self.mensaje):
            self.estado, self.mensaje = estado, mensaje
            self.version += 1

    def _bucle(self):
        while True:
            self._despertar.wait(0.1)
            self._despertar.clear()
            if self._cerrando:
                self._cerrar_puerto("desconectado", "Sin conectar", apagar=True)
                return
            try:
                self._revisar_aviso()
                self._mantener_conexion()
                self._enviar()
            except Exception:
                self._cerrar_puerto("error", "Error de comunicación con el Arduino")

    def _revisar_aviso(self):
        with self._lock:
            if self._despues and time.monotonic() >= self._retener_hasta:
                color, retener = self._despues
                self._despues = None
                self._retener_hasta = time.monotonic() + retener if retener else 0.0
                self._poner_color(color)

    def _mantener_conexion(self):
        if serial is None:
            return
        if self._quiere_desconectar:
            self._quiere_desconectar = False
            self._cerrar_puerto("desconectado", "Sin conectar", apagar=True)
            return
        if self._serial is not None:
            self._revisar_puerto()
            return
        if not self._auto:
            return
        ahora = time.monotonic()
        if ahora - self._ultimo_intento < REINTENTO:
            return
        self._ultimo_intento = ahora
        puerto = self._puerto_pedido or detectar_puerto()
        if not puerto:
            self._poner_estado("buscando", "Conecta el Arduino por USB")
            return
        self._poner_estado("conectando", f"Conectando a {puerto}…")
        try:
            s = serial.Serial(puerto, C.ARDUINO_BAUDIOS, timeout=0, write_timeout=1)
        except Exception as e:
            self._poner_estado("error", _explicar_error(e, puerto))
            return
        self._serial, self.puerto, self._enviado = s, puerto, None
        self._listo_desde = time.monotonic() + C.ARDUINO_ESPERA_REINICIO

    def _revisar_puerto(self):
        """Cada segundo: descarta lo que mande el Arduino y detecta si lo desconectaron."""
        ahora = time.monotonic()
        if ahora - self._ultima_revision < 1.0:
            return
        self._ultima_revision = ahora
        try:
            if self._serial.in_waiting:
                self._serial.read(self._serial.in_waiting)
        except Exception:
            self._cerrar_puerto("buscando", "Se desconectó el Arduino")

    def _enviar(self):
        s = self._serial
        if s is None or time.monotonic() < self._listo_desde:
            return
        if self.estado != "conectado":
            self._poner_estado("conectado", f"Conectado · {self.puerto}")
        color = self.color
        if color == self._enviado:
            return
        if self._escribir(color):
            self._enviado = color
            time.sleep(0.02)
        else:
            self._cerrar_puerto("buscando", "Se desconectó el Arduino")

    def _escribir(self, color):
        letra = str(C.ARDUINO_COMANDOS.get(color, ""))
        datos = (letra + C.ARDUINO_FIN_DE_LINEA).encode("ascii", "ignore")
        if not datos:
            return True
        try:
            self._serial.write(datos)
            self.enviados += 1
            return True
        except Exception:
            return False

    def _cerrar_puerto(self, estado, mensaje, apagar=False):
        s = self._serial
        if s is not None:
            if apagar and time.monotonic() >= self._listo_desde:
                self._escribir(APAGADO)
                try:
                    s.flush()
                except Exception:
                    pass
            try:
                s.close()
            except Exception:
                pass
        self._serial, self.puerto, self._enviado = None, None, None
        self._ultimo_intento = time.monotonic()
        if serial is not None:
            self._poner_estado(estado, mensaje)
