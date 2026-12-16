"""Ficha local do sistema, independente da saída do shell."""
import os
import platform
import pwd
from pathlib import Path

from gi.repository import Gtk, Gdk, GdkPixbuf, GLib, Pango
from PIL import Image, ImageOps

CAMPOS = ("Sistema", "Kernel", "Ambiente", "Shell", "Processador", "Memória", "Ligado")


def informacoes(shell):
    try:
        sistema = platform.freedesktop_os_release()["PRETTY_NAME"]
    except (OSError, KeyError):
        sistema = platform.system()
    dados = {"Sistema": sistema, "Kernel": platform.release(),
             "Ambiente": os.getenv("XDG_CURRENT_DESKTOP") or os.getenv("DESKTOP_SESSION") or "—",
             "Shell": Path(shell).name, "Processador": platform.machine()}
    try:
        for linha in Path("/proc/cpuinfo").read_text().splitlines():
            if linha.startswith("model name"):
                dados["Processador"] = linha.partition(":")[2].strip()
                break
        memoria = {k: int(v.split()[0]) for k, v in
                   (linha.split(":", 1) for linha in Path("/proc/meminfo").read_text().splitlines())}
        total = memoria["MemTotal"]
        dados["Memória"] = (f'{(total-memoria["MemAvailable"])/2**20:.1f} de '
                            f'{total/2**20:.1f} GiB').replace(".", ",")
        minutos = int(float(Path("/proc/uptime").read_text().split()[0])) // 60
        dados["Ligado"] = f"{minutos//60} h {minutos%60:02} min"
    except (OSError, KeyError, ValueError, IndexError):
        pass
    return dados


def miniatura(caminho):
    if not caminho:
        return None
    with Image.open(caminho, formats=("PNG", "JPEG", "WEBP")) as arquivo:
        arquivo.thumbnail((152, 152), Image.Resampling.LANCZOS)
        foto = ImageOps.exif_transpose(arquivo).convert("RGBA")
        return GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(foto.tobytes()),
            GdkPixbuf.Colorspace.RGB, True, 8, foto.width, foto.height, foto.width*4)


def simbolo(widget, cr):
    cor = widget.get_style_context().get_color(Gtk.StateFlags.NORMAL)
    Gdk.cairo_set_source_rgba(cr, cor)
    for i, altura in enumerate((12, 36, 58, 36, 18)):
        cr.rectangle(8+i*24, widget.get_allocated_height()/2+25-altura, 22, altura)
    cr.fill()


def resumo(shell, opcoes, foto, fechar=None):
    linha = Gtk.Box(spacing=22)
    linha.get_style_context().add_class("ficha")
    if foto and not opcoes["privado"]:
        limite = 80 + round(1.2 * opcoes["tamanho_retrato"])
        escala = limite / max(foto.get_width(), foto.get_height())
        largura = max(1, round(foto.get_width() * escala))
        altura = max(1, round(foto.get_height() * escala))
        marca = Gtk.Image.new_from_pixbuf(foto.scale_simple(largura, altura, GdkPixbuf.InterpType.BILINEAR))
    else:
        marca = Gtk.DrawingArea()
        marca.set_size_request(134, 76)
        marca.get_style_context().add_class("luz")
        marca.connect("draw", simbolo)
    linha.add(marca)
    grade = Gtk.Grid(column_spacing=16, row_spacing=4, valign=Gtk.Align.CENTER)
    linha.pack_start(grade, True, True, 0)

    def texto(valor, cor=False):
        label = Gtk.Label(label=valor, xalign=0, hexpand=True)
        label.set_ellipsize(Pango.EllipsizeMode.END)
        label.set_tooltip_text(valor)
        if cor:
            label.get_style_context().add_class("luz")
        return label

    usuario = "" if opcoes["privado"] or opcoes["ocultar_usuario"] else pwd.getpwuid(os.getuid()).pw_name
    maquina = "" if opcoes["privado"] or opcoes["ocultar_maquina"] else platform.node()
    titulo = texto("@".join(filter(None, (usuario, maquina))) or "Terminal Fósforo", True)
    titulo.get_style_context().add_class("maquina")
    titulo.set_margin_bottom(5)
    grade.attach(titulo, 0, 0, 2, 1)
    dados = informacoes(shell)
    for indice, campo in enumerate(CAMPOS, 1):
        if campo in opcoes["campos"].split(","):
            chave = texto(campo, True)
            chave.set_hexpand(False)
            chave.set_ellipsize(Pango.EllipsizeMode.NONE)
            grade.attach(chave, 0, indice, 1, 1)
            grade.attach(texto(dados.get(campo, "—")), 1, indice, 1, 1)
    if fechar:
        fechar.set_valign(Gtk.Align.START)
        linha.add(fechar)
    return linha
