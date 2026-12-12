"""
KikaiGuard 2.0 — punto de entrada.
Ejecuta:  python inicio.py

Orquesta:
1. Escaneo en un hilo separado (la ventana nunca se congela).
2. Detección por puntaje + origen de cada archivo + recomendaciones.
3. Informe HTML/TXT, cuarentena con restauración y lista de archivos seguros.
4. Semáforo con Arduino: verde = seguro, amarillo = amenaza media, rojo = amenaza alta.
"""
import os
import sys
import json
import queue
import threading
import subprocess
import webbrowser
import tkinter as tk
from tkinter import ttk, filedialog

import config as C
import componentes as K
from componentes import COLORES as COL, COLOR_RIESGO, px, F
import deteccion
import informe
import aislamiento
import origen
import pruebas
import arduino

ULTIMO_RESULTADO = os.path.join(C.DATOS_DIR, "ultimo_resultado.json")
NOMBRES_RIESGO = {"ALTO": "Alto", "MEDIO": "Medio", "BAJO": "Bajo"}


def miles(n):
    return f"{n:,}".replace(",", ".")


def acortar(texto, maximo):
    """Acorta por el medio: C:\\Users\\…\\Descargas\\archivo.exe"""
    if len(texto) <= maximo:
        return texto
    mitad = (maximo - 1) // 2
    return texto[:mitad] + "…" + texto[-(maximo - mitad - 1):]


def plural(n, singular, plural_):
    return f"{n} {singular if n == 1 else plural_}"


def abrir_en_sistema(ruta):
    try:
        if C.ES_WINDOWS:
            os.startfile(ruta)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", ruta])
        else:
            subprocess.Popen(["xdg-open", ruta])
    except OSError:
        pass


def mostrar_en_carpeta(ruta):
    if C.ES_WINDOWS and os.path.exists(ruta):
        subprocess.Popen(f'explorer /select,"{os.path.normpath(ruta)}"')
    else:
        abrir_en_sistema(os.path.dirname(ruta))


class AplicacionKikai:
    def __init__(self):
        K.preparar_dpi()
        self.root = tk.Tk()
        self.root.withdraw()
        K.inicializar_tema(self.root)
        self.root.title(f"{C.NOMBRE_APP} {C.VERSION}")
        self.root.configure(bg=COL["fondo"])
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        ancho, alto = min(px(1220), sw - px(40)), min(px(800), sh - px(80))
        self.root.geometry(f"{ancho}x{alto}+{(sw - ancho) // 2}+{max(0, (sh - alto) // 3)}")
        self.root.minsize(min(px(1000), sw), min(px(680), sh))
        self._icono = K.icono_ventana(self.root)
        self.puntos = {k: K.imagen_punto(self.root, c) for k, c in COLOR_RIESGO.items()}

        self.cola = queue.Queue()
        self.cancelar = threading.Event()
        self.escaneando = False
        self.resultado = None
        self.amenazas = []
        self.filtro = "TODAS"
        self.pagina_actual = None
        self._items = {}
        self.notif = K.Notificacion(self.root)
        self.semaforo = arduino.Semaforo()
        self._version_semaforo = -1
        self._racha = (None, 0)

        self._construir()
        self._modo_escaneo(False)
        self._cargar_ultimo_resultado()
        self._refrescar_todo()
        self.mostrar("escanear")
        self.root.after(80, self._procesar_cola)
        self.root.protocol("WM_DELETE_WINDOW", self._salir)
        self.root.deiconify()
        K.barra_titulo_oscura(self.root)

    def _construir(self):
        self.root.grid_columnconfigure(1, weight=1)
        self.root.grid_rowconfigure(0, weight=1)
        self._barra_lateral()
        self.contenedor = tk.Frame(self.root, bg=COL["fondo"])
        self.contenedor.grid(row=0, column=1, sticky="nsew")
        self.contenedor.grid_rowconfigure(0, weight=1)
        self.contenedor.grid_columnconfigure(0, weight=1)
        self.paginas = {}
        self._pagina_escanear()
        self._pagina_resultados()
        self._pagina_cuarentena()
        self._pagina_informes()

    def _barra_lateral(self):
        lat = tk.Frame(self.root, bg=COL["lateral"], width=px(240))
        lat.grid(row=0, column=0, sticky="ns")
        lat.pack_propagate(False)

        logo = tk.Canvas(lat, height=px(96), bg=COL["lateral"], highlightthickness=0, bd=0)
        logo.pack(fill="x")
        K.dibujar_escudo(logo, px(42), px(50), px(38), COL["acento"], "check", COL["lateral"])
        logo.create_text(px(72), px(42), text=C.NOMBRE_APP, anchor="w", fill=COL["texto"],
                         font=F(15, "bold"))
        logo.create_text(px(72), px(64), text="Escáner de amenazas", anchor="w",
                         fill=COL["tenue"], font=F(9))
        tk.Frame(lat, bg=COL["borde"], height=1).pack(fill="x", padx=px(20), pady=(0, px(14)))

        self.nav = {}
        for clave, texto in (("escanear", "Escanear"), ("resultados", "Resultados"),
                             ("cuarentena", "Cuarentena"), ("informes", "Informes")):
            item = K.ItemNavegacion(lat, texto, lambda c=clave: self.mostrar(c))
            item.pack(fill="x", pady=1)
            self.nav[clave] = item
        tk.Frame(lat, bg=COL["borde"], height=1).pack(fill="x", padx=px(20), pady=px(10))
        self.item_kiki = K.ItemNavegacion(lat, "Kiki", self.abrir_kiki)
        self.item_kiki.pack(fill="x", pady=1)
        self.item_kiki.poner_contador("IA", COL["acento"])

        pie = tk.Frame(lat, bg=COL["lateral"])
        pie.pack(side="bottom", fill="x", padx=px(20), pady=px(22))
        tk.Label(pie, text="ESTADO", font=F(8, "bold"), bg=COL["lateral"], fg=COL["tenue"],
                 anchor="w").pack(fill="x")
        fila = tk.Frame(pie, bg=COL["lateral"])
        fila.pack(fill="x", pady=(px(6), px(2)))
        self.punto_estado = tk.Canvas(fila, width=px(10), height=px(10), bg=COL["lateral"],
                                      highlightthickness=0)
        self.punto_estado.pack(side="left", padx=(0, px(8)))
        self.lbl_estado_lateral = tk.Label(fila, text="", font=F(10, "bold"),
                                           bg=COL["lateral"], fg=COL["texto"], anchor="w")
        self.lbl_estado_lateral.pack(side="left")
        self.lbl_ultimo_lateral = tk.Label(pie, text="", font=F(9), bg=COL["lateral"],
                                           fg=COL["tenue"], anchor="w", justify="left")
        self.lbl_ultimo_lateral.pack(fill="x")
        tk.Label(pie, text=f"Versión {C.VERSION}", font=F(8), bg=COL["lateral"],
                 fg=COL["tenue"], anchor="w").pack(fill="x", pady=(px(14), 0))
        tk.Frame(lat, bg=COL["borde"], height=1).pack(side="bottom", fill="x", padx=px(20))

        ard = tk.Frame(lat, bg=COL["lateral"])
        ard.pack(side="bottom", fill="x", padx=px(20), pady=(0, px(18)))
        tk.Label(ard, text="SEMÁFORO ARDUINO", font=F(8, "bold"), bg=COL["lateral"],
                 fg=COL["tenue"], anchor="w").pack(fill="x")
        fila_luces = tk.Frame(ard, bg=COL["lateral"])
        fila_luces.pack(fill="x", pady=(px(8), px(6)))
        self.luces = K.LucesSemaforo(fila_luces, diametro=16)
        self.luces.pack(side="left")
        self.lbl_luz = tk.Label(fila_luces, text="Apagado", font=F(9, "bold"),
                                bg=COL["lateral"], fg=COL["tenue"], anchor="w")
        self.lbl_luz.pack(side="left", padx=(px(10), 0))
        self.lbl_arduino = tk.Label(ard, text="", font=F(9), bg=COL["lateral"], fg=COL["tenue"],
                                    anchor="w", justify="left", wraplength=px(196))
        self.lbl_arduino.pack(fill="x")
        enlaces = tk.Frame(ard, bg=COL["lateral"])
        enlaces.pack(fill="x", pady=(px(6), 0))
        self.lnk_conectar = self._enlace(enlaces, "Conectar", self.conectar_arduino, F(9, "bold"))
        self.lnk_conectar.pack(side="left")
        tk.Label(enlaces, text="·", font=F(9), bg=COL["lateral"],
                 fg=COL["tenue"]).pack(side="left", padx=px(8))
        self._enlace(enlaces, "Probar luces", self.probar_semaforo,
                     F(9, "bold")).pack(side="left")

    def _enlace(self, padre, texto, comando, fuente=None):
        """Texto clicable de color acento (como «Probar con archivos de ejemplo →»)."""
        lbl = tk.Label(padre, text=texto, font=fuente or F(10, "bold"), bg=padre.cget("bg"),
                       fg=COL["acento"], cursor="hand2", anchor="w")
        lbl.bind("<Button-1>", lambda e: comando())
        lbl.bind("<Enter>", lambda e: lbl.configure(fg=COL["acento_hover"]))
        lbl.bind("<Leave>", lambda e: lbl.configure(fg=COL["acento"]))
        return lbl

    def _nueva_pagina(self, nombre):
        p = tk.Frame(self.contenedor, bg=COL["fondo"], padx=px(34), pady=px(26))
        p.grid(row=0, column=0, sticky="nsew")
        self.paginas[nombre] = p
        return p

    def _encabezado(self, pagina, titulo, subtitulo=""):
        enc = tk.Frame(pagina, bg=COL["fondo"])
        enc.pack(fill="x")
        izq = tk.Frame(enc, bg=COL["fondo"])
        izq.pack(side="left", fill="x", expand=True)
        tk.Label(izq, text=titulo, font=F(20, "bold"), bg=COL["fondo"], fg=COL["texto"],
                 anchor="w").pack(fill="x")
        sub = tk.Label(izq, text=subtitulo, font=F(10), bg=COL["fondo"], fg=COL["suave"],
                       anchor="w", justify="left")
        sub.pack(fill="x", pady=(px(2), 0))
        der = tk.Frame(enc, bg=COL["fondo"])
        der.pack(side="right", anchor="s")
        return sub, der

    def mostrar(self, nombre):
        self.pagina_actual = nombre
        self.paginas[nombre].tkraise()
        for clave, item in self.nav.items():
            item.activar(clave == nombre)
        if nombre == "cuarentena":
            self._poblar_cuarentena()
        elif nombre == "informes":
            self._poblar_informes()
        self._actualizar_led()

    def _pagina_escanear(self):
        p = self._nueva_pagina("escanear")
        self._encabezado(p, "Protección del equipo",
                         "Revisa las carpetas por donde suele llegar el malware: Descargas, "
                         "Escritorio, Documentos, Temp e Inicio.")

        heroe = K.Panel(p, pad=22, radio=20)
        heroe.pack(fill="x", pady=(px(18), px(14)))
        c = heroe.cuerpo
        c.grid_columnconfigure(1, weight=1)
        self.anillo = K.AnilloEstado(c, tam=168)
        self.anillo.grid(row=0, column=0, rowspan=4, padx=(0, px(30)))
        self.lbl_estado = tk.Label(c, font=F(19, "bold"), bg=COL["tarjeta"], fg=COL["texto"],
                                   anchor="w")
        self.lbl_estado.grid(row=0, column=1, sticky="sw")
        self.lbl_detalle = tk.Label(c, font=F(10), bg=COL["tarjeta"], fg=COL["suave"],
                                    anchor="w", justify="left", wraplength=px(520))
        self.lbl_detalle.grid(row=1, column=1, sticky="nw", pady=(px(6), px(16)))
        c.bind("<Configure>", lambda e: self.lbl_detalle.configure(
            wraplength=max(px(200), e.width - px(230))), add="+")

        self.marco_progreso = tk.Frame(c, bg=COL["tarjeta"])
        self.barra = K.BarraProgreso(self.marco_progreso, alto=8)
        self.barra.pack(fill="x")
        self.lbl_archivo = tk.Label(self.marco_progreso, font=(K.MONO, 9), bg=COL["tarjeta"],
                                    fg=COL["tenue"], anchor="w")
        self.lbl_archivo.pack(fill="x", pady=(px(8), px(14)))

        self.lnk_ver = self._enlace(c, "Ver resultados  →", lambda: self.mostrar("resultados"))

        self.fila_botones = tk.Frame(c, bg=COL["tarjeta"])
        self.fila_botones.grid(row=3, column=1, sticky="w")
        self.filas_botones = [tk.Frame(self.fila_botones, bg=COL["tarjeta"]) for _ in range(2)]
        self.filas_botones[0].pack(anchor="w")
        self._asignacion_botones = None
        self.btn_rapido = K.Boton(self.fila_botones, "Escaneo rápido", self.escaneo_rapido,
                                  "primario", alto=44, tam=11)
        self.btn_carpeta = K.Boton(self.fila_botones, "Elegir carpeta…", self.escanear_carpeta,
                                   alto=44)
        self.btn_archivo = K.Boton(self.fila_botones, "Elegir archivo…", self.escanear_archivo,
                                   alto=44)
        self.btn_usb = K.Boton(self.fila_botones, "Escanear USB", self.escanear_usb, alto=44)
        self.btn_detener = K.Boton(self.fila_botones, "Detener escaneo", self.detener,
                                   "peligro", alto=44)
        c.bind("<Configure>", lambda e: self._acomodar_botones(), add="+")

        fila = tk.Frame(p, bg=COL["fondo"])
        fila.pack(fill="x")
        self.datos = {}
        for i, (clave, etiqueta, color) in enumerate((
                ("total", "Archivos revisados", COL["acento"]),
                ("ALTO", "Riesgo alto", COL["alto"]),
                ("MEDIO", "Riesgo medio", COL["medio"]),
                ("BAJO", "Riesgo bajo", COL["bajo"]))):
            t = K.TarjetaDato(fila, etiqueta, color)
            t.grid(row=0, column=i * 2, sticky="ew")
            fila.grid_columnconfigure(i * 2, weight=1, uniform="datos")
            if i:
                fila.grid_columnconfigure(i * 2 - 1, minsize=px(14))
            self.datos[clave] = t

        abajo = tk.Frame(p, bg=COL["fondo"])
        abajo.pack(fill="both", expand=True, pady=(px(14), 0))
        abajo.grid_columnconfigure(0, weight=1, uniform="info")
        abajo.grid_columnconfigure(1, minsize=px(14))
        abajo.grid_columnconfigure(2, weight=1, uniform="info")
        self._tarjeta_lista(abajo, 0, "Qué revisa KikaiGuard", [
            "Programas disfrazados de PDF, fotos o documentos",
            "Scripts con órdenes ocultas (PowerShell, VBS, BAT)",
            "Virus de accesos directos y autorun de las USB",
            "Archivos que imitan procesos de Windows",
            "De dónde vino cada archivo y quién lo firmó",
        ], COL["acento"])
        cons = self._tarjeta_lista(abajo, 2, "Consejos rápidos", [
            "Muestra las extensiones de archivo en el Explorador",
            "Descarga programas solo de la página oficial",
            "No abras .exe que lleguen por WhatsApp o correo",
            "Escanea las memorias USB antes de abrirlas",
        ], COL["medio"])
        enlace = tk.Label(cons, text="Probar con archivos de ejemplo  →", font=F(10, "bold"),
                          bg=COL["tarjeta"], fg=COL["acento"], cursor="hand2", anchor="w")
        enlace.pack(fill="x", pady=(px(10), 0))
        enlace.bind("<Button-1>", lambda e: self.escanear_pruebas())
        enlace.bind("<Enter>", lambda e: enlace.configure(fg=COL["acento_hover"]))
        enlace.bind("<Leave>", lambda e: enlace.configure(fg=COL["acento"]))

    def _tarjeta_lista(self, padre, col, titulo, elementos, color):
        panel = K.Panel(padre, pad=22)
        panel.grid(row=0, column=col, sticky="new")
        c = panel.cuerpo
        etiquetas = []
        tk.Label(c, text=titulo, font=F(11, "bold"), bg=COL["tarjeta"], fg=COL["texto"],
                 anchor="w").pack(fill="x", pady=(0, px(10)))
        for texto in elementos:
            fila = tk.Frame(c, bg=COL["tarjeta"])
            fila.pack(fill="x", pady=px(3))
            punto = tk.Canvas(fila, width=px(14), height=px(14), bg=COL["tarjeta"],
                              highlightthickness=0)
            punto.create_oval(px(3), px(4), px(9), px(10), fill=color, outline=color)
            punto.pack(side="left", anchor="n", pady=(px(2), 0))
            lbl = tk.Label(fila, text=texto, font=F(10), bg=COL["tarjeta"], fg=COL["suave"],
                           anchor="w", justify="left")
            lbl.pack(side="left", fill="x", padx=(px(6), 0))
            etiquetas.append(lbl)
        c.bind("<Configure>", lambda e: [l.configure(wraplength=max(px(120), e.width - px(30)))
                                         for l in etiquetas], add="+")
        return c

    def _pagina_resultados(self):
        p = self._nueva_pagina("resultados")
        self.lbl_sub_res, der = self._encabezado(p, "Resultados del escaneo")
        self.btn_informe = K.Boton(der, "Abrir informe", self.abrir_informe_actual, alto=38)
        self.btn_informe.pack(side="right")
        self.btn_aislar_altos = K.Boton(der, "Aislar todas las de riesgo alto",
                                        self.aislar_altos, "peligro", alto=38)
        self.btn_aislar_altos.pack(side="right", padx=(0, px(10)))

        self.zona_resultados = tk.Frame(p, bg=COL["fondo"])
        self.zona_resultados.pack(fill="both", expand=True)

        chips = tk.Frame(self.zona_resultados, bg=COL["fondo"])
        chips.pack(fill="x", pady=(px(18), px(14)))
        self.chips = {}
        for clave, texto, color in (("TODAS", "Todas", None), ("ALTO", "Alto", COL["alto"]),
                                    ("MEDIO", "Medio", COL["medio"]), ("BAJO", "Bajo", COL["bajo"])):
            ch = K.Chip(chips, texto, lambda c=clave: self._filtrar(c), color)
            ch.pack(side="left", padx=(0, px(8)))
            self.chips[clave] = ch

        acciones = tk.Frame(self.zona_resultados, bg=COL["fondo"])
        acciones.pack(side="bottom", fill="x", pady=(px(14), 0))
        K.Boton(acciones, "Poner en cuarentena", self.accion_cuarentena, "primario",
                alto=40).pack(side="left")
        K.Boton(acciones, "Es seguro", self.accion_seguro, alto=40).pack(side="left", padx=(px(10), 0))
        K.Boton(acciones, "Abrir ubicación", self.accion_ubicacion, alto=40).pack(side="left", padx=(px(10), 0))
        K.Boton(acciones, "Buscar en VirusTotal", self.accion_virustotal, alto=40).pack(side="left", padx=(px(10), 0))
        K.Boton(acciones, "Eliminar", self.accion_eliminar, "peligro", alto=40).pack(side="right")

        cuerpo = tk.Frame(self.zona_resultados, bg=COL["fondo"])
        cuerpo.pack(fill="both", expand=True)
        cuerpo.grid_rowconfigure(0, weight=1)
        cuerpo.grid_columnconfigure(0, weight=5, uniform="res")
        cuerpo.grid_columnconfigure(1, weight=6, uniform="res")

        pl = K.Panel(cuerpo, pad=8, auto_alto=False)
        pl.grid(row=0, column=0, sticky="nsew", padx=(0, px(14)))
        self.tree = ttk.Treeview(pl.cuerpo, style="Kikai.Treeview", columns=("archivo", "origen"),
                                 show="tree headings", selectmode="extended")
        self.tree.heading("#0", text="RIESGO", anchor="w")
        self.tree.heading("archivo", text="ARCHIVO", anchor="w")
        self.tree.heading("origen", text="ORIGEN", anchor="w")
        self.tree.column("#0", width=px(92), minwidth=px(92), stretch=False)
        self.tree.column("archivo", width=px(150), minwidth=px(110), stretch=True)
        self.tree.column("origen", width=px(118), minwidth=px(90), stretch=False)
        sb = ttk.Scrollbar(pl.cuerpo, orient="vertical", command=self.tree.yview,
                           style="Kikai.Vertical.TScrollbar")
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", lambda e: self._al_seleccionar())

        pd = K.Panel(cuerpo, pad=6, auto_alto=False)
        pd.grid(row=0, column=1, sticky="nsew")
        self.txt = tk.Text(pd.cuerpo, bg=COL["tarjeta"], fg=COL["texto"], relief="flat", bd=0,
                           highlightthickness=0, wrap="word", padx=px(18), pady=px(14),
                           cursor="arrow", insertwidth=0, font=F(10), spacing1=px(1),
                           selectbackground=COL["seleccion"])
        sb2 = ttk.Scrollbar(pd.cuerpo, orient="vertical", command=self.txt.yview,
                            style="Kikai.Vertical.TScrollbar")
        self.txt.configure(yscrollcommand=sb2.set)
        sb2.pack(side="right", fill="y")
        self.txt.pack(fill="both", expand=True)
        self._estilos_detalle()

        self.vacio_res = tk.Frame(p, bg=COL["fondo"])
        panel = K.Panel(self.vacio_res, pad=40, radio=20)
        panel.pack(fill="x", pady=(px(24), 0))
        self.escudo_vacio = tk.Canvas(panel.cuerpo, width=px(90), height=px(100),
                                      bg=COL["tarjeta"], highlightthickness=0)
        self.escudo_vacio.pack()
        self.lbl_vacio_titulo = tk.Label(panel.cuerpo, font=F(16, "bold"), bg=COL["tarjeta"],
                                         fg=COL["texto"])
        self.lbl_vacio_titulo.pack(pady=(px(14), px(4)))
        self.lbl_vacio_texto = tk.Label(panel.cuerpo, font=F(10), bg=COL["tarjeta"],
                                        fg=COL["suave"], wraplength=px(480), justify="center")
        self.lbl_vacio_texto.pack()
        self.btn_vacio = K.Boton(panel.cuerpo, "Ir a escanear", lambda: self.mostrar("escanear"),
                                 "primario", alto=42)
        self.btn_vacio.pack(pady=(px(18), 0))

    def _estilos_detalle(self):
        t = self.txt
        t.tag_configure("titulo", font=F(15, "bold"), spacing1=px(10), spacing3=px(2))
        t.tag_configure("ruta", font=(K.MONO, 9), foreground=COL["tenue"], spacing3=px(4))
        for k in COLOR_RIESGO:
            t.tag_configure(f"insignia_{k}", font=F(9, "bold"), foreground=COLOR_RIESGO[k],
                            background=K.FONDO_RIESGO[k])
        t.tag_configure("seccion", font=F(9, "bold"), foreground=COL["tenue"],
                        spacing1=px(20), spacing3=px(8))
        t.tag_configure("seccion_roja", foreground=COL["alto"])
        t.tag_configure("razon", tabs=(px(46),), lmargin2=px(46), spacing3=px(6))
        t.tag_configure("pts_pos", font=F(9, "bold"), foreground=COL["alto"])
        t.tag_configure("pts_neg", font=F(9, "bold"), foreground=COL["acento"])
        t.tag_configure("kv", tabs=(px(138),), lmargin2=px(138), spacing3=px(6))
        t.tag_configure("clave", foreground=COL["suave"])
        t.tag_configure("fuerte", font=F(10, "bold"))
        t.tag_configure("url", font=(K.MONO, 9), foreground=COL["acento"])
        t.tag_configure("nota", foreground=COL["suave"], lmargin1=px(138), lmargin2=px(138),
                        spacing3=px(8))
        t.tag_configure("alerta", foreground=COL["medio"], lmargin1=px(0), lmargin2=px(22),
                        spacing1=px(2), spacing3=px(4))
        t.tag_configure("rec", tabs=(px(28),), lmargin2=px(28), spacing3=px(8))
        t.tag_configure("num", font=F(10, "bold"), foreground=COL["acento"])
        t.tag_configure("num_rojo", font=F(10, "bold"), foreground=COL["alto"])
        t.tag_configure("principal", font=F(10, "bold"))
        t.tag_configure("vacio", foreground=COL["tenue"], justify="center", spacing1=px(60))

    def _pagina_cuarentena(self):
        p = self._nueva_pagina("cuarentena")
        self.lbl_sub_cuar, der = self._encabezado(
            p, "Cuarentena", "Los archivos aislados ya no pueden ejecutarse. Si alguno era "
                             "seguro, puedes restaurarlo a su lugar.")
        K.Boton(der, "Abrir carpeta", lambda: (os.makedirs(C.CUARENTENA_DIR, exist_ok=True),
                                               abrir_en_sistema(C.CUARENTENA_DIR)),
                alto=38).pack(side="right")

        acciones = tk.Frame(p, bg=COL["fondo"])
        acciones.pack(side="bottom", fill="x", pady=(px(14), 0))
        K.Boton(acciones, "Restaurar", self.cuar_restaurar, "primario", alto=40).pack(side="left")
        K.Boton(acciones, "Eliminar para siempre", self.cuar_eliminar, "peligro",
                alto=40).pack(side="left", padx=(px(10), 0))
        K.Boton(acciones, "Vaciar cuarentena", self.cuar_vaciar, "peligro",
                alto=40).pack(side="right")

        panel = K.Panel(p, pad=8, auto_alto=False)
        panel.pack(fill="both", expand=True, pady=(px(20), 0))
        self.tree_cuar = ttk.Treeview(panel.cuerpo, style="Kikai.Treeview",
                                      columns=("fecha", "origen", "ruta"),
                                      show="tree headings", selectmode="extended")
        for col, texto, ancho, estirar in (("#0", "ARCHIVO", 230, True), ("fecha", "AISLADO", 130, False),
                                           ("origen", "ORIGEN", 200, False),
                                           ("ruta", "UBICACIÓN ORIGINAL", 260, True)):
            self.tree_cuar.heading(col, text=texto, anchor="w")
            self.tree_cuar.column(col, width=px(ancho), minwidth=px(80), stretch=estirar)
        sb = ttk.Scrollbar(panel.cuerpo, orient="vertical", command=self.tree_cuar.yview,
                           style="Kikai.Vertical.TScrollbar")
        self.tree_cuar.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tree_cuar.pack(fill="both", expand=True)
        self.vacio_cuar = tk.Label(panel.cuerpo, text="La cuarentena está vacía",
                                   font=F(11), bg=COL["tarjeta"], fg=COL["tenue"])

    def _pagina_informes(self):
        p = self._nueva_pagina("informes")
        _, der = self._encabezado(p, "Informes", "Cada escaneo genera un informe en HTML (para "
                                                 "abrir en el navegador o imprimir) y otro en texto.")
        K.Boton(der, "Abrir carpeta de informes", self.abrir_carpeta_informes,
                alto=38).pack(side="right")

        acciones = tk.Frame(p, bg=COL["fondo"])
        acciones.pack(side="bottom", fill="x", pady=(px(14), 0))
        K.Boton(acciones, "Abrir informe", self.abrir_informe_seleccionado, "primario",
                alto=40).pack(side="left")

        panel = K.Panel(p, pad=8, auto_alto=False)
        panel.pack(fill="both", expand=True, pady=(px(20), 0))
        self.tree_inf = ttk.Treeview(panel.cuerpo, style="Kikai.Treeview",
                                     columns=("archivos", "amenazas", "detalle", "duracion"),
                                     show="headings", selectmode="browse")
        for col, texto, ancho in (("archivos", "ARCHIVOS REVISADOS", 170),
                                  ("amenazas", "AMENAZAS", 110),
                                  ("detalle", "ALTO · MEDIO · BAJO", 190),
                                  ("duracion", "DURACIÓN", 110)):
            self.tree_inf.heading(col, text=texto, anchor="w")
            self.tree_inf.column(col, width=px(ancho), minwidth=px(80))
        self.tree_inf.configure(show="tree headings")
        self.tree_inf.heading("#0", text="FECHA", anchor="w")
        self.tree_inf.column("#0", width=px(190), minwidth=px(140))
        sb = ttk.Scrollbar(panel.cuerpo, orient="vertical", command=self.tree_inf.yview,
                           style="Kikai.Vertical.TScrollbar")
        self.tree_inf.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tree_inf.pack(fill="both", expand=True)
        self.tree_inf.bind("<Double-1>", lambda e: self.abrir_informe_seleccionado())
        self.vacio_inf = tk.Label(panel.cuerpo, text="Todavía no hay informes. Haz tu primer escaneo.",
                                  font=F(11), bg=COL["tarjeta"], fg=COL["tenue"])

    def escaneo_rapido(self):
        self._iniciar(C.RUTAS_ESCANEO_RAPIDO, "Escaneo rápido")

    def escanear_carpeta(self):
        carpeta = filedialog.askdirectory(parent=self.root, title="Elige la carpeta a escanear",
                                          initialdir=C.CARPETA_DESCARGAS
                                          if os.path.isdir(C.CARPETA_DESCARGAS) else C.HOME)
        if carpeta:
            self._iniciar([carpeta], os.path.basename(carpeta) or carpeta)

    def escanear_archivo(self):
        archivos = filedialog.askopenfilenames(
            parent=self.root, title="Elige uno o varios archivos para revisar",
            initialdir=C.CARPETA_DESCARGAS if os.path.isdir(C.CARPETA_DESCARGAS) else C.HOME)
        archivos = list(self.root.tk.splitlist(archivos)) if archivos else []
        if archivos:
            nombre = os.path.basename(archivos[0]) if len(archivos) == 1 else \
                plural(len(archivos), "archivo", "archivos")
            self._iniciar(archivos, nombre)

    def escanear_usb(self):
        unidades = origen.unidades_extraibles()
        if not unidades:
            K.avisar(self.root, "No hay memorias USB",
                     "No encontré ninguna memoria USB o disco extraíble conectado. "
                     "Conéctala y vuelve a intentarlo.")
            return
        self._iniciar(unidades, "USB " + ", ".join(unidades))

    def escanear_pruebas(self):
        if self.escaneando:
            return
        if not K.confirmar(self.root, "Archivos de ejemplo",
                           "Voy a crear la carpeta «pruebas» junto al programa con archivos "
                           "INOFENSIVOS que imitan trucos de malware real (doble extensión, "
                           "script oculto, virus de USB…) y la voy a escanear.",
                           si="Crear y escanear"):
            return
        self._iniciar([pruebas.crear_archivos_prueba()], "Archivos de ejemplo")

    def _iniciar(self, rutas, descripcion):
        if self.escaneando:
            return
        self.escaneando = True
        self.cancelar.clear()
        self.descripcion_escaneo = descripcion
        self.mostrar("escanear")
        self._modo_escaneo(True)
        self.anillo.estado("buscando")
        self.lbl_estado.configure(text="Preparando el escaneo…")
        self.lbl_detalle.configure(text=f"{descripcion}: buscando archivos…")
        self.lbl_archivo.configure(text="")
        self.barra.poner(0)
        for clave in ("ALTO", "MEDIO", "BAJO"):
            self.datos[clave].poner("—")
        self.datos["total"].poner("0")
        threading.Thread(target=self._trabajo, args=(list(rutas),), daemon=True).start()

    def _trabajo(self, rutas):
        try:
            res = deteccion.escanear(
                rutas,
                progreso=lambda i, t, r, n: self.cola.put(("progreso", i, t, r, n)),
                fase=lambda texto: self.cola.put(("fase", texto)),
                cancelar=self.cancelar,
                por_archivo=self._luz_en_vivo,
                lista_completa_max=C.ARDUINO_PASO_A_PASO_MAX,
            )
            archivos = res.pop("archivos", None)
            self.cola.put(("fase", "Generando el informe…"))
            try:
                res["informe"] = informe.generar_informe(res)
                informe.guardar_en_historial(res, res["informe"])
            except Exception:
                import traceback
                traceback.print_exc()
                res["informe"] = None
            if archivos and not res.get("cancelado"):
                self._recorrer_en_semaforo(archivos)
            self.cola.put(("fin", res))
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.cola.put(("error", str(e)))

    def _luz_en_vivo(self, ruta, riesgo, i, total):
        """(Hilo del escaneo) Escaneos grandes: la luz cambia con cada archivo revisado."""
        if total <= C.ARDUINO_PASO_A_PASO_MAX:
            return
        color = arduino.color_para(riesgo)
        self.semaforo.mostrar_en_vivo(
            color, 0 if color == arduino.VERDE else C.ARDUINO_SEGUNDOS_AVISO)

    def _recorrer_en_semaforo(self, archivos):
        """(Hilo del escaneo) Escaneos pequeños: muestra cada archivo con su luz final."""
        total = len(archivos)
        for i, x in enumerate(archivos, 1):
            if self.cancelar.is_set():
                break
            color = arduino.color_para(x["riesgo"])
            self.semaforo.mostrar(color)
            self.cola.put(("semaforo", i, total, x["ruta"], color))
            self.cancelar.wait(C.ARDUINO_SEGUNDOS_POR_ARCHIVO)

    def _paso_semaforo(self, i, total, ruta, color):
        if not self.escaneando:
            return
        if i == 1 and not self.cancelar.is_set():
            self.btn_detener.configurar(texto="Omitir recorrido", habilitado=True)
        fr = i / total
        self.anillo.progreso(fr, "en el semáforo")
        self.barra.poner(fr)
        self.datos["total"].poner(miles(total))
        n = self._racha[1] + 1 if self._racha[0] == color else 1
        self._racha = (color, n)
        seguidos = f"  ·  {n} seguidos, la luz sigue prendida" if n > 1 else ""
        self.lbl_estado.configure(text=f"Semáforo: archivo {i} de {total}")
        self.lbl_detalle.configure(
            text=f"{os.path.basename(ruta)}  →  {arduino.NOMBRE_COLOR[color]} "
                 f"(luz {color.lower()}){seguidos}", fg=K.COLORES_LED[color][0])
        self.lbl_archivo.configure(text=acortar(ruta, 90))

    def _actualizar_led(self):
        """Fuera del escaneo: en Resultados, la luz del archivo elegido; si no, la general."""
        if self.escaneando:
            return
        a = None
        if self.pagina_actual == "resultados":
            sel = self.tree.selection()
            foco = self.tree.focus()
            a = self._items.get(foco if foco in sel else (sel[0] if sel else None))
        if a:
            color = arduino.color_para(a["riesgo"])
        elif self.resultado is None:
            color = arduino.APAGADO
        else:
            color = arduino.color_general(self.amenazas)
        if color != self._racha[0]:
            self._racha = (None, 0)
        self.semaforo.mostrar(color)

    def _sincronizar_semaforo(self):
        """Refleja en la barra lateral lo que está mostrando el Arduino."""
        s = self.semaforo
        if s.version == self._version_semaforo:
            return
        self._version_semaforo = s.version
        color = s.color
        self.luces.poner(color)
        self.lbl_luz.configure(text=arduino.NOMBRE_COLOR.get(color, ""),
                               fg=K.COLORES_LED[color][0] if color in K.COLORES_LED else COL["tenue"])
        tinta = {"conectado": COL["acento"], "conectando": COL["medio"],
                 "error": COL["alto"], "sin_pyserial": COL["medio"]}.get(s.estado, COL["tenue"])
        self.lbl_arduino.configure(text=s.mensaje, fg=tinta)
        conectado = s.estado in ("conectado", "conectando")
        self.lnk_conectar.configure(text="Desconectar" if conectado else "Conectar")

    def conectar_arduino(self):
        s = self.semaforo
        if not arduino.hay_pyserial():
            K.avisar(self.root, "Falta instalar pyserial",
                     "Para hablar con el Arduino, KikaiGuard usa la librería pyserial. "
                     "Instálala una sola vez: abre el Símbolo del sistema (cmd) y escribe:\n\n"
                     "    pip install pyserial\n\n"
                     "Después cierra y vuelve a abrir KikaiGuard. Mientras tanto, el semáforo "
                     "se sigue viendo aquí en la pantalla.")
            return
        if s.estado in ("conectado", "conectando"):
            s.desconectar()
            self.notif.mostrar("Arduino desconectado.", "aviso")
            return
        puertos = arduino.puertos_disponibles()
        if not puertos:
            K.avisar(self.root, "No encontré el Arduino",
                     "Conéctalo con el cable USB y espera unos segundos. Si ya está conectado, "
                     "revisa en el IDE de Arduino (Herramientas → Puerto) que aparezca. "
                     "Si lo ves ahí, escribe ese puerto en ARDUINO_PUERTO dentro de config.py.")
            return
        if len(puertos) == 1:
            elegido = puertos[0][0]
        else:
            elegido = K.elegir(self.root, "Elige el puerto del Arduino",
                               "Hay varios puertos. El del Arduino es el mismo que aparece en el "
                               "IDE de Arduino, en Herramientas → Puerto.",
                               [(f"{p}  ·  {d}" + ("  (Arduino)" if es else ""), p)
                                for p, d, es in puertos[:6]])
            if not elegido:
                return
        s.conectar(elegido)
        self.notif.mostrar(f"Conectando al Arduino en {elegido}…")

    def abrir_kiki(self):
        import kiki
        kiki.abrir_desde(self)

    def probar_semaforo(self):
        self.semaforo.probar()
        if self.semaforo.conectado:
            self.notif.mostrar("Probando las tres luces del Arduino…")
        else:
            self.notif.mostrar("Probando las luces en pantalla (el Arduino no está conectado).",
                               "aviso")

    def _salir(self):
        self.cancelar.set()
        try:
            self.semaforo.cerrar()
        finally:
            self.root.destroy()

    def detener(self):
        if self.escaneando:
            self.cancelar.set()
            self.btn_detener.configurar(texto="Deteniendo…", habilitado=False)

    def _procesar_cola(self):
        ultimo = None
        try:
            while True:
                msg = self.cola.get_nowait()
                if msg[0] == "progreso":
                    ultimo = msg
                elif msg[0] == "fase":
                    self._fase(msg[1])
                elif msg[0] == "semaforo":
                    ultimo = None
                    self._paso_semaforo(*msg[1:])
                elif msg[0] == "fin":
                    ultimo = None
                    self._fin(msg[1])
                elif msg[0] == "error":
                    ultimo = None
                    self._error(msg[1])
        except queue.Empty:
            pass
        if ultimo and self.escaneando:
            self._progreso(*ultimo[1:])
        self._sincronizar_semaforo()
        self.root.after(60, self._procesar_cola)

    def _fase(self, texto):
        if not self.escaneando:
            return
        if texto.startswith("Buscando"):
            self.lbl_detalle.configure(text=f"{self.descripcion_escaneo}: {texto[0].lower()}{texto[1:]}")
        elif texto.startswith("Analizando"):
            self.lbl_estado.configure(text="Escaneando…")
        else:
            self.lbl_estado.configure(text=texto)
            self.lbl_archivo.configure(text="")
            self.anillo.estado("buscando")

    def _progreso(self, i, total, ruta, sospechosos):
        fr = i / total if total else 1
        self.anillo.progreso(fr)
        self.barra.poner(fr)
        self.lbl_archivo.configure(text=acortar(ruta, 90))
        self.lbl_detalle.configure(
            text=f"{miles(i)} de {miles(total)} archivos · "
                 f"{plural(sospechosos, 'sospechoso', 'sospechosos')} hasta ahora")
        self.datos["total"].poner(miles(i))

    def _fin(self, res):
        self.escaneando = False
        self._modo_escaneo(False)
        self.resultado = res
        self.amenazas = res["amenazas"]
        self.filtro = "TODAS"
        self._guardar_ultimo_resultado()
        self._refrescar_todo()
        n = len(self.amenazas)
        if res.get("cancelado"):
            self.notif.mostrar("Escaneo detenido. Se muestran los resultados parciales.", "aviso")
        elif n:
            self.notif.mostrar(f"Escaneo terminado: {plural(n, 'amenaza encontrada', 'amenazas encontradas')}.",
                               "error")
        else:
            self.notif.mostrar(f"Escaneo terminado: {miles(res['total'])} archivos, sin amenazas.")
        if n:
            self.root.after(700, lambda: self.mostrar("resultados"))

    def _error(self, mensaje):
        self.escaneando = False
        self._modo_escaneo(False)
        self._refrescar_todo()
        K.avisar(self.root, "Ocurrió un error", f"El escaneo no pudo terminar:\n{mensaje}", peligro=True)

    def _modo_escaneo(self, activo):
        for b in (self.btn_rapido, self.btn_carpeta, self.btn_archivo, self.btn_usb,
                  self.btn_detener):
            b.pack_forget()
        self.lnk_ver.grid_forget()
        self.lbl_detalle.configure(fg=COL["suave"])
        if activo:
            self.marco_progreso.grid(row=2, column=1, sticky="ew")
            self.filas_botones[1].pack_forget()
            self._asignacion_botones = None
            self.btn_detener.configurar(texto="Detener escaneo", habilitado=True)
            self.btn_detener.pack(in_=self.filas_botones[0], side="left")
        else:
            self.marco_progreso.grid_forget()
            self._acomodar_botones(forzar=True)

    def _acomodar_botones(self, forzar=False):
        """Reparte los botones del escaneo en una o dos filas según el ancho disponible."""
        if self.escaneando:
            return
        botones = (self.btn_rapido, self.btn_carpeta, self.btn_archivo, self.btn_usb)
        disponible = (self.fila_botones.master.winfo_width() - self.anillo.winfo_reqwidth()
                      - px(30))
        if disponible < px(120):
            disponible = 10 ** 6
        asignacion, fila, x = [], 0, 0
        for b in botones:
            w = b.winfo_reqwidth()
            if x and fila == 0 and x + px(10) + w > disponible:
                fila, x = 1, 0
            asignacion.append(fila)
            x += (px(10) if x else 0) + w
        if asignacion == self._asignacion_botones and not forzar:
            return
        self._asignacion_botones = asignacion
        for b in botones:
            b.pack_forget()
        anterior = None
        for b, f in zip(botones, asignacion):
            b.pack(in_=self.filas_botones[f], side="left",
                   padx=(0 if f != anterior else px(10), 0))
            anterior = f
        if 1 in asignacion:
            self.filas_botones[1].pack(anchor="w", pady=(px(10), 0))
        else:
            self.filas_botones[1].pack_forget()

    def _refrescar_todo(self):
        self._refrescar_estado()
        self._poblar_resultados()
        self.nav["cuarentena"].poner_contador(len(aislamiento.listar_cuarentena()), COL["tenue"])
        if self.pagina_actual == "cuarentena":
            self._poblar_cuarentena()
        self._actualizar_led()

    def _refrescar_estado(self):
        if self.escaneando:
            return
        res, n = self.resultado, len(self.amenazas)
        conteo = {k: sum(1 for a in self.amenazas if a["riesgo"] == k) for k in COLOR_RIESGO}
        self.lnk_ver.grid_forget()
        if res is None:
            self.anillo.estado("inicial")
            self.lbl_estado.configure(text="Analiza tu equipo")
            self.lbl_detalle.configure(text="Busca programas disfrazados, scripts peligrosos y virus "
                                            "de USB, y te dice de dónde llegó cada archivo.")
            estado, color = "Sin escanear", COL["tenue"]
            for t in self.datos.values():
                t.poner("—")
        else:
            cuando = f"Último escaneo: {res['fecha']} · {miles(res['total'])} archivos revisados"
            if res.get("cancelado"):
                cuando += " (detenido)"
            if n:
                self.anillo.estado("atencion")
                self.lbl_estado.configure(text=f"Hay {plural(n, 'amenaza', 'amenazas')} por revisar")
                self.lbl_detalle.configure(text=cuando + ".")
                self.lnk_ver.grid(row=2, column=1, sticky="w", pady=(0, px(16)))
                estado, color = plural(n, "amenaza", "amenazas"), COL["alto"]
            else:
                self.anillo.estado("protegido")
                self.lbl_estado.configure(text="Todo en orden")
                self.lbl_detalle.configure(text=cuando + ". No hay amenazas pendientes.")
                estado, color = "Protegido", COL["acento"]
            self.datos["total"].poner(miles(res["total"]))
            for k in conteo:
                self.datos[k].poner(str(conteo[k]))
        self.punto_estado.delete("all")
        self.punto_estado.create_oval(1, 1, px(9), px(9), fill=color, outline=color)
        self.lbl_estado_lateral.configure(text=estado)
        self.lbl_ultimo_lateral.configure(text=f"Último: {res['fecha']}" if res else "Aún no has escaneado")
        color_nav = COL["alto"] if conteo["ALTO"] else COL["medio"]
        self.nav["resultados"].poner_contador(n, color_nav)

    def _filtrar(self, clave):
        self.filtro = clave
        self._poblar_resultados()

    def _poblar_resultados(self):
        n = len(self.amenazas)
        conteo = {k: sum(1 for a in self.amenazas if a["riesgo"] == k) for k in COLOR_RIESGO}
        if self.resultado and self.resultado.get("informe"):
            self.btn_informe.pack(side="right")
        else:
            self.btn_informe.pack_forget()
        if not n:
            self.zona_resultados.pack_forget()
            self.btn_aislar_altos.pack_forget()
            self.escudo_vacio.delete("all")
            if self.resultado is None:
                K.dibujar_escudo(self.escudo_vacio, px(45), px(50), px(84), COL["tarjeta2"],
                                 "check", COL["acento"])
                self.lbl_vacio_titulo.configure(text="Aún no hay resultados")
                self.lbl_vacio_texto.configure(text="Haz un escaneo para ver aquí los archivos "
                                                    "sospechosos, de dónde llegaron y qué hacer.")
                self.btn_vacio.pack(pady=(px(18), 0))
            else:
                K.dibujar_escudo(self.escudo_vacio, px(45), px(50), px(84), COL["acento"], "check")
                self.lbl_vacio_titulo.configure(text="No hay amenazas pendientes")
                self.lbl_vacio_texto.configure(
                    text=f"Escaneo del {self.resultado['fecha']}: {miles(self.resultado['total'])} "
                         "archivos revisados. Todo lo detectado ya fue atendido.")
                self.btn_vacio.pack_forget()
            self.lbl_sub_res.configure(text="")
            self.vacio_res.pack(fill="both", expand=True)
            return

        self.vacio_res.pack_forget()
        self.zona_resultados.pack(fill="both", expand=True)
        if conteo["ALTO"]:
            self.btn_aislar_altos.pack(side="right", padx=(0, px(10)))
        else:
            self.btn_aislar_altos.pack_forget()
        detenido = " (escaneo detenido antes de terminar)" if self.resultado.get("cancelado") else ""
        self.lbl_sub_res.configure(
            text=f"{plural(n, 'amenaza', 'amenazas')} · escaneo del {self.resultado['fecha']} · "
                 f"{miles(self.resultado['total'])} archivos revisados{detenido}")
        self.chips["TODAS"].configurar(texto=f"Todas  {n}", activo=self.filtro == "TODAS")
        for k in COLOR_RIESGO:
            self.chips[k].configurar(texto=f"{NOMBRES_RIESGO[k]}  {conteo[k]}", activo=self.filtro == k)

        seleccion_previa = [self._items[i]["ruta"] for i in self.tree.selection() if i in self._items]
        self.tree.delete(*self.tree.get_children())
        self._items = {}
        visibles = [a for a in self.amenazas if self.filtro in ("TODAS", a["riesgo"])]
        for a in visibles:
            origen_txt = self._origen_corto(a)
            iid = self.tree.insert("", "end", text=f" {NOMBRES_RIESGO[a['riesgo']]}",
                                   image=self.puntos[a["riesgo"]],
                                   values=(a["nombre"], origen_txt))
            self._items[iid] = a
        reseleccionar = [i for i, a in self._items.items() if a["ruta"] in seleccion_previa]
        if not reseleccionar and self._items:
            reseleccionar = [next(iter(self._items))]
        if reseleccionar:
            self.tree.selection_set(reseleccionar)
            self.tree.focus(reseleccionar[0])
            self.tree.see(reseleccionar[0])
        else:
            self._mostrar_detalle(None)

    @staticmethod
    def _origen_corto(a):
        o = a.get("origen") or {}
        canal = o.get("canal") or "Desconocido"
        if canal in ("Navegador web", "Internet") and o.get("sitio"):
            return o["sitio"]
        return canal

    def _seleccionadas(self):
        return [self._items[i] for i in self.tree.selection() if i in self._items]

    def _al_seleccionar(self):
        sel = self.tree.selection()
        foco = self.tree.focus()
        if foco not in sel:
            foco = sel[0] if sel else None
        self._mostrar_detalle(self._items.get(foco), len(sel))
        self._actualizar_led()

    def _mostrar_detalle(self, a, cantidad=1):
        t = self.txt
        t.configure(state="normal")
        t.delete("1.0", "end")
        if a is None:
            t.insert("end", "Selecciona un archivo de la lista para ver por qué es sospechoso,\n"
                            "de dónde vino y qué hacer.", "vacio")
            t.configure(state="disabled")
            return
        r = a["riesgo"]
        t.insert("end", f"  RIESGO {r.upper()}  ·  {a['puntaje']}/100  ", f"insignia_{r}")
        if cantidad > 1:
            t.insert("end", f"   {cantidad} seleccionados", "clave")
        t.insert("end", "\n" + a["nombre"] + "\n", "titulo")
        t.insert("end", a["ruta"] + "\n", "ruta")

        t.insert("end", "POR QUÉ ES SOSPECHOSO\n", "seccion")
        for x in a["razones"]:
            signo = f"+{x['puntos']}" if x["puntos"] > 0 else str(x["puntos"])
            t.insert("end", signo + "\t", ("razon", "pts_pos" if x["puntos"] > 0 else "pts_neg"))
            t.insert("end", x["texto"] + "\n", "razon")

        o = a.get("origen") or {}
        t.insert("end", "DE DÓNDE VIENE\n", "seccion")
        self._kv("Cómo llegó", o.get("canal") or "Desconocido", fuerte=True)
        if o.get("explicacion"):
            t.insert("end", o["explicacion"] + "\n", "nota")
        if o.get("sitio"):
            self._kv("Sitio", o["sitio"] + (f"  ({o['tipo_sitio']})" if o.get("tipo_sitio") else ""))
        if o.get("url_descarga"):
            self._kv("Descargado de", o["url_descarga"], url=True)
        if o.get("url_inicial"):
            self._kv("Enlace inicial", o["url_inicial"], url=True)
        if o.get("pagina"):
            self._kv("Página visitada", o["pagina"], url=True)
        if o.get("navegador"):
            nav = o["navegador"] + (" (coincidencia por nombre)" if o.get("confianza") == "probable" else "")
            self._kv("Navegador", nav)
        if o.get("fecha_descarga"):
            self._kv("Fecha de descarga", o["fecha_descarga"])
        if o.get("zona"):
            self._kv("Zona de Windows", o["zona"])
        if a.get("firma"):
            f = a["firma"]
            self._kv("Firma digital", f["estado_texto"] + (f" — {f['firmante']}" if f.get("firmante") else ""))
        if a.get("creado"):
            self._kv("Llegó al equipo", a["creado"])
        self._kv("Carpeta", o.get("carpeta") or os.path.dirname(a["ruta"]))
        avisos = list(o.get("alertas_sitio") or [])
        if o.get("aviso_navegador"):
            avisos.append(o["aviso_navegador"])
        for al in avisos:
            t.insert("end", "⚠\t" + al + "\n", ("alerta", "rec"))

        recs = a.get("recomendaciones") or []
        pasos = [x for x in recs if x["tipo"] != "si_ya_abriste"]
        ya = [x for x in recs if x["tipo"] == "si_ya_abriste"]
        t.insert("end", "QUÉ HACER\n", "seccion")
        for i, x in enumerate(pasos, 1):
            t.insert("end", f"{i}\t", ("rec", "num"))
            t.insert("end", x["texto"] + "\n", ("rec", "principal") if i == 1 else "rec")
        if ya:
            t.insert("end", "SI YA LO ABRISTE\n", ("seccion", "seccion_roja"))
            for x in ya:
                t.insert("end", "•\t", ("rec", "num_rojo"))
                t.insert("end", x["texto"] + "\n", "rec")
        if a.get("hash"):
            t.insert("end", "HUELLA SHA256\n", "seccion")
            t.insert("end", a["hash"] + "\n", "ruta")
        t.configure(state="disabled")
        t.yview_moveto(0)

    def _kv(self, clave, valor, fuerte=False, url=False):
        t = self.txt
        t.insert("end", clave + "\t", ("kv", "clave"))
        etiquetas = ("kv",) + (("fuerte",) if fuerte else ()) + (("url",) if url else ())
        t.insert("end", str(valor) + "\n", etiquetas)

    def _exigir_seleccion(self):
        sel = self._seleccionadas()
        if not sel:
            self.notif.mostrar("Primero selecciona un archivo de la lista.", "aviso")
        return sel

    def _quitar(self, rutas):
        rutas = set(rutas)
        self.amenazas = [a for a in self.amenazas if a["ruta"] not in rutas]
        self._guardar_ultimo_resultado()
        self._refrescar_todo()

    def accion_cuarentena(self, seleccion=None):
        sel = seleccion or self._exigir_seleccion()
        if not sel:
            return
        if not K.confirmar(self.root, "Poner en cuarentena",
                           f"Se {'moverá' if len(sel) == 1 else 'moverán'} "
                           f"{plural(len(sel), 'archivo', 'archivos')} a la cuarentena. "
                           "Ya no se podrán ejecutar, pero podrás restaurarlos si fue un error.",
                           si="Poner en cuarentena"):
            return
        resultados = aislamiento.poner_en_cuarentena(sel)
        movidos = [r["origen"] for r in resultados if r["ok"]]
        errores = [f"• {os.path.basename(r['origen'])}: {r['error']}" for r in resultados if not r["ok"]]
        self._quitar(movidos)
        if errores:
            K.avisar(self.root, "Algunos archivos no se movieron", "\n".join(errores), peligro=True)
        else:
            self.notif.mostrar(f"{plural(len(movidos), 'archivo aislado', 'archivos aislados')} "
                               "en la cuarentena.")

    def aislar_altos(self):
        altos = [a for a in self.amenazas if a["riesgo"] == "ALTO"]
        if altos:
            self.accion_cuarentena(altos)

    def accion_seguro(self):
        sel = self._exigir_seleccion()
        if not sel:
            return
        if not K.confirmar(self.root, "Marcar como seguro",
                           "KikaiGuard no volverá a mostrar "
                           f"{'este archivo' if len(sel) == 1 else 'estos archivos'}. Hazlo solo "
                           "si estás seguro de que lo conoces y viene de una fuente confiable.",
                           si="Sí, es seguro"):
            return
        deteccion.agregar_a_lista_blanca(sel)
        self._quitar([a["ruta"] for a in sel])
        self.notif.mostrar("Marcado como seguro.")

    def accion_ubicacion(self):
        sel = self._exigir_seleccion()
        if sel:
            mostrar_en_carpeta(sel[0]["ruta"])

    def accion_virustotal(self):
        sel = self._exigir_seleccion()
        if not sel:
            return
        a = sel[0]
        h = a.get("hash") or deteccion.calcular_sha256(a["ruta"])
        if not h:
            self.notif.mostrar("No se pudo calcular la huella de este archivo.", "error")
            return
        webbrowser.open(f"https://www.virustotal.com/gui/file/{h}")

    def accion_eliminar(self):
        sel = self._exigir_seleccion()
        if not sel:
            return
        if not K.confirmar(self.root, "Eliminar para siempre",
                           f"Se {'borrará' if len(sel) == 1 else 'borrarán'} "
                           f"{plural(len(sel), 'archivo', 'archivos')} sin pasar por la papelera. "
                           "Esto no se puede deshacer. Si tienes dudas, usa la cuarentena.",
                           si="Eliminar", peligro=True):
            return
        eliminados, errores = aislamiento.eliminar_definitivo(sel)
        self._quitar(eliminados)
        if errores:
            K.avisar(self.root, "Algunos archivos no se eliminaron", "\n".join(errores), peligro=True)
        else:
            self.notif.mostrar(f"{plural(len(eliminados), 'archivo eliminado', 'archivos eliminados')}.")

    def abrir_informe_actual(self):
        ruta = (self.resultado or {}).get("informe")
        if ruta and os.path.exists(ruta):
            abrir_en_sistema(ruta)
        else:
            self.notif.mostrar("No se encontró el informe de este escaneo.", "aviso")

    def _poblar_cuarentena(self):
        elementos = aislamiento.listar_cuarentena()
        self.tree_cuar.delete(*self.tree_cuar.get_children())
        for r in elementos:
            img = self.puntos.get(r.get("riesgo"))
            self.tree_cuar.insert("", "end", iid=r["id"], text=" " + r["nombre"],
                                  image=img or "",
                                  values=(r["fecha"], r.get("origen") or "—", r["ruta_original"]))
        self.lbl_sub_cuar.configure(
            text=f"{plural(len(elementos), 'archivo aislado', 'archivos aislados')}. "
                 "Los archivos aislados ya no pueden ejecutarse; si alguno era seguro, restáuralo.")
        self.nav["cuarentena"].poner_contador(len(elementos), COL["tenue"])
        if elementos:
            self.vacio_cuar.place_forget()
        else:
            self.vacio_cuar.place(relx=0.5, rely=0.45, anchor="center")

    def cuar_restaurar(self):
        ids = list(self.tree_cuar.selection())
        if not ids:
            self.notif.mostrar("Selecciona un archivo de la cuarentena.", "aviso")
            return
        if not K.confirmar(self.root, "Restaurar",
                           "Los archivos volverán a su ubicación original y se marcarán como "
                           "seguros para que no se detecten otra vez. Hazlo solo si confías en ellos.",
                           si="Restaurar"):
            return
        restaurados, errores = aislamiento.restaurar(set(ids))
        deteccion.agregar_a_lista_blanca(restaurados)
        self._poblar_cuarentena()
        if errores:
            K.avisar(self.root, "Algunos archivos no se restauraron", "\n".join(errores), peligro=True)
        else:
            self.notif.mostrar(f"{plural(len(restaurados), 'archivo restaurado', 'archivos restaurados')}.")

    def cuar_eliminar(self, ids=None):
        ids = ids or list(self.tree_cuar.selection())
        if not ids:
            self.notif.mostrar("Selecciona un archivo de la cuarentena.", "aviso")
            return
        if not K.confirmar(self.root, "Eliminar para siempre",
                           f"Se {'borrará' if len(ids) == 1 else 'borrarán'} "
                           f"{plural(len(ids), 'archivo', 'archivos')} definitivamente. "
                           "Esto no se puede deshacer.", si="Eliminar", peligro=True):
            return
        n = aislamiento.eliminar_de_cuarentena(set(ids))
        self._poblar_cuarentena()
        self.notif.mostrar(f"{plural(n, 'archivo eliminado', 'archivos eliminados')}.")

    def cuar_vaciar(self):
        ids = list(self.tree_cuar.get_children())
        if not ids:
            self.notif.mostrar("La cuarentena ya está vacía.", "aviso")
            return
        self.cuar_eliminar(ids)

    def _poblar_informes(self):
        self.tree_inf.delete(*self.tree_inf.get_children())
        self._informes = {}
        for i, h in enumerate(informe.cargar_historial()):
            iid = self.tree_inf.insert("", "end", text="  " + h["fecha"], values=(
                miles(h["total"]),
                str(h["amenazas"]) + ("  (detenido)" if h.get("cancelado") else ""),
                f"{h.get('alto', 0)}  ·  {h.get('medio', 0)}  ·  {h.get('bajo', 0)}",
                f"{h['duracion']} s"))
            self._informes[iid] = h.get("informe")
        if self._informes:
            self.vacio_inf.place_forget()
        else:
            self.vacio_inf.place(relx=0.5, rely=0.45, anchor="center")

    def abrir_informe_seleccionado(self):
        sel = self.tree_inf.selection()
        if not sel:
            self.notif.mostrar("Selecciona un informe de la lista.", "aviso")
            return
        ruta = self._informes.get(sel[0])
        if ruta and os.path.exists(ruta):
            abrir_en_sistema(ruta)
        else:
            self.notif.mostrar("Ese informe ya no existe en la carpeta.", "error")

    def abrir_carpeta_informes(self):
        os.makedirs(C.INFORMES_DIR, exist_ok=True)
        abrir_en_sistema(C.INFORMES_DIR)

    def _guardar_ultimo_resultado(self):
        if not self.resultado:
            return
        datos = dict(self.resultado, amenazas=self.amenazas)
        try:
            os.makedirs(C.DATOS_DIR, exist_ok=True)
            with open(ULTIMO_RESULTADO, "w", encoding="utf-8") as f:
                json.dump(datos, f, ensure_ascii=False)
        except OSError:
            pass

    def _cargar_ultimo_resultado(self):
        try:
            with open(ULTIMO_RESULTADO, encoding="utf-8") as f:
                datos = json.load(f)
            self.resultado = datos
            self.amenazas = [a for a in datos.get("amenazas", []) if os.path.exists(a["ruta"])]
        except (OSError, ValueError, KeyError, TypeError):
            self.resultado, self.amenazas = None, []

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    AplicacionKikai().run()
