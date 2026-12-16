#!/usr/bin/python3
"""Monta os pacotes a partir de uma lista explícita de arquivos do aplicativo."""
import argparse
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import gi
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf

NOME = "terminal-fosforo"
VERSAO = "0.2.2"
PASTA = Path(__file__).resolve().parent
RAIZ = PASTA.parent
DIST = RAIZ / "dist"
ARQUIVOS = ("terminal_fosforo.py", "tema.py", "tema.css", "prompt.bash", "ficha.py",
            "fundo.py", "painel.py", "resumo.py", "sistema.py", "volume.py")


def copiar(origem, destino):
    destino.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(origem, destino)
    destino.chmod(0o644)


def montar(arvore):
    share = arvore / "usr/share"
    app = share / NOME
    for nome in ARQUIVOS:
        copiar(RAIZ / nome, app / nome)
    (app / "terminal_fosforo.py").chmod(0o755)
    comando = arvore / "usr/bin" / NOME
    comando.parent.mkdir(parents=True)
    comando.symlink_to("../share/terminal-fosforo/terminal_fosforo.py")
    copiar(RAIZ / "README.md", share / "doc" / NOME / "README.md")
    desktop = NOME + ".desktop"
    subprocess.run(["desktop-file-validate", PASTA / desktop], check=True)
    copiar(PASTA / desktop, share / "applications" / desktop)
    icones = share / "icons/hicolor"
    svg = NOME + ".svg"
    copiar(RAIZ / svg, icones / "scalable/apps" / svg)
    (app / svg).symlink_to("../icons/hicolor/scalable/apps/" + svg)
    for tamanho in (16, 24, 32, 48, 64, 128, 256, 512):
        png = icones / f"{tamanho}x{tamanho}/apps" / (NOME + ".png")
        png.parent.mkdir(parents=True)
        origem = RAIZ / svg
        if tamanho in (16, 24):
            origem = RAIZ / "design/icones" / f"grafite-{tamanho}.svg"
            copiar(origem, app / "design/icones" / origem.name)
        imagem = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(origem), tamanho, tamanho, True)
        imagem.savev(str(png), "png", [], [])
    copiar(png, DIST / png.name)


def deb(arvore):
    controle = arvore / "DEBIAN/control"
    controle.parent.mkdir()
    controle.write_text(f"""Package: {NOME}
Version: {VERSAO}-1
Architecture: all
Section: x11
Priority: optional
Maintainer: antonioebarros <antonioebarros@users.noreply.github.com>
Depends: python3 (>= 3.10), python3-gi, python3-gi-cairo, python3-pil, gir1.2-gtk-3.0, gir1.2-vte-2.91, librsvg2-common, bash, util-linux, iproute2, apt
Recommends: sudo
Suggests: pciutils, usbutils, kmod, podman, cryptsetup-bin, psmisc, smartmontools, network-manager
Description: Emulador de terminal GTK com painéis e consultas do sistema
 Terminal Fósforo oferece abas, temas, divisão de painéis e informações do sistema.
""")
    subprocess.run(["dpkg-deb", "--root-owner-group", "--build", arvore, DIST], check=True)


def rpm(arvore):
    topo = arvore.parent / "rpm"
    subprocess.run(["rpmbuild", "-bb", "--define", f"_topdir {topo}",
                    "--define", f"_tmppath {arvore.parent}", "--define", f"_dbpath {topo}/db",
                    "--define", f"arvore {arvore}", "--define", f"versao {VERSAO}",
                    "--define", "__os_install_post %{nil}",
                    PASTA / (NOME + ".spec")], check=True)
    for arquivo in (topo / "RPMS/noarch").glob("*.rpm"):
        copiar(arquivo, DIST / arquivo.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("formato", choices=("deb", "rpm", "ambos"), default="ambos", nargs="?")
    formato = parser.parse_args().formato
    os.umask(0o022)
    DIST.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as pasta:
        arvore = Path(pasta) / "pacote"
        montar(arvore)
        if formato != "rpm":
            deb(arvore)
        if formato != "deb":
            rpm(arvore)
