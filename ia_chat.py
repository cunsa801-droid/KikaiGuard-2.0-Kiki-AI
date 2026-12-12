import re
import math
import random
import difflib
import unicodedata
from collections import Counter

NO_ENTIENDE = 0.40
DUDA = 0.62

INTENCIONES = {
    "saludo": ("Saludar", [
        "hola", "hola como vas", "buenos dias", "buenas tardes", "buenas noches", "buenas",
        "hey", "saludos", "que mas", "quiubo", "hola hola", "hola kiki que mas",
    ]),
    "como_estas": ("Cómo está Kiki", [
        "como estas", "como te sientes", "como te va", "todo bien", "como vas",
        "estas bien", "como amaneciste", "que tal estas",
    ]),
    "quien_eres": ("Quién es Kiki", [
        "quien eres", "que eres", "como te llamas", "cual es tu nombre", "presentate",
        "que haces", "y tu que haces", "para que sirves", "que puedes hacer", "quien te creo",
        "quien te hizo", "de donde saliste",
    ]),
    "nivel": ("Su nivel", [
        "que nivel tienes", "que tan inteligente eres", "eres inteligente", "cuanto sabes",
        "que rango tienes", "eres avanzada", "cual es tu nivel", "eres muy lista",
    ]),
    "precision": ("Cuánto acierta", [
        "cuantas veces aciertas", "te equivocas mucho", "cuantos errores tienes",
        "que tan buena eres detectando", "cual es tu precision", "fallas mucho",
        "cuantas veces has fallado", "como te fue en el examen", "que nota sacaste",
    ]),
    "revisar": ("Revisar un archivo", [
        "revisa un archivo", "analiza este archivo", "mira este archivo",
        "es peligroso este archivo", "quiero revisar un archivo", "escanea un archivo",
        "revisa algo", "dime si un archivo es seguro", "examina un archivo",
    ]),
    "escaneo": ("El último escaneo", [
        "que encontro el escaneo", "hay virus en mi computador", "cuantas amenazas hay",
        "como salio el ultimo escaneo", "resultado del escaneo", "mi computador esta seguro",
        "encontraste algo", "que encontro kikaiguard", "hay amenazas", "estoy protegido",
    ]),
    "peor": ("La amenaza más grave", [
        "cual es el archivo mas peligroso", "cual es la peor amenaza", "que archivo es el mas grave",
        "el mas peligroso", "cual es la amenaza mas grave", "que es lo mas peligroso que encontraste",
    ]),
    "consejo": ("Un consejo", [
        "dame un consejo", "como me protejo", "como evito los virus", "que debo hacer para estar seguro",
        "recomiendame algo", "tips de seguridad", "como cuido mi computador", "un consejo",
    ]),
    "virus": ("Qué es un virus", [
        "que es un virus", "que es malware", "que hace un virus", "explicame que es un virus",
        "como funciona un virus", "que es un virus informatico", "para que sirve un virus",
    ]),
    "doble_ext": ("La doble extensión", [
        "que es la doble extension", "que es un archivo disfrazado", "por que un pdf puede ser exe",
        "que significa pdf exe", "que es una extension", "como se disfraza un virus",
    ]),
    "usb": ("Virus de USB", [
        "que es un virus de usb", "que es autorun", "como se contagia una usb",
        "virus de accesos directos", "mi usb tiene virus", "por que escanear la memoria usb",
    ]),
    "ia": ("Cómo funciona Kiki", [
        "que es una inteligencia artificial", "como aprendes", "como funcionas", "como piensas",
        "que es una neurona artificial", "como te entrenaron", "eres una ia", "como sabes si es peligroso",
        "que es aprendizaje automatico",
    ]),
    "semaforo": ("Las luces del Arduino", [
        "prende la luz roja", "enciende el led verde", "pon la luz amarilla", "apaga las luces",
        "prueba las luces", "prende el semaforo", "enciende la luz", "luz verde", "luz roja",
        "luz amarilla", "prende el led", "apaga el arduino", "prueba el arduino", "apaga la luz",
        "apaga todo", "enciende el rojo", "pon el verde", "prende el amarillo",
    ]),
    "examen": ("Presentar el examen", [
        "haz el examen", "quiero ver el examen", "ponte a prueba", "presenta el examen",
        "evaluate", "haz la prueba", "empieza el examen",
    ]),
    "chiste": ("Un chiste", [
        "cuentame un chiste", "dime algo gracioso", "hazme reir", "un chiste", "sabes chistes",
        "otro chiste",
    ]),
    "gracias": ("Agradecer", [
        "gracias", "muchas gracias", "mil gracias", "excelente", "muy bien", "buen trabajo", "genial", "te quiero",
        "eres la mejor",
    ]),
    "fuera": ("Otra cosa (no es de mis temas)", [
        "cual es la capital de francia", "cuanto es dos mas dos", "quien gano el partido",
        "que hora es", "como esta el clima", "cual es tu comida favorita", "quien es el presidente",
        "hazme la tarea", "cuanto cuesta un celular",
    ]),
    "despedida": ("Despedirse", [
        "adios", "chao", "chao chao", "hasta luego", "nos vemos", "bye", "me voy", "hasta manana",
        "chao nos vemos", "me tengo que ir",
    ]),
}
NOMBRE_INTENCION = {k: v[0] for k, v in INTENCIONES.items()}

VACIAS = {"el", "la", "los", "las", "un", "una", "unos", "unas", "de", "del", "al", "y", "o",
          "a", "en", "me", "mi", "mis", "tu", "tus", "te", "se", "lo", "le", "les", "con", "su",
          "sus", "kiki", "oye", "porfa", "favor", "porfavor", "ya", "eso", "esto", "este", "esta",
          "pues", "bueno", "para", "ahora", "si"}

SALUDOS = [
    "¡Hola! Soy Kiki, la IA de KikaiGuard. Pregúntame por tus archivos o pídeme que revise uno.",
    "¡Hola! Lista para aprender algo nuevo.",
    "¡Hola! Recuerda que soy de rango bajo: si me equivoco, enséñame.",
]
COMO_ESTOY = [
    "¡Bien! Con los circuitos tranquilos.",
    "Un poco confundida con tantas extensiones de archivo, pero bien.",
    "Bien, aprendiendo. Ya llevo {revisados} respuestas sobre archivos.",
]
CONSEJOS = [
    "Activa «Mostrar extensiones de archivo» en el Explorador: así ves si una «foto» en realidad "
    "termina en .exe.",
    "Descarga programas solo desde su página oficial. Los «crack» y los «gratis full» casi siempre "
    "traen sorpresas.",
    "Antes de abrir una memoria USB, escanéala con KikaiGuard.",
    "Si te llega por WhatsApp o por correo un archivo que no esperabas, pregúntale primero a quien "
    "te lo mandó.",
    "Mantén Windows y el antivirus actualizados: muchas actualizaciones tapan huecos de seguridad.",
    "Nunca compartas tus contraseñas, ni siquiera conmigo.",
]
CHISTES = [
    "¿Por qué el computador fue al médico? Porque tenía un virus… y no era gripa.",
    "¿Qué le dijo el .exe al .pdf? «Deja de copiarme el disfraz».",
    "Soy tan de rango bajo que una vez pensé que una factura de la luz era un virus. Bueno… eso "
    "pasó en mi examen.",
    "Mi contraseña es «incorrecta». Así, cuando la olvido, el computador me la recuerda: «Su "
    "contraseña es incorrecta».",
]
GRACIAS = ["¡Con gusto!", "¡Gracias a ti por enseñarme!",
           "Para eso estoy. Bueno, para eso y para equivocarme de vez en cuando."]
DESPEDIDAS = ["¡Chao! Escanea tus memorias USB.", "¡Hasta luego! Seguiré practicando.",
              "¡Nos vemos! No abras archivos raros mientras no estoy."]
FUERA = [
    "Eso no lo sé: solo sé de archivos, virus y un poquito de mí misma. Soy de rango bajo, ¿recuerdas?",
    "Uy, eso está fuera de mis temas. Pregúntame por tus archivos o por cómo protegerte.",
]
NO_ENTENDI = [
    "Mmm… no entendí. Todavía estoy aprendiendo a hablar.",
    "Eso no lo sé responder. Si me muestras qué querías con «Enséñame qué querías», aprendo.",
    "Mis circuitos se enredaron con esa pregunta. ¿Me la dices de otra forma?",
]

_azar = random.Random()


def _palabras(texto):
    t = unicodedata.normalize("NFD", texto.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"[^a-z0-9 ]+", " ", t)
    return [p for p in t.split() if p not in VACIAS]


def _raiz(p):
    if len(p) > 4 and p.endswith("es") and p[-3] in "rlnd":
        return p[:-2]
    if len(p) > 3 and p.endswith("s"):
        return p[:-1]
    return p


def _fichas(raices):
    return raices + [f"{a}_{b}" for a, b in zip(raices, raices[1:])]


class Chat:
    def __init__(self, aprendidas=()):
        self.aprendidas = [list(f) for f in aprendidas if len(f) == 2 and f[1] in INTENCIONES]
        self._entrenar()

    def _entrenar(self):
        self.conteos = {i: Counter() for i in INTENCIONES}
        for i, (_, frases) in INTENCIONES.items():
            for f in frases:
                self.conteos[i].update(_fichas([_raiz(p) for p in _palabras(f)]))
        for frase, i in self.aprendidas:
            for _ in range(2):
                self.conteos[i].update(_fichas([_raiz(p) for p in _palabras(frase)]))
        self.totales = {i: sum(c.values()) for i, c in self.conteos.items()}
        self.vocab = set()
        for c in self.conteos.values():
            self.vocab.update(c)
        self.vocab_simple = sorted(v for v in self.vocab if "_" not in v)

    def _corregir(self, raiz):
        if raiz in self.vocab:
            return raiz
        parecida = difflib.get_close_matches(raiz, self.vocab_simple, n=1, cutoff=0.8)
        return parecida[0] if parecida else None

    def entender(self, texto):
        raices = [_raiz(p) for p in _palabras(texto)]
        if not raices:
            return {"intencion": None, "confianza": 0.0, "ranking": [], "conocidas": 0, "total": 0}
        corregidas = [self._corregir(r) for r in raices]
        conocidas = [r for r in corregidas if r]
        fichas = [f for f in _fichas(conocidas) if f in self.vocab]
        if not fichas:
            return {"intencion": None, "confianza": 0.0, "ranking": [], "conocidas": 0,
                    "total": len(raices)}
        alfa, v = 0.1, len(self.vocab)
        puntajes = {}
        for i in INTENCIONES:
            total = self.totales[i]
            puntajes[i] = sum(math.log((self.conteos[i][f] + alfa) / (total + alfa * v))
                              for f in fichas)
        mayor = max(puntajes.values())
        exps = {i: math.exp(s - mayor) for i, s in puntajes.items()}
        suma = sum(exps.values())
        ranking = sorted(((e / suma, i) for i, e in exps.items()), reverse=True)
        cobertura = (len(conocidas) / len(raices)) ** 0.5
        prob, mejor = ranking[0]
        return {"intencion": mejor, "confianza": prob * cobertura, "ranking": ranking[:4],
                "conocidas": len(conocidas), "total": len(raices)}

    def aprender(self, frase, intencion):
        if intencion not in INTENCIONES or not _palabras(frase):
            return False
        self.aprendidas.append([frase, intencion])
        self.aprendidas = self.aprendidas[-300:]
        self._entrenar()
        return True


def _plural(n, uno, varios):
    return f"{n} {uno if n == 1 else varios}"


def _luz_pedida(texto):
    t = " ".join(_palabras(texto))
    if "roj" in t:
        return "ROJO"
    if "amarill" in t:
        return "AMARILLO"
    if "verde" in t:
        return "VERDE"
    if "apag" in t:
        return "APAGADO"
    if "prueb" in t or "todas" in t or "semaforo" in t:
        return "PROBAR"
    return None


def responder(intencion, texto, ctx):
    cerebro = ctx.cerebro
    if intencion == "saludo":
        return _azar.choice(SALUDOS), None
    if intencion == "como_estas":
        return _azar.choice(COMO_ESTOY).format(revisados=cerebro.revisados), None
    if intencion == "quien_eres":
        return ("Soy Kiki, la inteligencia artificial de KikaiGuard. Soy de rango bajo: aprendo con "
                "ejemplos, me equivoco a veces y mejoro cuando me corriges. Puedo revisar archivos, "
                "presentar un examen, prender las luces del Arduino y conversar un poco. Nací como parte "
                "del proyecto KikaiGuard."), None
    if intencion == "nivel":
        n = cerebro.nivel()
        return (f"Soy una IA de rango {n['rango']}, nivel {n['numero']} ({n['titulo']}). Aprendí con "
                f"{cerebro.ejemplos_iniciales} ejemplos y llevo "
                f"{_plural(cerebro.lecciones, 'lección extra', 'lecciones extra')}. Me faltan "
                f"{_plural(n['faltan'], 'lección', 'lecciones')} para subir de nivel."), None
    if intencion == "precision":
        if not cerebro.revisados:
            return ("Todavía no he revisado archivos de verdad. Pruébame en «Revisar archivos» o "
                    "ponme el «Examen»."), None
        texto_r = (f"He respondido {_plural(cerebro.revisados, 'vez', 'veces')} sobre archivos: acerté {cerebro.aciertos} "
                   f"y fallé {cerebro.fallos}. Eso es {round(cerebro.precision * 100)} % de aciertos.")
        if cerebro.examenes:
            e = cerebro.examenes[-1]
            texto_r += f" En mi último examen saqué {e['nota']} de {e['total']}."
        return texto_r, None
    if intencion == "revisar":
        return "Claro. Elige el archivo y te digo qué pienso.", "revisar_archivo"
    if intencion == "escaneo":
        res = ctx.resultado_kikai()
        if not res:
            return ("Todavía no veo ningún escaneo de KikaiGuard. Haz uno en la pantalla «Escanear» "
                    "y vuelve a preguntarme."), None
        amenazas = res.get("amenazas") or []
        fecha, total = res.get("fecha", "?"), res.get("total", 0)
        if not amenazas:
            return (f"El último escaneo fue el {fecha}: KikaiGuard revisó {total} archivos y no "
                    f"encontró amenazas. ¡Todo en orden!"), ("luz", "VERDE")
        conteo = Counter(a.get("riesgo") for a in amenazas)
        peor = max(amenazas, key=lambda a: a.get("puntaje", 0))
        luz = "ROJO" if conteo["ALTO"] else "AMARILLO"
        return (f"El último escaneo fue el {fecha}: KikaiGuard revisó {total} archivos y encontró "
                f"{_plural(len(amenazas), 'amenaza', 'amenazas')} ({conteo['ALTO']} de riesgo alto, "
                f"{conteo['MEDIO']} medio y {conteo['BAJO']} bajo). La más grave es "
                f"«{peor.get('nombre', '?')}»."), ("luz", luz)
    if intencion == "peor":
        res = ctx.resultado_kikai()
        amenazas = (res or {}).get("amenazas") or []
        if not amenazas:
            return ("No tengo amenazas para comparar: el último escaneo salió limpio o todavía no "
                    "has escaneado."), None
        peor = max(amenazas, key=lambda a: a.get("puntaje", 0))
        razones = sorted(peor.get("razones") or [], key=lambda r: -r.get("puntos", 0))
        motivo = f" KikaiGuard dice: {razones[0]['texto']}." if razones else ""
        texto_r = (f"La más peligrosa es «{peor.get('nombre', '?')}», con {peor.get('puntaje', 0)} "
                   f"puntos.{motivo}")
        opinion = ctx.opinion(peor.get("ruta", ""))
        if opinion:
            pct = round(opinion["p"] * 100)
            if opinion["dice_peligroso"]:
                texto_r += f" Yo le doy {pct} % de peligro, así que estoy de acuerdo."
            else:
                texto_r += (f" Yo solo le doy {pct} % de peligro… con este me habría equivocado. "
                            "Todavía me falta aprender.")
        luz = "ROJO" if peor.get("riesgo") == "ALTO" else "AMARILLO"
        return texto_r, ("luz", luz)
    if intencion == "consejo":
        return _azar.choice(CONSEJOS), None
    if intencion == "virus":
        return ("Un virus (o malware) es un programa hecho para hacer daño: robar contraseñas, borrar "
                "archivos, espiar o tomar el control del computador. Casi siempre necesita que alguien "
                "lo abra, por eso se disfraza de foto, de PDF o de juego gratis."), None
    if intencion == "doble_ext":
        return ("Es un truco: el archivo se llama, por ejemplo, «Factura.pdf.exe». Si Windows esconde "
                "las extensiones, solo ves «Factura.pdf» y crees que es un documento, pero en realidad "
                "es un programa. KikaiGuard lo detecta, y yo también… casi siempre."), None
    if intencion == "usb":
        return ("Los virus de USB esconden tus carpetas y ponen accesos directos con el mismo nombre. "
                "Cuando haces doble clic, en vez de abrir la carpeta ejecutan un comando. Algunos usan "
                "un archivo autorun.inf para arrancar solos. Por eso conviene escanear la USB antes de "
                "abrirla."), None
    if intencion == "ia":
        return ("Soy una red neuronal de una sola neurona (regresión logística). Miro 19 pistas de "
                "cada archivo: la extensión, el nombre, lo que tiene por dentro y dónde está. Cada "
                "pista tiene un peso; los sumo y, si el total es alto, digo «peligroso». Esos pesos "
                "los aprendí con ejemplos y los ajusto un poquito cada vez que me corriges. Para "
                "entenderte uso otro modelo pequeño (Naive Bayes) que aprendió con frases de ejemplo. "
                "Mis pesos están en «Mi cerebro»."), None
    if intencion == "semaforo":
        luz = _luz_pedida(texto)
        nota = "" if ctx.arduino_conectado() else (" (El Arduino no está conectado, así que la luz "
                                                   "se ve solo en la pantalla.)")
        if luz is None:
            return ("¿Cuál luz? Puedo prender la roja, la amarilla o la verde, apagarlas o "
                    "probarlas todas."), None
        if luz == "PROBAR":
            return "¡Mira el semáforo! Voy a probar las tres luces." + nota, ("luz", "PROBAR")
        if luz == "APAGADO":
            return "Listo, apagué las luces." + nota, ("luz", "APAGADO")
        nombre = {"ROJO": "roja", "AMARILLO": "amarilla", "VERDE": "verde"}[luz]
        return f"Listo, prendí la luz {nombre}." + nota, ("luz", luz)
    if intencion == "examen":
        return "¡Bueno! Voy a presentar el examen. Mira el semáforo.", "examen"
    if intencion == "chiste":
        return _azar.choice(CHISTES), None
    if intencion == "gracias":
        return _azar.choice(GRACIAS), None
    if intencion == "despedida":
        return _azar.choice(DESPEDIDAS), None
    if intencion == "fuera":
        return _azar.choice(FUERA), None
    return _azar.choice(NO_ENTENDI), None


def no_entendi():
    return _azar.choice(NO_ENTENDI)
