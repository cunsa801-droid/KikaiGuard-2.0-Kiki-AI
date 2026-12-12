import os
import json
import queue
import random
import threading
import tkinter as tk
from tkinter import ttk, filedialog, font as tkfont

import config as C
import componentes as K
from componentes import COLORES as COL, px, F
import arduino
import deteccion
import origen
import pruebas
import ia_cerebro as IA
import ia_chat

ULTIMO_RESULTADO = os.path.join(C.DATOS_DIR, "ultimo_resultado.json")
MAX_REVISAR = 400
PAUSA_POR_ARCHIVO = 0.9
PAUSA_EXAMEN = 1100

LUZ_DE = {"PELIGROSO": arduino.ROJO, "DUDA": arduino.AMARILLO, "SEGURO": arduino.VERDE}
TEXTO_VEREDICTO = {"PELIGROSO": "Peligroso", "DUDA": "No estoy segura", "SEGURO": "Seguro"}
CORTO_VEREDICTO = {"PELIGROSO": "Peligroso", "DUDA": "Duda", "SEGURO": "Seguro"}
COLOR_VEREDICTO = {"PELIGROSO": COL["alto"], "DUDA": COL["medio"], "SEGURO": COL["acento"]}
NOMBRE_RIESGO = {"ALTO": "Alto", "MEDIO": "Medio", "BAJO": "Bajo", None: "Seguro"}

_ventana_abierta = None


def acortar(texto, maximo):
    if len(texto) <= maximo:
        return texto
    mitad = (maximo - 1) // 2
    return texto[:mitad] + "…" + texto[-(maximo - mitad - 1):]


def plural(n, uno, varios):
    return f"{n} {uno if n == 1 else varios}"


def minuscula(texto):
    return texto[:1].lower() + texto[1:] if texto else texto


def etiqueta(p):
    if p["veredicto"] == "DUDA":
        return "¿Peligroso?" if p["dice_peligroso"] else "¿Seguro?"
    return CORTO_VEREDICTO[p["veredicto"]]


def recortar_a(texto, fuente, ancho):
    medida = tkfont.Font(font=fuente)
    if medida.measure(texto) <= ancho:
        return texto
    while texto and medida.measure(texto + "…") > ancho:
        texto = texto[:-1]
    return texto.rstrip() + "…"


class CaraKiki(tk.Canvas):
    def __init__(self, padre, tam=140):
        self.t = px(tam)
        super().__init__(padre, width=self.t, height=self.t, bg=padre.cget("bg"),
                         highlightthickness=0, bd=0)
        self.animo = "normal"
        self._ojos_cerrados = False
        self._glitch = 0
        self._paso = 0
        self._id_volver = None
        self._azar = random.Random()
        self._dibujar()
        self._programar(2600, self._parpadear)
        self._programar(350, self._animar)

    def _programar(self, ms, funcion):
        try:
            return self.after(ms, funcion)
        except tk.TclError:
            return None

    def poner(self, animo, volver_en=None):
        self.animo = animo
        if self._id_volver:
            try:
                self.after_cancel(self._id_volver)
            except tk.TclError:
                pass
            self._id_volver = None
        if volver_en:
            self._id_volver = self._programar(volver_en, lambda: self.poner("normal"))
        self._dibujar()

    def glitch(self):
        self._glitch = 7
        self._sacudir()

    def _sacudir(self):
        if not self.winfo_exists():
            return
        self._dibujar()
        if self._glitch > 0:
            self._glitch -= 1
            self._programar(55, self._sacudir)

    def _parpadear(self):
        if not self.winfo_exists():
            return
        if self.animo in ("normal", "pensando", "triste"):
            self._ojos_cerrados = True
            self._dibujar()
            self._programar(130, self._abrir_ojos)
        self._programar(self._azar.randint(2200, 5200), self._parpadear)

    def _abrir_ojos(self):
        self._ojos_cerrados = False
        if self.winfo_exists():
            self._dibujar()

    def _animar(self):
        if not self.winfo_exists():
            return
        self._paso = (self._paso + 1) % 3
        if self.animo == "pensando":
            self._dibujar()
        self._programar(350, self._animar)

    def _dibujar(self):
        self.delete("all")
        t = self.t
        c = COL
        dx = self._azar.randint(-px(6), px(6)) if self._glitch else 0

        def P(x, y):
            return x * t + dx, y * t

        color_antena = {"feliz": c["acento"], "pensando": c["medio"], "confundida": c["medio"],
                        "triste": c["alto"]}.get(self.animo, c["acento"])
        if self._glitch:
            color_antena = c["alto"]
        x0, y0 = P(0.5, 0.20)
        x1, y1 = P(0.5, 0.08)
        self.create_line(x0, y0, x1, y1, fill=c["borde"], width=px(3))
        r = t * 0.04
        self.create_oval(x1 - r, y1 - r, x1 + r, y1 + r, fill=color_antena, outline=color_antena)
        for lado in (0.10, 0.84):
            a, b = P(lado, 0.40)
            e, f = P(lado + 0.06, 0.60)
            K.rect_redondeado(self, a, b, e, f, px(4), fill=c["borde"], outline=c["borde"])
        a, b = P(0.14, 0.20)
        e, f = P(0.86, 0.84)
        K.rect_redondeado(self, a, b, e, f, t * 0.16, fill=c["tarjeta2"], outline=c["borde"],
                          width=px(2))
        a, b = P(0.22, 0.31)
        e, f = P(0.78, 0.74)
        K.rect_redondeado(self, a, b, e, f, t * 0.10, fill="#070b16", outline="#070b16")
        ojo = c["acento"] if not self._glitch else c["alto"]
        grosor = max(2, px(3))
        for cx in (0.38, 0.62):
            x, y = P(cx, 0.47)
            rr = t * 0.055
            if self._ojos_cerrados:
                self.create_line(x - rr, y, x + rr, y, fill=ojo, width=grosor, capstyle="round")
            elif self.animo == "feliz":
                self.create_arc(x - rr, y - rr * 0.6, x + rr, y + rr * 1.4, start=20, extent=140,
                                style="arc", outline=ojo, width=grosor)
            elif self.animo == "pensando":
                self.create_oval(x - rr * 0.8 + rr * 0.35, y - rr * 0.8 - rr * 0.35,
                                 x + rr * 0.8 + rr * 0.35, y + rr * 0.8 - rr * 0.35,
                                 fill=ojo, outline=ojo)
            elif self.animo == "confundida":
                k = 1.15 if cx < 0.5 else 0.6
                self.create_oval(x - rr * k, y - rr * k, x + rr * k, y + rr * k, fill=ojo, outline=ojo)
            elif self.animo == "triste":
                self.create_oval(x - rr, y - rr, x + rr, y + rr, fill=ojo, outline=ojo)
                self.create_rectangle(x - rr - 1, y - rr - 1, x + rr + 1, y - rr * 0.15,
                                      fill="#070b16", outline="#070b16")
            else:
                self.create_oval(x - rr, y - rr, x + rr, y + rr, fill=ojo, outline=ojo)
        mx, my = P(0.5, 0.62)
        ancho = t * 0.10
        if self.animo == "feliz":
            self.create_arc(mx - ancho * 1.3, my - ancho * 1.1, mx + ancho * 1.3, my + ancho * 0.9,
                            start=200, extent=140, style="arc", outline=ojo, width=grosor)
        elif self.animo == "pensando":
            self.create_line(mx - ancho * 0.6, my, mx + ancho * 0.6, my, fill=ojo, width=grosor,
                             capstyle="round")
        elif self.animo == "confundida":
            puntos = []
            for i in range(7):
                puntos += [mx - ancho + i * ancho / 3, my + (px(3) if i % 2 else -px(3))]
            self.create_line(*puntos, fill=ojo, width=grosor, capstyle="round", joinstyle="round")
        elif self.animo == "triste":
            self.create_arc(mx - ancho, my, mx + ancho, my + ancho * 1.6, start=20, extent=140,
                            style="arc", outline=ojo, width=grosor)
        else:
            self.create_arc(mx - ancho, my - ancho * 0.9, mx + ancho, my + ancho * 0.5,
                            start=205, extent=130, style="arc", outline=ojo, width=grosor)
        if self.animo == "pensando":
            for i in range(3):
                x, y = P(0.40 + i * 0.10, 0.93)
                rr = t * 0.022
                color = c["medio"] if i == self._paso else c["borde"]
                self.create_oval(x - rr, y - rr, x + rr, y + rr, fill=color, outline=color)
        if self.animo == "confundida":
            x, y = P(0.90, 0.16)
            self.create_text(x, y, text="?", fill=c["medio"], font=F(18, "bold"))
        if self._glitch:
            for _ in range(3):
                yy = self._azar.uniform(0.25, 0.80) * t
                xa = self._azar.uniform(0.10, 0.40) * t
                xb = self._azar.uniform(0.60, 0.92) * t
                color = self._azar.choice((c["alto"], c["acento"], c["medio"]))
                self.create_rectangle(xa, yy, xb, yy + px(3), fill=color, outline="")


class VentanaKiki:
    def __init__(self, ventana, semaforo, app=None):
        self.win = ventana
        self.app = app
        self.semaforo = semaforo
        self.cerebro = IA.Cerebro()
        self.chat = ia_chat.Chat(self.cerebro.frases_chat)
        self.cola = queue.Queue()
        self.cancelar = threading.Event()
        self.ocupada = None
        self.filas = {}
        self.examen = None
        self.respuestas_examen = {}
        self.pagina_actual = None
        self._cerrada = False
        self._pensando = False
        self._version_semaforo = -1
        self._enlaces = 0
        self._frase_a_ensenar = None
        self._aciertos_ronda = 0

        self.win.title("Kiki · IA de KikaiGuard")
        self.win.configure(bg=COL["fondo"])
        sw, sh = self.win.winfo_screenwidth(), self.win.winfo_screenheight()
        ancho, alto = min(px(1240), sw - px(40)), min(px(780), sh - px(80))
        self.win.geometry(f"{ancho}x{alto}+{(sw - ancho) // 2 + px(20)}+{max(0, (sh - alto) // 3)}")
        self.win.minsize(min(px(1040), sw), min(px(660), sh))
        self.notif = K.Notificacion(self.win)

        self._construir()
        self.mostrar("chat")
        self._refrescar_estado()
        self.win.protocol("WM_DELETE_WINDOW", self.cerrar)
        self.win.after(80, self._procesar_cola)
        self.win.after(450, self._saludo_inicial)

    def _construir(self):
        self.win.grid_columnconfigure(1, weight=1)
        self.win.grid_rowconfigure(0, weight=1)
        self._barra_lateral()
        self.contenedor = tk.Frame(self.win, bg=COL["fondo"])
        self.contenedor.grid(row=0, column=1, sticky="nsew")
        self.contenedor.grid_rowconfigure(0, weight=1)
        self.contenedor.grid_columnconfigure(0, weight=1)
        self.paginas = {}
        self._pagina_chat()
        self._pagina_revisar()
        self._pagina_examen()
        self._pagina_cerebro()

    def _barra_lateral(self):
        lat = tk.Frame(self.win, bg=COL["lateral"], width=px(250))
        lat.grid(row=0, column=0, sticky="ns")
        lat.pack_propagate(False)
        self.cara = CaraKiki(lat, 128)
        self.cara.pack(pady=(px(16), 0))
        tk.Label(lat, text="Kiki", font=F(17, "bold"), bg=COL["lateral"],
                 fg=COL["texto"]).pack()
        tk.Label(lat, text="Inteligencia artificial de KikaiGuard", font=F(9), bg=COL["lateral"],
                 fg=COL["tenue"]).pack()
        self.lbl_rango = tk.Label(lat, text="", font=F(9, "bold"), bg=COL["acento_fondo"],
                                  fg=COL["acento"], padx=px(10), pady=px(3))
        self.lbl_rango.pack(pady=(px(10), px(8)))
        xp = tk.Frame(lat, bg=COL["lateral"])
        xp.pack(fill="x", padx=px(26))
        self.barra_xp = K.BarraProgreso(xp, alto=6)
        self.barra_xp.pack(fill="x")
        self.lbl_xp = tk.Label(xp, text="", font=F(8), bg=COL["lateral"], fg=COL["tenue"])
        self.lbl_xp.pack(pady=(px(4), 0))
        tk.Frame(lat, bg=COL["borde"], height=1).pack(fill="x", padx=px(20), pady=(px(12), px(10)))

        self.nav = {}
        for clave, texto in (("chat", "Hablar con Kiki"), ("revisar", "Revisar archivos"),
                             ("examen", "Examen"), ("cerebro", "Mi cerebro")):
            item = K.ItemNavegacion(lat, texto, lambda c=clave: self.mostrar(c))
            item.pack(fill="x", pady=1)
            self.nav[clave] = item

        pie = tk.Frame(lat, bg=COL["lateral"])
        pie.pack(side="bottom", fill="x", padx=px(20), pady=(0, px(18)))
        tk.Label(pie, text="SEMÁFORO ARDUINO", font=F(8, "bold"), bg=COL["lateral"],
                 fg=COL["tenue"], anchor="w").pack(fill="x")
        fila = tk.Frame(pie, bg=COL["lateral"])
        fila.pack(fill="x", pady=(px(8), px(6)))
        self.luces = K.LucesSemaforo(fila, diametro=16)
        self.luces.pack(side="left")
        self.lbl_luz = tk.Label(fila, text="Apagado", font=F(9, "bold"), bg=COL["lateral"],
                                fg=COL["tenue"], anchor="w")
        self.lbl_luz.pack(side="left", padx=(px(10), 0))
        self.lbl_arduino = tk.Label(pie, text="", font=F(9), bg=COL["lateral"], fg=COL["tenue"],
                                    anchor="w", justify="left", wraplength=px(200))
        self.lbl_arduino.pack(fill="x")
        enlaces = tk.Frame(pie, bg=COL["lateral"])
        enlaces.pack(fill="x", pady=(px(6), 0))
        self.lnk_conectar = self._enlace(enlaces, "Conectar", self.conectar_arduino, F(9, "bold"))
        self.lnk_conectar.pack(side="left")
        tk.Label(enlaces, text="·", font=F(9), bg=COL["lateral"],
                 fg=COL["tenue"]).pack(side="left", padx=px(8))
        self._enlace(enlaces, "Probar luces", self.probar_luces, F(9, "bold")).pack(side="left")

        tk.Frame(lat, bg=COL["borde"], height=1).pack(side="bottom", fill="x", padx=px(20),
                                                      pady=(0, px(16)))
        stats = tk.Frame(lat, bg=COL["lateral"])
        stats.pack(side="bottom", fill="x", padx=px(20), pady=(0, px(14)))
        tk.Label(stats, text="PRECISIÓN DE KIKI", font=F(8, "bold"), bg=COL["lateral"],
                 fg=COL["tenue"], anchor="w").pack(fill="x")
        self.lbl_precision = tk.Label(stats, text="—", font=F(22, "bold"), bg=COL["lateral"],
                                      fg=COL["texto"], anchor="w")
        self.lbl_precision.pack(fill="x")
        self.lbl_conteo = tk.Label(stats, text="", font=F(9), bg=COL["lateral"], fg=COL["tenue"],
                                   anchor="w", justify="left")
        self.lbl_conteo.pack(fill="x")

    def _enlace(self, padre, texto, comando, fuente=None):
        lbl = tk.Label(padre, text=texto, font=fuente or F(10, "bold"), bg=padre.cget("bg"),
                       fg=COL["acento"], cursor="hand2", anchor="w")
        lbl.bind("<Button-1>", lambda e: comando())
        lbl.bind("<Enter>", lambda e: lbl.configure(fg=COL["acento_hover"]))
        lbl.bind("<Leave>", lambda e: lbl.configure(fg=COL["acento"]))
        return lbl

    def _nueva_pagina(self, nombre):
        p = tk.Frame(self.contenedor, bg=COL["fondo"], padx=px(30), pady=px(24))
        p.grid(row=0, column=0, sticky="nsew")
        self.paginas[nombre] = p
        return p

    def _encabezado(self, pagina, titulo, subtitulo=""):
        enc = tk.Frame(pagina, bg=COL["fondo"])
        enc.pack(fill="x")
        tk.Label(enc, text=titulo, font=F(20, "bold"), bg=COL["fondo"], fg=COL["texto"],
                 anchor="w").pack(fill="x")
        sub = tk.Label(enc, text=subtitulo, font=F(10), bg=COL["fondo"], fg=COL["suave"],
                       anchor="w", justify="left")
        sub.pack(fill="x", pady=(px(2), 0))
        enc.bind("<Configure>", lambda e: sub.configure(wraplength=max(px(300), e.width - px(10))),
                 add="+")
        return sub

    def mostrar(self, nombre):
        self.pagina_actual = nombre
        self.paginas[nombre].tkraise()
        for clave, item in self.nav.items():
            item.activar(clave == nombre)
        if nombre == "cerebro":
            self._refrescar_cerebro()
        elif nombre == "examen":
            self._dibujar_progreso()
        elif nombre == "chat":
            self.win.after(50, self._enfocar_entrada)

    def _enfocar_entrada(self):
        if not self._cerrada:
            self.entrada.focus_set()

    def _pagina_chat(self):
        p = self._nueva_pagina("chat")
        self._encabezado(p, "Hablar con Kiki",
                         "Kiki entiende preguntas sencillas. Debajo de cada respuesta ves qué entendió "
                         "y qué tan segura estaba. Si no te entiende, enséñale.")

        entrada = tk.Frame(p, bg=COL["fondo"])
        entrada.pack(side="bottom", fill="x", pady=(px(10), 0))
        caja = tk.Frame(entrada, bg=COL["tarjeta2"], highlightthickness=1,
                        highlightbackground=COL["borde"], highlightcolor=COL["acento"])
        caja.pack(side="left", fill="x", expand=True, padx=(0, px(10)))
        self.entrada = tk.Entry(caja, bg=COL["tarjeta2"], fg=COL["texto"], relief="flat", bd=0,
                                insertbackground=COL["texto"], font=F(11), highlightthickness=0,
                                disabledbackground=COL["tarjeta2"])
        self.entrada.pack(fill="x", padx=px(14), pady=px(10))
        self.entrada.bind("<Return>", lambda e: self.enviar())
        self.entrada.bind("<FocusIn>", lambda e: caja.configure(highlightbackground=COL["acento"]))
        self.entrada.bind("<FocusOut>", lambda e: caja.configure(highlightbackground=COL["borde"]))
        K.Boton(entrada, "Enviar", self.enviar, "primario", alto=42, ancho=110).pack(side="right")

        self.marco_sugerencias = tk.Frame(p, bg=COL["fondo"])
        self.marco_sugerencias.pack(side="bottom", fill="x", pady=(px(8), 0))
        sugerencias = ("¿Qué encontró el escaneo?", "Revisa un archivo", "Prende la luz roja",
                       "¿Qué es un virus?", "¿Cómo aprendes?", "Haz el examen")
        for i, s in enumerate(sugerencias):
            ch = K.Chip(self.marco_sugerencias, s, lambda t=s: self.enviar(t))
            ch.grid(row=i // 3, column=i % 3, sticky="w", padx=(0, px(8)), pady=(0, px(6)))

        self.marco_ensenar = tk.Frame(p, bg=COL["fondo"])
        cab = tk.Frame(self.marco_ensenar, bg=COL["fondo"])
        cab.pack(fill="x", pady=(0, px(8)))
        self.lbl_ensenar = tk.Label(cab, text="", font=F(10, "bold"), bg=COL["fondo"],
                                    fg=COL["medio"], anchor="w", justify="left")
        self.lbl_ensenar.pack(side="left", fill="x", expand=True)
        self._enlace(cab, "Cancelar", self._ocultar_ensenar, F(9, "bold")).pack(side="right")
        self.chips_ensenar = tk.Frame(self.marco_ensenar, bg=COL["fondo"])
        self.chips_ensenar.pack(fill="x")
        columnas = 4
        for n, (clave, nombre) in enumerate(ia_chat.NOMBRE_INTENCION.items()):
            ch = K.Chip(self.chips_ensenar, nombre, lambda c=clave: self._aprender_frase(c))
            ch.grid(row=n // columnas, column=n % columnas, sticky="w", padx=(0, px(6)),
                    pady=(0, px(6)))

        panel = K.Panel(p, pad=6, auto_alto=False)
        panel.pack(fill="both", expand=True, pady=(px(16), 0))
        self.panel_chat = panel
        self.txt_chat = tk.Text(panel.cuerpo, bg=COL["tarjeta"], fg=COL["texto"], relief="flat",
                                bd=0, highlightthickness=0, wrap="word", padx=px(18), pady=px(10),
                                cursor="arrow", insertwidth=0, font=F(11),
                                selectbackground=COL["seleccion"], state="disabled")
        sb = ttk.Scrollbar(panel.cuerpo, orient="vertical", command=self.txt_chat.yview,
                           style="Kikai.Vertical.TScrollbar")
        self.txt_chat.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.txt_chat.pack(fill="both", expand=True)
        t = self.txt_chat
        t.tag_configure("quien_kiki", font=F(8, "bold"), foreground=COL["acento"], spacing1=px(14))
        t.tag_configure("quien_yo", font=F(8, "bold"), foreground=COL["tenue"], spacing1=px(14),
                        justify="right")
        t.tag_configure("msg_kiki", font=F(11), foreground=COL["texto"], rmargin=px(90),
                        spacing1=px(3), spacing2=px(2))
        t.tag_configure("msg_yo", font=F(11), foreground=COL["suave"], justify="right",
                        lmargin1=px(90), lmargin2=px(90), spacing1=px(3), spacing2=px(2))
        t.tag_configure("meta", font=F(8), foreground=COL["tenue"], spacing1=px(4))
        t.tag_configure("meta_duda", foreground=COL["medio"])
        t.tag_configure("meta_mal", foreground=COL["alto"])
        t.tag_configure("meta_bien", foreground=COL["acento"])
        t.tag_configure("enlace", font=F(8, "bold"), foreground=COL["acento"])
        t.tag_configure("pensando", font=F(9), foreground=COL["tenue"], spacing1=px(12))

    def _pagina_revisar(self):
        p = self._nueva_pagina("revisar")
        self._encabezado(p, "Revisar archivos",
                         "Kiki adivina si cada archivo es peligroso y compara su respuesta con el "
                         "detector de KikaiGuard, que hace de profesor. Cuando falla, puedes enseñarle.")
        fila = tk.Frame(p, bg=COL["fondo"])
        fila.pack(fill="x", pady=(px(16), px(12)))
        self.btn_ejemplos = K.Boton(fila, "Archivos de ejemplo", self.revisar_ejemplos, "primario",
                                    alto=40)
        self.btn_ejemplos.pack(side="left")
        self.btn_rev_archivo = K.Boton(fila, "Elegir archivo…", self.revisar_archivo, alto=40)
        self.btn_rev_archivo.pack(side="left", padx=(px(10), 0))
        self.btn_rev_carpeta = K.Boton(fila, "Elegir carpeta…", self.revisar_carpeta, alto=40)
        self.btn_rev_carpeta.pack(side="left", padx=(px(10), 0))
        self.btn_rev_detener = K.Boton(fila, "Detener", self.detener, "peligro", alto=40)
        self.lbl_marcador = tk.Label(fila, text="", font=F(11, "bold"), bg=COL["fondo"],
                                     fg=COL["texto"], anchor="e")
        self.lbl_marcador.pack(side="right")

        acciones = tk.Frame(p, bg=COL["fondo"])
        acciones.pack(side="bottom", fill="x", pady=(px(12), 0))
        self.btn_aprender = K.Boton(acciones, "Aprender de todos sus errores",
                                    self.aprender_errores, "primario", alto=40)
        self.btn_aprender.pack(side="left")
        self.btn_ens_peligro = K.Boton(acciones, "Enseñarle: es peligroso",
                                       lambda: self.ensenar(True), "peligro", alto=40)
        self.btn_ens_peligro.pack(side="left", padx=(px(10), 0))
        self.btn_ens_seguro = K.Boton(acciones, "Enseñarle: es seguro",
                                      lambda: self.ensenar(False), alto=40)
        self.btn_ens_seguro.pack(side="left", padx=(px(10), 0))
        self.lbl_info_rev = tk.Label(p, text="", font=F(10), bg=COL["fondo"], fg=COL["suave"],
                                     anchor="w", justify="left")
        self.lbl_info_rev.pack(side="bottom", fill="x", pady=(px(10), 0))
        p.bind("<Configure>", lambda e: self.lbl_info_rev.configure(
            wraplength=max(px(300), e.width - px(70))), add="+")

        cuerpo = tk.Frame(p, bg=COL["fondo"])
        cuerpo.pack(fill="both", expand=True)
        cuerpo.grid_rowconfigure(0, weight=1)
        cuerpo.grid_columnconfigure(0, weight=3, uniform="rev")
        cuerpo.grid_columnconfigure(1, weight=2, uniform="rev")
        pl = K.Panel(cuerpo, pad=8, auto_alto=False)
        pl.grid(row=0, column=0, sticky="nsew", padx=(0, px(14)))
        self.tree = ttk.Treeview(pl.cuerpo, style="Kikai.Treeview",
                                 columns=("archivo", "kiki", "maestro", "resultado"),
                                 show="headings", selectmode="extended")
        for col, texto, ancho, estirar in (("archivo", "ARCHIVO", 150, True),
                                           ("kiki", "KIKI DICE", 128, False),
                                           ("maestro", "KIKAIGUARD", 98, False),
                                           ("resultado", "¿BIEN?", 76, False)):
            self.tree.heading(col, text=texto, anchor="w")
            self.tree.column(col, width=px(ancho), minwidth=px(min(ancho, 80)), stretch=estirar)
        self.tree.tag_configure("fallo", foreground=COL["alto"])
        sb = ttk.Scrollbar(pl.cuerpo, orient="vertical", command=self.tree.yview,
                           style="Kikai.Vertical.TScrollbar")
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", lambda e: self._al_seleccionar())

        pd = K.Panel(cuerpo, pad=6, auto_alto=False)
        pd.grid(row=0, column=1, sticky="nsew")
        self.txt_det = tk.Text(pd.cuerpo, bg=COL["tarjeta"], fg=COL["texto"], relief="flat", bd=0,
                               highlightthickness=0, wrap="word", padx=px(16), pady=px(12),
                               cursor="arrow", insertwidth=0, font=F(10), spacing1=px(1),
                               selectbackground=COL["seleccion"], state="disabled")
        sb2 = ttk.Scrollbar(pd.cuerpo, orient="vertical", command=self.txt_det.yview,
                            style="Kikai.Vertical.TScrollbar")
        self.txt_det.configure(yscrollcommand=sb2.set)
        sb2.pack(side="right", fill="y")
        self.txt_det.pack(fill="both", expand=True)
        t = self.txt_det
        t.tag_configure("titulo", font=F(14, "bold"), spacing1=px(6), spacing3=px(2))
        t.tag_configure("ruta", font=(K.MONO, 9), foreground=COL["tenue"], spacing3=px(4))
        t.tag_configure("seccion", font=F(9, "bold"), foreground=COL["tenue"], spacing1=px(16),
                        spacing3=px(6))
        t.tag_configure("fuerte", font=F(11, "bold"))
        t.tag_configure("suave", foreground=COL["suave"])
        t.tag_configure("sub", font=F(9, "bold"), foreground=COL["suave"], spacing1=px(8),
                        spacing3=px(4))
        t.tag_configure("razon", tabs=(px(44),), lmargin2=px(44), spacing3=px(4))
        t.tag_configure("pos", font=F(9, "bold"), foreground=COL["alto"])
        t.tag_configure("neg", font=F(9, "bold"), foreground=COL["acento"])
        t.tag_configure("nueva", foreground=COL["medio"])
        for clave, color in COLOR_VEREDICTO.items():
            t.tag_configure("v_" + clave, foreground=color)
        t.tag_configure("bien", font=F(11, "bold"), foreground=COL["acento"])
        t.tag_configure("mal", font=F(11, "bold"), foreground=COL["alto"])
        t.tag_configure("vacio", foreground=COL["tenue"], justify="center", spacing1=px(60))
        self._detalle_vacio()

    def _pagina_examen(self):
        p = self._nueva_pagina("examen")
        self._encabezado(p, "Examen de Kiki",
                         f"{len(IA.EXAMEN)} archivos inofensivos con trampas, cada uno con su respuesta "
                         "correcta. Así se ve si Kiki de verdad está aprendiendo.")
        heroe = K.Panel(p, pad=20, radio=20)
        heroe.pack(fill="x", pady=(px(16), px(14)))
        c = heroe.cuerpo
        c.grid_columnconfigure(1, weight=1)
        self.lienzo_nota = tk.Canvas(c, width=px(132), height=px(132), bg=COL["tarjeta"],
                                     highlightthickness=0, bd=0)
        self.lienzo_nota.grid(row=0, column=0, rowspan=4, padx=(0, px(26)))
        self.lbl_ex_estado = tk.Label(c, text="", font=F(17, "bold"), bg=COL["tarjeta"],
                                      fg=COL["texto"], anchor="w")
        self.lbl_ex_estado.grid(row=0, column=1, sticky="sw")
        self.lbl_ex_detalle = tk.Label(c, text="", font=F(10), bg=COL["tarjeta"], fg=COL["suave"],
                                       anchor="w", justify="left", wraplength=px(520))
        self.lbl_ex_detalle.grid(row=1, column=1, sticky="nw", pady=(px(6), px(12)))
        c.bind("<Configure>", lambda e: self.lbl_ex_detalle.configure(
            wraplength=max(px(220), e.width - px(180))), add="+")
        self.barra_ex = K.BarraProgreso(c, alto=8)
        botones = tk.Frame(c, bg=COL["tarjeta"])
        botones.grid(row=3, column=1, sticky="w")
        self.btn_examen = K.Boton(botones, "Empezar examen", self.empezar_examen, "primario",
                                  alto=44, tam=11)
        self.btn_examen.pack(side="left")
        self.btn_estudiar = K.Boton(botones, "Estudiar mis errores", self.estudiar_errores, alto=44)
        self.btn_estudiar.pack(side="left", padx=(px(10), 0))

        abajo = tk.Frame(p, bg=COL["fondo"])
        abajo.pack(fill="both", expand=True)
        abajo.grid_rowconfigure(0, weight=1)
        abajo.grid_columnconfigure(0, weight=3, uniform="ex")
        abajo.grid_columnconfigure(1, weight=2, uniform="ex")
        pl = K.Panel(abajo, pad=8, auto_alto=False)
        pl.grid(row=0, column=0, sticky="nsew", padx=(0, px(14)))
        self.lbl_leccion = tk.Label(pl.cuerpo, text="Selecciona una pregunta para ver la lección.",
                                    font=F(9), bg=COL["tarjeta"], fg=COL["tenue"], anchor="w",
                                    justify="left", padx=px(10), pady=px(8))
        self.lbl_leccion.pack(side="bottom", fill="x")
        pl.cuerpo.bind("<Configure>", lambda e: self.lbl_leccion.configure(
            wraplength=max(px(200), e.width - px(30))), add="+")
        self.tree_ex = ttk.Treeview(pl.cuerpo, style="Kikai.Treeview",
                                    columns=("n", "archivo", "correcta", "kiki", "ok"),
                                    show="headings", selectmode="browse")
        for col, texto, ancho, estirar in (("n", "#", 34, False), ("archivo", "ARCHIVO", 170, True),
                                           ("correcta", "RESPUESTA", 88, False),
                                           ("kiki", "KIKI DIJO", 122, False),
                                           ("ok", "", 40, False)):
            self.tree_ex.heading(col, text=texto, anchor="w")
            self.tree_ex.column(col, width=px(ancho), minwidth=px(min(ancho, 34)), stretch=estirar)
        self.tree_ex.tag_configure("fallo", foreground=COL["alto"])
        sb = ttk.Scrollbar(pl.cuerpo, orient="vertical", command=self.tree_ex.yview,
                           style="Kikai.Vertical.TScrollbar")
        self.tree_ex.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tree_ex.pack(fill="both", expand=True)
        self.tree_ex.bind("<<TreeviewSelect>>", lambda e: self._ver_leccion())

        pr = K.Panel(abajo, pad=18, auto_alto=False)
        pr.grid(row=0, column=1, sticky="nsew")
        tk.Label(pr.cuerpo, text="Así va mejorando", font=F(11, "bold"), bg=COL["tarjeta"],
                 fg=COL["texto"], anchor="w").pack(fill="x")
        tk.Label(pr.cuerpo, text="Nota de cada intento", font=F(9), bg=COL["tarjeta"],
                 fg=COL["tenue"], anchor="w").pack(fill="x")
        self.lbl_progreso = tk.Label(pr.cuerpo, text="", font=F(9), bg=COL["tarjeta"],
                                     fg=COL["suave"], anchor="w", justify="left")
        self.lbl_progreso.pack(side="bottom", fill="x")
        pr.cuerpo.bind("<Configure>", lambda e: self.lbl_progreso.configure(
            wraplength=max(px(150), e.width - px(10))), add="+")
        self.lienzo_progreso = tk.Canvas(pr.cuerpo, bg=COL["tarjeta"], highlightthickness=0, bd=0,
                                         height=px(160))
        self.lienzo_progreso.pack(fill="both", expand=True, pady=(px(8), px(8)))
        self.lienzo_progreso.bind("<Configure>", lambda e: self._dibujar_progreso())
        self._estado_examen_inicial()

    def _pagina_cerebro(self):
        p = self._nueva_pagina("cerebro")
        self._encabezado(p, "Mi cerebro",
                         f"Kiki es una neurona artificial: mira {len(IA.PISTAS)} pistas de cada archivo "
                         "y a cada una le da un peso. Las pistas en rojo la hacen sospechar; las verdes "
                         "la tranquilizan. Los pesos cambian cada vez que aprende.")
        cuerpo = tk.Frame(p, bg=COL["fondo"])
        cuerpo.pack(fill="both", expand=True, pady=(px(16), 0))
        cuerpo.grid_rowconfigure(0, weight=1)
        cuerpo.grid_columnconfigure(0, weight=3, uniform="ce")
        cuerpo.grid_columnconfigure(1, weight=2, uniform="ce")
        pl = K.Panel(cuerpo, pad=16, auto_alto=False)
        pl.grid(row=0, column=0, sticky="nsew", padx=(0, px(14)))
        self.lienzo_pesos = tk.Canvas(pl.cuerpo, bg=COL["tarjeta"], highlightthickness=0, bd=0)
        self.lienzo_pesos.pack(fill="both", expand=True)
        self.lienzo_pesos.bind("<Configure>", lambda e: self._dibujar_pesos())

        pr = K.Panel(cuerpo, pad=20, auto_alto=False)
        pr.grid(row=0, column=1, sticky="nsew")
        c = pr.cuerpo
        tk.Label(c, text="Datos de Kiki", font=F(11, "bold"), bg=COL["tarjeta"], fg=COL["texto"],
                 anchor="w").pack(fill="x", pady=(0, px(8)))
        self.marco_datos = tk.Frame(c, bg=COL["tarjeta"])
        self.marco_datos.pack(fill="x")
        self.marco_datos.grid_columnconfigure(1, weight=1)
        self.etq_datos = {}
        for i, (clave, texto) in enumerate((("nivel", "Nivel"), ("inicial", "Ejemplos al nacer"),
                                            ("lecciones", "Lecciones aprendidas"),
                                            ("frases", "Frases que le enseñaste"),
                                            ("revisados", "Respuestas sobre archivos"),
                                            ("aciertos", "Aciertos / fallos"),
                                            ("examenes", "Exámenes presentados"),
                                            ("creada", "Creada el"))):
            tk.Label(self.marco_datos, text=texto, font=F(9), bg=COL["tarjeta"], fg=COL["suave"],
                     anchor="w").grid(row=i, column=0, sticky="w", pady=px(2))
            v = tk.Label(self.marco_datos, text="", font=F(9, "bold"), bg=COL["tarjeta"],
                         fg=COL["texto"], anchor="e")
            v.grid(row=i, column=1, sticky="e", pady=px(2))
            self.etq_datos[clave] = v
        tk.Frame(c, bg=COL["borde"], height=1).pack(fill="x", pady=px(12))
        tk.Label(c, text="Cómo decide", font=F(10, "bold"), bg=COL["tarjeta"], fg=COL["texto"],
                 anchor="w").pack(fill="x")
        self.lbl_como = tk.Label(
            c, font=F(9), bg=COL["tarjeta"], fg=COL["suave"], anchor="w", justify="left",
            text=(f"Suma el peso de cada pista que encuentra. Si la probabilidad de peligro pasa de "
                  f"{round(IA.UMBRAL_PELIGRO * 100)} %, dice «peligroso» (luz roja); si baja de "
                  f"{round(IA.UMBRAL_SEGURO * 100)} %, «seguro» (luz verde); en medio, «no estoy "
                  "segura» (luz amarilla). Las pistas grises todavía no las ha aprendido: por eso "
                  "se equivoca con cosas que nunca ha visto."))
        self.lbl_como.pack(fill="x", pady=(px(4), 0))
        c.bind("<Configure>", lambda e: self.lbl_como.configure(
            wraplength=max(px(160), e.width - px(4))), add="+")
        K.Boton(c, "Reiniciar a Kiki", self.reiniciar_kiki, "peligro", alto=38).pack(
            side="bottom", anchor="w")

    def _saludo_inicial(self):
        if self._cerrada:
            return
        n = self.cerebro.nivel()
        if self.cerebro.lecciones or self.cerebro.revisados:
            texto = (f"¡Hola de nuevo! Llevo {plural(self.cerebro.lecciones, 'lección aprendida', 'lecciones aprendidas')} "
                     "y sigo practicando. Pregúntame algo, pídeme que revise un archivo o ponme el "
                     "examen.")
        else:
            texto = ("¡Hola! Soy Kiki, la inteligencia artificial de KikaiGuard. Soy de rango bajo: "
                     "puedo revisar archivos, presentar un examen y prender las luces del Arduino, "
                     "pero todavía me equivoco. Si fallo, enséñame.")
        self._escribir_kiki(texto, f"Nivel {n['numero']} · {n['titulo']} · rango {n['rango']}")
        self.cara.poner("feliz", 1800)

    def _escribir(self, quien, texto, meta=None, estilo_meta=None, enlace=None):
        t = self.txt_chat
        t.configure(state="normal")
        if quien == "kiki":
            t.insert("end", "KIKI\n", "quien_kiki")
            t.insert("end", texto + "\n", "msg_kiki")
            if meta or enlace:
                etiquetas = ("meta", estilo_meta) if estilo_meta else ("meta",)
                t.insert("end", meta or "", etiquetas)
                if enlace:
                    self._enlaces += 1
                    marca = f"enlace{self._enlaces}"
                    t.insert("end", ("     " if meta else "") + enlace[0],
                             ("meta", "enlace", marca))
                    t.tag_bind(marca, "<Button-1>", lambda e, f=enlace[1]: f())
                    t.tag_bind(marca, "<Enter>", lambda e: t.configure(cursor="hand2"))
                    t.tag_bind(marca, "<Leave>", lambda e: t.configure(cursor="arrow"))
                t.insert("end", "\n", "meta")
        else:
            t.insert("end", "TÚ\n", "quien_yo")
            t.insert("end", texto + "\n", "msg_yo")
        t.configure(state="disabled")
        t.see("end")

    def _escribir_kiki(self, texto, meta=None, estilo_meta=None, enlace=None):
        self._escribir("kiki", texto, meta, estilo_meta, enlace)

    def _mostrar_pensando(self, activo):
        t = self.txt_chat
        t.configure(state="normal")
        rangos = t.tag_ranges("pensando")
        if rangos:
            t.delete(rangos[0], rangos[-1])
        if activo:
            t.insert("end", "Kiki está pensando…\n", "pensando")
        t.configure(state="disabled")
        t.see("end")

    def enviar(self, texto=None):
        if texto is None:
            texto = self.entrada.get()
        texto = texto.strip()
        if not texto or self._pensando:
            return
        if self.pagina_actual != "chat":
            self.mostrar("chat")
        self.entrada.delete(0, "end")
        self._ocultar_ensenar()
        self._escribir("yo", texto)
        self._pensando = True
        self.cara.poner("pensando")
        self._mostrar_pensando(True)
        self.win.after(random.randint(450, 950), lambda: self._responder(texto))

    def _responder(self, texto, forzada=None):
        if self._cerrada:
            return
        self._pensando = False
        self._mostrar_pensando(False)
        if forzada:
            intencion, confianza = forzada, 1.0
        else:
            r = self.chat.entender(texto)
            intencion, confianza = r["intencion"], r["confianza"]
        pct = round(confianza * 100)
        nombre = ia_chat.NOMBRE_INTENCION.get(intencion, "")
        if intencion is None or confianza < ia_chat.NO_ENTIENDE:
            idea = (f"mi mejor idea era «{nombre}» ({pct} %)" if intencion
                    else "no reconocí ninguna palabra")
            self._escribir_kiki(ia_chat.no_entendi(), f"No entendí · {idea}", "meta_mal",
                                ("Enséñame qué querías", lambda: self._ensenar(texto)))
            self.cara.poner("confundida", 2600)
            self.cara.glitch()
            return
        respuesta, accion = ia_chat.responder(intencion, texto, self)
        duda = confianza < ia_chat.DUDA and not forzada
        if duda:
            respuesta = f"Creo que me preguntas por «{nombre}», pero no estoy segura. " + respuesta
        if forzada:
            self._escribir_kiki(respuesta, f"Ahora sé que esto es «{nombre}»", "meta_bien")
        else:
            self._escribir_kiki(respuesta, f"Entendí: {nombre} · {pct} % segura",
                                "meta_duda" if duda else None,
                                ("No me entendiste", lambda: self._ensenar(texto)))
        self.cara.poner("normal" if duda else "feliz", 1800)
        self._ejecutar(accion)

    def _ejecutar(self, accion):
        if accion is None:
            return
        if accion == "revisar_archivo":
            self.win.after(250, self._chat_revisar_archivo)
        elif accion == "examen":
            self.win.after(700, self.empezar_examen)
        elif accion[0] == "luz":
            if accion[1] == "PROBAR":
                self.semaforo.probar()
            else:
                self.semaforo.mostrar(accion[1])

    def _ensenar(self, frase):
        self._frase_a_ensenar = frase
        self.lbl_ensenar.configure(text=f"¿Qué querías decir con «{acortar(frase, 60)}»? "
                                        "Elige el tema y Kiki lo aprende:")
        self.marco_ensenar.pack(side="bottom", fill="x", pady=(px(10), 0),
                                before=self.marco_sugerencias)
        self.marco_sugerencias.pack_forget()
        self.cara.poner("pensando")

    def _ocultar_ensenar(self):
        self._frase_a_ensenar = None
        if self.marco_ensenar.winfo_ismapped():
            self.marco_ensenar.pack_forget()
            self.marco_sugerencias.pack(side="bottom", fill="x", pady=(px(8), 0),
                                        before=self.panel_chat)
            self.cara.poner("normal")

    def _aprender_frase(self, intencion):
        frase = self._frase_a_ensenar
        if not frase:
            return
        self._ocultar_ensenar()
        self.chat.aprender(frase, intencion)
        self.cerebro.frases_chat = self.chat.aprendidas
        self.cerebro.guardar()
        self._escribir_kiki(f"¡Gracias! Anoté que «{acortar(frase, 60)}» es "
                            f"«{ia_chat.NOMBRE_INTENCION[intencion]}». La próxima vez lo entenderé mejor.",
                            "Aprendí una frase nueva", "meta_bien")
        self.cara.poner("feliz", 1500)
        self._refrescar_estado()
        self.win.after(700, lambda: self._responder(frase, forzada=intencion))

    def resultado_kikai(self):
        if self.app is not None:
            if not self.app.resultado:
                return None
            return dict(self.app.resultado, amenazas=self.app.amenazas)
        try:
            with open(ULTIMO_RESULTADO, encoding="utf-8") as f:
                datos = json.load(f)
            datos["amenazas"] = [a for a in datos.get("amenazas", []) if os.path.exists(a["ruta"])]
            return datos
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def opinion(self, ruta):
        if not ruta or not os.path.isfile(ruta):
            return None
        return self.cerebro.pensar(IA.pistas_de_archivo(ruta, origen.unidades_extraibles()))

    def arduino_conectado(self):
        return self.semaforo.conectado

    def _chat_revisar_archivo(self):
        if self.ocupada:
            self._escribir_kiki("Estoy ocupada con otra cosa. Espera a que termine y me lo vuelves a pedir.")
            return
        ruta = filedialog.askopenfilename(parent=self.win, title="Elige un archivo para Kiki")
        if not ruta:
            self._escribir_kiki("Bueno, cuando quieras me muestras uno.")
            return
        ruta = os.path.normpath(ruta)
        self.cara.poner("pensando")
        self.win.after(600, lambda: self._chat_opinar(ruta))

    def _chat_opinar(self, ruta):
        f = self._analizar(ruta, deteccion._Contexto())
        pens = f["pensamiento"]
        self.semaforo.mostrar(LUZ_DE[pens["veredicto"]])
        self.cerebro.anotar(f["acierto"])
        partes = [f"Revisé «{f['nombre']}». Creo que es {minuscula(TEXTO_VEREDICTO[pens['veredicto']])}"
                  f" ({round(pens['p'] * 100)} % de peligro)."]
        if pens["veredicto"] == "DUDA":
            partes[0] = (f"Revisé «{f['nombre']}» y no estoy segura: le doy "
                         f"{round(pens['p'] * 100)} % de peligro.")
        if pens["sospecha"]:
            partes.append("Me hizo sospechar: " + "; ".join(minuscula(s) for s, _ in pens["sospecha"][:2]) + ".")
        if pens["nuevas"]:
            partes.append("Vi pistas que todavía no sé interpretar: "
                          + "; ".join(minuscula(s) for s in pens["nuevas"][:2]) + ".")
        partes.append(f"KikaiGuard dice: {self._texto_maestro(f)}.")
        if f["acierto"]:
            partes.append("¡Coincidimos!")
            self.cerebro.guardar()
            self._escribir_kiki(" ".join(partes), "Acerté", "meta_bien")
            self.cara.poner("feliz", 2000)
        else:
            self.cerebro.aprender([(f["nombre"], f["x"], f["verdad"])], "chat")
            despues = self.cerebro.pensar(f["x"])
            ok = despues["dice_peligroso"] == f["verdad"]
            partes.append(f"Me equivoqué. Ya estudié este error: ahora le daría "
                          f"{round(despues['p'] * 100)} % de peligro"
                          + ("." if ok else ", así que todavía me confundo con este."))
            self._escribir_kiki(" ".join(partes), "Fallé y aprendí una lección", "meta_mal")
            self.cara.poner("confundida", 2600)
            self.cara.glitch()
        self._refrescar_estado()

    def _texto_maestro(self, f):
        if f.get("tuyo"):
            return "peligroso (tú se lo enseñaste)" if f["verdad"] else "seguro (tú se lo enseñaste)"
        if f["riesgo"] is None:
            return "seguro, no encontró señales sospechosas"
        return f"riesgo {NOMBRE_RIESGO[f['riesgo']].lower()} ({f['puntaje']} puntos)"

    def _analizar(self, ruta, ctx, carpeta=None):
        x = IA.pistas_de_archivo(ruta, ctx.extraibles, carpeta)
        pens = self.cerebro.pensar(x)
        try:
            r = deteccion.analizar_archivo(ruta, ctx)
        except Exception:
            r = None
        riesgo = r["riesgo"] if r else None
        razones = sorted((r or {}).get("razones") or [], key=lambda z: -z["puntos"])
        verdad = riesgo is not None
        return {"ruta": ruta, "nombre": os.path.basename(ruta), "x": x, "pensamiento": pens,
                "riesgo": riesgo, "puntaje": (r or {}).get("puntaje", 0),
                "razones": [z["texto"] for z in razones if z["puntos"] > 0][:3],
                "verdad": verdad, "acierto": pens["dice_peligroso"] == verdad, "tuyo": False}

    def revisar_ejemplos(self):
        if self.ocupada:
            return
        self._iniciar_revision([pruebas.crear_archivos_prueba()], "Archivos de ejemplo")

    def revisar_archivo(self):
        if self.ocupada:
            return
        rutas = filedialog.askopenfilenames(parent=self.win, title="Elige archivos para Kiki")
        if rutas:
            self._iniciar_revision([os.path.normpath(r) for r in rutas], "Archivos elegidos")

    def revisar_carpeta(self):
        if self.ocupada:
            return
        ruta = filedialog.askdirectory(parent=self.win, title="Elige una carpeta para Kiki")
        if ruta:
            self._iniciar_revision([os.path.normpath(ruta)], os.path.basename(ruta) or ruta)

    def _iniciar_revision(self, rutas, descripcion):
        self.ocupada = "revision"
        self.cancelar.clear()
        self.mostrar("revisar")
        self.tree.delete(*self.tree.get_children())
        self.filas.clear()
        self._aciertos_ronda = 0
        self._detalle_vacio("Kiki está revisando…")
        self.lbl_info_rev.configure(text="")
        self.lbl_marcador.configure(text="Buscando archivos…", fg=COL["suave"])
        self.btn_rev_detener.configurar(texto="Detener", habilitado=True)
        self.btn_rev_detener.pack(side="left", padx=(px(10), 0))
        self._habilitar_botones()
        self.cara.poner("pensando")
        threading.Thread(target=self._trabajo_revision, args=(list(rutas),), daemon=True).start()

    def _trabajo_revision(self, rutas):
        try:
            archivos = deteccion.listar_archivos(rutas, self.cancelar)
            recortado = len(archivos) > MAX_REVISAR
            archivos = archivos[:MAX_REVISAR]
            ctx = deteccion._Contexto()
            total = len(archivos)
            paso_a_paso = total <= C.ARDUINO_PASO_A_PASO_MAX
            for i, ruta in enumerate(archivos, 1):
                if self.cancelar.is_set():
                    break
                f = self._analizar(ruta, ctx)
                color = LUZ_DE[f["pensamiento"]["veredicto"]]
                if paso_a_paso:
                    self.semaforo.mostrar(color)
                else:
                    self.semaforo.mostrar_en_vivo(color, 0 if color == arduino.VERDE else 1.0)
                self.cola.put(("fila", f, i, total, paso_a_paso))
                if paso_a_paso:
                    self.cancelar.wait(PAUSA_POR_ARCHIVO)
            self.cola.put(("fin_revision", recortado, total))
        except Exception as e:
            self.cola.put(("error", str(e)))

    def detener(self):
        if self.ocupada == "revision":
            self.cancelar.set()
            self.btn_rev_detener.configurar(texto="Deteniendo…", habilitado=False)

    def _valores(self, f):
        p = f["pensamiento"]
        if f.get("tuyo"):
            maestro = "Peligroso (tú)" if f["verdad"] else "Seguro (tú)"
        else:
            maestro = NOMBRE_RIESGO[f["riesgo"]]
        return (f["nombre"], f"{etiqueta(p)} · {round(p['p'] * 100)} %", maestro,
                "✓ Sí" if f["acierto"] else "✗ No")

    def _agregar_fila(self, f, i, total, paso_a_paso):
        iid = self.tree.insert("", "end", values=self._valores(f),
                               tags=() if f["acierto"] else ("fallo",))
        self.filas[iid] = f
        self._aciertos_ronda += f["acierto"]
        n = len(self.filas)
        self.lbl_marcador.configure(text=f"Kiki va acertando {self._aciertos_ronda} de {n}"
                                         + (f"  ·  {i} de {total}" if total > n else ""),
                                    fg=COL["texto"])
        if paso_a_paso:
            self.tree.see(iid)
            self.tree.selection_set(iid)
            if f["acierto"]:
                self.cara.poner("feliz")
            else:
                self.cara.poner("confundida")
                self.cara.glitch()

    def _fin_revision(self, recortado, total):
        self.ocupada = None
        self.btn_rev_detener.pack_forget()
        self._habilitar_botones()
        n = len(self.filas)
        if not n:
            self.lbl_marcador.configure(text="No había archivos para revisar", fg=COL["suave"])
            self._detalle_vacio()
            self.cara.poner("normal")
            return
        aciertos = self._aciertos_ronda
        self.cerebro.anotar(True, aciertos)
        self.cerebro.anotar(False, n - aciertos)
        self.cerebro.guardar()
        pct = round(aciertos * 100 / n)
        color = COL["acento"] if pct >= 80 else (COL["medio"] if pct >= 55 else COL["alto"])
        self.lbl_marcador.configure(text=f"Kiki acertó {aciertos} de {n} ({pct} %)", fg=color)
        errores = [iid for iid, f in self.filas.items() if not f["acierto"]]
        if errores:
            self.tree.selection_set(errores[0])
            self.tree.see(errores[0])
            self.lbl_info_rev.configure(
                text=f"Kiki se equivocó en {plural(len(errores), 'archivo', 'archivos')} (en rojo). "
                     "Haz clic en uno para ver por qué y enséñale con los botones de abajo.",
                fg=COL["medio"])
            self.cara.poner("triste" if pct < 55 else "normal")
        else:
            self.lbl_info_rev.configure(text="¡Kiki acertó todos los archivos de esta lista!",
                                        fg=COL["acento"])
            self.cara.poner("feliz", 2500)
        if recortado:
            self.notif.mostrar(f"Había muchos archivos: Kiki solo revisó los primeros {MAX_REVISAR}.",
                               "aviso", 5)
        self._escribir_kiki(f"Terminé de revisar {plural(n, 'archivo', 'archivos')}: acerté {aciertos} "
                            f"({pct} %).", "Resumen de «Revisar archivos»")
        self._refrescar_estado()

    def _al_seleccionar(self):
        sel = self.tree.selection()
        if not sel or sel[0] not in self.filas:
            return
        f = self.filas[self.tree.focus() if self.tree.focus() in sel else sel[0]]
        self._detalle(f)
        if not self.ocupada:
            self.semaforo.mostrar(LUZ_DE[f["pensamiento"]["veredicto"]])

    def _detalle_vacio(self, texto=None):
        t = self.txt_det
        t.configure(state="normal")
        t.delete("1.0", "end")
        t.insert("end", texto or "Elige qué revisar con los botones de arriba.\nAl hacer clic en un "
                                 "archivo verás lo que pensó Kiki.", "vacio")
        t.configure(state="disabled")

    def _detalle(self, f):
        t = self.txt_det
        p = f["pensamiento"]
        t.configure(state="normal")
        t.delete("1.0", "end")
        t.insert("end", f["nombre"] + "\n", "titulo")
        t.insert("end", acortar(f["ruta"], 64) + "\n", "ruta")
        t.insert("end", "LO QUE PENSÓ KIKI\n", "seccion")
        t.insert("end", TEXTO_VEREDICTO[p["veredicto"]], ("fuerte", "v_" + p["veredicto"]))
        if p["veredicto"] == "DUDA":
            t.insert("end", " (creo que es peligroso)" if p["dice_peligroso"] else " (creo que es seguro)",
                     "suave")
        t.insert("end", f"   {round(p['p'] * 100)} % de peligro\n", "suave")
        if p["sospecha"]:
            t.insert("end", "Me hizo sospechar\n", "sub")
            for texto, aporte in p["sospecha"]:
                t.insert("end", f"+{aporte:.1f}", ("razon", "pos"))
                t.insert("end", f"\t{texto}\n", "razon")
        if p["calma"]:
            t.insert("end", "Me pareció seguro porque\n", "sub")
            for texto, aporte in p["calma"]:
                t.insert("end", f"{aporte:.1f}".replace("-", "−"), ("razon", "neg"))
                t.insert("end", f"\t{texto}\n", "razon")
        if p["nuevas"]:
            t.insert("end", "Pistas que todavía no sé interpretar\n", "sub")
            for texto in p["nuevas"]:
                t.insert("end", "?", ("razon", "nueva"))
                t.insert("end", f"\t{texto}\n", "razon")
        t.insert("end", "LO QUE DIJO KIKAIGUARD\n", "seccion")
        if f.get("tuyo"):
            t.insert("end", ("Peligroso" if f["verdad"] else "Seguro") + "\n", "fuerte")
            t.insert("end", "Tú le enseñaste a Kiki la respuesta correcta.\n", "suave")
        elif f["riesgo"] is None:
            t.insert("end", "Seguro\n", ("fuerte", "v_SEGURO"))
            t.insert("end", "No encontró señales sospechosas.\n", "suave")
        else:
            t.insert("end", f"Riesgo {NOMBRE_RIESGO[f['riesgo']].lower()}",
                     ("fuerte", "v_PELIGROSO" if f["riesgo"] == "ALTO" else "v_DUDA"))
            t.insert("end", f"   {f['puntaje']} puntos\n", "suave")
            for texto in f["razones"]:
                t.insert("end", "•", ("razon", "suave"))
                t.insert("end", f"\t{texto}\n", "razon")
        t.insert("end", "RESULTADO\n", "seccion")
        if f["acierto"]:
            t.insert("end", "✓ Kiki acertó\n", "bien")
        else:
            t.insert("end", "✗ Kiki se equivocó\n", "mal")
            if f["verdad"]:
                t.insert("end", "Dijo que era seguro, pero era peligroso. Eso se llama falso "
                                "negativo: es el error más grave, porque deja pasar una amenaza.\n",
                         "suave")
            else:
                t.insert("end", "Dijo que era peligroso, pero era seguro. Eso se llama falso "
                                "positivo: una falsa alarma.\n", "suave")
            t.insert("end", "\nUsa «Enseñarle…» o «Aprender de todos sus errores» para que "
                            "mejore.\n", "suave")
        t.configure(state="disabled")

    def ensenar(self, peligroso):
        if self.ocupada:
            return
        sel = [iid for iid in self.tree.selection() if iid in self.filas]
        if not sel:
            self.notif.mostrar("Primero elige uno o más archivos de la lista.", "aviso")
            return
        ejemplos = []
        for iid in sel:
            f = self.filas[iid]
            f["verdad"], f["tuyo"] = peligroso, True
            ejemplos.append((f["nombre"], f["x"], peligroso))
        self._aprender_y_actualizar(ejemplos, "revision")

    def aprender_errores(self):
        if self.ocupada:
            return
        errores = [f for f in self.filas.values() if not f["acierto"]]
        if not self.filas:
            self.notif.mostrar("Primero pon a Kiki a revisar algunos archivos.", "aviso")
            return
        if not errores:
            self.notif.mostrar("Kiki no tiene errores en esta lista.")
            return
        self._aprender_y_actualizar([(f["nombre"], f["x"], f["verdad"]) for f in errores],
                                    "revision")

    def _aprender_y_actualizar(self, ejemplos, fuente):
        antes = sum(f["acierto"] for f in self.filas.values())
        bien_antes = {iid: f["acierto"] for iid, f in self.filas.items()}
        nivel_antes = self.cerebro.nivel()["numero"]
        self.cara.poner("pensando")
        self.win.update_idletasks()
        n = self.cerebro.aprender(ejemplos, fuente)
        for iid, f in self.filas.items():
            f["pensamiento"] = self.cerebro.pensar(f["x"])
            f["acierto"] = f["pensamiento"]["dice_peligroso"] == f["verdad"]
            self.tree.item(iid, values=self._valores(f), tags=() if f["acierto"] else ("fallo",))
        despues = sum(f["acierto"] for f in self.filas.values())
        total = len(self.filas)
        pct = round(despues * 100 / total)
        color = COL["acento"] if pct >= 80 else (COL["medio"] if pct >= 55 else COL["alto"])
        self.lbl_marcador.configure(text=f"Ahora acierta {despues} de {total} ({pct} %)", fg=color)
        arreglados = sum(1 for iid, f in self.filas.items() if f["acierto"] and not bien_antes[iid])
        danados = sum(1 for iid, f in self.filas.items() if not f["acierto"] and bien_antes[iid])
        mensaje = (f"Kiki estudió {plural(n, 'ejemplo', 'ejemplos')}. Antes acertaba {antes} de "
                   f"{total}; ahora acierta {despues}.")
        if danados:
            mensaje += (f" Corrigió {arreglados}, pero se le dañaron {danados} que tenía bien: al "
                        "aprender algo nuevo, a veces olvida otra cosa.")
        elif despues == antes:
            mensaje += " Todavía necesita más práctica: inténtalo otra vez."
        self.lbl_info_rev.configure(text=mensaje,
                                    fg=COL["acento"] if despues > antes and not danados else COL["medio"])
        self.cara.poner("feliz" if despues > antes else "confundida", 2200)
        if danados:
            self.cara.glitch()
        self._avisar_nivel(nivel_antes)
        self._al_seleccionar()
        self._refrescar_estado()

    def _avisar_nivel(self, antes):
        n = self.cerebro.nivel()
        if n["numero"] > antes:
            self.notif.mostrar(f"¡Kiki subió al nivel {n['numero']} ({n['titulo']})!", "ok", 5)
            self._escribir_kiki(f"¡Subí al nivel {n['numero']}! Ahora soy {n['titulo']}, rango "
                                f"{n['rango']}.", "Subí de nivel", "meta_bien")

    def _estado_examen_inicial(self):
        self.lbl_ex_estado.configure(text="¿Lista para el examen?")
        anterior = self.cerebro.examenes[-1] if self.cerebro.examenes else None
        if anterior:
            self.lbl_ex_detalle.configure(text=f"La última vez Kiki sacó {anterior['nota']} de "
                                               f"{anterior['total']}. Mira el semáforo mientras responde.")
        else:
            self.lbl_ex_detalle.configure(text="Kiki va a responder pregunta por pregunta si cada "
                                               "archivo es peligroso o seguro. Mira el semáforo "
                                               "mientras responde.")
        self.btn_estudiar.configurar(habilitado=False)
        self._dibujar_nota(None, len(IA.EXAMEN))

    def _dibujar_nota(self, nota, total, color=None):
        cv = self.lienzo_nota
        cv.delete("all")
        t = int(cv.cget("width"))
        g = px(10)
        m = g / 2 + px(3)
        cv.create_oval(m, m, t - m, t - m, outline=COL["borde"], width=g)
        if nota is not None and total:
            fr = nota / total
            color = color or (COL["acento"] if fr >= 0.8 else (COL["medio"] if fr >= 0.5 else COL["alto"]))
            if fr > 0:
                cv.create_arc(m, m, t - m, t - m, start=90, extent=-359.9 * fr, style="arc",
                              outline=color, width=g)
            cv.create_text(t / 2, t / 2 - px(6), text=f"{nota}/{total}", fill=COL["texto"],
                           font=F(20, "bold"))
            cv.create_text(t / 2, t / 2 + px(22), text="aciertos", fill=COL["suave"], font=F(9))
        else:
            cv.create_text(t / 2, t / 2, text="—", fill=COL["tenue"], font=F(24, "bold"))

    def empezar_examen(self):
        if self.ocupada:
            if self.ocupada == "revision":
                self.notif.mostrar("Kiki está revisando archivos. Espera a que termine.", "aviso")
            return
        self.ocupada = "examen"
        self._habilitar_botones()
        self.mostrar("examen")
        try:
            preguntas = IA.crear_examen()
        except OSError as e:
            self.ocupada = None
            self._habilitar_botones()
            K.avisar(self.win, "No pude preparar el examen", f"No se pudieron crear los archivos:\n{e}",
                     peligro=True)
            return
        self.tree_ex.delete(*self.tree_ex.get_children())
        self.respuestas_examen.clear()
        self.examen = {"preguntas": preguntas, "i": 0, "nota": 0, "errores": [],
                       "anterior": self.cerebro.examenes[-1] if self.cerebro.examenes else None}
        self.lbl_ex_estado.configure(text="Kiki está presentando el examen…")
        self.lbl_ex_detalle.configure(text="")
        self.lbl_leccion.configure(text="Selecciona una pregunta para ver la lección.")
        self.barra_ex.poner(0)
        self.barra_ex.grid(row=2, column=1, sticky="ew", pady=(0, px(14)))
        self._dibujar_nota(0, len(preguntas))
        self.cara.poner("pensando")
        self.win.after(600, self._paso_examen)

    def _paso_examen(self):
        if self._cerrada or not self.examen:
            return
        ex = self.examen
        if ex["i"] >= len(ex["preguntas"]):
            self._fin_examen()
            return
        q = ex["preguntas"][ex["i"]]
        self.lbl_ex_detalle.configure(text=f"Pregunta {ex['i'] + 1} de {len(ex['preguntas'])}:  "
                                           f"{q['nombre']}", fg=COL["suave"])
        self.cara.poner("pensando")
        self.win.after(500, self._responder_pregunta)

    def _responder_pregunta(self):
        if self._cerrada or not self.examen:
            return
        ex = self.examen
        q = ex["preguntas"][ex["i"]]
        x = IA.pistas_de_archivo(q["ruta"], (), q["carpeta"])
        pens = self.cerebro.pensar(x)
        acierto = pens["dice_peligroso"] == q["peligroso"]
        ex["nota"] += acierto
        if not acierto:
            ex["errores"].append((q["nombre"], x, q["peligroso"]))
        self.semaforo.mostrar(LUZ_DE[pens["veredicto"]])
        iid = self.tree_ex.insert("", "end", values=(
            ex["i"] + 1, q["nombre"], "Peligroso" if q["peligroso"] else "Seguro",
            f"{etiqueta(pens)} · {round(pens['p'] * 100)} %",
            "✓" if acierto else "✗"), tags=() if acierto else ("fallo",))
        self.respuestas_examen[iid] = (q, pens, acierto)
        self.tree_ex.see(iid)
        color = COLOR_VEREDICTO[pens["veredicto"]]
        self.lbl_ex_detalle.configure(
            text=f"Pregunta {ex['i'] + 1} de {len(ex['preguntas'])}:  {q['nombre']}  →  "
                 f"{TEXTO_VEREDICTO[pens['veredicto']]}  {'✓' if acierto else '✗'}", fg=color)
        if acierto:
            self.cara.poner("feliz")
        else:
            self.cara.poner("confundida")
            self.cara.glitch()
        ex["i"] += 1
        self.barra_ex.poner(ex["i"] / len(ex["preguntas"]))
        self._dibujar_nota(ex["nota"], len(ex["preguntas"]), COL["acento"])
        self.win.after(PAUSA_EXAMEN, self._paso_examen)

    def _fin_examen(self):
        ex = self.examen
        total, nota = len(ex["preguntas"]), ex["nota"]
        self.ocupada = None
        self.barra_ex.grid_forget()
        self.cerebro.anotar(True, nota)
        self.cerebro.anotar(False, total - nota)
        self.cerebro.registrar_examen(nota, total)
        fr = nota / total
        self._dibujar_nota(nota, total)
        self.semaforo.mostrar(arduino.VERDE if fr >= 0.8 else (arduino.AMARILLO if fr >= 0.5 else arduino.ROJO))
        self.lbl_ex_estado.configure(text=f"Kiki sacó {nota} de {total}")
        partes = []
        anterior = ex["anterior"]
        if anterior:
            if nota > anterior["nota"]:
                partes.append(f"Mejoró: la vez pasada sacó {anterior['nota']}.")
            elif nota < anterior["nota"]:
                partes.append(f"Empeoró: la vez pasada sacó {anterior['nota']}. Al aprender cosas "
                              "nuevas, a veces se le olvidan otras.")
            else:
                partes.append(f"Igual que la vez pasada ({anterior['nota']}).")
        if ex["errores"]:
            nombres = ", ".join(n for n, _, _ in ex["errores"][:4])
            if len(ex["errores"]) > 4:
                nombres += "…"
            partes.append(f"Se equivocó en: {nombres}. Haz clic en una pregunta para ver por qué, o "
                          "pulsa «Estudiar mis errores».")
        elif self.cerebro.lecciones:
            partes.append("¡Perfecto! Pero ojo: ya había estudiado estas mismas preguntas, así que "
                          "pudo aprendérselas de memoria. Pruébala con archivos nuevos en «Revisar "
                          "archivos».")
        else:
            partes.append("¡Perfecto!")
        self.lbl_ex_detalle.configure(text=" ".join(partes), fg=COL["suave"])
        self.btn_examen.configurar(texto="Repetir examen")
        self._habilitar_botones()
        self.btn_estudiar.configurar(texto="Estudiar mis errores", habilitado=bool(ex["errores"]))
        if fr >= 0.8:
            self.cara.poner("feliz", 3000)
        elif fr >= 0.5:
            self.cara.poner("normal")
        else:
            self.cara.poner("triste")
        self._escribir_kiki(f"Presenté el examen y saqué {nota} de {total}."
                            + (" Me equivoqué en algunas, pero puedo estudiarlas." if ex["errores"] else ""),
                            "Resultado del examen", "meta_bien" if fr >= 0.8 else "meta_duda")
        errores = [iid for iid, (_, _, ok) in self.respuestas_examen.items() if not ok]
        if errores:
            self.tree_ex.selection_set(errores[0])
        self._dibujar_progreso()
        self._refrescar_estado()

    def estudiar_errores(self):
        if self.ocupada or not self.examen or not self.examen["errores"]:
            return
        nivel_antes = self.cerebro.nivel()["numero"]
        self.cara.poner("pensando")
        self.win.update_idletasks()
        n = self.cerebro.aprender(self.examen["errores"], "examen")
        self.examen["errores"] = []
        self.btn_estudiar.configurar(texto="Errores estudiados", habilitado=False)
        self.lbl_ex_estado.configure(text="Kiki estudió sus errores")
        self.lbl_ex_detalle.configure(text=f"Repasó {plural(n, 'pregunta', 'preguntas')} que tuvo mal. "
                                           "¿Repetimos el examen para ver si aprendió?", fg=COL["suave"])
        self.cara.poner("feliz", 2000)
        self._avisar_nivel(nivel_antes)
        self._refrescar_estado()

    def _ver_leccion(self):
        sel = self.tree_ex.selection()
        if not sel or sel[0] not in self.respuestas_examen:
            return
        q, pens, acierto = self.respuestas_examen[sel[0]]
        texto = f"Lección: {q['leccion']}"
        if not acierto:
            if pens["dice_peligroso"] and pens["sospecha"]:
                texto += f"  Kiki se confundió porque: {minuscula(pens['sospecha'][0][0])}."
            elif not pens["dice_peligroso"] and pens["calma"]:
                texto += f"  Kiki se confió porque: {minuscula(pens['calma'][0][0])}."
            if pens["nuevas"]:
                texto += f"  Pista que no conocía: {minuscula(pens['nuevas'][0])}."
        self.lbl_leccion.configure(text=texto, fg=COL["texto"] if acierto else COL["medio"])

    def _dibujar_progreso(self):
        cv = self.lienzo_progreso
        cv.delete("all")
        w, h = cv.winfo_width(), cv.winfo_height()
        if w < 40 or h < 60:
            return
        todos = self.cerebro.examenes
        ex = todos[-8:]
        if not ex:
            cv.create_text(w / 2, h / 2, text="Todavía no ha presentado\nel examen.",
                           fill=COL["tenue"], font=F(10), justify="center")
            self.lbl_progreso.configure(text="")
            return
        base, arriba = h - px(26), px(22)
        for fr in (0.5, 1.0):
            y = base - (base - arriba) * fr
            cv.create_line(0, y, w, y, fill=COL["borde"], dash=(2, 4))
        cv.create_line(0, base, w, base, fill=COL["borde"])
        paso = w / len(ex)
        ancho = min(px(40), paso * 0.62)
        primero = len(todos) - len(ex) + 1
        for i, e in enumerate(ex):
            fr = e["nota"] / e["total"] if e["total"] else 0
            x = paso * i + paso / 2
            y = base - (base - arriba) * fr
            color = COL["acento"] if fr >= 0.8 else (COL["medio"] if fr >= 0.5 else COL["alto"])
            if base - y > 1:
                cv.create_rectangle(x - ancho / 2, y, x + ancho / 2, base, fill=color, outline="")
            cv.create_text(x, y - px(10), text=str(e["nota"]), fill=COL["texto"], font=F(10, "bold"))
            cv.create_text(x, base + px(13), text=f"#{primero + i}", fill=COL["tenue"], font=F(8))
        mejor = max(todos, key=lambda e: e["nota"] / e["total"] if e["total"] else 0)
        self.lbl_progreso.configure(
            text=f"{plural(len(todos), 'intento', 'intentos')} · mejor nota: {mejor['nota']} de "
                 f"{mejor['total']} · {plural(self.cerebro.lecciones, 'lección aprendida', 'lecciones aprendidas')}")

    def _dibujar_pesos(self):
        cv = self.lienzo_pesos
        cv.delete("all")
        w, h = cv.winfo_width(), cv.winfo_height()
        if w < 200 or h < 100:
            return
        pesos = self.cerebro.pesos_ordenados()
        cv.create_text(0, px(8), text="PISTA", anchor="w", fill=COL["tenue"], font=F(8, "bold"))
        cv.create_text(w, px(8), text="PESO", anchor="e", fill=COL["tenue"], font=F(8, "bold"))
        arriba = px(24)
        alto_fila = max(px(16), min(px(26), (h - arriba) / len(pesos)))
        col_texto = min(int(w * 0.64), px(360))
        zona_izq, zona_der = col_texto + px(10), w - px(40)
        cero = (zona_izq + zona_der) / 2
        maximo = max(1.0, max(abs(p) for p, _, _ in pesos))
        mitad = (zona_der - zona_izq) / 2
        cv.create_line(cero, arriba - px(4), cero, arriba + alto_fila * len(pesos), fill=COL["borde"])
        fuente = F(9) if alto_fila >= px(20) else F(8)
        for i, (peso, _, texto) in enumerate(pesos):
            y = arriba + alto_fila * i + alto_fila / 2
            sin_aprender = abs(peso) < 0.15
            cv.create_text(0, y, text=recortar_a(texto, fuente, col_texto), anchor="w", font=fuente,
                           fill=COL["tenue"] if sin_aprender else COL["suave"])
            largo = mitad * abs(peso) / maximo
            color = COL["alto"] if peso > 0 else COL["acento"]
            g = max(px(6), alto_fila * 0.42)
            if sin_aprender:
                cv.create_text(cero + px(6), y, text="sin aprender", anchor="w", fill=COL["tenue"],
                               font=F(8))
            elif peso > 0:
                cv.create_rectangle(cero, y - g / 2, cero + max(largo, px(3)), y + g / 2,
                                    fill=color, outline="")
            else:
                cv.create_rectangle(cero - max(largo, px(3)), y - g / 2, cero, y + g / 2,
                                    fill=color, outline="")
            cv.create_text(w, y, text=f"{peso:+.1f}".replace("-", "−"), anchor="e", font=F(8, "bold"),
                           fill=COL["tenue"] if sin_aprender else color)

    def _refrescar_cerebro(self):
        c = self.cerebro
        n = c.nivel()
        mejor = max(c.examenes, key=lambda e: e["nota"] / e["total"] if e["total"] else 0) if c.examenes else None
        valores = {
            "nivel": f"{n['numero']} · {n['titulo']} (rango {n['rango']})",
            "inicial": str(c.ejemplos_iniciales),
            "lecciones": str(c.lecciones),
            "frases": str(len(self.chat.aprendidas)),
            "revisados": str(c.revisados),
            "aciertos": f"{c.aciertos} / {c.fallos}",
            "examenes": (f"{len(c.examenes)} (mejor: {mejor['nota']}/{mejor['total']})" if mejor else "0"),
            "creada": c.creada or "—",
        }
        for clave, v in valores.items():
            self.etq_datos[clave].configure(text=v)
        self._dibujar_pesos()

    def _refrescar_estado(self):
        c = self.cerebro
        n = c.nivel()
        self.lbl_rango.configure(text=f"Rango {n['rango']}  ·  Nivel {n['numero']} · {n['titulo']}")
        self.barra_xp.poner(n["avance"])
        self.lbl_xp.configure(text=f"Faltan {plural(n['faltan'], 'lección', 'lecciones')} para el "
                                   f"nivel {n['numero'] + 1}")
        if c.precision is None:
            self.lbl_precision.configure(text="—", fg=COL["texto"])
            self.lbl_conteo.configure(text="Todavía no ha respondido\nsobre archivos")
        else:
            pct = round(c.precision * 100)
            color = COL["acento"] if pct >= 80 else (COL["medio"] if pct >= 55 else COL["alto"])
            self.lbl_precision.configure(text=f"{pct} %", fg=color)
            self.lbl_conteo.configure(text=f"{plural(c.aciertos, 'acierto', 'aciertos')} · "
                                           f"{plural(c.fallos, 'fallo', 'fallos')}")
        if self.pagina_actual == "cerebro":
            self._refrescar_cerebro()

    def _habilitar_botones(self):
        libre = not self.ocupada
        for b in (self.btn_ejemplos, self.btn_rev_archivo, self.btn_rev_carpeta, self.btn_ens_peligro,
                  self.btn_ens_seguro, self.btn_aprender, self.btn_examen):
            b.configurar(habilitado=libre)
        if not libre:
            self.btn_estudiar.configurar(habilitado=False)

    def reiniciar_kiki(self):
        if self.ocupada:
            return
        if not K.confirmar(self.win, "¿Reiniciar a Kiki?",
                           "Kiki olvidará todo lo que ha aprendido (lecciones, frases, aciertos y "
                           "exámenes) y volverá a ser como nueva, con sus ejemplos iniciales.",
                           si="Reiniciar", peligro=True):
            return
        self.cerebro.reiniciar()
        self.chat = ia_chat.Chat([])
        self.tree.delete(*self.tree.get_children())
        self.filas.clear()
        self.tree_ex.delete(*self.tree_ex.get_children())
        self.respuestas_examen.clear()
        self.examen = None
        self.lbl_marcador.configure(text="")
        self._detalle_vacio()
        self.btn_examen.configurar(texto="Empezar examen")
        self._estado_examen_inicial()
        self._dibujar_progreso()
        self._refrescar_estado()
        self._refrescar_cerebro()
        self.cara.poner("normal")
        self.cara.glitch()
        self._escribir_kiki("Me reiniciaron. Soy nueva otra vez: nivel 1, aprendiz.", "Memoria borrada",
                            "meta_mal")
        self.notif.mostrar("Kiki volvió a empezar desde cero.", "aviso")

    def conectar_arduino(self):
        if self.app is not None:
            self.app.conectar_arduino()
            return
        s = self.semaforo
        if not arduino.hay_pyserial():
            K.avisar(self.win, "Falta instalar pyserial",
                     "Para hablar con el Arduino hace falta la librería pyserial. Instálala una sola "
                     "vez: abre el Símbolo del sistema (cmd) y escribe:\n\n    pip install pyserial\n\n"
                     "Después vuelve a abrir Kiki. Mientras tanto, las luces se ven en la pantalla.")
            return
        if s.estado in ("conectado", "conectando"):
            s.desconectar()
            self.notif.mostrar("Arduino desconectado.", "aviso")
            return
        puertos = arduino.puertos_disponibles()
        if not puertos:
            K.avisar(self.win, "No encontré el Arduino",
                     "Conéctalo con el cable USB y espera unos segundos. Si ya está conectado, revisa "
                     "en el IDE de Arduino (Herramientas → Puerto) que aparezca y cierra el Monitor "
                     "Serie.")
            return
        if len(puertos) == 1:
            elegido = puertos[0][0]
        else:
            elegido = K.elegir(self.win, "Elige el puerto del Arduino",
                               "Hay varios puertos. El del Arduino es el mismo que aparece en el IDE "
                               "de Arduino, en Herramientas → Puerto.",
                               [(f"{p}  ·  {d}" + ("  (Arduino)" if es else ""), p)
                                for p, d, es in puertos[:6]])
            if not elegido:
                return
        s.conectar(elegido)
        self.notif.mostrar(f"Conectando al Arduino en {elegido}…")

    def probar_luces(self):
        self.semaforo.probar()
        if not self.semaforo.conectado:
            self.notif.mostrar("Probando las luces en pantalla (el Arduino no está conectado).", "aviso")

    def _sincronizar_semaforo(self):
        s = self.semaforo
        if s.version == self._version_semaforo:
            return
        self._version_semaforo = s.version
        color = s.color
        self.luces.poner(color)
        self.lbl_luz.configure(text=arduino.NOMBRE_COLOR.get(color, ""),
                               fg=K.COLORES_LED[color][0] if color in K.COLORES_LED else COL["tenue"])
        tinta = {"conectado": COL["acento"], "conectando": COL["medio"], "error": COL["alto"],
                 "sin_pyserial": COL["medio"]}.get(s.estado, COL["tenue"])
        self.lbl_arduino.configure(text=s.mensaje, fg=tinta)
        conectado = s.estado in ("conectado", "conectando")
        self.lnk_conectar.configure(text="Desconectar" if conectado else "Conectar")

    def _procesar_cola(self):
        if self._cerrada:
            return
        try:
            while True:
                msg = self.cola.get_nowait()
                if msg[0] == "fila":
                    self._agregar_fila(*msg[1:])
                elif msg[0] == "fin_revision":
                    self._fin_revision(*msg[1:])
                elif msg[0] == "error":
                    self.ocupada = None
                    self.btn_rev_detener.pack_forget()
                    self._habilitar_botones()
                    K.avisar(self.win, "Ocurrió un error", f"Kiki no pudo terminar:\n{msg[1]}",
                             peligro=True)
        except queue.Empty:
            pass
        self._sincronizar_semaforo()
        try:
            self.win.after(60, self._procesar_cola)
        except tk.TclError:
            pass

    def cerrar(self):
        global _ventana_abierta
        self._cerrada = True
        self.cancelar.set()
        self.cerebro.guardar()
        _ventana_abierta = None
        if self.app is None:
            try:
                self.semaforo.cerrar()
            finally:
                self.win.destroy()
        else:
            self.win.destroy()
            try:
                self.app._actualizar_led()
            except Exception:
                pass


def abrir_desde(app):
    global _ventana_abierta
    if _ventana_abierta is not None:
        try:
            if _ventana_abierta.win.winfo_exists():
                _ventana_abierta.win.deiconify()
                _ventana_abierta.win.lift()
                _ventana_abierta.win.focus_force()
                return _ventana_abierta
        except tk.TclError:
            pass
    top = tk.Toplevel(app.root)
    top.withdraw()
    _ventana_abierta = VentanaKiki(top, app.semaforo, app)
    top.deiconify()
    K.barra_titulo_oscura(top)
    return _ventana_abierta


def main():
    global _ventana_abierta
    K.preparar_dpi()
    root = tk.Tk()
    root.withdraw()
    K.inicializar_tema(root)
    icono = K.icono_ventana(root)
    semaforo = arduino.Semaforo()
    _ventana_abierta = VentanaKiki(root, semaforo)
    _ventana_abierta.icono = icono
    root.deiconify()
    K.barra_titulo_oscura(root)
    root.mainloop()


if __name__ == "__main__":
    main()
