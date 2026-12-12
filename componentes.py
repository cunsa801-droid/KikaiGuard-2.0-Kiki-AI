"""
Tema visual y componentes reutilizables de la interfaz de KikaiGuard
(solo tkinter, sin instalar nada extra).
"""
import tkinter as tk
from tkinter import ttk, font as tkfont

COLORES = {
    "fondo": "#0b1020",
    "lateral": "#0e1429",
    "tarjeta": "#141c33",
    "tarjeta2": "#1b2542",
    "borde": "#26314f",
    "texto": "#e8edf7",
    "suave": "#9aa6c2",
    "tenue": "#5f6b8a",
    "acento": "#38e0b5",
    "acento_hover": "#6bf0cd",
    "acento_tinta": "#062a22",
    "acento_fondo": "#11322f",
    "alto": "#ff4d6d",
    "alto_fondo": "#3a1424",
    "medio": "#ffb020",
    "medio_fondo": "#3a2a10",
    "bajo": "#4da3ff",
    "bajo_fondo": "#13284a",
    "seleccion": "#22305a",
}
COLOR_RIESGO = {"ALTO": COLORES["alto"], "MEDIO": COLORES["medio"], "BAJO": COLORES["bajo"]}
FONDO_RIESGO = {"ALTO": COLORES["alto_fondo"], "MEDIO": COLORES["medio_fondo"],
                "BAJO": COLORES["bajo_fondo"]}
COLORES_LED = {
    "VERDE": ("#2ee86f", "#12301f", "#c4ffd8"),
    "AMARILLO": ("#ffd23a", "#352f12", "#fff3c2"),
    "ROJO": ("#ff4545", "#3a1619", "#ffd0d0"),
}

ESCALA = 1.0
FUENTE = "Segoe UI"
MONO = "Consolas"


def px(n):
    """Convierte píxeles de diseño a píxeles reales según la escala de la pantalla."""
    return int(round(n * ESCALA))


def F(tam, peso="normal"):
    return (FUENTE, tam, peso)


def inicializar_tema(root):
    """Detecta escala y fuentes, y configura los estilos ttk (tablas, barras de desplazamiento)."""
    global ESCALA, FUENTE, MONO
    ESCALA = max(1.0, root.winfo_fpixels("1i") / 96.0)
    familias = set(tkfont.families(root))
    FUENTE = next((f for f in ("Segoe UI", "Inter", "Ubuntu", "Cantarell", "DejaVu Sans")
                   if f in familias), "TkDefaultFont")
    MONO = next((f for f in ("Cascadia Mono", "Consolas", "DejaVu Sans Mono")
                 if f in familias), "TkFixedFont")

    c = COLORES
    estilo = ttk.Style(root)
    estilo.theme_use("clam")
    estilo.configure("Kikai.Treeview", background=c["tarjeta"], fieldbackground=c["tarjeta"],
                     foreground=c["texto"], rowheight=px(38), borderwidth=0,
                     font=F(10), relief="flat")
    estilo.map("Kikai.Treeview",
               background=[("selected", c["seleccion"])],
               foreground=[("selected", c["texto"])])
    estilo.configure("Kikai.Treeview.Heading", background=c["tarjeta"], foreground=c["tenue"],
                     font=F(9, "bold"), relief="flat", borderwidth=0, padding=(px(8), px(8)))
    estilo.map("Kikai.Treeview.Heading", background=[("active", c["tarjeta"])])
    estilo.layout("Kikai.Treeview", [("Kikai.Treeview.treearea", {"sticky": "nswe"})])

    for orient in ("Vertical", "Horizontal"):
        estilo.configure(f"Kikai.{orient}.TScrollbar", background=c["borde"],
                         troughcolor=c["tarjeta"], bordercolor=c["tarjeta"],
                         lightcolor=c["borde"], darkcolor=c["borde"],
                         arrowcolor=c["suave"], gripcount=0, arrowsize=px(12))
        estilo.map(f"Kikai.{orient}.TScrollbar",
                   background=[("active", c["tenue"]), ("pressed", c["tenue"])])


def rect_redondeado(canvas, x1, y1, x2, y2, r, **kw):
    r = max(0, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    puntos = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
              x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return canvas.create_polygon(puntos, smooth=True, splinesteps=24, **kw)


def dibujar_escudo(canvas, cx, cy, alto, color, simbolo="check", color_simbolo=None):
    """Escudo con un check (protegido), un signo ! (atención) o nada."""
    a = alto
    w = a * 0.82
    puntos = [
        cx, cy - a / 2,
        cx + w / 2, cy - a / 2 + a * 0.16,
        cx + w / 2, cy - a * 0.02,
        cx + w * 0.40, cy + a * 0.20,
        cx + w * 0.22, cy + a * 0.37,
        cx, cy + a / 2,
        cx - w * 0.22, cy + a * 0.37,
        cx - w * 0.40, cy + a * 0.20,
        cx - w / 2, cy - a * 0.02,
        cx - w / 2, cy - a / 2 + a * 0.16,
    ]
    canvas.create_polygon(puntos, fill=color, outline=color, smooth=True, splinesteps=12)
    tinta = color_simbolo or COLORES["fondo"]
    grosor = max(2, int(a * 0.09))
    if simbolo == "check":
        canvas.create_line(cx - w * 0.22, cy + a * 0.01, cx - w * 0.04, cy + a * 0.17,
                           cx + w * 0.26, cy - a * 0.15, fill=tinta, width=grosor,
                           capstyle="round", joinstyle="round")
    elif simbolo == "alerta":
        canvas.create_line(cx, cy - a * 0.20, cx, cy + a * 0.06, fill=tinta, width=grosor,
                           capstyle="round")
        r = grosor * 0.6
        canvas.create_oval(cx - r, cy + a * 0.17 - r, cx + r, cy + a * 0.17 + r,
                           fill=tinta, outline=tinta)


def imagen_punto(root, color, tam=12):
    """PhotoImage transparente con un círculo de color (para las filas de las tablas)."""
    t = px(tam)
    img = tk.PhotoImage(master=root, width=t + px(10), height=t)
    r = t / 2
    for y in range(t):
        dy = y + 0.5 - r
        if abs(dy) >= r - 0.5:
            continue
        dx = ((r - 0.5) ** 2 - dy ** 2) ** 0.5
        x0, x1 = int(round(r - dx)), int(round(r + dx))
        if x1 > x0:
            img.put(color, to=(x0, y, x1, y + 1))
    return img


def icono_ventana(root):
    """Ícono de la ventana: escudo color menta dibujado píxel a píxel."""
    t = 32
    img = tk.PhotoImage(master=root, width=t, height=t)
    filas = []
    for y in range(t):
        fila = []
        for x in range(t):
            u, v = (x + 0.5) / t, (y + 0.5) / t
            if v < 0.62:
                dentro = 0.14 < u < 0.86 and v > 0.06 + 0.06 * abs(u - 0.5) * 2
            else:
                dentro = abs(u - 0.5) < 0.36 * (1 - (v - 0.62) / 0.36) and v < 0.97
            fila.append(COLORES["acento"] if dentro else COLORES["fondo"])
        filas.append("{" + " ".join(fila) + "}")
    img.put(" ".join(filas))
    root.iconphoto(True, img)
    return img


class Panel(tk.Canvas):
    """
    Tarjeta con esquinas redondeadas. Los widgets se ponen dentro de `panel.cuerpo`.
    auto_alto=True: la tarjeta crece con su contenido. False: llena el espacio disponible.
    """

    def __init__(self, padre, pad=20, radio=16, auto_alto=True, color=None, borde=True):
        super().__init__(padre, bg=padre.cget("bg"), highlightthickness=0, bd=0, height=px(40))
        self.color = color or COLORES["tarjeta"]
        self.color_borde = COLORES["borde"] if borde else self.color
        self.pad, self.radio = px(pad), px(radio)
        self.cuerpo = tk.Frame(self, bg=self.color)
        if auto_alto:
            self.cuerpo.place(x=self.pad, y=self.pad, relwidth=1, width=-2 * self.pad)
            self.cuerpo.bind("<Configure>", self._ajustar_alto, add="+")
        else:
            self.cuerpo.place(x=self.pad, y=self.pad, relwidth=1, relheight=1,
                              width=-2 * self.pad, height=-2 * self.pad)
        self.bind("<Configure>", lambda e: self._dibujar(), add="+")

    def _ajustar_alto(self, evento):
        alto = evento.height + 2 * self.pad
        if int(float(self.cget("height"))) != alto:
            self.configure(height=alto)

    def _dibujar(self):
        self.delete("fondo")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 4 or h < 4:
            return
        rect_redondeado(self, 1, 1, w - 1, h - 1, self.radio, fill=self.color,
                        outline=self.color_borde, tags="fondo")
        self.tag_lower("fondo")


class Boton(tk.Canvas):
    """Botón con esquinas redondeadas y efecto al pasar el mouse."""

    ESTILOS = {
        "primario": ("acento", "acento_tinta", "acento_hover"),
        "secundario": ("tarjeta2", "texto", "borde"),
        "peligro": ("alto_fondo", "alto", "#4d1a2f"),
        "fantasma": (None, "suave", "tarjeta2"),
    }

    def __init__(self, padre, texto, comando=None, estilo="secundario", alto=40,
                 ancho=None, tam=10, fondo_padre=None):
        self.fondo_padre = fondo_padre or padre.cget("bg")
        self.fuente = tkfont.Font(family=FUENTE, size=tam, weight="bold")
        self.texto = texto
        self.ancho_fijo = ancho
        ancho_real = px(ancho) if ancho else self.fuente.measure(texto) + px(40)
        super().__init__(padre, width=ancho_real, height=px(alto), bg=self.fondo_padre,
                         highlightthickness=0, bd=0, cursor="hand2")
        self.comando = comando
        self.estilo = estilo
        self.habilitado = True
        self._hover = False
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.bind("<ButtonRelease-1>", self._clic)
        self.bind("<Configure>", lambda e: self._dibujar())
        self._dibujar()

    def _color(self, clave):
        if clave is None:
            return self.fondo_padre
        return COLORES.get(clave, clave)

    def _dibujar(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w <= 1:
            w, h = int(self.cget("width")), int(self.cget("height"))
        fondo, tinta, hover = self.ESTILOS[self.estilo]
        relleno = self._color(hover if self._hover and self.habilitado else fondo)
        color_texto = self._color(tinta)
        if not self.habilitado:
            relleno = COLORES["tarjeta2"] if fondo else self.fondo_padre
            color_texto = COLORES["tenue"]
        rect_redondeado(self, 1, 1, w - 1, h - 1, px(10), fill=relleno, outline=relleno)
        self.create_text(w / 2, h / 2, text=self.texto, fill=color_texto, font=self.fuente)

    def _set_hover(self, valor):
        self._hover = valor
        self._dibujar()

    def _clic(self, _evento):
        if self.habilitado and self.comando and self._hover:
            self.comando()

    def configurar(self, texto=None, habilitado=None, estilo=None):
        if texto is not None and texto != self.texto:
            self.texto = texto
            if not self.ancho_fijo:
                self.configure(width=self.fuente.measure(texto) + px(40))
        if habilitado is not None:
            self.habilitado = habilitado
            self.configure(cursor="hand2" if habilitado else "arrow")
        if estilo is not None:
            self.estilo = estilo
        self._dibujar()


class Chip(tk.Canvas):
    """Filtro seleccionable en forma de píldora (Todas / Alto / Medio / Bajo)."""

    def __init__(self, padre, texto, comando, color=None):
        self.fuente = tkfont.Font(family=FUENTE, size=9, weight="bold")
        self.texto = texto
        self.color = color
        self.activo = False
        super().__init__(padre, height=px(30), width=self.fuente.measure(texto) + px(34),
                         bg=padre.cget("bg"), highlightthickness=0, bd=0, cursor="hand2")
        self.comando = comando
        self.bind("<ButtonRelease-1>", lambda e: self.comando())
        self._dibujar()

    def _dibujar(self):
        self.delete("all")
        w, h = int(self.cget("width")), int(self.cget("height"))
        if self.activo:
            fondo, tinta, borde = COLORES["texto"], COLORES["fondo"], COLORES["texto"]
        else:
            fondo, tinta, borde = COLORES["fondo"], COLORES["suave"], COLORES["borde"]
        rect_redondeado(self, 1, 1, w - 1, h - 1, h / 2, fill=fondo, outline=borde)
        x = w / 2
        if self.color:
            r = px(4)
            x += px(5)
            self.create_oval(px(13) - r, h / 2 - r, px(13) + r, h / 2 + r,
                             fill=self.color, outline=self.color)
        self.create_text(x, h / 2, text=self.texto, fill=tinta, font=self.fuente)

    def configurar(self, texto=None, activo=None):
        if texto is not None:
            self.texto = texto
            extra = px(44) if self.color else px(34)
            self.configure(width=self.fuente.measure(texto) + extra)
        if activo is not None:
            self.activo = activo
        self._dibujar()


class TarjetaDato(tk.Canvas):
    """Tarjeta con un número grande y una etiqueta (archivos revisados, riesgo alto…)."""

    def __init__(self, padre, etiqueta, color, valor="—"):
        super().__init__(padre, height=px(104), bg=padre.cget("bg"), highlightthickness=0, bd=0)
        self.etiqueta, self.color, self.valor = etiqueta, color, valor
        self.bind("<Configure>", lambda e: self._dibujar())

    def _dibujar(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 10:
            return
        rect_redondeado(self, 1, 1, w - 1, h - 1, px(16), fill=COLORES["tarjeta"],
                        outline=COLORES["borde"])
        r = px(5)
        self.create_oval(px(20) - r, px(26) - r, px(20) + r, px(26) + r,
                         fill=self.color, outline=self.color)
        self.create_text(px(34), px(26), text=self.etiqueta, anchor="w",
                         fill=COLORES["suave"], font=F(9, "bold"))
        self.create_text(px(18), px(66), text=self.valor, anchor="w",
                         fill=COLORES["texto"], font=F(24, "bold"))

    def poner(self, valor):
        self.valor = valor
        self._dibujar()


class BarraProgreso(tk.Canvas):
    def __init__(self, padre, alto=8):
        super().__init__(padre, height=px(alto), bg=padre.cget("bg"), highlightthickness=0, bd=0)
        self.fraccion = 0.0
        self.bind("<Configure>", lambda e: self._dibujar())

    def _dibujar(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 4:
            return
        rect_redondeado(self, 0, 0, w, h, h / 2, fill=COLORES["borde"], outline=COLORES["borde"])
        lleno = max(h, w * self.fraccion) if self.fraccion > 0 else 0
        if lleno:
            rect_redondeado(self, 0, 0, lleno, h, h / 2, fill=COLORES["acento"],
                            outline=COLORES["acento"])

    def poner(self, fraccion):
        self.fraccion = max(0.0, min(1.0, fraccion))
        self._dibujar()


class AnilloEstado(tk.Canvas):
    """Anillo grande del panel principal: estado del equipo o progreso del escaneo."""

    def __init__(self, padre, tam=196):
        self.tam = px(tam)
        super().__init__(padre, width=self.tam, height=self.tam, bg=padre.cget("bg"),
                         highlightthickness=0, bd=0)
        self.modo = "inicial"
        self.fraccion = 0.0
        self.etiqueta = "analizado"
        self._angulo = 0
        self._animando = False
        self.dibujar()

    def estado(self, modo):
        """modo: inicial | protegido | atencion | buscando | progreso"""
        self.modo = modo
        if modo == "buscando" and not self._animando:
            self._animando = True
            self._girar()
        elif modo != "buscando":
            self._animando = False
        self.dibujar()

    def progreso(self, fraccion, etiqueta="analizado"):
        self.fraccion = fraccion
        self.etiqueta = etiqueta
        if self.modo != "progreso":
            self.estado("progreso")
        else:
            self.dibujar()

    def _girar(self):
        if not self._animando:
            return
        self._angulo = (self._angulo - 9) % 360
        self.dibujar()
        self.after(30, self._girar)

    def dibujar(self):
        self.delete("all")
        t = self.tam
        g = px(12)
        m = g / 2 + px(4)
        c = COLORES
        color = {"protegido": c["acento"], "atencion": c["alto"]}.get(self.modo, c["acento"])

        for i, alfa in enumerate((c["tarjeta2"], c["tarjeta"])):
            d = px(14) + i * px(6)
            self.create_oval(m + d, m + d, t - m - d, t - m - d, outline=alfa, width=px(2))
        self.create_oval(m, m, t - m, t - m, outline=c["borde"], width=g)

        if self.modo == "progreso":
            ext = -359.9 * self.fraccion
            if ext:
                self.create_arc(m, m, t - m, t - m, start=90, extent=ext, style="arc",
                                outline=c["acento"], width=g)
            self.create_text(t / 2, t / 2 - px(8), text=f"{int(self.fraccion * 100)}%",
                             fill=c["texto"], font=F(26, "bold"))
            self.create_text(t / 2, t / 2 + px(26), text=self.etiqueta,
                             fill=c["suave"], font=F(9))
        elif self.modo == "buscando":
            self.create_arc(m, m, t - m, t - m, start=self._angulo, extent=80, style="arc",
                            outline=c["acento"], width=g)
            dibujar_escudo(self, t / 2, t / 2, t * 0.34, c["tarjeta2"], simbolo=None)
        else:
            if self.modo in ("protegido", "atencion"):
                self.create_arc(m, m, t - m, t - m, start=90, extent=-359.9, style="arc",
                                outline=color, width=g)
            simbolo = "alerta" if self.modo == "atencion" else "check"
            relleno = color if self.modo != "inicial" else c["tarjeta2"]
            tinta = c["fondo"] if self.modo != "inicial" else c["acento"]
            dibujar_escudo(self, t / 2, t / 2, t * 0.36, relleno, simbolo, tinta)


class LucesSemaforo(tk.Canvas):
    """Copia en pantalla de los tres LEDs del Arduino (verde, amarillo, rojo)."""

    ORDEN = ("VERDE", "AMARILLO", "ROJO")

    def __init__(self, padre, diametro=18):
        self.d, self.sep, self.m = px(diametro), px(8), px(8)
        ancho = 2 * self.m + 3 * self.d + 2 * self.sep
        super().__init__(padre, width=ancho, height=self.d + 2 * self.m, bg=padre.cget("bg"),
                         highlightthickness=0, bd=0)
        self.color = "APAGADO"
        self._dibujar()

    def _dibujar(self):
        self.delete("all")
        w, h = int(self.cget("width")), int(self.cget("height"))
        rect_redondeado(self, 1, 1, w - 1, h - 1, h / 2, fill="#070b16", outline=COLORES["borde"])
        d = self.d
        for i, clave in enumerate(self.ORDEN):
            x, y = self.m + i * (d + self.sep), self.m
            encendido, apagado, brillo = COLORES_LED[clave]
            if clave == self.color:
                g = px(4)
                self.create_oval(x - g, y - g, x + d + g, y + d + g, fill=apagado, outline="")
                self.create_oval(x, y, x + d, y + d, fill=encendido, outline=encendido)
                b = d * 0.3
                self.create_oval(x + d * 0.2, y + d * 0.16, x + d * 0.2 + b, y + d * 0.16 + b,
                                 fill=brillo, outline="")
            else:
                self.create_oval(x, y, x + d, y + d, fill=apagado, outline=apagado)

    def poner(self, color):
        if color != self.color:
            self.color = color
            self._dibujar()


class ItemNavegacion(tk.Frame):
    """Elemento de la barra lateral con indicador y contador."""

    def __init__(self, padre, texto, comando):
        super().__init__(padre, bg=COLORES["lateral"], cursor="hand2")
        self.comando = comando
        self.activo = False
        self.indicador = tk.Frame(self, width=px(4), bg=COLORES["lateral"])
        self.indicador.pack(side="left", fill="y")
        self.etiqueta = tk.Label(self, text=texto, anchor="w", font=F(11),
                                 bg=COLORES["lateral"], fg=COLORES["suave"],
                                 padx=px(18), pady=px(11))
        self.etiqueta.pack(side="left", fill="x", expand=True)
        self.contador = tk.Label(self, text="", font=F(9, "bold"), bg=COLORES["lateral"],
                                 fg=COLORES["fondo"], padx=px(7))
        for w in (self, self.etiqueta, self.contador):
            w.bind("<Enter>", lambda e: self._pintar(True))
            w.bind("<Leave>", lambda e: self._pintar(False))
            w.bind("<Button-1>", lambda e: self.comando())

    def _pintar(self, hover=False):
        fondo = COLORES["tarjeta"] if (self.activo or hover) else COLORES["lateral"]
        for w in (self, self.etiqueta):
            w.configure(bg=fondo)
        self.indicador.configure(bg=COLORES["acento"] if self.activo else fondo)
        self.etiqueta.configure(fg=COLORES["texto"] if self.activo else COLORES["suave"],
                                font=F(11, "bold") if self.activo else F(11))
        if self.contador.winfo_ismapped():
            self.contador.configure(bg=self.contador.cget("bg"))

    def activar(self, valor):
        self.activo = valor
        self._pintar()

    def poner_contador(self, n, color=None):
        if n:
            self.contador.configure(text=str(n), bg=color or COLORES["acento"])
            self.contador.pack(side="right", padx=(0, px(14)))
        else:
            self.contador.pack_forget()


class _Dialogo(tk.Toplevel):
    def __init__(self, root, titulo, mensaje, botones, peligro=False, opciones=()):
        super().__init__(root)
        self.resultado = None
        self.withdraw()
        self.title(titulo)
        self.configure(bg=COLORES["tarjeta"])
        self.resizable(False, False)
        self.transient(root)

        marco = tk.Frame(self, bg=COLORES["tarjeta"], padx=px(28), pady=px(24))
        marco.pack(fill="both", expand=True)
        franja = tk.Frame(marco, bg=COLORES["alto"] if peligro else COLORES["acento"],
                          height=px(4), width=px(48))
        franja.pack(anchor="w", pady=(0, px(14)))
        tk.Label(marco, text=titulo, font=F(14, "bold"), bg=COLORES["tarjeta"],
                 fg=COLORES["texto"], anchor="w").pack(fill="x")
        tk.Label(marco, text=mensaje, font=F(10), bg=COLORES["tarjeta"], fg=COLORES["suave"],
                 justify="left", wraplength=px(420), anchor="w").pack(fill="x", pady=(px(8), px(22)))
        if opciones:
            lista = tk.Frame(marco, bg=COLORES["tarjeta"])
            lista.pack(fill="x", pady=(0, px(18)))
            for texto, valor in opciones:
                Boton(lista, texto, lambda v=valor: self._cerrar(v), alto=40,
                      ancho=420).pack(fill="x", pady=(0, px(8)))
        fila = tk.Frame(marco, bg=COLORES["tarjeta"])
        fila.pack(fill="x")
        for texto, valor, estilo in reversed(botones):
            Boton(fila, texto, lambda v=valor: self._cerrar(v), estilo=estilo,
                  alto=38).pack(side="right", padx=(px(8), 0))

        self.protocol("WM_DELETE_WINDOW", lambda: self._cerrar(None))
        self.bind("<Escape>", lambda e: self._cerrar(None))
        self.update_idletasks()
        x = root.winfo_rootx() + (root.winfo_width() - self.winfo_reqwidth()) // 2
        y = root.winfo_rooty() + (root.winfo_height() - self.winfo_reqheight()) // 3
        self.geometry(f"+{max(0, x)}+{max(0, y)}")
        barra_titulo_oscura(self)
        self.deiconify()
        self.grab_set()
        self.focus_set()
        self.wait_window()

    def _cerrar(self, valor):
        self.resultado = valor
        self.grab_release()
        self.destroy()


def confirmar(root, titulo, mensaje, si="Aceptar", no="Cancelar", peligro=False):
    estilo_si = "peligro" if peligro else "primario"
    d = _Dialogo(root, titulo, mensaje, [(no, False, "secundario"), (si, True, estilo_si)], peligro)
    return bool(d.resultado)


def avisar(root, titulo, mensaje, peligro=False):
    _Dialogo(root, titulo, mensaje, [("Entendido", True, "primario")], peligro)


def elegir(root, titulo, mensaje, opciones, no="Cancelar"):
    """Muestra una lista de opciones [(texto, valor)]. Devuelve el valor elegido o None."""
    d = _Dialogo(root, titulo, mensaje, [(no, None, "secundario")], opciones=opciones)
    return d.resultado


class Notificacion:
    """Mensaje flotante breve en la esquina inferior derecha."""

    def __init__(self, root):
        self.root = root
        self.marco = None
        self._id = None

    def mostrar(self, texto, tipo="ok", segundos=3.5):
        if self.marco is not None:
            self.marco.destroy()
            if self._id:
                self.root.after_cancel(self._id)
        color = {"ok": COLORES["acento"], "error": COLORES["alto"],
                 "aviso": COLORES["medio"]}.get(tipo, COLORES["acento"])
        self.marco = tk.Frame(self.root, bg=COLORES["tarjeta2"], highlightthickness=1,
                              highlightbackground=COLORES["borde"])
        tk.Frame(self.marco, bg=color, width=px(4)).pack(side="left", fill="y")
        tk.Label(self.marco, text=texto, bg=COLORES["tarjeta2"], fg=COLORES["texto"],
                 font=F(10), padx=px(16), pady=px(12), wraplength=px(360),
                 justify="left").pack(side="left")
        self.marco.place(relx=1.0, rely=1.0, x=-px(24), y=-px(24), anchor="se")
        self.marco.lift()
        self._id = self.root.after(int(segundos * 1000), self._ocultar)

    def _ocultar(self):
        if self.marco is not None:
            self.marco.destroy()
            self.marco = None


def preparar_dpi():
    """Texto nítido en pantallas con escala (Windows). Debe llamarse antes de crear Tk()."""
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass


def barra_titulo_oscura(ventana):
    """Barra de título oscura en Windows 10/11."""
    try:
        import ctypes
        ventana.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(ventana.winfo_id())
        valor = ctypes.c_int(1)
        for atributo in (20, 19):
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(
                    hwnd, atributo, ctypes.byref(valor), ctypes.sizeof(valor)) == 0:
                break
    except Exception:
        pass
