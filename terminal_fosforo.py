#!/usr/bin/env python3
import os
from math import pi, cos
import pwd
import re
import threading
from pathlib import Path

import gi
import cairo
from gi.repository import GLib
GLib.set_prgname("terminal-fosforo")
GLib.set_application_name("Terminal Fósforo")
gi.require_version("Gtk", "3.0")
gi.require_version("Vte", "2.91")
from gi.repository import Gtk, Gdk, GdkPixbuf, Pango, Vte
from PIL import Image
from fundo import Fundo
import resumo
import volume
from painel import Painel
import sistema
import tema
import ficha


def icone_menu(nome):
    """Traços na mesma grade de 24 unidades em todos os temas de ícones."""
    caminhos = {
        "Hardware": "5 5 19 5 19 19 5 19 5 5;9 9 15 9 15 15 9 15 9 9;9 2 9 5;15 2 15 5;9 19 9 22;15 19 15 22;2 9 5 9;2 15 5 15;19 9 22 9;19 15 22 15",
        "Segurança": "12 2 21 6 20 14 17 18 12 22 7 18 4 14 3 6 12 2;8 12 11 15 16 9",
        "Registros": "5 3 19 3 19 21 5 21 5 3;8 8 16 8;8 12 16 12;8 16 13 16",
        "Terminal": "4 5 20 5 20 19 4 19 4 5;7 9 10 12 7 15;12 15 17 15",
        "Pacotes": "3 7 12 2 21 7 21 17 12 22 3 17 3 7 12 12 21 7;12 12 12 22;8 5 17 10",
        "Serviços": "3 7 7 7;11 7 21 7;3 17 13 17;17 17 21 17;7 5 11 5 11 9 7 9 7 5;13 15 17 15 17 19 13 19 13 15",
        "Contêineres": "3 3 10 3 10 10 3 10 3 3;14 3 21 3 21 10 14 10 14 3;3 14 10 14 10 21 3 21 3 14;14 14 21 14 21 21 14 21 14 14",
        "Armazenamento": "3 14 6 4 18 4 21 14 21 19 3 19 3 14 21 14;16 16.5 17 16.5",
    }
    area = Gtk.DrawingArea()
    area.set_size_request(18, 18)
    area.set_valign(Gtk.Align.CENTER)

    def desenhar(widget, cr):
        cr.scale(.75, .75)
        cr.set_line_width(1.7)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        Gdk.cairo_set_source_rgba(cr, widget.get_style_context().get_color(Gtk.StateFlags.NORMAL))
        if nome == "Rede":
            for raio in (2, 7, 12, 17):
                cr.new_sub_path()
                cr.arc(12, 21, raio, 1.27*pi, 1.73*pi)
        elif nome == "Aparência":
            cr.arc(12, 12, 9, pi/2, 2*pi)
            cr.curve_to(21, 19, 10, 11, 13, 18)
            cr.curve_to(14, 20, 13, 21, 12, 21)
            for x, y in ((7, 11), (11, 7), (16, 9)):
                cr.new_sub_path()
                cr.arc(x, y, .6, 0, 2*pi)
        else:
            for trecho in caminhos[nome].split(";"):
                coords = iter(map(float, trecho.split()))
                cr.move_to(next(coords), next(coords))
                for x, y in zip(coords, coords):
                    cr.line_to(x, y)
        cr.stroke()

    area.connect("draw", desenhar)
    return area


def estilo(widget, classe):
    widget.get_style_context().add_class(classe)
    return widget


def caixa(vertical=False, espaco=8, margem=0):
    box = Gtk.Box(orientation=int(vertical), spacing=espaco)
    box.set_border_width(margem)
    return box


def texto(valor, classe=""):
    label = Gtk.Label(label=valor, xalign=0)
    return estilo(label, classe) if classe else label


def botao(nome, acao, icone=None, classe="icone"):
    b = estilo(Gtk.Button(), classe)
    if icone:
        b.set_image(Gtk.Image.new_from_icon_name(icone+"-symbolic", Gtk.IconSize.BUTTON))
        b.set_tooltip_text(nome)
    else:
        b.set_label(nome)
    b.get_accessible().set_name(nome)
    b.connect("clicked", lambda *_: acao())
    return b


class Fosforo(Gtk.Window):
    def __init__(self):
        super().__init__(title="Terminal Fósforo")
        self.set_icon_name("terminal-fosforo")
        icone = Path(__file__).resolve().with_name("terminal-fosforo.svg")
        if icone.is_file():
            try:
                icones = [GdkPixbuf.Pixbuf.new_from_file(str(icone))]
                for tamanho in (16, 24):
                    pequeno = icone.parent / "design/icones" / f"grafite-{tamanho}.svg"
                    if pequeno.is_file():
                        icones.append(GdkPixbuf.Pixbuf.new_from_file(str(pequeno)))
                self.set_icon_list(icones)
            except GLib.Error:
                self.set_icon_name("utilities-terminal")
        self.set_default_size(1120, 720)
        visual = self.get_screen().get_rgba_visual()
        if visual:
            self.set_visual(visual)
        self.composicao = bool(visual and self.get_screen().is_composited())
        self.opcoes = tema.preferencias()
        self.cor, self.brilho = self.opcoes["cor"], self.opcoes["brilho"]
        self.fundo = Fundo(self.opcoes)
        self.em_foco = False
        self.provedor = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(self.get_screen(), self.provedor, 800)
        self.terminais = {}
        self.copia_privada = None
        self.expiracao = None
        self.connect("destroy", self.descartar_copia)
        self.connect("destroy", lambda *_: self.terminais.clear())
        self.sessao = 0
        self.shell = os.getenv("SHELL") or pwd.getpwuid(os.getuid()).pw_shell or "/bin/sh"
        header = Gtk.HeaderBar(show_close_button=False)
        self.set_titlebar(header)
        self.menu = botao("Alternar menu compacto", self.alternar, "open-menu")
        header.pack_start(self.menu)
        header.pack_start(texto("▂▆█▆▃", "luz"))
        header.pack_start(texto("Fósforo", "marca"))
        header.set_custom_title(texto(""))
        header.pack_end(botao("Fechar janela", self.close, "window-close"))
        header.pack_end(botao("Maximizar ou restaurar", lambda: self.unmaximize() if self.is_maximized() else self.maximize(), "window-maximize"))
        header.pack_end(botao("Minimizar", self.iconify, "window-minimize"))
        header.pack_end(botao("Modo Foco · F11", self.alternar_foco, "view-fullscreen"))
        raiz = caixa(espaco=0)
        self.add(raiz)
        self.lateral = estilo(caixa(True, 0), "lateral")
        raiz.add(self.lateral)
        nav = estilo(caixa(True, 4), "vidro")
        rolagem = Gtk.ScrolledWindow()
        rolagem.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        rolagem.add(nav)
        self.lateral.pack_start(rolagem, True, True, 0)
        self.grupo_sistema = texto("SISTEMA", "grupo")
        self.rotulos = []
        self.paginas = Gtk.Stack(transition_type=Gtk.StackTransitionType.NONE,
                                 transition_duration=0)
        self.paginas.connect("notify::visible-child", self.redesenhar_pagina)
        raiz.pack_start(self.paginas, True, True, 0)
        self.botoes = {}
        for nome in ["Terminal", *sistema.CONSULTAS, "Aparência"]:
            if nome == "Pacotes":
                nav.add(self.grupo_sistema)
            b = estilo(Gtk.Button(), "nav")
            b.set_tooltip_text(nome)
            b.get_accessible().set_name(nome)
            b.connect("clicked", lambda _, n=nome: self.abrir(n))
            linha = caixa(espaco=12)
            linha.add(icone_menu(nome))
            rotulo = texto(nome)
            self.rotulos.append(rotulo)
            linha.add(rotulo)
            b.add(linha)
            self.botoes[nome] = b
            if nome == "Aparência":
                nav.pack_end(b, False, False, 0)
            else:
                nav.add(b)
        self.paginas.add_named(self.console(), "Terminal")
        self.paginas.add_named(self.aparencia(), "Aparência")
        for nome in sistema.CONSULTAS:
            self.paginas.add_named(self.consulta(nome), nome)
        self.aplicar(False)
        self.connect("key-press-event", self.tecla)
        self.connect("size-allocate", self.redimensionar)
        self.connect("delete-event", self.sair)
        self.show_all()
        self.adaptar()
        self.nova()
        if self.opcoes["foco"]:
            self.alternar_foco()

    estreita = None

    def redimensionar(self, _, rect):
        if self.estreita != (rect.width < 850):
            self.estreita = rect.width < 850
            GLib.idle_add(self.adaptar)

    def adaptar(self):
        compacta = self.estreita or self.opcoes["compacta"]
        self.lateral.set_visible(not self.em_foco)
        self.lateral.set_size_request(64 if compacta else 200, -1)
        for w in [self.grupo_sistema, *self.rotulos]:
            w.set_visible(not compacta)
        ctx = self.lateral.get_style_context()
        (ctx.add_class if self.opcoes["densa"] else ctx.remove_class)("densa")
        self.rodape.set_visible(not self.em_foco and self.opcoes["estado"])

    def alternar(self):
        if self.estreita:
            self.lateral.set_visible(not self.lateral.get_visible())
        else:
            self.compacta.set_active(not self.opcoes["compacta"])

    def redesenhar_pagina(self, stack, *_):
        # Invalide também as janelas filhas do VTE após o GTK mapear a página.
        stack.queue_draw()
        if stack.get_visible_child_name() == "Terminal" and stack.get_mapped():
            stack.add_tick_callback(self.redesenhar_terminal)

    def redesenhar_terminal(self, stack, _relogio):
        if stack.get_visible_child_name() == "Terminal":
            self.queue_draw()
            janela = self.abas.get_window()
            if janela:
                janela.invalidate_rect(None, True)
        return GLib.SOURCE_REMOVE

    def abrir(self, nome):
        self.paginas.set_visible_child_name(nome)
        for key, b in self.botoes.items():
            ctx = b.get_style_context()
            (ctx.add_class if key == nome else ctx.remove_class)("ativo")
        if nome == "Terminal":
            self.focar()
        elif nome in sistema.CONSULTAS:
            self.paginas.get_visible_child().atualizar()

    def aparencia(self):
        area = estilo(Gtk.ScrolledWindow(), "consulta")
        col = caixa(True, 16, 26)
        area.add(col)
        topo = caixa()
        topo.pack_start(texto("Aparência", "titulo"), True, True, 0)
        topo.add(botao("Ver terminal", lambda: self.abrir("Terminal"), classe="secundario"))
        col.add(topo)
        abas = estilo(caixa(espaco=2), "categorias")
        navegacao = Gtk.ScrolledWindow()
        navegacao.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
        navegacao.add(abas)
        col.add(navegacao)
        self.amostra_fundo = caixa(True, 6)
        self.amostra_fundo.set_size_request(-1, 114)
        self.amostra_fundo.connect("draw", self.fundo.desenhar)
        self.exemplo = texto("")
        self.exemplo.set_ellipsize(Pango.EllipsizeMode.END)
        self.exemplo.set_margin_top(12)
        self.exemplo.set_margin_start(16)
        self.amostra_fundo.pack_start(self.exemplo, True, True, 0)
        linha = caixa()
        linha.connect("draw", self.previa_comando)
        self.prompt_previa = texto("")
        self.prompt_previa.set_margin_start(16)
        self.prompt_previa.set_margin_top(6)
        self.prompt_previa.set_margin_bottom(6)
        linha.add(self.prompt_previa)
        self.amostra_fundo.add(linha)
        col.add(self.amostra_fundo)
        self.secoes = Gtk.Stack(hhomogeneous=False, vhomogeneous=False)
        col.add(self.secoes)
        self.categorias = {}

        def selecionar(nome):
            self.secoes.set_visible_child_name(nome)
            self.amostra_fundo.set_visible(nome not in ("Resumo", "Privacidade"))
            for chave, b in self.categorias.items():
                ctx = b.get_style_context()
                (ctx.add_class if chave == nome else ctx.remove_class)("ativo")
            area.get_vadjustment().set_value(0)

        for nome, montar in (("Geral", self.controles_gerais), ("Cores", self.controles_cores),
                            ("Tipografia", self.controles_fonte), ("Fundo", self.controles_fundo),
                            ("Resumo", self.controles_ficha), ("Privacidade", self.controles_privacidade)):
            b = botao(nome, lambda n=nome: selecionar(n), classe="categoria")
            abas.add(b)
            self.categorias[nome] = b
            grupo = caixa(True, 14)
            self.secoes.add_named(grupo, nome)
            montar(grupo)
        self.secoes.show_all()
        selecionar("Geral")
        self.aviso = texto("", "subtexto")
        self.aviso.set_line_wrap(True)
        col.add(self.aviso)
        return area

    def opcao(self, col, nome, controle):
        linha = estilo(caixa(), "opcao")
        rotulo = texto(nome)
        rotulo.set_line_wrap(True)
        linha.pack_start(rotulo, True, True, 0)
        controle.get_accessible().set_name(nome)
        controle.set_valign(Gtk.Align.CENTER)
        linha.add(controle)
        col.add(linha)
        return controle

    def interruptor(self, col, nome, chave):
        controle = Gtk.Switch(active=self.opcoes[chave])
        controle.connect("notify::active", lambda w, _: self.configurar(chave, w.get_active()))
        return self.opcao(col, nome, controle)

    def controle_escala(self, col, nome, chave):
        controle = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        controle.set_size_request(200, -1)
        controle.set_value_pos(Gtk.PositionType.RIGHT)
        controle.set_value(self.opcoes[chave])
        controle.connect("format-value", lambda _, v: f"{v:.0f}%")
        controle.connect("value-changed", lambda w: self.configurar(chave, round(w.get_value())))
        return self.opcao(col, nome, controle)

    def controles_cores(self, col):
        self.nome_cor = texto("", "secao")
        col.add(self.nome_cor)
        cores = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, column_spacing=4,
                            min_children_per_line=1, max_children_per_line=7, homogeneous=True)
        self.amostras = {}
        for nome in tema.CORES:
            b = botao(nome, lambda n=nome: self.selecionar(n), classe="amostra")
            b.set_name(nome)
            b.set_size_request(32, 32)
            b.set_halign(Gtk.Align.CENTER)
            self.amostras[nome] = b
            grupo = caixa(True, 6)
            grupo.add(b)
            grupo.add(Gtk.Label(label=nome))
            cores.add(grupo)
        col.add(cores)
        self.personalizada = Gtk.ColorButton()
        self.personalizada.props.use_alpha = False
        self.personalizada.connect("color-set", self.escolher_cor)
        self.opcao(col, "Cor personalizada", self.personalizada)
        self.escala = self.controle_escala(col, "Brilho ambiente", "brilho")
        self.controle_escala(col, "Iluminação do comando", "faixa")

    def escolher_cor(self, controle):
        c = controle.get_rgba()
        rgb = (c.red, c.green, c.blue)
        luminosidade = sum(p * (v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4)
                           for p, v in zip((.2126, .7152, .0722), rgb))
        if luminosidade < .24:
            self.aplicar(False)
            self.aviso.set_text("Escolha uma cor mais clara para manter o contraste com o grafite.")
            return
        self.selecionar("#" + "".join(f"{round(x*255):02X}" for x in rgb))

    def controles_fonte(self, col):
        grupo = caixa(True, 12)
        grupo.add(texto("Fonte do terminal", "secao"))
        self.seletor_fonte = Gtk.FontButton(title="Fonte e estilo do terminal")
        self.seletor_fonte.set_level(Gtk.FontChooserLevel.STYLE | Gtk.FontChooserLevel.SIZE)
        self.seletor_fonte.set_preview_text("~  $  ls  ·  Documentos  0O  1Il  {}  []")
        # O VTE reserva itálico e oblíquo para as sequências ANSI dos programas.
        self.seletor_fonte.set_filter_func(
            lambda familia, face, *_: face is None or face.describe().get_style() == Pango.Style.NORMAL)
        self.seletor_fonte.set_show_style(True)
        self.seletor_fonte.get_accessible().set_name("Escolher fonte e estilo")
        grupo.add(self.seletor_fonte)
        linha = caixa()
        linha.add(texto("Estilo"))
        self.peso = Gtk.ComboBoxText()
        self.peso.get_accessible().set_name("Peso da fonte")
        for peso, nome in ((300, "Leve"), (400, "Normal"), (500, "Médio"),
                           (600, "Seminegrito"), (700, "Negrito"), (900, "Pesado")):
            self.peso.append(str(peso), nome)
        linha.add(self.peso)
        linha.add(texto("Tamanho (pt)"))
        self.tamanho = Gtk.SpinButton.new_with_range(6, 72, 0.5)
        self.tamanho.set_numeric(True)
        self.tamanho.get_accessible().set_name("Tamanho em pontos")
        linha.add(self.tamanho)
        linha.add(botao("Restaurar fonte", lambda: self.definir_fonte(tema.PADRAO["fonte"]),
                        "edit-undo"))
        grupo.add(linha)
        dica = texto("Clique na fonte para escolher o estilo. Fontes monoespaçadas mantêm as colunas alinhadas.")
        dica.set_line_wrap(True)
        grupo.add(dica)
        self.amostra_fonte = estilo(texto("~  $  ls   0O  1Il  áé  []"), "previa")
        self.amostra_fonte.set_ellipsize(Pango.EllipsizeMode.END)
        grupo.add(self.amostra_fonte)
        col.add(grupo)
        self.definir_fonte(self.opcoes["fonte"], inicial=True)
        self.seletor_fonte.connect("font-set", lambda w: self.definir_fonte(w.get_font()))
        self.tamanho.connect("value-changed", self.mudar_tamanho)
        self.peso.connect("changed", self.mudar_peso)

    def mudar_peso(self, controle):
        valor = controle.get_active_id()
        if valor and int(valor) != self.fonte.get_weight():
            fonte = self.fonte.copy()
            fonte.set_weight(Pango.Weight(int(valor)))
            self.definir_fonte(fonte.to_string())

    def mudar_tamanho(self, controle):
        tamanho = round(controle.get_value() * Pango.SCALE)
        if self.fonte.get_size() != tamanho:
            fonte = self.fonte.copy()
            fonte.set_size(tamanho)
            self.definir_fonte(fonte.to_string())

    def definir_fonte(self, nome, inicial=False):
        fonte = Pango.FontDescription.from_string(nome)
        if not fonte.get_family() or not fonte.get_size():
            fonte = Pango.FontDescription.from_string(tema.PADRAO["fonte"])
        fonte.set_size(max(6 * Pango.SCALE, min(72 * Pango.SCALE, fonte.get_size())))
        fonte.set_style(Pango.Style.NORMAL)
        self.fonte = fonte
        peso = str(int(fonte.get_weight()))
        if not self.peso.set_active_id(peso):
            self.peso.append(peso, "Peso " + peso)
            self.peso.set_active_id(peso)
        self.opcoes["fonte"] = fonte.to_string()
        self.seletor_fonte.set_font_desc(fonte)
        self.tamanho.set_value(fonte.get_size() / Pango.SCALE)
        atributos = Pango.AttrList()
        atributos.insert(Pango.attr_font_desc_new(fonte))
        self.amostra_fonte.set_attributes(atributos)
        self.exemplo.set_attributes(atributos)
        self.prompt_previa.set_attributes(atributos)
        for term in self.terminais:
            term.set_font(fonte)
        if not inicial:
            self.gravar()

    def controles_fundo(self, col):
        col.add(texto("Imagem do terminal", "secao"))
        linha = caixa()
        linha.add(botao("Escolher imagem", self.escolher_imagem, classe="principal"))
        linha.add(botao("Remover", lambda: self.imagem(""), classe="nav"))
        col.add(linha)
        self.nome_imagem = texto("")
        self.nome_imagem.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        col.add(self.nome_imagem)
        self.imagem(self.opcoes["imagem"], inicial=True)
        self.controle_escala(col, "Visibilidade da imagem", "opacidade")
        self.transparencia = self.controle_escala(col, "Transparência do fundo", "transparencia")
        if not self.composicao:
            aviso = texto("⚠ A sessão gráfica atual não oferece transparência.")
            aviso.set_line_wrap(True)
            col.add(aviso)
        self.vidro = self.interruptor(col, "Vidro fosco", "vidro")
        self.intensidade = self.controle_escala(col, "Intensidade do vidro", "intensidade")
        self.intensidade.set_sensitive(self.opcoes["vidro"])

    def controles_gerais(self, col):
        col.add(texto("Interface", "secao"))
        self.inicial = Gtk.ComboBoxText()
        self.inicial.get_accessible().set_name("Modo ao iniciar")
        self.inicial.append_text("Padrão · interface completa")
        self.inicial.append_text("Foco · somente terminal")
        self.inicial.set_active(int(self.opcoes["foco"]))
        self.inicial.connect("changed", lambda w: self.configurar("foco", w.get_active() == 1))
        self.opcao(col, "Ao iniciar", self.inicial)
        self.compacta = self.interruptor(col, "Barra lateral somente com ícones", "compacta")
        self.interruptor(col, "Reduzir espaço entre itens do menu", "densa")
        self.interruptor(col, "Mostrar barra de estado", "estado")
        self.interruptor(col, "Mostrar resumo na primeira aba", "ficha")
        self.animar_cursor = self.interruptor(col, "Pulsação suave do cursor", "animar_cursor")
        atalhos = Gtk.Expander(label="Atalhos do terminal")
        col.add(atalhos)
        ajuda = texto("F11 volta aos menus. Os atalhos funcionam nos dois modos.\n"
                      "Ctrl+Shift+T  ·  Nova aba\n"
                      "Ctrl+Tab  ·  Próxima aba     Ctrl+Shift+Tab  ·  Aba anterior\n"
                      "Ctrl+Shift+→  ·  Dividir à direita\n"
                      "Ctrl+Shift+↓  ·  Dividir abaixo\n"
                      "Ctrl+Shift+P  ·  Alternar painel")
        ajuda.set_line_wrap(True)
        ajuda.set_margin_top(10)
        atalhos.add(ajuda)

    def controles_privacidade(self, col):
        self.modo_privado = self.interruptor(col, "Modo privado", "privado")
        dica = texto("Oculta nome, computador, retrato e caminho no rodapé, bloqueia os registros "
                     "e limita novas cópias a 60 segundos. As preferências individuais são preservadas.", "subtexto")
        dica.set_line_wrap(True)
        col.add(dica)
        self.privacidade = caixa(True, 12)
        col.add(self.privacidade)
        for nome, chave in (("Ocultar usuário no resumo", "ocultar_usuario"),
                            ("Ocultar computador no resumo", "ocultar_maquina"),
                            ("Abreviar pasta pessoal com ~", "abreviar_pasta"),
                            ("Limitar novas cópias a 60 segundos", "copia_temporaria"),
                            ("Bloquear consultas de registros", "bloquear_logs")):
            self.interruptor(self.privacidade, nome, chave)
        self.privacidade.set_sensitive(not self.opcoes["privado"])
        self.interruptor(col, "Sem histórico de rolagem nos novos painéis", "sem_rolagem")
        aviso = texto("A saída dos comandos, o histórico do shell, o papel de parede e cópias "
                      "guardadas por outros aplicativos continuam fora deste controle.", "subtexto")
        aviso.set_line_wrap(True)
        col.add(aviso)

    def controles_ficha(self, col):
        self.previa_ficha = estilo(caixa(True, 0), "leitura")
        col.add(self.previa_ficha)
        self.controle_escala(col, "Tamanho do retrato", "tamanho_retrato")
        col.add(texto("Informações exibidas", "secao"))
        campos = Gtk.Grid(column_spacing=12, row_spacing=8)
        col.add(campos)
        self.campos = {}

        def atualizar(*_):
            ativos = ",".join(k for k, b in self.campos.items() if b.get_active())
            self.configurar("campos", ativos)
            self.atualizar_fichas()

        for i, campo in enumerate(ficha.CAMPOS):
            b = Gtk.CheckButton(label=campo)
            b.set_active(campo in self.opcoes["campos"].split(","))
            self.campos[campo] = b
            campos.attach(b, i % 3, i // 3, 1, 1)
            b.connect("toggled", atualizar)
        linha = caixa()
        linha.add(botao("Imagem do resumo", lambda: self.escolher_imagem(True), classe="principal"))
        linha.add(botao("Usar símbolo", lambda: self.retrato(""), classe="nav"))
        col.add(linha)
        self.nome_retrato = texto("")
        self.nome_retrato.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        col.add(self.nome_retrato)
        self.foto_ficha = None
        self.retrato(self.opcoes["retrato"], inicial=True)

    def retrato(self, caminho, inicial=False):
        try:
            self.foto_ficha = ficha.miniatura(caminho)
        except (OSError, ValueError, Image.DecompressionBombError):
            self.nome_retrato.set_text("Imagem indisponível. Escolha outra imagem.")
        else:
            self.nome_retrato.set_text(Path(caminho).name if caminho else "Símbolo do Fósforo")
            if not inicial:
                self.configurar("retrato", caminho)
        self.atualizar_fichas()

    def atualizar_fichas(self):
        for anterior in self.previa_ficha.get_children():
            anterior.destroy()
        self.previa_ficha.add(ficha.resumo(self.shell, self.opcoes, self.foto_ficha))
        self.previa_ficha.show_all()
        for pagina in self.abas.get_children():
            if pagina.ficha:
                self.mostrar_ficha(pagina)

    def mostrar_ficha(self, pagina):
        if pagina.ficha:
            pagina.ficha.destroy()
        fechar = botao("Ocultar resumo", self.alternar_ficha, "window-close")
        pagina.ficha = ficha.resumo(self.shell, self.opcoes, self.foto_ficha, fechar)
        pagina.pack_start(pagina.ficha, False, False, 0)
        pagina.reorder_child(pagina.ficha, 0)
        pagina.ficha.show_all()

    def alternar_ficha(self):
        pagina = self.pagina()
        if pagina.ficha:
            pagina.ficha.destroy()
            pagina.ficha = None
        else:
            self.mostrar_ficha(pagina)
        self.focar()

    def escolher_imagem(self, retrato=False):
        dialogo = Gtk.FileChooserDialog(title="Imagem do resumo" if retrato else "Imagem de fundo", transient_for=self,
                                        action=Gtk.FileChooserAction.OPEN)
        dialogo.add_buttons("Cancelar", Gtk.ResponseType.CANCEL, "Abrir", Gtk.ResponseType.OK)
        filtro = Gtk.FileFilter()
        filtro.set_name("PNG, JPEG ou WebP")
        for tipo in ("image/png", "image/jpeg", "image/webp"):
            filtro.add_mime_type(tipo)
        dialogo.add_filter(filtro)
        if dialogo.run() == Gtk.ResponseType.OK:
            (self.retrato if retrato else self.imagem)(dialogo.get_filename())
        dialogo.destroy()

    def imagem(self, caminho, inicial=False):
        try:
            self.fundo.carregar(caminho)
        except (OSError, ValueError, Image.DecompressionBombError):
            self.nome_imagem.set_text("⚠ Imagem indisponível. Escolha outra imagem.")
            return
        self.nome_imagem.set_text(Path(caminho).name if caminho else "Fundo grafite")
        if not inicial:
            self.configurar("imagem", caminho)

    def configurar(self, chave, valor):
        self.opcoes[chave] = valor
        if chave == "brilho":
            self.aplicar()
            return
        if chave in ("compacta", "densa", "estado"):
            self.adaptar()
        if chave in ("privado", "abreviar_pasta"):
            self.status()
        if chave == "privado":
            self.privacidade.set_sensitive(not valor)
        if chave in ("privado", "bloquear_logs"):
            for nome in ("Registros", "Serviços"):
                self.paginas.get_child_by_name(nome).limpar()
        if chave in ("privado", "ocultar_usuario", "ocultar_maquina", "tamanho_retrato"):
            self.atualizar_fichas()
        if chave == "animar_cursor":
            for term in self.terminais:
                self.sincronizar_cursor(term)
        if chave == "faixa":
            for term in self.terminais:
                term.queue_draw()
        self.intensidade.set_sensitive(self.opcoes["vidro"])
        self.amostra_fundo.queue_draw()
        self.abas.queue_draw()
        self.gravar()

    def gravar(self):
        self.opcoes.update(cor=self.cor, brilho=self.brilho)
        ok = tema.salvar(**self.opcoes)
        self.aviso.set_text("✓ Salvamento automático" if ok else "⚠ Falha ao salvar. Ajustes válidos nesta sessão.")

    def alternar_foco(self):
        self.em_foco = not self.em_foco
        self.abrir("Terminal")
        self.busca.hide()
        for w in (self.get_titlebar(), self.barra):
            w.set_visible(not self.em_foco)
        self.abas.set_show_tabs(not self.em_foco)
        self.arraste.set_visible(self.em_foco)
        self.adaptar()
        self.focar()

    def selecionar(self, nome):
        self.cor = nome
        self.aplicar()

    def aplicar(self, gravar=True):
        self.brilho = round(self.escala.get_value())
        self.provedor.load_from_data(tema.css(self.cor, self.brilho).encode())
        ansi = tema.paleta_ansi(self.cor)
        self.prompt_previa.set_markup(
            f'<span foreground="{ansi[14]}">~</span>  <span foreground="{ansi[11]}">$</span>  '
            f'<span foreground="{ansi[14]}">█</span>')
        self.exemplo.set_markup(
            f'<span foreground="{ansi[14]}">~</span>  <span foreground="{ansi[11]}">$</span>  '
            f'<span foreground="{tema.TEXTO_TERMINAL}">ls</span>'
            f'\n<span foreground="{ansi[4]}" weight="bold">Documentos   Imagens</span>')
        valor = tema.destaque(self.cor)
        self.nome_cor.set_text("Cor de destaque  ·  " + valor)
        cor = Gdk.RGBA()
        cor.parse(valor)
        self.personalizada.set_rgba(cor)
        for nome, b in self.amostras.items():
            b.set_label("✓" if nome == self.cor else "")
            b.get_accessible().set_name(nome + (" selecionada" if nome == self.cor else ""))
        for term in self.terminais:
            self.aplicar_paleta(term)
        if gravar:
            self.gravar()
        else:
            self.aviso.set_text("✓ Salvamento automático")

    def aplicar_paleta(self, term):
        def rgba(valor):
            cor = Gdk.RGBA()
            cor.parse(valor)
            return cor

        fundo = rgba(tema.FUNDO_TERMINAL)
        destaque = rgba(tema.destaque(self.cor))
        term.set_colors(rgba(tema.TEXTO_TERMINAL), fundo,
                        [rgba(valor) for valor in tema.paleta_ansi(self.cor)])
        term.set_color_highlight(destaque)
        term.set_color_highlight_foreground(fundo)
        term.cor_cursor = destaque
        term.set_color_cursor(destaque)
        term.set_color_cursor_foreground(fundo)
        term.queue_draw()

    def sincronizar_cursor(self, term, *_):
        if term.pulso:
            GLib.source_remove(term.pulso)
            term.pulso = None
        term.set_color_cursor(term.cor_cursor)
        if (not self.opcoes["animar_cursor"] or not term.has_focus() or not term.get_mapped()
                or not term.get_settings().get_property("gtk-enable-animations")):
            return
        inicio = GLib.get_monotonic_time()

        def pulsar():
            if not term.has_focus() or not term.get_mapped():
                term.pulso = None
                term.set_color_cursor(term.cor_cursor)
                return GLib.SOURCE_REMOVE
            fase = (GLib.get_monotonic_time() - inicio) / 2_400_000
            brilho = .85 + .15 * cos(2 * pi * fase)
            cor = term.cor_cursor
            term.set_color_cursor(Gdk.RGBA(cor.red * brilho, cor.green * brilho, cor.blue * brilho, 1))
            return GLib.SOURCE_CONTINUE

        term.pulso = GLib.timeout_add(50, pulsar)

    def limites_comando(self, term):
        """Linhas físicas do comando em edição, em coordenadas do histórico."""
        cursor = term.get_cursor_position()[1]
        if Path(self.shell).name != "bash" or not hasattr(term, "get_text_range_format"):
            return cursor, cursor

        ajuste = term.get_vadjustment()
        primeira = int(ajuste.get_value())
        ultima = min(int(ajuste.get_upper()), primeira + term.get_row_count())
        colunas = term.get_column_count()

        def conteudo(linha):
            parte, _ = term.get_text_range_format(Vte.Format.TEXT, linha, 0, linha, colunas)
            return (parte or "").rstrip("\n")

        # O PS1 do Fósforo é caminho, dois espaços, $ ou # e dois espaços.
        # Leia uma linha por vez para preservar as quebras automáticas do VTE.
        inicio = cursor
        for linha in range(cursor, primeira - 1, -1):
            if re.match(r"^(?:~|/).*?  [#$](?:  | *$)", conteudo(linha)):
                inicio = linha
                break
        else:
            # Um comando maior que a janela pode ocultar o próprio prompt.
            if primeira > 0 and cursor == ultima - 1:
                inicio = primeira

        # Durante a edição, o cursor pode voltar ao meio do comando.
        fim = cursor
        for linha in range(ultima - 1, cursor, -1):
            if conteudo(linha).strip():
                fim = linha
                break
        return inicio, fim

    def desenhar_faixa(self, term, cr):
        # O VTE desenha os caracteres sobre a faixa, sem sobrepor a seleção.
        pty = term.get_pty()
        if not pty or term.pid <= 0 or term.comando:
            return False
        try:
            if os.tcgetpgrp(pty.get_fd()) != term.pid:
                return False
        except OSError:
            return False
        largura = term.get_allocated_width()
        altura = term.get_char_height()
        ajuste = term.get_vadjustment()
        linha = term.get_cursor_position()[1] - ajuste.get_value()
        if not 0 <= linha < term.get_row_count():
            return False
        padding = term.get_style_context().get_padding(Gtk.StateFlags.NORMAL)
        inicio, fim = self.limites_comando(term)
        linhas = fim - inicio + 1
        y = padding.top + (inicio - ajuste.get_value()) * altura
        margem = min(8, altura // 2)
        topo = y - margem
        base = y + linhas * altura + margem
        centro = padding.top + (linha + .5) * altura
        extenso = linhas > 1 and linhas >= term.get_row_count() * .5
        return self.pintar_faixa(cr, largura, topo, base, linhas, altura, centro, extenso)

    def previa_comando(self, widget, cr):
        altura = widget.get_allocated_height()
        return self.pintar_faixa(cr, widget.get_allocated_width(), 0, altura, 1, altura, altura/2, False)

    def pintar_faixa(self, cr, largura, topo, base, linhas, altura, centro, extenso):
        raio = min(12, largura / 2, (base-topo)/2)
        cr.save()
        cr.new_sub_path()
        for x, cy, a in ((largura-raio, topo+raio, -1), (largura-raio, base-raio, 0),
                         (raio, base-raio, 1), (raio, topo+raio, 2)):
            cr.arc(x, cy, raio, a*pi/2, (a+1)*pi/2)
        cr.close_path()
        cor = Gdk.RGBA()
        cor.parse(tema.destaque(self.cor))
        intensidade = self.opcoes["faixa"] / 100
        if linhas == 1:
            gradiente = cairo.LinearGradient(0, topo, largura*.36, topo+largura*.25)
        else:
            gradiente = cairo.LinearGradient(0, 0, largura*.48, 0)
            intensidade *= .24 if extenso else .52
        rgb = cor.red, cor.green, cor.blue
        gradiente.add_color_stop_rgba(0, *rgb, .76 * intensidade)
        gradiente.add_color_stop_rgba(.08, *rgb, .30 * intensidade)
        gradiente.add_color_stop_rgba(1, *rgb, 0)
        cr.set_source(gradiente)
        cr.fill_preserve()
        cr.set_line_width(1)
        cr.set_source_rgba(1, 1, 1, .13)
        cr.stroke_preserve()
        if linhas > 1:
            cr.clip()
            luz = cairo.RadialGradient(0, centro, 0, 0, centro, altura * 3)
            luz.add_color_stop_rgba(0, *rgb, .15 * self.opcoes["faixa"] / 100)
            luz.add_color_stop_rgba(1, *rgb, 0)
            cr.set_source(luz)
            cr.paint()
            if extenso:
                cr.set_source_rgba(*rgb, .75)
                cr.rectangle(0, topo, 3, base - topo)
                cr.fill()
        else:
            cr.new_path()
        cr.restore()
        return False

    def consulta(self, nome):
        area = Gtk.ScrolledWindow()
        col = caixa(True, 16, 24)
        area.add(col)
        estilo(area, "consulta")
        linha = caixa()
        linha.pack_start(texto(nome, "titulo"), True, True, 0)
        opcoes = Gtk.ComboBoxText()
        opcoes.append_text("Visão geral")
        for chave in sistema.CONSULTAS[nome]:
            opcoes.append_text(chave)
        opcoes.set_active(0)
        linha.add(opcoes)
        if nome == "Pacotes":
            for acao in ("Instalar", "Remover", "Atualizar"):
                opcoes.append_text(acao)
        col.add(linha)
        label = texto("")
        entrada = Gtk.Entry()
        for w in (label, entrada):
            w.set_no_show_all(True)
            col.add(w)
        scroll = Gtk.ScrolledWindow()
        view = Gtk.TextView(editable=False, left_margin=16, top_margin=16, bottom_margin=16)
        scroll.add(view)

        def executar_pacote_confirmado(acao, alvo):
            try:
                args = sistema.comando_pacote(acao, alvo)
            except ValueError as erro:
                if painel.get_visible():
                    painel.resumo.set_text(f"⚠ {erro}")
                else:
                    buffer.set_text(f"⚠ {erro}")
                return
            if self.confirmar("Executar a operação em uma nova aba?", " ".join(args), "Executar"):
                self.nova(args)

        def operar_volume(acao):
            detalhe = f"Destino: {volume.DESTINO}\n"
            if acao in (volume.FECHAR, volume.BLOQUEAR):
                detalhe += "Serviços dependentes podem perder acesso. Nenhum processo será encerrado."
            else:
                detalhe += "Digite as senhas solicitadas apenas na nova aba do terminal."
            if self.confirmar(f"{acao} dados?", detalhe, acao):
                self.nova(["/usr/bin/python3", str(Path(volume.__file__).resolve()), acao])

        painel = Painel(lambda alvo: executar_pacote_confirmado("Atualizar", alvo), operar_volume,
                        armazenamento=nome == "Armazenamento")
        for bloco in (scroll, painel):
            col.pack_start(bloco, True, True, 0)
            bloco.show_all()
            bloco.set_no_show_all(True)
        buffer = view.get_buffer()
        versao = 0

        def limpar():
            nonlocal versao
            versao += 1
            buffer.set_text("")
            entrada.set_text("")
            painel.busca.set_text("")
            painel.carregar([], "")

        area.limpar = limpar

        def atualizar(*_, executar_pacote=False):
            nonlocal versao
            versao += 1
            pedido = versao
            chave = opcoes.get_active_text()
            registros = nome == "Registros" or (nome == "Serviços" and chave == "Erros recentes")
            if registros and (self.opcoes["privado"] or self.opcoes["bloquear_logs"]):
                limpar()
                painel.hide()
                scroll.show()
                buffer.set_text("Consulta bloqueada em Aparência → Privacidade.")
                return
            geral = chave == "Visão geral"
            painel.set_visible(geral)
            scroll.set_visible(not geral)
            valor = entrada.get_text().strip()
            operacao = chave in ("Instalar", "Remover", "Atualizar")
            campos = {"Dependências": "Nome do pacote", "SMART": "Disco (exemplo /dev/sda)",
                      "Permissões de um caminho": "Arquivo ou pasta (exemplo ~/Documentos)"}
            campo = chave in campos or operacao
            consultar.set_label(chave if operacao else "Consultar")
            label.set_text(campos.get(chave, "Nome do pacote"))
            entrada.get_accessible().set_name(label.get_text())
            for w in (label, entrada):
                w.set_visible(campo)
            if operacao:
                buffer.set_text(f"Informe um pacote. Revise a operação antes de autorizar o {sistema.GERENCIADOR}.")
                if executar_pacote:
                    executar_pacote_confirmado(chave, valor)
                return
            if geral:
                painel.resumo.set_text("Consultando…")
                painel.set_sensitive(False)
            else:
                buffer.set_text("Consultando…")

            def mostrar(saida):
                if pedido == versao:
                    if geral:
                        painel.carregar(*saida)
                        painel.set_sensitive(True)
                    else:
                        buffer.set_text(saida)

            def executar():
                try:
                    saida = resumo.consultar(nome) if geral else sistema.consultar(nome, chave, valor)
                except (ValueError, KeyError, TypeError, OSError) as erro:
                    aviso = f"⚠ {erro}"
                    saida = ([], aviso) if geral else aviso
                GLib.idle_add(mostrar, saida)
            threading.Thread(target=executar, daemon=True).start()

        area.atualizar = atualizar
        consultar = botao("Consultar", lambda: atualizar(executar_pacote=True), classe="secundario")
        linha.add(consultar)
        entrada.connect("activate", lambda *_: consultar.clicked())
        opcoes.connect("changed", atualizar)
        return area

    def cursor_arraste(self, faixa):
        cursor = Gdk.Cursor.new_from_name(faixa.get_display(), "move")
        faixa.get_parent_window().set_cursor(cursor)

    def mover_janela(self, _, evento):
        if not self.em_foco or evento.button != 1 or evento.type != Gdk.EventType.BUTTON_PRESS:
            return False
        self.begin_move_drag(evento.button, int(evento.x_root), int(evento.y_root), evento.time)
        return True

    def console(self):
        col = caixa(True, 0)
        self.barra = barra = caixa(espaco=0)
        self.caminho = texto("", "meta")
        self.caminho.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        barra.add(botao("Resumo do sistema · Ctrl Shift I", self.alternar_ficha, "dialog-information"))
        self.botao_copiar = botao("Copiar seleção · Ctrl+Shift+C ou Ctrl+Insert",
                                  lambda: self.copiar(self.pagina().ativo), "edit-copy")
        self.botao_copiar.set_focus_on_click(False)
        self.botao_copiar.set_sensitive(False)
        barra.add(self.botao_copiar)
        barra.add(botao("Pesquisar · Ctrl Shift F", self.pesquisar, "edit-find"))
        barra.add(botao("Dividir à direita · Ctrl+Shift+→", lambda: self.dividir(False), "view-dual"))
        barra.add(botao("Dividir abaixo · Ctrl+Shift+↓", lambda: self.dividir(True), "go-bottom"))
        barra.add(botao("Fechar painel", self.fechar, "window-close"))
        self.busca = caixa(margem=8)
        self.busca.set_no_show_all(True)
        self.termo = Gtk.SearchEntry(placeholder_text="Pesquisar no painel ativo")
        self.termo.connect("activate", lambda *_: self.buscar())
        self.termo.connect("stop-search", lambda *_: self.pesquisar())
        self.busca.pack_start(self.termo, True, True, 0)
        self.busca.add(botao("Anterior", lambda: self.buscar(True), "go-up"))
        self.busca.add(botao("Próxima", self.buscar, "go-down"))
        self.busca.add(botao("Fechar pesquisa", self.pesquisar, "window-close"))

        for w in self.busca.get_children():
            w.show_all()
        col.add(self.busca)
        self.abas = Gtk.Notebook(scrollable=True)
        nova = botao("Nova aba · Ctrl+Shift+T", self.nova, "list-add")
        self.abas.set_action_widget(nova, Gtk.PackType.START)
        self.abas.set_action_widget(barra, Gtk.PackType.END)
        nova.show_all()
        barra.show_all()
        self.abas.connect("switch-page", lambda *_: GLib.idle_add(self.focar))
        # A sobreposição ocupa só a margem superior já existente (16 px).
        camada = Gtk.Overlay()
        camada.add(self.abas)
        self.arraste = Gtk.EventBox(visible_window=False, valign=Gtk.Align.START)
        self.arraste.set_size_request(-1, 12)
        self.arraste.set_no_show_all(True)
        self.arraste.connect("button-press-event", self.mover_janela)
        self.arraste.connect("realize", self.cursor_arraste)
        camada.add_overlay(self.arraste)
        col.pack_start(camada, True, True, 0)
        self.estado = texto("", "meta")
        self.rodape = estilo(caixa(espaco=16), "rodape")
        self.rodape.add(texto("●", "luz"))
        self.shell_atual = texto("", "meta")
        self.rodape.add(self.shell_atual)
        self.rodape.pack_start(self.caminho, True, True, 0)
        self.estado.set_ellipsize(Pango.EllipsizeMode.END)
        self.rodape.add(self.estado)
        col.pack_end(self.rodape, False, False, 0)
        return col

    def pagina(self):
        return self.abas.get_nth_page(self.abas.get_current_page())

    def focar(self):
        if self.pagina() and self.paginas.get_visible_child_name() == "Terminal":
            self.pagina().ativo.grab_focus()
            self.status()

    def atualizar_copia(self, term):
        if self.pagina() and self.pagina().ativo == term:
            self.botao_copiar.set_sensitive(term.get_has_selection())

    def descartar_copia(self, *_):
        if self.expiracao:
            GLib.source_remove(self.expiracao)
            self.expiracao = None
        dono, self.copia_privada = self.copia_privada, None
        if dono:
            dono.destroy()
        return GLib.SOURCE_REMOVE

    def copiar_temporariamente(self, trecho):
        # Soltar apenas a nossa seleção, sem apagar uma cópia posterior de outro aplicativo.
        self.descartar_copia()
        dono = Gtk.Invisible.new()
        dono.realize()
        for alvo in ("UTF8_STRING", "text/plain;charset=utf-8", "text/plain", "STRING"):
            Gtk.selection_add_target(dono, Gdk.SELECTION_CLIPBOARD, Gdk.Atom.intern(alvo, False), 0)
        dono.connect("selection-get", lambda _, dados, *_args: dados.set_text(trecho, -1))
        if not Gtk.selection_owner_set(dono, Gdk.SELECTION_CLIPBOARD, Gdk.CURRENT_TIME):
            dono.destroy()
            return False
        self.copia_privada = dono
        self.expiracao = GLib.timeout_add_seconds(60, self.descartar_copia)
        return True

    def copiar(self, term):
        if not term.get_has_selection():
            self.estado.set_text("Selecione um trecho para copiar")
            return
        temporaria = self.opcoes["privado"] or self.opcoes["copia_temporaria"]
        if temporaria:
            trecho = term.get_text_selected(Vte.Format.TEXT) if hasattr(term, "get_text_selected") else None
            if trecho and self.copiar_temporariamente(trecho):
                self.estado.set_text("Cópia temporária · 60 s")
            else:
                self.estado.set_text("Cópia temporária indisponível")
            return
        self.descartar_copia()
        if hasattr(term, "get_text_selected"):
            trecho = term.get_text_selected(Vte.Format.TEXT)
            if not trecho:
                return
            # A área de transferência permanece válida mesmo se o painel fechar.
            clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
            clipboard.set_text(trecho, -1)
            clipboard.set_can_store(None)
        else:
            term.copy_clipboard_format(Vte.Format.TEXT)
        self.estado.set_text("Seleção copiada")

    def menu_terminal(self, term):
        menu = Gtk.Menu()
        copiar = Gtk.MenuItem(label="Copiar seleção    Ctrl+Shift+C")
        copiar.connect("activate", lambda *_: self.copiar(term))
        menu.append(copiar)
        colar = Gtk.MenuItem(label="Colar    Ctrl+Shift+V")
        colar.connect("activate", lambda *_: term.paste_clipboard())
        menu.append(colar)
        menu.connect("show", lambda *_: copiar.set_sensitive(term.get_has_selection()))
        menu.show_all()
        menu.hide()
        if hasattr(term, "set_context_menu"):
            term.set_context_menu(menu)
        else:
            def abrir_menu(_, evento):
                if evento.button != 3 or not (term.get_has_selection() or
                                               evento.state & Gdk.ModifierType.SHIFT_MASK):
                    return False
                menu.popup_at_pointer(evento)
                return True
            term.connect("button-press-event", abrir_menu)

    def status(self, *_):
        if not self.pagina():
            return
        term = self.pagina().ativo
        if term not in self.terminais:
            return
        try:
            local = os.readlink(f"/proc/{term.pid}/cwd")
        except OSError:
            local = str(Path.home())
        self.atualizar_copia(term)
        if self.opcoes["privado"]:
            local = "Modo privado"
        elif self.opcoes["abreviar_pasta"] and Path(local).is_relative_to(Path.home()):
            local = str(Path("~") / Path(local).relative_to(Path.home()))
        self.caminho.set_text(local)
        self.shell_atual.set_text(self.nome_aba(term.comando))
        self.estado.set_text(f"UTF-8    {term.get_column_count()} × {term.get_row_count()}")
        if term.erro:
            self.estado.set_text("⚠ " + term.erro)

    def nome_aba(self, comando):
        if not comando:
            return Path(self.shell).name
        return "Disco" if comando[0] == "/usr/bin/python3" else sistema.GERENCIADOR

    def criar(self, pagina, comando=None):
        term = Vte.Terminal()
        estilo(term, "console")
        term.set_clear_background(False)
        term.connect("draw", self.desenhar_faixa)
        term.connect("cursor-moved", lambda t: t.queue_draw())
        term.get_vadjustment().connect("value-changed", lambda *_: term.queue_draw())
        term.comando = comando
        term.pid = 0
        term.erro = ""
        self.terminais[term] = pagina
        term.connect("destroy", lambda *_: self.terminais.pop(term, None))
        pagina.ativo = term
        term.set_font(self.fonte)
        term.set_scrollback_lines(0 if self.opcoes["sem_rolagem"] else 10000)
        term.set_cursor_shape(Vte.CursorShape.BLOCK)
        term.set_cursor_blink_mode(Vte.CursorBlinkMode.OFF)
        term.search_set_wrap_around(True)
        self.aplicar_paleta(term)

        def foco(*_):
            pagina.ativo = term
            self.status()

        def inicio(_, pid, erro, *_args):
            term.pid = pid
            term.queue_draw()
            if erro:
                term.erro = str(erro)
            self.status()

        term.pulso = None
        term.connect("notify::has-focus", self.sincronizar_cursor)
        term.connect("map", self.sincronizar_cursor)
        term.connect("unmap", self.sincronizar_cursor)
        self.menu_terminal(term)
        term.connect("selection-changed", self.atualizar_copia)
        term.connect("focus-in-event", foco)
        term.connect("contents-changed", self.status)
        term.connect("contents-changed", lambda t: t.queue_draw())
        term.connect("size-allocate", self.status)
        def terminou(_, status):
            if comando and term in self.terminais:
                codigo = os.waitstatus_to_exitcode(status)
                term.erro = f"{self.nome_aba(comando)} encerrado com código {codigo}." if codigo else ""
                term.feed(f"\r\n{self.nome_aba(comando)} encerrado. Código {codigo}. Feche esta aba para continuar.\r\n".encode())
                self.status()
            else:
                self.remover(term)
        term.connect("child-exited", terminou)
        argumentos = [self.shell]
        if Path(self.shell).name == "bash":
            argumentos.extend(["--rcfile", str(Path(__file__).resolve().with_name("prompt.bash"))])
        term.spawn_async(Vte.PtyFlags.DEFAULT, str(Path.home()), comando or argumentos, None,
                         GLib.SpawnFlags.SEARCH_PATH, None, None, -1, None, inicio, None)
        return term

    def nova(self, comando=None):
        pagina = caixa(True, 0)
        pagina.ficha = None
        if not comando and not self.sessao and self.opcoes["ficha"]:
            self.mostrar_ficha(pagina)
        pagina.connect("draw", self.fundo.desenhar)
        pagina.pack_start(self.criar(pagina, comando), True, True, 0)
        self.sessao += 1
        aba = caixa()
        aba.add(texto(f"{self.nome_aba(comando)}  ·  {self.sessao:02}"))
        aba.add(botao("Fechar aba", lambda: self.fechar_aba(pagina), "window-close"))
        aba.show_all()
        pagina.show_all()
        self.abas.set_current_page(self.abas.append_page(pagina, aba))
        self.abrir("Terminal")

    def dividir(self, vertical):
        pagina = self.pagina()
        antigo = pagina.ativo
        pai = antigo.get_parent()
        pos = pai.get_children().index(antigo)
        tamanho = antigo.get_allocated_height() if vertical else antigo.get_allocated_width()
        par = Gtk.Paned(orientation=int(vertical))
        pai.remove(antigo)
        self.inserir(pai, par, pos)
        par.pack1(antigo, True, True)
        par.pack2(self.criar(pagina), True, True)
        par.set_position(tamanho//2)
        par.show_all()
        self.focar()

    @staticmethod
    def inserir(pai, filho, pos):
        if isinstance(pai, Gtk.Paned):
            (pai.pack1 if pos == 0 else pai.pack2)(filho, True, True)
        else:
            pai.pack_start(filho, True, True, 0)

    def remover(self, term):
        pagina = self.terminais.pop(term, None)
        if pagina is None:
            return
        pai = term.get_parent()
        if pai == pagina:
            pagina.destroy()
            if not self.terminais:
                self.destroy()
                return
        else:
            avo = pai.get_parent()
            pos = avo.get_children().index(pai)
            outro = next(w for w in pai.get_children() if w != term)
            pai.remove(outro)
            pai.destroy()
            self.inserir(avo, outro, pos)
            if pagina.ativo == term:
                pagina.ativo = next(t for t,p in self.terminais.items() if p == pagina)
        self.focar()

    def confirmar(self, titulo="Encerrar as sessões selecionadas?",
                  detalhe="Processos em execução podem ser interrompidos.", acao="Encerrar"):
        dialog = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.WARNING,
                                   text=titulo)
        dialog.format_secondary_text(detalhe)
        dialog.add_button("Cancelar", Gtk.ResponseType.CANCEL)
        estilo(dialog.add_button(acao, Gtk.ResponseType.OK), "principal")
        resposta = dialog.run()
        dialog.destroy()
        return resposta == Gtk.ResponseType.OK

    def sair(self, *_):
        return not self.confirmar()

    def fechar_aba(self, pagina):
        if self.confirmar():
            for t,p in list(self.terminais.items()):
                if p == pagina:
                    self.remover(t)

    def fechar(self):
        term = self.pagina().ativo
        if self.confirmar():
            self.remover(term)

    def pesquisar(self):
        self.busca.set_visible(not self.busca.get_visible())
        if self.busca.get_visible():
            self.termo.grab_focus()
        else:
            self.focar()

    def buscar(self, anterior=False):
        t = self.pagina().ativo
        valor = self.termo.get_text()
        if valor:
            regex = Vte.Regex.new_for_search(re.escape(valor), -1, 0x400 | 0x8)
            t.search_set_regex(regex, 0)
            achou = t.search_find_previous() if anterior else t.search_find_next()
            if not achou:
                self.estado.set_text("⚠ Nenhuma ocorrência")

    def alternar_painel(self):
        pagina = self.pagina()
        paineis = [term for term, pai in self.terminais.items() if pai == pagina]
        pagina.ativo = paineis[(paineis.index(pagina.ativo) + 1) % len(paineis)]
        self.focar()

    def tecla(self, _, evento):
        if evento.keyval == Gdk.KEY_F11 and not evento.state & Gtk.accelerator_get_default_mod_mask():
            self.alternar_foco()
            return True
        ctrl = Gdk.ModifierType.CONTROL_MASK
        mods = ctrl | Gdk.ModifierType.SHIFT_MASK
        estado = evento.state & Gtk.accelerator_get_default_mod_mask()
        if (self.paginas.get_visible_child_name() == "Terminal"
                and evento.keyval in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab)
                and estado in (ctrl, mods)):
            passo = -1 if estado == mods or evento.keyval == Gdk.KEY_ISO_Left_Tab else 1
            atual = self.abas.get_current_page()
            self.abas.set_current_page((atual + passo) % self.abas.get_n_pages())
            self.focar()
            return True
        if (estado == ctrl and evento.keyval in (Gdk.KEY_Insert, Gdk.KEY_KP_Insert)
                and isinstance(self.get_focus(), Vte.Terminal)):
            self.copiar(self.get_focus())
            return True
        if estado != mods:
            return False
        key = (Gdk.keyval_name(evento.keyval) or "").lower()
        if key == "t":
            self.nova()
            return True
        if self.paginas.get_visible_child_name() != "Terminal":
            return False
        t = self.pagina().ativo
        acoes = {"i": self.alternar_ficha, "f": self.pesquisar, "w": self.fechar,
                 "d": lambda: self.dividir(False), "right": lambda: self.dividir(False),
                 "down": lambda: self.dividir(True),
                 "c": lambda: self.copiar(t), "v": t.paste_clipboard,
                 "p": self.alternar_painel}
        if key in acoes:
            acoes[key]()
            return True
        return False


if __name__ == "__main__":
    if not Gtk.init_check()[0]:
        raise SystemExit("O GTK não conseguiu acessar a tela. Abra o Terminal Fósforo na sessão gráfica do Linux.")
    janela = Fosforo()
    janela.connect("destroy", Gtk.main_quit)
    Gtk.main()
