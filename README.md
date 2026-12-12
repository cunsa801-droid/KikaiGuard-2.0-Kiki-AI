# KikaiGuard 2.0

Escáner de archivos sospechosos para Windows con interfaz moderna. Detecta programas
disfrazados, scripts peligrosos y virus de USB, **te dice de dónde llegó cada archivo**
y **qué hacer con él**.

## Cómo ejecutarlo

1. Instala Python 3.10 o más reciente desde python.org (marca «Add Python to PATH»).
2. Abre la carpeta `KikaiGuard` y ejecuta:

   ```
   python inicio.py
   ```

Para probarlo sin riesgo, en la pantalla principal usa **«Probar con archivos de
ejemplo»**: crea archivos inofensivos que imitan trucos reales (y algunos normales).

Para el semáforo con Arduino hace falta una sola librería (ver abajo):

```
pip install pyserial
```

## Semáforo con Arduino

KikaiGuard prende un LED según lo que encuentre en cada archivo:

| Luz | Significa | Letra que recibe el Arduino |
|---|---|---|
| 🟢 Verde | Archivo seguro | `V` |
| 🟡 Amarillo | Amenaza media (y también riesgo bajo) | `A` |
| 🔴 Rojo | Amenaza alta | `R` |
| Apagado | Al salir del programa | `N` |

**Montaje** (igual para los tres LEDs): pin del Arduino → resistencia de 220 Ω → pata
larga del LED; pata corta → GND. Pines: verde **9**, amarillo **10**, rojo **11**.

**Pasos**

1. Abre `sketch_arduino/KikaiGuard_semaforo/KikaiGuard_semaforo.ino` en el IDE de Arduino y
   súbelo a la placa. Al encender, los tres LEDs parpadean una vez.
2. **Cierra el Monitor Serie** del IDE (si está abierto, el puerto queda ocupado).
3. Instala pyserial (`pip install pyserial`) y abre KikaiGuard. Busca el Arduino solo;
   en la barra lateral, «Semáforo Arduino» dice «Conectado · COM3» (o el puerto que sea).
4. Usa «Probar luces» para ver verde, amarillo y rojo.

**Cómo se usa durante el escaneo**

- **Escaneos pequeños** (hasta 30 archivos, por ejemplo «Elegir archivo…» o los archivos de
  ejemplo): al terminar, el semáforo muestra los archivos **uno por uno** con su luz, y la
  pantalla dice cuál es. «Omitir recorrido» lo salta.
- **Escaneos grandes**: la luz cambia en vivo con cada archivo; cuando aparece una amenaza se
  queda prendida 1,5 s para que alcances a verla.
- **Varios archivos seguidos con el mismo resultado** (por ejemplo, tres seguros): la luz se
  queda prendida fija, sin apagarse entre uno y otro, también si los revisas de a uno con
  «Elegir archivo…». La pantalla dice cuántos van seguidos.
- **Al terminar**: queda la luz del resultado general (rojo si hay alguna amenaza alta).
- **En «Resultados»**: al hacer clic en un archivo, el semáforo muestra la luz de ese archivo.

Si no hay Arduino, todo funciona igual y el semáforo se ve solo en la pantalla.

**Si ya tienes tu propio sketch** con otras letras o números, cámbialos en `config.py`
(`ARDUINO_COMANDOS`). Ahí también están el puerto (`ARDUINO_PUERTO = "COM3"` si no lo
encuentra solo), la velocidad (`ARDUINO_BAUDIOS`, igual al `Serial.begin()` del sketch) y la
luz para el riesgo bajo (`ARDUINO_COLOR_RIESGO_BAJO`).

## Qué hace

| Función | Detalle |
|---|---|
| Detección por puntaje (0–100) | Doble extensión (`factura.pdf.exe`), carácter invisible RLO, relleno de espacios, contenido que no coincide con la extensión, nombres que imitan procesos de Windows, scripts con órdenes ocultas, accesos directos que lanzan comandos, autorun.inf, archivos ocultos, huellas SHA256 conocidas. |
| Origen del archivo | Lee la «marca de la web» de Windows (Zone.Identifier) y el historial de descargas de Chrome, Edge, Brave, Opera, Vivaldi y Firefox: URL de descarga, página que visitabas, navegador y fecha. Reconoce si llegó por WhatsApp, Telegram, Gmail/Outlook, Discord, Classroom, USB o un comprimido. |
| Análisis del sitio | Avisa si vino de sitios para compartir archivos, acortadores, direcciones IP, dominios baratos o páginas de cracks. |
| Firma digital | Verifica quién firmó el programa (con PowerShell); una firma válida reduce el riesgo. |
| Recomendaciones | Pasos concretos según el tipo de amenaza y su origen, más qué hacer si ya lo abriste. |
| Cuarentena | Mueve los archivos a `cuarentena/` con extensión `.kikai` (no se pueden ejecutar). Se pueden restaurar o eliminar. |
| Lista de seguros | «Es seguro» evita que un archivo vuelva a aparecer. |
| Informes | HTML (para abrir o imprimir) y TXT en `informes/`. |

## Archivos

| Archivo | Para qué sirve |
|---|---|
| `inicio.py` | Interfaz y punto de entrada |
| `componentes.py` | Tema visual y botones, tarjetas, diálogos |
| `deteccion.py` | Motor de detección y puntaje |
| `origen.py` | Origen de los archivos, historial de navegadores, firmas |
| `recomendaciones.py` | Qué hacer con cada amenaza |
| `aislamiento.py` | Cuarentena, restaurar, eliminar |
| `informe.py` | Informes HTML/TXT e historial |
| `config.py` | Carpetas a revisar, reglas, umbrales y ajustes del Arduino |
| `pruebas.py` | Crea archivos de prueba inofensivos |
| `arduino.py` | Conexión con el Arduino y luces del semáforo |
| `sketch_arduino/` | Programa para subir al Arduino (`.ino`) |
| `kiki.py` | Kiki, la IA: ventana con el chat, la revisión de archivos, el examen y su cerebro |
| `ia_cerebro.py` | El cerebro de Kiki: pistas de cada archivo, aprendizaje y examen |
| `ia_chat.py` | El chat de Kiki: entiende frases y le responde |

## Kiki, la IA de rango bajo

Kiki es una inteligencia artificial pequeña que vive dentro de KikaiGuard. No usa
reglas escritas a mano: **aprende con ejemplos**, y por eso a veces se equivoca. Sirve
para mostrar cómo funciona (y cómo falla) una IA de verdad.

**Cómo abrirla:** en KikaiGuard, haz clic en **«Kiki»** en la barra lateral (así comparte
el Arduino con KikaiGuard). También se puede abrir sola con `python kiki.py`.

| Sección | Qué hace |
|---|---|
| Hablar con Kiki | Chat. Debajo de cada respuesta dice qué entendió y qué tan segura estaba. Si no entiende, «Enséñame qué querías» le enseña la frase. Puede contar qué encontró el último escaneo, revisar un archivo y prender las luces del Arduino («prende la luz roja»). |
| Revisar archivos | Kiki adivina si cada archivo es peligroso y lo compara con el detector de KikaiGuard, que hace de profesor. Muestra qué pistas la hicieron sospechar y si fue un falso positivo o un falso negativo. Los botones «Enseñarle…» y «Aprender de todos sus errores» la entrenan. |
| Examen | 12 archivos inofensivos con trampas y su respuesta correcta. El semáforo muestra cada respuesta (verde = seguro, amarillo = duda, rojo = peligroso) y la gráfica muestra la nota de cada intento. |
| Mi cerebro | Los pesos que aprendió para cada una de sus 19 pistas, en rojo (sospecha) o verde (tranquiliza). Las pistas grises todavía no las conoce. |

**Por qué se equivoca (de verdad, no a propósito)**

- Nació con solo 18 ejemplos, así que aprende atajos: cree que todo lo que dice «factura»
  o «premio» es peligroso y no conoce trucos que nunca ha visto (como las imágenes `.iso`).
- Es una sola neurona (regresión logística): suma pistas, pero no entiende el contenido.
- Al aprender algo nuevo a veces olvida otra cosa (en la pantalla aparece «se le dañaron…»).
- El chat usa otro modelo pequeño (Naive Bayes) entrenado con pocas frases: entiende las
  preguntas comunes, pero se confunde con frases nuevas.

**Para mostrarla en una presentación**

1. Ve a **Examen** y pulsa **Empezar examen**. Recién creada, Kiki saca más o menos 7 de 12.
2. Haz clic en las preguntas en rojo para ver la lección y por qué se confundió.
3. Pulsa **Estudiar mis errores** y luego **Repetir examen**. Mejora, pero puede fallar en
   algunas que antes tenía bien. Repite hasta que la gráfica muestre cómo va subiendo.
4. En **Mi cerebro**, muestra cómo cambiaron los pesos.
5. En **Hablar con Kiki**, escribe una pregunta rara para que no entienda y enséñale.
6. Si sacó 12 de 12, prueba **Revisar archivos → Archivos de ejemplo**: con archivos que no
   ha estudiado todavía se equivoca, y eso muestra la diferencia entre memorizar y aprender.

Lo que aprende se guarda en `datos/kiki_memoria.json`. Para empezar de cero (por ejemplo,
antes de la presentación), usa **Reiniciar a Kiki** en «Mi cerebro». Los archivos del examen
se crean en la carpeta `pruebas_ia/` y son inofensivos.

## Personalizar

- **Carpetas del escaneo rápido:** `RUTAS_ESCANEO_RAPIDO` en `config.py`.
- **Huellas de malware:** agrega líneas `hash;nombre` en `datos/hashes_maliciosos.txt`
  (o en `HASHES_MALICIOSOS` de `config.py`).
- **Sensibilidad:** `UMBRAL_ALTO`, `UMBRAL_MEDIO` y `UMBRAL_REPORTE` en `config.py`.

> KikaiGuard detecta señales sospechosas; no reemplaza a un antivirus completo como
> Microsoft Defender. Úsalo como una segunda revisión.
