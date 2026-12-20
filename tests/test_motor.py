import pytest

from transpilador import motor
from transpilador.contexto import Contexto
from transpilador.motor import Arg, ErrorTraduccion, Regla, compilar_patron, traducir

CTX = Contexto.para_pruebas()


def regla(patrones, comando="x", **kw):
    return Regla(id=kw.pop("id", "prueba.regla"), patrones=patrones, comando=comando, descripcion="prueba", **kw)


def t(frase, *reglas):
    return traducir(frase, list(reglas), CTX)


def test_literal_ignora_mayusculas_tildes_y_articulos():
    r = regla(["ver <archivo>"], "ls")
    assert t("VER ARCHIVOS", r).comando == "ls"
    assert t("ver los archivos", r).comando == "ls"
    assert t("ver ficheros", r).comando == "ls"
    assert t("ver", r) is None
    assert t("ver archivos ya", r) is None


def test_hueco_simple_conserva_mayusculas_y_tildes():
    r = regla(["entrar en [<carpeta>] {ruta}"], "cd {ruta}")
    assert t("entrar en Música", r).comando == "cd Música"
    assert t("entrar en la carpeta Fotos", r).comando == "cd Fotos"
    assert t('entrar en "mis cosas"', r).comando == "cd 'mis cosas'"


def test_de_y_a_aceptan_del_y_al():
    r = regla(["copiar {origen} a {destino}"], "cp {origen} {destino}")
    assert t("copiar a.txt al escritorio", r).comando == "cp a.txt escritorio"
    r2 = regla(["contenido de {archivo}"], "cat {archivo}")
    assert t("contenido del notas.txt", r2).comando == "cat notas.txt"


def test_hueco_varios():
    r = regla(["borrar {archivos...}"], "rm {archivos}")
    c = t("borrar a.txt, b.txt y c.txt", r)
    assert c.comando == "rm a.txt b.txt c.txt"
    assert c.valores["archivos"] == ["a.txt", "b.txt", "c.txt"]
    assert t('borrar "mi foto.png" otra.png', r).comando == "rm 'mi foto.png' otra.png"


def test_hueco_libre_no_salta_articulos():
    r = regla(["escribe {texto*} en {archivo}"], "echo {texto} > {archivo}")
    c = t("escribe la casa es roja en notas.txt", r)
    assert c.valores["texto"] == "la casa es roja"
    assert c.comando == "echo 'la casa es roja' > notas.txt"


def test_hueco_numero_en_cifras_o_palabras():
    r = regla(["esperar {n:num} segundos"], "sleep {n}")
    assert t("esperar 5 segundos", r).comando == "sleep 5"
    assert t("esperar cinco segundos", r).comando == "sleep 5"
    assert t("esperar un segundos", r).comando == "sleep 1"


def test_opcional_al_principio():
    r = regla(["[por] favor ver {x}"], "ls {x}")
    assert t("favor ver a", r).comando == "ls a"


def test_gana_la_regla_mas_especifica():
    general = regla(["ver {archivo}"], "cat {archivo}", id="prueba.cat")
    especifica = regla(["ver procesos"], "ps", id="prueba.ps")
    assert t("ver procesos", general, especifica).comando == "ps"
    assert t("ver notas.txt", general, especifica).comando == "cat notas.txt"


def test_prioridad_manda():
    a = regla(["saluda mundo"], "a", id="prueba.a")
    b = regla(["saluda {x}"], "b", id="prueba.b", prioridad=5)
    assert t("saluda mundo", a, b).comando == "b"


def test_hueco_opcional_ausente_se_quita_de_la_plantilla():
    r = regla(["listar", "listar {ruta}"], "ls -la {ruta}")
    assert t("listar", r).comando == "ls -la"
    assert t("listar fotos", r).comando == "ls -la fotos"


def test_llaves_de_bash_no_son_huecos():
    r = regla(["primera columna de {archivo}"], "awk '{print $1}' {archivo} && echo ${HOME}")
    assert t("primera columna de datos.txt", r).comando == "awk '{print $1}' datos.txt && echo ${HOME}"


def test_comando_funcion_y_error_traduccion():
    def generar(v, ctx):
        if v["x"] == "mal":
            raise ErrorTraduccion("no vale")
        return "echo " + v["x"]

    r = regla(["di {x}"], generar)
    assert t("di hola", r).comando == "echo hola"
    with pytest.raises(ErrorTraduccion):
        t("di mal", r)


def test_peligroso_y_aviso():
    r = regla(["borrar {archivos...}"], "rm {archivos}", peligroso=True, aviso="Vas a borrar {archivos}")
    c = t("borrar a b", r)
    assert c.peligroso
    assert c.aviso == "Vas a borrar a, b"


def test_cortesia_no_estorba():
    r = regla(["ver <archivo>"], "ls")
    assert t("¿Me puedes ver los archivos, por favor?", r).comando == "ls"


def test_arg_recuerda_si_venia_citado():
    a = Arg("x", citado=True)
    assert a == "x" and a.citado
    assert not Arg("y").citado


@pytest.mark.parametrize(
    "patron",
    ["", "[solo opcional]", "ver {x} {x}", "<no_existe>", "ver ) mal"],
)
def test_patrones_invalidos(patron):
    with pytest.raises(ValueError):
        compilar_patron(patron)


def test_id_invalido():
    with pytest.raises(ValueError):
        Regla(id="sin_punto", patrones=["x"], comando="x", descripcion="d")


def test_redefinir_macro_distinta_falla():
    motor.definir_macros({"prueba_macro_unica": ["uno", "dos"]})
    motor.definir_macros({"prueba_macro_unica": ["uno", "dos"]})  # igual: no pasa nada
    with pytest.raises(ValueError):
        motor.definir_macros({"prueba_macro_unica": ["tres"]})


def test_sugerir():
    r = regla(["ver <archivo>"], "ls", ejemplos=[("ver archivos", "ls")])
    assert motor.sugerir("ver archivs", [r]) == ["ver archivos"]
