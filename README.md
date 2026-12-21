# Transpilador

**Fábrica de herramientas en español.**

Le pides una herramienta con tus palabras y te la crea: un programa que
funciona solo, con su menú, sus ajustes y su modo automático, guardado en la
carpeta `herramientas`. Antes de guardarla te dice lo que hará y te pregunta si
quieres verla funcionar.

```text
herramienta> organiza mis descargas por tipo
✔ Organizar descargas  (organizar_descargas.py)
  Cuándo: Cuando la pones en marcha
  Lo que hace:
    1. Mira los archivos de Descargas.
    2. Pone cada uno en una carpeta según su tipo (Imágenes, Documentos, Vídeos...).
  Hace cambios: antes de lo que no se puede deshacer, pregunta (y con --simulacro dice lo que haría).
¿Quieres ver una prueba antes de guardarla? (s/n) n
Guardada en herramientas/organizar_descargas.py
Para usarla: python3 herramientas/organizar_descargas.py
```

Todo es código propio, también lo que entiende tus pedidos: funciona sin
internet y no usa modelos, APIs ni servicios de nadie que te los puedan quitar.
Las herramientas que crea tampoco: solo necesitan Python 3.8 o más nuevo.

## Instalación

### Probar sin instalar nada

```bash
git clone https://github.com/anonymousxxz/transpilador
```

```bash
cd transpilador
```

```bash
./transpilador
```

### Instalar el comando `transpilador`

Desde la carpeta del proyecto (no necesita `sudo`):

```bash
./instalar.sh
```

Crea el comando en `~/.local/bin` (en Termux, en `$PREFIX/bin`). Si esa carpeta
no está en tu `PATH`, el instalador te dice exactamente qué copiar. Para
quitarlo: `./instalar.sh --desinstalar`.

También se puede instalar con `pipx`:

```bash
pipx install git+https://github.com/anonymousxxz/transpilador
```

> **Termux (Android):** instala antes git y Python con `pkg install git python`.
>
> **Windows:** úsalo dentro de WSL (el Linux de Windows).

## Cómo se usa

Abre la fábrica y pide herramientas, una detrás de otra:

```bash
transpilador
```

O pide una directamente:

```bash
transpilador avísame si la batería baja del 20%
```

Cada pedido se entiende solo, desde cero: no se acuerda de los anteriores. Si
algo no lo entiende, te dice qué parte y cómo pedirlo. Dentro de la fábrica,
«ayuda» enseña todo lo que sabe hacer, «lista» tus herramientas y «salir»
termina.

### La prueba antes de guardarla

Antes de guardar la herramienta te pregunta si quieres ver una prueba:

- Si dices que **sí**, la pone en marcha tal cual, con su menú. Cuando termina
  (o la paras con Ctrl+C), te pregunta si te la quedas. Si dices que sí, se
  guarda en `herramientas` con lo que haya creado al probarla (sus ajustes, su
  registro...). Si dices que no, se borra y no queda nada.
- Si dices que **no**, se guarda directamente.

Si no hay nadie delante para contestar (por ejemplo, en un script), se guarda
sin preguntar. Con `--sin-prueba`, también.

### Qué herramientas sabe crear

Las que se montan con estas piezas, juntándolas en el orden que digas (con
comas, «y», «luego»...):

- **Archivos:** elegirlos por carpeta, tipo, tamaño, fecha o nombre; moverlos,
  copiarlos, borrarlos (a la papelera), cambiarles el nombre, organizarlos por
  tipo o fecha, comprimirlos y descomprimirlos; copias de seguridad, carpetas
  iguales, archivos repetidos, los más grandes, carpetas vacías, lo que ocupa
  una carpeta, las líneas nuevas de un registro...
- **Datos y textos:** buscar un texto (también dentro de PDF, Word y
  LibreOffice), contar líneas y palabras, sacar correos, webs, teléfonos o
  fechas, cambiar un texto por otro, juntar archivos, convertir CSV y JSON,
  sumas y medias de un CSV...
- **El ordenador:** procesador, memoria, disco, batería, temperatura, los
  programas que más gastan, abrir y cerrar programas, apagar, reiniciar o
  bloquear, vaciar la papelera...
- **Internet y la red:** si una web funciona, si cambia, si aparece un texto,
  el precio de algo, sus titulares y enlaces, descargar archivos, ping, puertos
  abiertos, los aparatos conectados a tu red...
- **Tiempo:** recordatorios, alarmas, temporizadores, cuántos días faltan, la
  hora.
- **Enseñar, guardar y avisar:** en la pantalla, en un CSV o un archivo de
  texto, con una notificación y un pitido, o en voz alta.

Y **cuándo** lo hacen: «cada 5 minutos», «a las 22:00», «de lunes a viernes»,
«cuando llegue un archivo a descargas», «dentro de una hora», «hasta que...».
Con «sin preguntar» no piden permiso.

También crea programas completos (calculadora, generador de contraseñas,
reloj, pomodoro, servidor web, lista de tareas, agenda, juegos como el
ahorcado, el tres en raya o adivina el número) y los que describes: «un
programa que pida dos números y muestre la suma».

Todas las piezas, con ejemplos de cómo pedirlas, están en
[docs/HERRAMIENTAS.md](docs/HERRAMIENTAS.md). Algunos pedidos y lo que crean:

<!-- herramientas: cada pedido de esta tabla da justo esa herramienta (tests/test_readme.py) -->
| Pides | Te crea |
|---|---|
| `organiza mis descargas por tipo` | `organizar_descargas.py` |
| `cada vez que llegue un pdf a descargas, muévelo a documentos` | `mover_a_documentos.py` |
| `haz una copia de seguridad de documentos cada día a las 22:00 en /media/usb/copias` | `copia_de_seguridad_documentos.py` |
| `busca las fotos repetidas en imágenes y mándalas a la papelera` | `borrar_duplicados_imagenes.py` |
| `convierte las imágenes png de escritorio a jpg` | `convertir_a_jpg.py` |
| `busca la palabra "factura" en los pdf de documentos` | `buscar_texto.py` |
| `saca los correos de los txt de la carpeta clientes y guárdalos en correos.csv` | `extraer_emails.py` |
| `avísame si la batería baja del 20%` | `vigilar_bateria.py` |
| `cada 5 minutos apunta la memoria usada en memoria.csv` | `vigilar_memoria.py` |
| `comprueba cada 5 minutos si https://mi-web.es funciona y avísame si se cae` | `vigilar_web.py` |
| `vigila el precio de https://tienda.example.com/tele y avísame si baja de 300` | `vigilar_precio.py` |
| `vigila el archivo servidor.log y avísame cuando aparezca "ERROR"` | `vigilar_servidor_log.py` |
| `recuérdame beber agua cada hora` | `recordar_beber_agua.py` |
| `una alarma a las 7:30 de lunes a viernes que diga "levántate"` | `recordar_levantate.py` |
| `un temporizador de 25 minutos` | `temporizador.py` |
| `una calculadora` | `calculadora.py` |
| `el juego del ahorcado` | `ahorcado.py` |
| `un programa que pida dos números y muestre la suma` | `suma.py` |
<!-- /herramientas -->

### Cómo son las herramientas

Cada una es un archivo `.py` que funciona solo, sin instalar nada más:

```bash
python3 herramientas/organizar_descargas.py
```

- Sin nada detrás, enseña un **menú**: hacerlo ahora, que lo haga solo,
  probar sin tocar nada, cambiar los ajustes, ver lo que ha hecho...
- La primera vez te pregunta lo que no le dijiste (por ejemplo, qué carpeta) y
  lo **guarda** para la próxima.
- Con `--auto` lo hace sola, sin preguntar nada: cada cierto tiempo, a su hora
  o vigilando una carpeta, según lo que pediste. Con `--una-vez`, lo hace una
  vez y termina. Con `--programar`, se pone en marcha sola cuando toca.
- Con `--simulacro` dice lo que haría, sin tocar nada.
- Antes de lo que no se puede deshacer (borrar para siempre, cerrar programas,
  apagar...) **pregunta**. Lo que borra va a la papelera. Para que en
  automático no pregunte, añade `--si` (o pídela «sin preguntar»).
- **Avisa** con una notificación, un pitido y un mensaje, y apunta lo que hace
  en su registro.
- `--ayuda` enseña todas sus opciones.

### Dónde se guardan

En la carpeta `herramientas` de donde estés. Para usar otra:
`--carpeta ~/mis-herramientas`, o la variable `TRANSPILADOR_HERRAMIENTAS`.
Nunca se pisa una herramienta: si ya hay una con ese nombre, la nueva acaba en
`_2`, `_3`...

### Lo que tienes que saber

- Entiende con reglas escritas a mano, no con un modelo. Si pides algo que no
  encaja con sus piezas, te dice qué parte no ha entendido y cómo pedirlo.
- Para convertir imágenes, audio, vídeo o documentos de oficina usa programas
  gratuitos que tengas instalados (ImageMagick, ffmpeg o LibreOffice); si falta
  alguno, la herramienta te dice cuál. Leer PDF, Word y LibreOffice lo hace
  sola.
- Para hablar en voz alta usa la voz del ordenador (en Linux hace falta
  `espeak-ng`).
- No maneja las ventanas de otros programas (pulsar botones de otra
  aplicación).
- Para lo que va por internet usa las direcciones que tú le das: no se conecta
  a servicios de nadie por su cuenta.

## El español telegráfico

Por dentro, la fábrica escribe los programas que describes con un español de
frases cortas, como en un telegrama, que se convierte en Python. También lo
puedes usar tú: está explicado en [docs/LENGUAJE.md](docs/LENGUAJE.md), y todo
lo que sabe decir, en el [diccionario](docs/DICCIONARIO.md).

## Licencia

Todos los derechos reservados. Puedes usar el transpilador gratis, pero no
modificarlo ni redistribuirlo sin permiso: lee la [licencia](LICENSE).
