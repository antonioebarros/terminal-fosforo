#!/usr/bin/env python3
import os
from math import pi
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
from gi.repository import Gtk, Gdk, Pango, Vte
from PIL import Image
from fundo import Fundo
import resumo
import volume
from painel import Painel
import sistema
import tema
import ficha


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
        self.connect("destroy", lambda *_: self.terminais.clear())
        self.sessao = 0
        self.shell = os.getenv("SHELL") or pwd.getpwuid(os.getuid()).pw_shell or "/bin/sh"
        header = Gtk.HeaderBar(show_close_button=False)
        self.set_titlebar(header)
        self.menu = botao("Mostrar ou ocultar menu", self.alternar, "open-menu")
        header.pack_start(self.menu)
        header.pack_start(texto("▂▆█▆▃", "luz"))
        header.pack_start(texto("Terminal Fósforo"))
        self.titulo = texto("TERMINAL", "meta")
        header.set_custom_title(self.titulo)
        header.pack_end(botao("Fechar janela", self.close, "window-close"))
        header.pack_end(botao("Maximizar ou restaurar", lambda: self.unmaximize() if self.is_maximized() else self.maximize(), "window-maximize"))
        header.pack_end(botao("Minimizar", self.iconify, "window-minimize"))
        nova_aba = botao("+  Nova aba", self.nova, classe="principal")
        nova_aba.set_tooltip_text("Nova aba · Ctrl+Shift+T")
        header.pack_end(nova_aba)
        raiz = caixa(espaco=0)
        self.add(raiz)
        self.lateral = estilo(caixa(True, 0), "lateral")
        raiz.add(self.lateral)
        nav = estilo(caixa(True, 8), "vidro")
        self.lateral.pack_start(nav, True, True, 0)
        nav.add(texto("ESPAÇO DE TRABALHO", "meta"))
        self.paginas = Gtk.Stack(transition_type=Gtk.StackTransitionType.NONE,
                                 transition_duration=0)
        self.paginas.connect("notify::visible-child", self.redesenhar_pagina)
        raiz.pack_start(self.paginas, True, True, 0)
        self.botoes = {}
        icones = ["utilities-terminal", "system-software-install", "preferences-system",
                  "view-grid", "drive-harddisk", "network-wired", "applications-graphics"]
        for nome, icone in zip(["Terminal", *sistema.CONSULTAS, "Aparência"], icones):
            b = botao(nome, lambda n=nome: self.abrir(n), icone, "nav")
            b.set_label(nome)
            b.set_always_show_image(True)
            b.set_alignment(0, .5)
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
        self.nova()
        if self.opcoes["foco"]:
            self.alternar_foco()

    estreita = None

    def redimensionar(self, _, rect):
        if self.estreita != (rect.width < 850):
            self.estreita = rect.width < 850
            GLib.idle_add(self.adaptar)

    def adaptar(self):
        self.lateral.set_visible(not self.estreita and not self.em_foco)
        self.titulo.set_visible(not self.estreita)

    def alternar(self):
        self.lateral.set_visible(not self.lateral.get_visible())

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
        self.titulo.set_text(nome.upper())
        for key, b in self.botoes.items():
            ctx = b.get_style_context()
            (ctx.add_class if key == nome else ctx.remove_class)("ativo")
        if self.estreita:
            self.lateral.hide()
        if nome == "Terminal":
            self.focar()
        elif nome in sistema.CONSULTAS:
            self.paginas.get_visible_child().atualizar()

    def aparencia(self):
        area = Gtk.ScrolledWindow()
        col = caixa(True, 24, 32)
        area.add(col)
        col.add(texto("Aparência", "titulo"))
        previa = estilo(caixa(margem=16), "previa")
        self.exemplo = texto("")
        self.exemplo.set_ellipsize(Pango.EllipsizeMode.END)
        self.exemplo.set_hexpand(True)
        previa.add(self.exemplo)
        col.add(previa)
        col.add(texto("COR DE DESTAQUE", "meta"))
        self.nome_cor = texto("", "luz")
        col.add(self.nome_cor)
        cores = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, column_spacing=8,
                            min_children_per_line=1, max_children_per_line=7, homogeneous=True)
        self.amostras = {}
        for nome in tema.CORES:
            b = botao(nome, lambda n=nome: self.selecionar(n), classe="amostra")
            b.set_name(nome)
            b.set_tooltip_text(nome)
            b.set_size_request(40, 40)
            b.set_halign(Gtk.Align.START)
            self.amostras[nome] = b
            cores.add(b)
        col.add(cores)
        self.percentual = texto("")
        col.add(self.percentual)
        self.escala = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        self.escala.get_accessible().set_name("Brilho ambiente")
        self.escala.set_draw_value(False)
        self.escala.set_value(self.brilho)
        self.escala.connect("value-changed", lambda *_: self.aplicar())
        col.add(self.escala)
        self.controles_fonte(col)
        self.controles_fundo(col)
        self.controles_ficha(col)
        self.aviso = texto("")
        self.aviso.set_line_wrap(True)
        col.add(self.aviso)
        return area

    def controles_fonte(self, col):
        grupo = caixa(True, 12)
        grupo.add(texto("FONTE E ESTILO DO TERMINAL", "meta"))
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
        for term in self.terminais:
            term.set_font(fonte)
        if not inicial:
            self.gravar()

    def controles_fundo(self, col):
        col.add(texto("FUNDO DO TERMINAL", "meta"))
        linha = caixa()
        linha.add(botao("Escolher imagem", self.escolher_imagem, classe="principal"))
        linha.add(botao("Remover", lambda: self.imagem(""), classe="nav"))
        col.add(linha)
        self.nome_imagem = texto("")
        self.nome_imagem.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        col.add(self.nome_imagem)
        self.imagem(self.opcoes["imagem"], inicial=True)
        self.amostra_fundo = caixa(margem=16)
        self.amostra_fundo.set_size_request(-1, 112)
        self.amostra_fundo.connect("draw", self.fundo.desenhar)
        self.amostra_fundo.add(texto("~  $  █", "luz"))
        col.add(self.amostra_fundo)

        def escala(chave, titulo):
            grupo = caixa(True)
            rotulo = texto("")
            controle = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
            controle.get_accessible().set_name(titulo)
            controle.set_draw_value(False)
            controle.set_value(self.opcoes[chave])

            def mudar(*_):
                valor = round(controle.get_value())
                rotulo.set_text(f"{titulo}     {valor}%")
                if valor != self.opcoes[chave]:
                    self.configurar(chave, valor)

            mudar()
            controle.connect("value-changed", mudar)
            grupo.add(rotulo)
            grupo.add(controle)
            col.add(grupo)
            return controle

        self.transparencia = escala("transparencia", "Transparência do fundo")
        if not self.composicao:
            aviso = texto("⚠ A sessão gráfica atual não oferece transparência.")
            aviso.set_line_wrap(True)
            col.add(aviso)
        self.vidro = Gtk.CheckButton(label="Vidro fosco")
        self.vidro.set_active(self.opcoes["vidro"])
        col.add(self.vidro)
        self.intensidade = escala("intensidade", "Intensidade do vidro")
        self.intensidade.set_sensitive(self.opcoes["vidro"])
        self.vidro.connect("toggled", lambda w: self.configurar("vidro", w.get_active()))
        col.add(texto("AO INICIAR", "meta"))
        self.inicial = Gtk.ComboBoxText()
        self.inicial.get_accessible().set_name("Modo ao iniciar")
        self.inicial.append_text("Padrão · interface completa")
        self.inicial.append_text("Foco · somente terminal")
        self.inicial.set_active(int(self.opcoes["foco"]))
        self.inicial.connect("changed", lambda w: self.configurar("foco", w.get_active() == 1))
        col.add(self.inicial)
        col.add(botao("Entrar no modo Foco · F11", self.alternar_foco, classe="principal"))
        ajuda = texto("F11 volta aos menus. Os atalhos funcionam nos dois modos.\n"
                      "Ctrl+Shift+T  ·  Nova aba\n"
                      "Ctrl+Tab  ·  Próxima aba     Ctrl+Shift+Tab  ·  Aba anterior\n"
                      "Ctrl+Shift+→  ·  Dividir à direita\n"
                      "Ctrl+Shift+↓  ·  Dividir abaixo\n"
                      "Ctrl+Shift+P  ·  Alternar painel")
        ajuda.set_line_wrap(True)
        col.add(ajuda)

    def controles_ficha(self, col):
        col.add(texto("RESUMO DO SISTEMA  ·  CTRL + SHIFT + I", "meta"))
        inicio = Gtk.CheckButton(label="Mostrar ao iniciar o Fósforo")
        inicio.set_active(self.opcoes["ficha"])
        inicio.connect("toggled", lambda b: self.configurar("ficha", b.get_active()))
        col.add(inicio)
        self.previa_ficha = estilo(caixa(True, 0), "leitura")
        col.add(self.previa_ficha)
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
        if self.em_foco:
            self.menu_anterior = self.lateral.get_visible()
        self.abrir("Terminal")
        self.busca.hide()
        for w in (self.get_titlebar(), self.barra, self.estado):
            w.set_visible(not self.em_foco)
        self.abas.set_show_tabs(not self.em_foco)
        self.lateral.set_visible(not self.em_foco and self.menu_anterior and not self.estreita)
        self.focar()

    def selecionar(self, nome):
        self.cor = nome
        self.aplicar()

    def aplicar(self, gravar=True):
        self.brilho = round(self.escala.get_value())
        self.provedor.load_from_data(tema.css(self.cor, self.brilho).encode())
        ansi = tema.paleta_ansi(self.cor)
        self.exemplo.set_markup(
            f'<span foreground="{ansi[14]}">~</span>  <span foreground="{ansi[11]}">$</span>  '
            f'<span foreground="{tema.TEXTO_TERMINAL}">ls</span> <span foreground="{ansi[14]}">█</span>'
            f'\n<span foreground="{ansi[4]}" weight="bold">Documentos   Imagens</span>')
        self.nome_cor.set_text(f"{self.cor}  ·  {tema.CORES[self.cor]}")
        self.percentual.set_text(f"Brilho ambiente     {self.brilho}%")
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
        destaque = rgba(tema.CORES[self.cor])
        term.set_colors(rgba(tema.TEXTO_TERMINAL), fundo,
                        [rgba(valor) for valor in tema.paleta_ansi(self.cor)])
        term.set_color_cursor(destaque)
        term.set_color_cursor_foreground(fundo)
        term.queue_draw()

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
        raio = min(12, largura / 2)
        cr.save()
        cr.new_sub_path()
        for x, cy, a in ((largura-raio, topo+raio, -1), (largura-raio, base-raio, 0),
                         (raio, base-raio, 1), (raio, topo+raio, 2)):
            cr.arc(x, cy, raio, a*pi/2, (a+1)*pi/2)
        cr.close_path()
        cor = Gdk.RGBA()
        cor.parse(tema.CORES[self.cor])
        extenso = linhas > 1 and linhas >= term.get_row_count() * .5
        intensidade = self.brilho / 100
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
            centro = padding.top + (linha + .5) * altura
            luz = cairo.RadialGradient(0, centro, 0, 0, centro, altura * 3)
            luz.add_color_stop_rgba(0, *rgb, .15 * self.brilho / 100)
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
        col.add(texto(nome, "titulo"))
        linha = caixa()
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

        def executar_apt_confirmado(acao, alvo):
            try:
                args = sistema.comando_apt(acao, alvo)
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

        painel = Painel(lambda alvo: executar_apt_confirmado("Atualizar", alvo), operar_volume)
        for bloco in (scroll, painel):
            col.pack_start(bloco, True, True, 0)
            bloco.show_all()
            bloco.set_no_show_all(True)
        buffer = view.get_buffer()
        versao = 0

        def atualizar(*_, executar_apt=False):
            nonlocal versao
            versao += 1
            pedido = versao
            chave = opcoes.get_active_text()
            geral = chave == "Visão geral"
            painel.set_visible(geral)
            scroll.set_visible(not geral)
            valor = entrada.get_text().strip()
            operacao = chave in ("Instalar", "Remover", "Atualizar")
            campo = chave in ("Dependências", "SMART") or operacao
            consultar.set_label(chave if operacao else "Consultar")
            label.set_text("Nome do pacote" if chave != "SMART" else "Disco (exemplo /dev/sda)")
            entrada.get_accessible().set_name(label.get_text())
            for w in (label, entrada):
                w.set_visible(campo)
            if operacao:
                buffer.set_text("Informe um pacote. Revise a operação antes de autorizar o APT.")
                if executar_apt:
                    executar_apt_confirmado(chave, valor)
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
        consultar = botao("Consultar", lambda: atualizar(executar_apt=True), classe="principal")
        linha.add(consultar)
        entrada.connect("activate", lambda *_: consultar.clicked())
        opcoes.connect("changed", atualizar)
        return area

    def console(self):
        col = caixa(True, 0)
        self.barra = barra = caixa(margem=8)
        self.caminho = texto("", "meta")
        self.caminho.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        barra.pack_start(self.caminho, True, True, 8)
        barra.add(botao("Resumo do sistema · Ctrl Shift I", self.alternar_ficha, "dialog-information"))
        barra.add(botao("Modo Foco · F11", self.alternar_foco, "view-fullscreen"))
        barra.add(botao("Pesquisar · Ctrl Shift F", self.pesquisar, "edit-find"))
        barra.add(botao("Dividir à direita · Ctrl+Shift+→", lambda: self.dividir(False), "view-dual"))
        barra.add(botao("Dividir abaixo · Ctrl+Shift+↓", lambda: self.dividir(True), "go-bottom"))
        barra.add(botao("Fechar painel", self.fechar, "window-close"))
        col.add(barra)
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
        self.abas.connect("switch-page", lambda *_: GLib.idle_add(self.focar))
        col.pack_start(self.abas, True, True, 0)
        self.estado = texto("", "meta")
        self.estado.set_margin_start(16)
        col.pack_end(self.estado, False, False, 12)
        return col

    def pagina(self):
        return self.abas.get_nth_page(self.abas.get_current_page())

    def focar(self):
        if self.pagina() and self.paginas.get_visible_child_name() == "Terminal":
            self.pagina().ativo.grab_focus()
            self.status()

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
        self.caminho.set_text(local)
        self.estado.set_text(f"●  {Path(self.shell).name}    /    UTF-8    /    {term.get_column_count()} × {term.get_row_count()}")
        if term.erro:
            self.estado.set_text("⚠ " + term.erro)

    def nome_aba(self, comando):
        if not comando:
            return Path(self.shell).name
        return "Disco" if comando[0] == "/usr/bin/python3" else "APT"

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
        term.set_scrollback_lines(10000)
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
        if estado != mods:
            return False
        key = (Gdk.keyval_name(evento.keyval) or "").lower()
        if key == "t":
            self.nova()
            return True
        if self.paginas.get_visible_child_name() != "Terminal":
            return False
        t = self.pagina().ativo
        paineis = [w for w,p in self.terminais.items() if p == self.pagina()]
        acoes = {"i": self.alternar_ficha, "f": self.pesquisar, "w": self.fechar,
                 "d": lambda: self.dividir(False), "right": lambda: self.dividir(False),
                 "down": lambda: self.dividir(True),
                 "c": lambda: t.copy_clipboard_format(Vte.Format.TEXT), "v": t.paste_clipboard,
                 "p": paineis[(paineis.index(t)+1)%len(paineis)].grab_focus}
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
