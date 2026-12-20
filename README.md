# Transpilador

**Habla con tu terminal en español.**

Escribe lo que quieres hacer, con tus palabras, y la máquina lo entiende y lo
hace. Sin aprender órdenes raras: solo español, en frases cortas, como si
contaras una historia en un telegrama.

```text
(es) ana@portatil:~$ ver archivos
Descargas  Documentos  proyecto
(es) ana@portatil:~$ entra en proyecto
(es) ana@portatil:~/proyecto$ ver archivos
saludo.py
(es) ana@portatil:~/proyecto$ ejecuta saludo.py
¡Hola, mundo!
(es) ana@portatil:~/proyecto$ crea la carpeta web, entra en ella y crea index.html
(es) ana@portatil:~/proyecto/web$ dónde estoy
/home/ana/proyecto/web
```

## ¿Para qué?

Mucha gente se queda atascada en la terminal no por falta de ideas, sino por no
saber «el idioma». Aquí el idioma deja de ser la barrera: dices **qué** quieres
hacer y se hace. Así te puedes concentrar en lo importante: entender cómo
funcionan las cosas y resolver problemas, que es lo que de verdad hace bueno a
un *hacker* (en el sentido original de la palabra: alguien curioso que aprende
cómo funcionan los sistemas y construye cosas con ellos).

- Solo escribes en español. El transpilador traduce por dentro y nunca te
  enseña código.
- Puedes contar varias cosas seguidas en una línea, como una historia.
- Puedes programar en español telegráfico: «para cada n de 1 a 5 muestra n».
- Antes de borrar o sobrescribir algo, te pregunta.
- Da igual las mayúsculas, las tildes, los artículos o el «por favor».
- Funciona en **Linux, macOS, WSL (Windows) y Termux (Android)**. Solo necesita
  Python 3.8 o más nuevo y bash. Sin dependencias.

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

Abre el transpilador y escribe. Si no sabes por dónde empezar, escribe
«tutorial»: te guía paso a paso en una carpeta de prácticas.

### Frases

<!-- ejemplos: esta tabla se comprueba en tests/test_readme.py -->
| Escribes | Qué pasa |
|---|---|
| `ver archivos` | ves lo que hay en la carpeta |
| `entra en fotos` | entras en la carpeta fotos |
| `vuelve atrás` | subes a la carpeta de arriba |
| `dónde estoy` | te dice en qué carpeta estás |
| `crea la carpeta proyectos` | crea una carpeta nueva |
| `copia notas.txt a la carpeta copias` | hace una copia del archivo |
| `busca la palabra hola en notas.txt` | te enseña las líneas donde sale «hola» |
| `ejecuta hola.py` | pone en marcha el programa |
| `comprime la carpeta fotos` | la mete en un archivo comprimido |
| `cuánto espacio queda` | te dice cuánto sitio libre tiene el disco |
| `crea la carpeta web, entra en ella y crea index.html` | tres cosas seguidas |
| `python_muestra hola` | programa en español: escribe «hola» |
| `python_para cada n de 1 a 5 muestra n` | cuenta del 1 al 5 |
<!-- /ejemplos -->

Hay cientos de formas de decir las cosas. Dentro del transpilador escribe
«ayuda» para ver los temas, o «ayuda» y una palabra para buscar
(«ayuda borrar»). Si no sabes cómo se dice algo, pregúntalo:
«cómo borro una carpeta» te dice la frase sin hacer nada.

Algunos trucos:

- Si un nombre tiene espacios, ponlo entre comillas: «entra en "mis fotos"».
- Lo que va entre comillas se respeta tal cual.
- Si te equivocas con las mayúsculas o las tildes al entrar en una carpeta
  («entra en musica»), te lleva a «Música» y te avisa.
- «ejecuta .py» pone en marcha el único programa de Python de la carpeta.

### Historias: varias cosas en una línea

Separa los pasos con comas, puntos, «y», «luego», «después»... y usa
pronombres, como al hablar:

- «crea la carpeta web, entra en ella y crea index.html»
- «entra en fotos y luego mira qué hay»
- «crea notas.txt, escribe hola dentro y muéstralo»
- «entra en web, crea index.html, vuelve atrás y bórralo»

También vale contarlo en primera persona, como quien narra lo que hace:
«entro en web, creo index.html y lo abro», o «voy a crear la carpeta fotos».

Los pasos se hacen en orden. Si uno sale mal, o le dices que no a una pregunta,
se para ahí y te dice qué se ha quedado sin hacer.

Si un nombre parece una orden, ponlo entre comillas para que no se confunda con
otro paso: «crea las carpetas 'lee' y 'escribe'».

### Programar en español

Empieza la línea con `python_` y escribe en español telegráfico (si te
resulta más claro, también vale entre paréntesis: `python_(muestra hola)`):

| Escribes | Qué pasa |
|---|---|
| `python_muestra hola` | escribe «hola» |
| `python_edad vale 20` | guarda 20 en «edad» (se acuerda para las siguientes líneas) |
| `python_si edad mayor que 17 muestra adulto si no muestra niño` | decide entre dos cosas |
| `python_para cada n de 1 a 5 muestra n al cuadrado` | 1, 4, 9, 16, 25 |
| `python_repite 3 veces: muestra hola. fin.` | repite una cosa |
| `python_a vale 2, b vale 3, muestra a por b` | varias órdenes seguidas: 6 |
| `python_` | entra en el **modo Python**: todas las líneas son de programar («salir» para volver) |

Los programas largos se escriben en un archivo `.es`. Este es
[ejemplos/adivina.es](ejemplos/adivina.es), un juego para adivinar un número:

```text
secreto vale un número al azar entre 1 y 10
veces vale 0
muestra He pensado un número del 1 al 10. ¿Cuál es?
repite siempre:
    pide un número y guárdalo en intento
    suma 1 a veces
    si intento igual a secreto:
        muestra ¡Acertaste en veces intentos!
        rompe el bucle
    si intento menor que secreto:
        muestra Más alto.
    si no:
        muestra Más bajo.
```

Para jugar, escribe «ejecuta adivina.es» en el transpilador. Si algo falla, te
lo explica en español y te dice en qué línea.

Cada palabra de programar tiene varias formas de decirse: «rango», «entre»,
«de 1 a 10» o «desde 1 hasta 10» significan lo mismo. Están todas en el
[diccionario de Python en español](docs/DICCIONARIO_PYTHON.md).

### Órdenes del transpilador

| Escribes | Para qué sirve |
|---|---|
| «ayuda» | qué puedes hacer y los temas disponibles |
| «ayuda borrar» | frases que contienen una palabra, o las de un tema («ayuda archivos») |
| «ayuda python» | cómo se programa en español |
| «cómo borro una carpeta» | te dice cómo se dice, sin hacerlo |
| «tutorial» | aprende lo básico paso a paso |
| «historial» | lo que has escrito antes (también con las flechas ↑ ↓) |
| «salir» | cierra el transpilador (también Ctrl+D) |

La tecla Tab completa los nombres de archivos y carpetas.

### Seguridad

- Antes de borrar, sobrescribir, cerrar programas o desinstalar, te pregunta.
  Si solo pulsas Enter, **no** se hace nada.
- Lo que puede destrozar el sistema pide que escribas «si» entero.

### Desde tu terminal de siempre

También puedes usarlo sin entrar en la consola:

```bash
transpilador ver archivos
```

```bash
transpilador adivina.es
```

```bash
transpilador -f pasos.txt
```

Con `-f` hace las frases de un archivo, una por línea (las líneas que empiezan
por `#` son comentarios).

## Diccionarios

- [Python en español](docs/DICCIONARIO_PYTHON.md): cada palabra de Python y
  todas las formas de decirla.
- [La terminal en español](docs/DICCIONARIO_TERMINAL.md): todas las frases que
  entiende la terminal.

Son solo una referencia para curiosos: mientras lo usas, el transpilador nunca
enseña código.

## Licencia

Todos los derechos reservados. Puedes usar el transpilador gratis, pero no
modificarlo ni redistribuirlo sin permiso: lee la [licencia](LICENSE).
