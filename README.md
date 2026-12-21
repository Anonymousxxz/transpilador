# Transpilador

**Programa en español.**

Si sabes español, ya sabes programar: escribe lo que quieres que haga el
ordenador, con frases cortas, como en un telegrama, y el transpilador lo
entiende y lo hace.

```text
(es) ~> muestra hola
hola
(es) ~> edad vale 20
Guardado: edad vale 20.
(es) ~> si edad es mayor que 17 muestra adulto si no muestra menor
adulto
(es) ~> para cada n de 1 a 4 muestra n al cuadrado
1
4
9
16
(es) ~> función doble con n devuelve n por 2
Aprendido: ya sé hacer «doble».
(es) ~> muestra doble de 21
42
(es) ~> ¿cuánto es eso entre 2?
21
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
- Se puede hablar con él: contesta siempre, sigue el hilo de lo que le vas
  diciendo, recuerda lo que le cuentas y, cuando no entiende, te pregunta.
- Si algo falla, te lo explica en español y te dice en qué línea.
- Antes de borrar algo, te pregunta.
- Da igual escribir con mayúsculas o sin ellas, con tildes o sin ellas.
- Funciona en **Linux, macOS, WSL (Windows) y Termux (Android)**. Solo necesita
  Python 3.8 o más nuevo. Sin dependencias.
- Le pides un programa y lo crea: «créame un programa que pida dos números y
  muestre la suma» deja `suma.py` en la carpeta, listo para usar.
- Todo es código propio, también su inteligencia artificial: funciona sin
  internet y no usa modelos ni servicios de nadie que alguien pueda quitar.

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
| `muestra los puertos abiertos` | ves qué puertos de tu ordenador están abiertos y qué programa usa cada uno |
| `ejecuta juego.es` | pone en marcha un programa guardado |
<!-- /frases -->

Hay cientos de formas de decir las cosas. Dentro del transpilador escribe
«ayuda» para ver los temas, o «ayuda» y una palabra para buscar («ayuda
ordenar»). Si no sabes cómo se dice algo, pregúntalo: «cómo ordeno una lista»
te contesta con las frases, sin hacer nada.

Algunos trucos:

- Varias órdenes en una línea se separan con comas, puntos, «y», «luego»...
  y se hacen en ese orden (más abajo, en [Paso a paso](#paso-a-paso-la-coma)).
- Si un texto tiene palabras que podrían confundirse con una orden, ponlo
  entre comillas: «muestra "si no"».
- También puedes contarlo como una historia, en primera persona y con
  educación: «creo la carpeta fotos y entro en fotos, por favor».
- Si ya sabes Python, también puedes escribirlo tal cual: se entiende igual.

### Paso a paso: la coma

La coma dice el orden: primero se hace lo primero y, cuando ha terminado, lo
siguiente. El punto, el punto y coma, «luego» y «después» también separan
pasos. Así se automatiza cualquier cosa en una sola línea:

<!-- pasos: esta tabla se comprueba en tests/test_readme.py -->
| Escribes | Qué pasa |
|---|---|
| `crea carpeta prueba, crea 1.txt` | crea la carpeta y, cuando ya está, el archivo |
| `crea la carpeta fotos, entra en ella, crea 1.txt` | «ella» es la carpeta de antes: el archivo queda dentro |
| `vuelve atrás` | sales a la carpeta de arriba |
| `crea 2.txt, 3.txt y 4.txt en fotos` | sin una orden detrás, la coma junta cosas: crea los tres |
| `para cada n de 1 a 3, crea la carpeta dia{n}` | «{n}» se cambia por lo que vale n: dia1, dia2 y dia3 |
| `para cada archivo de la carpeta fotos, muestra archivo` | los archivos de fotos, uno a uno |
| `x vale 0, bucle (suma 1 a x, para si x vale 5), muestra x` | repite lo de dentro hasta que x vale 5; luego enseña 5 |
<!-- /pasos -->

Si un paso falla, los de después no se hacen, y te dice cuál ha fallado y
cuáles ya estaban hechos:

```text
(es) ~> crea carpeta prueba, entra en noexiste, crea 1.txt
Error en el paso 2 de 3: No existe el archivo o carpeta «noexiste».
  » entra en noexiste
  (El paso 1 ya está hecho; los de después, no.)
```

Todas las reglas, con ejemplos y recetas para automatizar, están al principio
del [diccionario](docs/DICCIONARIO.md).

### Hablar con él

No hace falta ir dando órdenes sueltas: se puede ir hablando. Contesta siempre
algo, sigue el hilo de lo que se está diciendo y, si no entiende, pregunta.

<!-- conversacion: esta charla se comprueba en tests/test_readme.py -->
```text
(es) ~> hola
¡Hola! Dime qué quieres que haga, por ejemplo: muestra hola
Escribe «ayuda» para ver más ejemplos o «tutorial» para aprender paso a paso.
(es) ~> me llamo Ana
Encantado, Ana. Me acordaré de tu nombre.
(es) ~> x vale 17
Guardado: x vale 17.
(es) ~> ¿es primo?
(Entiendo: ¿x es primo?)
Sí.
(es) ~> el doble
(Entiendo: el doble de x)
34
(es) ~> guarda eso en total
Guardado: total vale 34.
(es) ~> mustra total
No entiendo «mustra».
¿Querías decir «muestra total»?
(Contesta «sí» y lo hago.)
(es) ~> sí
34
(es) ~> lista vale [3, 1, 2]
Guardado: lista vale [3, 1, 2].
(es) ~> ordénala
(Entiendo: ordena lista)
Ahora lista vale [1, 2, 3].
(es) ~> añádele 9
(Entiendo: añade 9 a lista)
Ahora lista vale [1, 2, 3, 9].
(es) ~> deshaz
Deshecho: «añade 9 a lista». Lo que tenías guardado vuelve a estar como antes.
(es) ~> recuerda que la capital de Francia es París
Apuntado: La capital de Francia es París.
(es) ~> ¿cuál es la capital de Francia?
La capital de Francia es París.
(es) ~> ¿qué llevamos?
Esto es lo que llevamos (7 órdenes):
  1. x vale 17
  2. ¿x es primo?
  3. el doble de x
  4. guarda 34 en total
  5. muestra total
  6. lista vale [3, 1, 2]
  7. ordena lista
(Es un programa. Para guardarlo y poder repetirlo: guarda esto como programa agenda)
(es) ~> guarda esto como programa cuentas
Guardado en cuentas.es: 7 órdenes.
Para volver a hacerlo todo, cuando quieras: ejecuta cuentas.es
```
<!-- /conversacion -->

| Dices | Qué pasa |
|---|---|
| «¿cuánto es 12 por 12?», «¿17 es primo?» | las preguntas se contestan |
| «eso», «el resultado anterior» | es lo último que salió: «guarda eso en total» |
| «ordénala», «súmale 3», «¿es primo?», «el doble» | sigue hablando de lo último que se nombró, y dice cómo lo ha entendido |
| «otra vez» | repite lo último |
| «deshaz» | lo guardado vuelve a estar como antes del último cambio |
| «¿por qué?» | explica el último fallo y qué se puede hacer |
| «me llamo Ana», «recuerda que el wifi es abc123» | se lo apunta, y se acuerda otro día |
| «¿qué recuerdas?», «olvida lo del wifi» | enseña o borra lo que tiene apuntado |
| «cuando diga buenos días, haz muestra la hora», «apréndelo» | aprende frases tuyas (más abajo, en [Una inteligencia artificial propia](#una-inteligencia-artificial-propia)) |
| «¿qué llevamos?» | enseña las órdenes que han salido bien: el programa que llevas escrito |
| «guarda esto como programa agenda» | lo guarda en `agenda.es`, para volver a ejecutarlo cuando quieras |
| «empieza de cero» | borra lo guardado en la conversación (antes pregunta) |

Lo que le pides recordar se guarda en un archivo tuyo, en tu ordenador
(`.transpilador_memoria.json`, en tu carpeta personal). Nadie más lo ve.

### Una inteligencia artificial propia

El transpilador es una inteligencia artificial hecha solo con código propio,
desde cero: no usa modelos de nadie ni servicios de internet. Entiende lo que
le pides con reglas de español escritas a mano y con lo que tú le enseñas.

- **Entiende lo que quieres aunque no lo digas como una orden.** «quiero ver
  mis puertos cercanos», «¿me creas la carpeta fotos?», «pon la fecha de hoy»:
  prueba a decirlo de otras maneras y, si así lo entiende entero, lo hace.
- **Crea programas de Python.** «créame un programa que pida dos números y
  muestre la suma» crea `suma.py` en la carpeta. No lo pone en marcha: te dice
  cómo se usa, y con «pruébalo» lo prueba ahí mismo. Lo que describes con pasos
  sencillos se convierte en el programa, y sabe hacer enteros una calculadora,
  un temporizador, un cronómetro, un reloj, un conversor de unidades, un
  generador de contraseñas, un escáner de puertos, un servidor web, un monitor
  del sistema, una lista de tareas, una agenda, un diario, un control de
  gastos, un organizador de archivos, copias de seguridad, un buscador de
  texto, un renombrador de archivos y juegos (el ahorcado, tres en raya,
  adivina el número, piedra, papel o tijera, la serpiente...). Lo que pides
  además («de 10 minutos», «del 1 al 50», «en el puerto 8080», «en la carpeta
  proyectos») va dentro. Los programas funcionan solos, con Python, sin el
  transpilador.
- **Aprende de ti.** «cuando diga buenos días, haz muestra la hora» le enseña
  una frase. Y si no te entiende, se lo dices de otra manera y sale bien,
  «apréndelo» hace que la próxima vez entienda lo primero. Se acuerda también
  otro día.

<!-- ia: esta sesión se comprueba en tests/test_readme.py -->
```text
(es) ~> créame un programa que cuente del 1 al 3
He creado contar.py, un programa que cuente del 1 al 3.
Para usarlo: ejecuta contar.py   (o en la terminal: python3 contar.py)
Ejecútalo y verás el resultado.
(Di «pruébalo» y lo pongo en marcha ahora.)
(es) ~> pruébalo
1
2
3
(es) ~> hazme un juego
¿Qué juego quieres? Sé hacer estos: adivina el número, dados, piedra, papel o tijera, el ahorcado, tres en raya, preguntas de cultura general, la serpiente.
(es) ~> el ahorcado
He creado ahorcado.py, el juego del ahorcado.
Para usarlo: ejecuta ahorcado.py   (o en la terminal: python3 ahorcado.py)
Escribe una letra (o la palabra entera) en cada turno.
(Di «pruébalo» y lo pongo en marcha ahora.)
(es) ~> crea un programa que vuele
No sé hacer todavía esta parte: «vuele».
Dímelo con pasos sencillos, por ejemplo: que pida dos números y muestre la suma   ·   que pida el nombre y salude   ·   que cuente del 1 al 10
(es) ~> ¿me creas la carpeta fotos?
(Entiendo: crea la carpeta fotos)
Hecho.
(es) ~> cuando diga a trabajar, haz crea la carpeta trabajo
Aprendido: cuando digas «a trabajar», haré «crea la carpeta trabajo».
(es) ~> a trabajar
(Entiendo: crea la carpeta trabajo)
Hecho.
(es) ~> chequea los archivos
No entiendo esta frase.
  Prueba a empezar con una orden: muestra, guarda, si, repite, para cada, función...
Escribe «ayuda» para ver lo que sé hacer, o pregúntame: cómo ordeno una lista
(Si me lo dices de otra manera y sale bien, di «apréndelo» y la próxima vez lo entenderé.)
(es) ~> muestra los archivos
ahorcado.py
contar.py
fotos
trabajo
(es) ~> apréndelo
Aprendido: cuando digas «chequea los archivos», haré «muestra los archivos».
(es) ~> chequea los archivos
(Entiendo: muestra los archivos)
ahorcado.py
contar.py
fotos
trabajo
(es) ~> guarda esto como programa carpetas.py
He creado carpetas.py: lo que llevamos (4 órdenes), en Python. Funciona solo, sin el transpilador.
Para usarlo: ejecuta carpetas.py   (o en la terminal: python3 carpetas.py)
(Di «pruébalo» y lo pongo en marcha ahora.)
```
<!-- /ia -->

Más maneras de pedirlo, cada una crea su archivo:

<!-- crear: estas también se comprueban en tests/test_readme.py -->
| Escribes | Crea |
|---|---|
| `créame un programa que pida el nombre y salude` | `saludo.py` |
| `hazme un programa que pida dos números y muestre la suma` | `suma.py` |
| `crea un programa que pida un número y diga si es primo` | `primo.py` |
| `créame un programa que me diga la hora` | `hora.py` |
| `hazme un programa para calcular el área de un círculo` | `area.py` |
| `crea un programa que pase de grados celsius a fahrenheit` | `fahrenheit.py` |
| `créame una calculadora` | `calculadora.py` |
| `hazme un temporizador de 5 minutos` | `temporizador.py` |
| `crea un juego de adivinar el número del 1 al 50` | `adivina_el_numero.py` |
| `créame un escáner de puertos para 192.168.1.1` | `escaner_de_puertos.py` |
| `crea una lista de tareas` | `tareas.py` |
| `crea el programa hola.py en la carpeta proyectos que diga hola` | `proyectos/hola.py` |
<!-- /crear -->

También se puede escribir el programa en español, línea a línea, y que lo
deje en Python: «crea el programa doble.py:» y debajo sus órdenes («pide n
como número», «muestra n por 2»), con una línea vacía para acabar. Y lo que
llevas hecho en la consola, igual: «guarda esto como programa cuentas.py».

**Lo que no es:** no es un modelo de lenguaje como los que hay en internet.
No se inventa las cosas, no sabe del mundo más que lo que tiene escrito y no
aprende sola: aprende lo que tú le enseñas. Lo que no sabe hacer, lo dice
(«No sé hacer todavía esta parte...», «Eso no lo sé: no tengo enciclopedia ni
internet...») y te propone cómo decirlo con pasos sencillos. A cambio, con la
misma frase hace siempre lo mismo, funciona sin internet y nadie te lo puede
quitar.

### Sin internet y sin depender de nadie

Todo lo que hace el transpilador está escrito en su propio código. No llama a
ninguna inteligencia artificial de fuera, ni a servicios de internet, ni necesita
cuentas, claves ni permisos de nadie: solo usa Python y lo que Python trae de
serie. Por eso nadie lo puede apagar desde fuera, y lo que entiende hoy lo
entenderá igual mañana, con internet o sin él.

Solo se conecta a internet si tú se lo pides con una orden que lo dice
(«descarga https://...», «el contenido de la página https://...», «instala la
librería...»). Para todo lo demás, incluido conversar, no hace falta conexión.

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

En una sola línea, sin paréntesis, el bloque llega hasta el final de la
línea. Con paréntesis, acaba en el paréntesis y lo de después se hace una
vez, al acabar. «bucle (…)» repite hasta que «para si…» lo corta:

```text
(es) ~> repite 2 veces (muestra hola), muestra fin
hola
hola
fin
(es) ~> x vale 0, bucle (suma 1 a x, para si x vale 3), muestra x
3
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

Lo que puedes hacer y cómo se dice cada cosa está en el
[diccionario](docs/DICCIONARIO.md). Empieza por las reglas para juntar órdenes
(la coma, los bloques, «ella» y «ahí») y unas recetas para automatizar, y
luego tiene todo lo que sabe hacer, por temas, con ejemplos.

Cada palabra de Python tiene también su forma en español, y casi siempre
varias: están en el [diccionario de Python en español](docs/DICCIONARIO_PYTHON.md).
Es solo una referencia para curiosos: mientras lo usas, el transpilador nunca
enseña código.

### Órdenes de la consola

| Escribes | Para qué sirve |
|---|---|
| «ayuda» | cómo funciona y los temas que hay |
| «ayuda ordenar» | frases que tienen que ver con una palabra, o las de un tema («ayuda texto») |
| «cómo ordeno una lista» | te dice cómo se dice, sin hacerlo |
| «variables» | lo que tienes guardado |
| «otra vez», «deshaz», «¿por qué?» | repite lo último, lo deshace o te explica el último fallo |
| «¿qué llevamos?» | las órdenes que han salido bien, que son tu programa hasta ahora |
| «guarda esto como programa agenda» | guarda ese programa para volver a ejecutarlo |
| «guarda esto como programa agenda.py» | lo pasa a un programa de Python que funciona solo |
| «créame un programa que...» | crea un programa de Python en la carpeta |
| «empieza de cero» | borra lo guardado (antes pregunta) |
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
