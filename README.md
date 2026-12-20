# Transpilador

**Programa en español.**

Si sabes español, ya sabes programar: escribe lo que quieres que haga el
ordenador, con frases cortas, como en un telegrama, y el transpilador lo
entiende y lo hace.

```text
(es) ~> muestra hola
hola
(es) ~> edad vale 20
(es) ~> si edad es mayor que 17 muestra adulto si no muestra menor
adulto
(es) ~> para cada n de 1 a 4 muestra n al cuadrado
1
4
9
16
(es) ~> función doble con n devuelve n por 2
(es) ~> muestra doble de 21
42
```

Por dentro, cada frase se convierte en **Python**, uno de los lenguajes más
usados del mundo, y se ejecuta al momento. Python es el único lenguaje al que
se traduce: así todo lo que se puede hacer con Python se puede decir en
español.

## ¿Para qué?

Lo difícil de programar no debería ser el idioma. Mucha gente con buenas ideas
se queda atascada en palabras raras en inglés, símbolos y reglas de escritura.
Aquí el idioma deja de ser la barrera: dices **qué** quieres que pase y te
concentras en lo importante, que es pensar cómo resolver el problema.

- Solo escribes en español. El transpilador traduce por dentro y nunca te
  enseña código.
- Sirve para lo mismo que cualquier lenguaje: cuentas, textos, listas,
  decisiones, bucles, funciones, clases, archivos, fechas, azar, dibujos...
- Cada cosa se puede decir de varias maneras: «de 1 a 10», «desde 1 hasta 10»
  o «entre 1 y 10» son lo mismo.
- Si algo falla, te lo explica en español y te dice en qué línea.
- Antes de borrar algo, te pregunta.
- Da igual escribir con mayúsculas o sin ellas, con tildes o sin ellas.
- Funciona en **Linux, macOS, WSL (Windows) y Termux (Android)**. Solo necesita
  Python 3.8 o más nuevo. Sin dependencias.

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
«tutorial»: te enseña a programar paso a paso, desde cero.

### Frases

Esto es lo que sale al escribir cada frase, una detrás de otra (lo que se
guarda en una línea se recuerda en las siguientes):

<!-- ejemplos: esta tabla se comprueba en tests/test_readme.py -->
| Escribes | Sale |
|---|---|
| `muestra hola` | `hola` |
| `muestra 2 más 3 por 4` | `14` |
| `edad vale 20` | (guarda el dato; no sale nada) |
| `muestra edad más 1` | `21` |
| `si edad es mayor que 17 muestra adulto si no muestra menor` | `adulto` |
| `repite 2 veces muestra hola` | `hola` `hola` |
| `para cada n de 1 a 4 muestra n al cuadrado` | `1` `4` `9` `16` |
| `frutas vale lista con manzana, pera y uva` | |
| `añade kiwi a frutas` | |
| `muestra el largo de frutas` | `4` |
| `muestra frutas ordenadas` | `['kiwi', 'manzana', 'pera', 'uva']` |
| `nombre vale Ana` | |
| `muestra nombre en mayúsculas` | `ANA` |
| `función doble con n devuelve n por 2` | |
| `muestra doble de 21` | `42` |
| `a vale 2, b vale 3, muestra a por b` | `6` |
<!-- /ejemplos -->

También sirve para el día a día con el ordenador:

<!-- frases: estas también se comprueban en tests/test_readme.py -->
| Escribes | Qué pasa |
|---|---|
| `dónde estoy` | te dice en qué carpeta estás |
| `ver archivos` | ves lo que hay en la carpeta |
| `crea la carpeta proyectos` | crea una carpeta nueva |
| `entra en la carpeta proyectos` | entras en ella |
| `escribe hola en el archivo notas.txt` | crea el archivo con ese texto |
| `muestra el contenido de notas.txt` | ves lo que pone |
| `copia notas.txt a copia.txt` | hace una copia del archivo |
| `vuelve atrás` | sales a la carpeta de arriba |
| `ejecuta juego.es` | pone en marcha un programa guardado |
<!-- /frases -->

Hay cientos de formas de decir las cosas. Dentro del transpilador escribe
«ayuda» para ver los temas, o «ayuda» y una palabra para buscar («ayuda
ordenar»). Si no sabes cómo se dice algo, pregúntalo: «cómo ordeno una lista»
te contesta con las frases, sin hacer nada.

Algunos trucos:

- Varias órdenes en una línea se separan con comas, puntos, «y», «luego»...
- Si un texto tiene palabras que podrían confundirse con una orden, ponlo
  entre comillas: «muestra "si no"».
- También puedes contarlo como una historia, en primera persona y con
  educación: «creo la carpeta fotos y entro en fotos, por favor».
- Si ya sabes Python, también puedes escribirlo tal cual: se entiende igual.

### Bloques: decidir y repetir

Las órdenes que llevan otras dentro («si», «repite», «para cada», «mientras»,
«función», «clase»...) se pueden escribir en una sola línea o en varias. En
varias, lo de dentro va más a la derecha, o a la misma altura y acabado con
«fin»:

```text
(es) ~> para cada n de 1 a 3:
...      muestra n
...      muestra n por 10
...
1
10
2
20
3
30
```

### Programas

Los programas largos se escriben en un archivo que acabe en `.es`, con una
orden en cada línea. Este es [ejemplos/adivina.es](ejemplos/adivina.es), un
juego para adivinar un número:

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

Para jugar, escribe «ejecuta adivina.es» en el transpilador, o desde tu
terminal de siempre:

```bash
transpilador adivina.es
```

Si algo falla, te lo explica en español y te dice en qué línea.

### Contado como una historia

Un programa se puede contar casi como se lo contarías a alguien. Las cosas
tienen sus datos y saben hacer cosas, y luego se dice qué le pasa a cada una:

<!-- historia: este programa se comprueba en tests/test_readme.py -->
```text
clase Mascota con nombre y energía:
    método comer:
        energía sube en 2
    método jugar con amiga:
        energía baja en 1
        muestra "{nombre} juega con {el nombre de amiga}"
    método saludar a alguien:
        muestra "{nombre} saluda a {alguien}"

rex es una Mascota con nombre "Rex" y energía 5
luna es una Mascota llamada "Luna" con energía 3

rex come
rex juega con luna
luna saluda a Ana
muestra la energía de rex
```
<!-- /historia -->

Enseña «Rex juega con Luna», «Luna saluda a Ana» y un 6. Dentro de la clase,
«nombre» y «energía» son los de cada mascota; fuera, «rex come» le pide a Rex
que coma.

### Tus funciones son órdenes nuevas

A una función se le pone el nombre que le pondrías tú («mostrar la agenda»,
«apuntar contacto») y desde ese momento es una orden más: se dice con su
verbo, como las de siempre. Y un diccionario sirve de agenda: guarda una cosa
de cada quien.

<!-- agenda: este programa se comprueba en tests/test_readme.py -->
```text
teléfonos es un diccionario vacío

función apuntar contacto con nombre y número:
    el teléfono de nombre vale número

función mostrar la agenda:
    para cada nombre y número de teléfonos:
        muestra "{nombre}: {número}"

función despedirse:
    muestra "Hasta luego"

apunta contacto con "Ana" y "600 11 22 33"
apunta contacto con "Luis" y "600 44 55 66"
muestra la agenda
muestra el teléfono de Luis
despídete 2 veces
```
<!-- /agenda -->

Enseña los dos contactos, el teléfono de Luis y se despide dos veces:
cualquier orden se repite diciendo cuántas veces («suma 1 a contador 5
veces»). Varias órdenes caben en una frase: «muestra la agenda y despídete».

### Programas grandes: varios archivos

Cuando un programa crece, se reparte en varios archivos: lo que hay en uno
(sus funciones, sus clases, sus variables) se usa desde otro. Si en
`utilidades.es` pones:

<!-- varios: estos dos archivos se comprueban en tests/test_readme.py -->
```text
función doble con n:
    devuelve n por 2

IVA vale 21
```

en cualquier otro programa de la misma carpeta puedes escribir:

```text
usa el archivo utilidades.es
muestra doble de 21
muestra IVA
```
<!-- /varios -->

y salen 42 y 21. También vale «usa utilidades», traer solo una cosa («importa
doble de utilidades») o usar un archivo de una carpeta de dentro («usa el
archivo herramientas/dibujos.es»). Si algo falla en el otro archivo, el error
dice en cuál y en qué línea.

### Para ir más lejos

Cuando los programas crecen, también se dice en español lo que usan los
programadores con años de oficio: elegir entre muchos casos, funciones que
recuerdan lo que ya han calculado, tareas que trabajan a la vez, patrones
para buscar en textos...

<!-- avanzado: este programa se comprueba en tests/test_readme.py -->
```text
recuerda los resultados
función fibonacci con n:
    si n menor que 2 devuelve n
    devuelve fibonacci de (n menos 1) más fibonacci de (n menos 2)

nota vale fibonacci de 6
según nota:
    caso menor que 5:
        muestra suspenso
    caso 5 o 6:
        muestra aprobado
    caso entre 7 y 8:
        muestra notable
    en otro caso:
        muestra sobresaliente
```
<!-- /avanzado -->

Sale «notable», porque el sexto número de Fibonacci es 8. Con «recuerda los
resultados» la función no repite cuentas: «fibonacci de 300» sale al
instante.

Del mismo estilo hay decoradores, propiedades («propiedad área»),
enumeraciones («enumeración Color con rojo, verde y azul»), tareas que esperan
sin parar el programa («tarea», «espera a», «a la vez») y patrones de texto
(«las coincidencias del patrón...»).

### El diccionario

Cada palabra de Python tiene su forma en español, y casi siempre varias. Están
todas, con ejemplos, en el
[diccionario de Python en español](docs/DICCIONARIO_PYTHON.md). Es solo una
referencia para curiosos: mientras lo usas, el transpilador nunca enseña
código.

### Órdenes de la consola

| Escribes | Para qué sirve |
|---|---|
| «ayuda» | cómo funciona y los temas que hay |
| «ayuda ordenar» | frases que tienen que ver con una palabra, o las de un tema («ayuda texto») |
| «cómo ordeno una lista» | te dice cómo se dice, sin hacerlo |
| «variables» | lo que tienes guardado |
| «tutorial» | aprende a programar paso a paso |
| «historial» | lo que has escrito antes (también con las flechas ↑ ↓) |
| «salir» | cierra el transpilador (también Ctrl+D) |

La tecla Tab completa las órdenes, tus variables y los nombres de archivos.

### Seguridad

Antes de borrar o vaciar un archivo o una carpeta, la consola te pregunta. Si
solo pulsas Enter, **no** se hace nada. (Dentro de un programa guardado no se
pregunta: el programa hace lo que tiene escrito.)

### Desde tu terminal de siempre

También puedes usarlo sin entrar en la consola:

```bash
transpilador muestra 2 más 2
```

```bash
transpilador juego.es
```

```bash
transpilador -f programa.txt
```

Con `-f` se ejecuta un programa aunque su nombre no acabe en `.es`.

## Licencia

Todos los derechos reservados. Puedes usar el transpilador gratis, pero no
modificarlo ni redistribuirlo sin permiso: lee la [licencia](LICENSE).
