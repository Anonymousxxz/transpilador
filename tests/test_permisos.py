"""Pruebas de las reglas de «Permisos y dueños» (reglas/permisos.py)."""

import pytest

from transpilador.motor import ErrorTraduccion

from util import comando, ctx, es_peligrosa, regla_de, traducir


@pytest.mark.parametrize(
    "frase, regla, esperado",
    [
        # ver
        ("ver permisos", "permisos.ver", "ls -l"),
        ("muestra los permisos de script.sh y notas.txt", "permisos.ver", "ls -l script.sh notas.txt"),
        ("quién puede leer notas.txt", "permisos.ver", "ls -l notas.txt"),
        ("de quién es notas.txt", "permisos.ver", "ls -l notas.txt"),
        ("quién es el dueño de la carpeta web", "permisos.ver", "ls -ld web"),
        ("quién puede entrar en la carpeta privado", "permisos.ver", "ls -ld privado"),
        ('ver los permisos de "mi script.sh"', "permisos.ver", "ls -l 'mi script.sh'"),
        # +x
        ("haz ejecutable el script instalar.sh", "permisos.ejecutable", "chmod +x instalar.sh"),
        ("vuelve ejecutables a.sh y b.sh", "permisos.ejecutable", "chmod +x a.sh b.sh"),
        ("pon script.sh ejecutable", "permisos.ejecutable", "chmod +x script.sh"),
        ("dale permiso de ejecución al script.sh", "permisos.ejecutable", "chmod +x script.sh"),
        ("añade permisos de ejecución a script.sh", "permisos.ejecutable", "chmod +x script.sh"),
        ("convierte en ejecutable programa", "permisos.ejecutable", "chmod +x programa"),
        ("que se pueda ejecutar script.sh", "permisos.ejecutable", "chmod +x script.sh"),
        ("haz ejecutable -raro.sh", "permisos.ejecutable", "chmod +x ./-raro.sh"),
        # -x
        ("quita los permisos de ejecución de script.sh", "permisos.quitar_ejecucion", "chmod -x script.sh"),
        ("que no se pueda ejecutar borrar_todo.sh", "permisos.quitar_ejecucion", "chmod -x borrar_todo.sh"),
        ("haz notas.txt no ejecutable", "permisos.quitar_ejecucion", "chmod -x notas.txt"),
        # privado
        ("haz privado claves.txt", "permisos.privado", "chmod 600 claves.txt"),
        ("haz la carpeta diario privada", "permisos.privado", "chmod 700 diario"),
        ("que nadie más pueda leer diario.txt", "permisos.privado", "chmod 600 diario.txt"),
        ("que solo yo pueda entrar en la carpeta secretos", "permisos.privado", "chmod 700 secretos"),
        # solo lectura / escritura / lectura para todos
        ("pon notas.txt en solo lectura", "permisos.solo_lectura", "chmod a-w notas.txt"),
        ("haz de solo lectura contrato.pdf", "permisos.solo_lectura", "chmod a-w contrato.pdf"),
        ("protege contrato.pdf contra escritura", "permisos.solo_lectura", "chmod a-w contrato.pdf"),
        ("quita el permiso de escritura a notas.txt", "permisos.solo_lectura", "chmod a-w notas.txt"),
        ("que se pueda modificar notas.txt", "permisos.escritura", "chmod u+w notas.txt"),
        ("que todo el mundo pueda leer index.html", "permisos.todos_leer", "chmod a+r index.html"),
        # números y letras
        ("cambia los permisos de script.sh a 644", "permisos.numerico", "chmod 644 script.sh"),
        ("pon los permisos de web a 755", "permisos.numerico", "chmod 755 web"),
        ("dar permisos 0755 a la carpeta web", "permisos.numerico", "chmod 0755 web"),
        ("asigna permisos go-w a notas.txt y datos.txt", "permisos.numerico", "chmod go-w notas.txt datos.txt"),
        # recursivo
        ("cambiar los permisos de la carpeta web y todo lo que tiene dentro a 755", "permisos.recursivo", "chmod -R 755 web"),
        ("dar permisos u=rwX,go=rX a la carpeta web y todo su contenido", "permisos.recursivo", "chmod -R u=rwX,go=rX web"),
        ("cambia de forma recursiva los permisos de proyecto a 700", "permisos.recursivo", "chmod -R 700 proyecto"),
        # dueño y grupo
        ("cambia el dueño de notas.txt a mí", "permisos.dueno", "sudo chown $USER notas.txt"),
        ("cambia el dueño de notas.txt a mí mismo", "permisos.dueno", "sudo chown $USER notas.txt"),
        ("que pepe sea el dueño de notas.txt", "permisos.dueno", "sudo chown pepe notas.txt"),
        ("haz a ana propietaria de informe.pdf", "permisos.dueno", "sudo chown ana informe.pdf"),
        ("cambia el propietario de web.html a www-data:www-data", "permisos.dueno", "sudo chown www-data:www-data web.html"),
        ("cambia el propietario de la carpeta web recursivamente a www-data", "permisos.dueno_recursivo", "sudo chown -R www-data web"),
        ("cambia el grupo de notas.txt a staff", "permisos.grupo", "sudo chgrp staff notas.txt"),
    ],
)
def test_frases(frase, regla, esperado):
    assert regla_de(frase) == regla
    assert comando(frase) == esperado


def test_permisos_validos_y_no_validos():
    for malo in ("999", "75", "77777", "totales", "rwx", "u+q"):
        with pytest.raises(ErrorTraduccion):
            comando("da permisos %s a script.sh" % malo)


def test_recursivo_sin_x_romperia_las_carpetas():
    with pytest.raises(ErrorTraduccion) as error:
        comando("dar permisos 644 a la carpeta web y todo su contenido")
    assert "Usa 755 o 700" in str(error.value)


def test_que_es_peligroso():
    assert es_peligrosa("da permisos 777 a script.sh")
    assert es_peligrosa("da permisos 666 a notas.txt")
    assert es_peligrosa("dar permisos o+w a notas.txt")
    assert not es_peligrosa("da permisos 755 a script.sh")
    assert not es_peligrosa("da permisos u+x a script.sh")
    assert not es_peligrosa("hacer ejecutable script.sh")
    assert not es_peligrosa("haz privado claves.txt")
    assert es_peligrosa("cambiar los permisos de web recursivamente a 755")
    assert es_peligrosa("cambia el dueño de notas.txt a pepe")
    assert es_peligrosa("cambia el grupo de notas.txt a staff")


def test_avisos_usan_los_nombres():
    assert "web" in traducir("cambiar los permisos de web recursivamente a 755").aviso
    assert "777" in traducir("da permisos 777 a script.sh").aviso


def test_sudo_segun_el_sistema():
    assert comando("cambia el dueño de notas.txt a pepe", ctx(es_root=True)) == "chown pepe notas.txt"
    assert comando("cambia el dueño de notas.txt a pepe", ctx(sistema="termux")) == "chown pepe notas.txt"
    assert comando("cambia el dueño de notas.txt a pepe", ctx(sistema="mac")) == "sudo chown pepe notas.txt"


def test_usuario_raro_se_rechaza():
    with pytest.raises(ErrorTraduccion):
        comando('cambia el dueño de notas.txt a "rm -rf"')
    with pytest.raises(ErrorTraduccion):
        comando("cambia el dueño de notas.txt a pepe;ls")


def test_carpetas_reales(tmp_path):
    (tmp_path / "fotos").mkdir()
    (tmp_path / "notas.txt").write_text("x")
    c = ctx(cwd=str(tmp_path))
    assert comando("ver los permisos de fotos", c) == "ls -ld fotos"
    assert comando("haz privado fotos", c) == "chmod 700 fotos"
    assert comando("haz privado notas.txt", c) == "chmod 600 notas.txt"
    assert comando("haz privados fotos y notas.txt", c) == "chmod go-rwx fotos notas.txt"


@pytest.mark.parametrize(
    "frase",
    [
        "ver archivos con detalles",
        "ejecutar script.sh",
        "borrar notas.txt",
        "crear archivo notas.txt",
        "cambiar el nombre de a.txt a b.txt",
        "entrar en la carpeta web",
        "escribe hola en notas.txt",
    ],
)
def test_no_roba_frases_de_otras_categorias(frase):
    assert not (regla_de(frase) or "").startswith("permisos.")
