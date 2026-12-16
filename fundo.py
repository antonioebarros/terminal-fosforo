"""Fundo compartilhado pelos painéis e pela prévia de aparência."""
import cairo
from gi.repository import Gdk, GdkPixbuf, GLib
from PIL import Image, ImageFilter, ImageOps


class Fundo:
    def __init__(self, preferencias):
        self.opcoes = preferencias
        self.imagem = None
        self.cache = None

    def carregar(self, caminho):
        imagem = None
        if caminho:
            with Image.open(caminho, formats=("PNG", "JPEG", "WEBP")) as arquivo:
                arquivo.thumbnail((3840, 3840))
                imagem = ImageOps.exif_transpose(arquivo).convert("RGBA")
        self.imagem = imagem
        self.opcoes["imagem"] = caminho
        self.cache = None

    def textura(self):
        intensidade = self.opcoes["intensidade"] if self.opcoes["vidro"] else 0
        if self.cache is None or self.cache[0] != intensidade:
            imagem = self.imagem
            if intensidade:
                # Limite o custo do filtro e mantenha o raio proporcional à foto.
                imagem = imagem.copy()
                imagem.thumbnail((1200, 1200))
                raio = max(imagem.size) * intensidade / 3000
                imagem = imagem.filter(ImageFilter.GaussianBlur(raio))
            pixbuf = GdkPixbuf.Pixbuf.new_from_bytes(
                GLib.Bytes.new(imagem.tobytes()), GdkPixbuf.Colorspace.RGB,
                True, 8, imagem.width, imagem.height, imagem.width * 4)
            self.cache = intensidade, pixbuf
        return self.cache[1]

    def desenhar(self, widget, cr):
        largura, altura = widget.get_allocated_width(), widget.get_allocated_height()
        cr.save()
        cr.rectangle(0, 0, largura, altura)
        cr.clip()
        cr.push_group()
        cr.set_source_rgb(16/255, 17/255, 19/255)
        cr.paint()
        if self.imagem is not None:
            foto = self.textura()
            w, h = foto.get_width(), foto.get_height()
            escala = max(largura/w, altura/h)
            cr.save()
            cr.translate((largura-w*escala)/2, (altura-h*escala)/2)
            cr.scale(escala, escala)
            Gdk.cairo_set_source_pixbuf(cr, foto, 0, 0)
            cr.get_source().set_extend(cairo.EXTEND_PAD)
            cr.paint_with_alpha(self.opcoes["opacidade"] / 100)
            cr.restore()
        if self.opcoes["vidro"]:
            cr.set_source_rgb(.74, .80, .86)
            cr.paint_with_alpha(.0007*self.opcoes["intensidade"])
        cr.pop_group_to_source()
        cr.set_operator(cairo.OPERATOR_CLEAR)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        if widget.get_screen().is_composited():
            cr.paint_with_alpha(1-self.opcoes["transparencia"]/100)
        else:
            cr.paint()
        cr.restore()
        return False
