import tempfile
import sistema
from unittest.mock import patch
from resumo import Item
import time
from pathlib import Path
from terminal_fosforo import Fosforo, Gtk, Gdk, tema, Painel


def esperar():
    fim = time.monotonic()+.24
    while time.monotonic()<fim:
        Gtk.main_iteration_do(False)
        time.sleep(.002)


def foto(nome):
    esperar()
    win = app.get_window()
    captura = Gdk.pixbuf_get_from_window(win,0,0,win.get_width(),win.get_height())
    return captura


with tempfile.TemporaryDirectory() as pasta:
    tema.ARQUIVO = Path(pasta)/"teste.json"
    app = Fosforo()
    esperar()
    t = app.pagina().ativo
    assert t.pid > 0
    app.animar_cursor.set_active(False)
    assert t.pulso is None and not tema.preferencias()["animar_cursor"]
    app.animar_cursor.set_active(True)
    assert tema.preferencias()["animar_cursor"]
    if t.has_focus() and t.get_settings().get_property("gtk-enable-animations"):
        assert t.pulso
    for nome in ("Hardware", "Segurança", "Registros"):
        assert nome in app.botoes
        with patch("resumo.consultar", return_value=([Item("Teste", "Grupo", "Texto", "Info")], "Teste")):
            app.botoes[nome].clicked()
            esperar()
            assert app.paginas.get_visible_child_name() == nome and not t.pulso
    app.abrir("Terminal")
    esperar()
    if app.shell.endswith("/bash") and hasattr(t, "get_text_range_format"):
        def linhas():
            esperar()
            topo, base = app.limites_comando(t)
            return base - topo + 1

        assert linhas() == 1
        t.feed_child(b"echo " + b"a" * (2 * t.get_column_count()))
        assert linhas() == 3
        t.feed_child(b"\x01")  # Ctrl+A, antes do texto já digitado.
        assert linhas() == 3
        t.feed_child(b"\x03")
        assert linhas() == 1
        t.feed_child(b"echo \\\r  dois \\\r  tres")
        assert linhas() == 3
        t.feed_child(b"\r")
        assert linhas() == 1
        t.feed_child(b"echo " + b"x" * (t.get_row_count() * t.get_column_count()))
        assert linhas() == t.get_row_count()
        t.feed_child(b"\x03")
        assert linhas() == 1
        t.feed_child(b"\x0c")
        esperar()

    app.selecionar("Prata")
    app.escala.set_value(64)
    foto("prompt")
    inicio = t.get_cursor_position()[1]
    t.feed_child(b"sleep 0.6\n")
    foto("ocupado")
    esperar()
    esperar()
    if app.shell.endswith("/bash"):
        assert t.get_cursor_position()[1] == inicio + 2
    t.feed_child(b"printf 'fosforo-ok\\n'\n")
    esperar()
    t.feed_child(b"LS_COLORS=di=01\\;34 ls --color=always -d /home /usr /tmp /var\n")
    foto("terminal")
    app.selecionar("Gelo")
    foto("gelo")
    app.pesquisar()
    app.termo.set_text("fosforo-ok")
    app.buscar()
    assert t.get_has_selection()
    app.pesquisar()
    esperar()
    assert app.botao_copiar.get_sensitive()
    with patch.object(Gtk.Clipboard, "get") as obter:
        clipboard = obter.return_value
        app.botao_copiar.clicked()
        clipboard.set_text.assert_called_once_with("fosforo-ok", -1)
        copiar = Gdk.Event.new(Gdk.EventType.KEY_PRESS)
        copiar.keyval = Gdk.KEY_Insert
        copiar.state = Gdk.ModifierType.CONTROL_MASK
        assert app.tecla(app, copiar)
        copiar.keyval = Gdk.KEY_c
        assert not app.tecla(app, copiar)  # Ctrl+C continua disponível para o shell.
        copiar.state |= Gdk.ModifierType.SHIFT_MASK
        assert app.tecla(app, copiar)
        assert clipboard.set_text.call_count == 3
        t.unselect_all()
        esperar()
        assert not app.botao_copiar.get_sensitive()
        clipboard.reset_mock()
        assert app.tecla(app, copiar)
        clipboard.set_text.assert_not_called()
    if hasattr(t, "get_context_menu"):
        # Arraste entre duas linhas reais, com uma quebra automática no meio.
        trecho = "ação " + "x" * t.get_column_count() + " fim"
        t.feed(("\r\nABC " + trecho + "\r\nsegunda linha XYZ").encode())
        esperar()
        linha = t.get_cursor_position()[1] - int(t.get_vadjustment().get_value())
        margem = t.get_style_context().get_padding(Gtk.StateFlags.NORMAL)
        janela = t.get_window()
        if not t.get_has_window():
            janela = next(w for w in janela.get_children()
                          if w.get_width() == t.get_allocated_width()
                          and w.get_height() == t.get_allocated_height())

        def mouse(tipo, x, y, botao=1):
            evento = Gdk.Event.new(tipo)
            evento.window = janela
            evento.set_device(t.get_display().get_default_seat().get_pointer())
            evento.x = margem.left + (x + .1) * t.get_char_width()
            evento.y = margem.top + (y + .5) * t.get_char_height()
            if tipo != Gdk.EventType.MOTION_NOTIFY:
                evento.button = botao
            if tipo != Gdk.EventType.BUTTON_PRESS:
                evento.state = Gdk.ModifierType.BUTTON1_MASK
            t.event(evento)

        mouse(Gdk.EventType.BUTTON_PRESS, 4, linha-2)
        mouse(Gdk.EventType.MOTION_NOTIFY, 18, linha-2)
        mouse(Gdk.EventType.MOTION_NOTIFY, 32, linha-1)
        mouse(Gdk.EventType.MOTION_NOTIFY, 13, linha)
        mouse(Gdk.EventType.BUTTON_RELEASE, 13, linha)
        with patch.object(Gtk.Clipboard, "get") as obter:
            mouse(Gdk.EventType.BUTTON_PRESS, 6, linha, 3)
            esperar()
            menu = t.get_context_menu()
            assert menu.get_visible() and menu.get_children()[0].get_sensitive()
            menu.get_children()[0].activate()
            menu.popdown()
            obter.return_value.set_text.assert_called_once_with(trecho + "\nsegunda linha", -1)
        t.unselect_all()
        t.feed_child(b"\x0c")
        esperar()
    app.modo_privado.set_active(True)
    assert tema.preferencias()["privado"]
    assert app.caminho.get_text() == "Modo privado"
    assert not app.privacidade.get_sensitive()
    with patch("resumo.consultar") as consulta:
        app.abrir("Registros")
        esperar()
        consulta.assert_not_called()
    app.abrir("Terminal")
    app.modo_privado.set_active(False)
    assert app.privacidade.get_sensitive()
    assert app.caminho.get_text() != "Modo privado"
    assert app.pagina().ficha.get_visible()
    atalho = Gdk.Event.new(Gdk.EventType.KEY_PRESS)
    atalho.keyval = Gdk.KEY_I
    atalho.state = Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.SHIFT_MASK
    assert app.tecla(app, atalho)
    assert app.pagina().ficha is None
    esperar()
    app.dividir(False)
    app.dividir(True)
    esperar()
    app.remover(app.pagina().ativo)
    app.nova()
    esperar()
    assert len(app.terminais)==3
    app.pagina().ativo.feed_child(b"exit\n")
    esperar()
    assert len(app.terminais)==2
    app.abrir("Aparência")
    app.alternar()
    assert app.opcoes["compacta"] and not app.rotulos[0].get_visible()
    app.alternar()
    assert app.rotulos[0].get_visible()
    for nome, categoria in app.categorias.items():
        categoria.clicked()
        assert app.secoes.get_visible_child_name() == nome
        assert app.amostra_fundo.get_visible() == (nome not in ("Resumo", "Privacidade"))
    app.categorias["Cores"].clicked()
    cor_teste = Gdk.RGBA()
    cor_teste.parse("#ABCDEF")
    app.personalizada.set_rgba(cor_teste)
    app.personalizada.emit("color-set")
    assert tema.preferencias()["cor"] == "#ABCDEF"
    for cor in tema.CORES:
        app.amostras[cor].clicked()
        for valor in (0,50,100):
            app.escala.set_value(valor)
            assert tema.carregar()==(cor,valor)
    foto("prata")
    app.seletor_fonte.set_font("DejaVu Sans Mono 13")
    app.seletor_fonte.emit("font-set")
    app.peso.set_active_id("700")
    app.tamanho.set_value(14)
    fonte = "DejaVu Sans Mono Bold 14"
    assert app.opcoes["fonte"] == fonte, app.opcoes["fonte"]
    assert all(t.get_font().to_string() == fonte for t in app.terminais)
    if app.composicao:
        for valor in (65, 90, 15):
            app.transparencia.set_value(valor)
            esperar()
            app.abrir("Terminal")
            esperar()
            win = app.get_window()
            # Meça o fundo do painel novo, longe do prompt e do histórico do Bash.
            direito = t.get_parent().get_child2()
            x, y = direito.translate_coordinates(app, 0, 0)
            largura = direito.get_allocated_width()
            altura = direito.get_allocated_height()
            captura = Gdk.pixbuf_get_from_window(win, x+24, y+altura//2, largura-48, 100)
            alfa = round((100 - valor) * 2.55)
            amostras = captura.get_pixels()[3::4]
            assert sum(abs(a-alfa) <= 1 for a in amostras) > len(amostras)*.97
            app.abrir("Aparência")
    app.selecionar("Lavanda")
    app.escala.set_value(35)
    app.imagem(str(Path(__file__).resolve().parent / "design/previa.png"))
    app.retrato(str(Path(__file__).resolve().parent / "design/previa.png"))
    app.campos["Kernel"].set_active(False)
    app.vidro.set_active(True)
    app.intensidade.set_value(65)
    app.transparencia.set_value(20)
    app.inicial.set_active(1)
    app.compacta.set_active(True)
    app.configurar("estado", False)
    app.destroy()
    app = Fosforo()
    assert app.foto_ficha and app.foto_ficha.get_width() <= 152
    assert not app.campos["Kernel"].get_active()
    assert app.pagina().ficha.get_visible()
    assert app.pagina().ativo.get_font().to_string() == fonte
    assert app.em_foco and not app.lateral.get_visible() and not app.abas.get_show_tabs()
    assert app.opcoes["intensidade"] == 65 and app.opcoes["transparencia"] == 20
    assert app.fundo.imagem and app.vidro.get_active()
    foco = foto("foco")
    assert app.arraste.get_mapped() and app.arraste.get_allocated_height() == 12
    assert app.arraste.translate_coordinates(app.abas, 0, 0) == (0, 0)
    assert app.arraste.get_allocated_width() == app.abas.get_allocated_width()
    clique = Gdk.Event.new(Gdk.EventType.BUTTON_PRESS)
    clique.x_root, clique.y_root, clique.time = 310, 75, 123
    with patch.object(app, "begin_move_drag") as mover:
        clique.button = 3
        assert not app.mover_janela(app.arraste, clique)
        clique.button = 1
        assert app.arraste.emit("button-press-event", clique)
        mover.assert_called_once_with(1, 310, 75, 123)
    def posicoes():
        return [(w.translate_coordinates(app, 0, 0), w.get_allocated_width(), w.get_allocated_height())
                for w in (app.pagina().ficha, app.pagina().ativo)]
    antes = posicoes()
    app.arraste.hide()
    esperar()
    assert posicoes() == antes
    app.arraste.show()
    esperar()
    assert posicoes() == antes
    if app.composicao:
        app.transparencia.set_value(70)
        transparente = foto("transparente")
        for captura, alfa in ((foco, 204), (transparente, 77)):
            assert captura.get_has_alpha()
            pos = captura.get_rowstride() * 350 + 380 * 4 + 3
            assert abs(captura.get_pixels()[pos] - alfa) <= 1
        app.transparencia.set_value(20)
    app.resize(790,540)
    app.vidro.set_active(False)
    foto("foto")
    tecla = Gdk.Event.new(Gdk.EventType.KEY_PRESS)
    ctrl = Gdk.ModifierType.CONTROL_MASK
    mods = ctrl | Gdk.ModifierType.SHIFT_MASK

    def pressionar(keyval, estado=mods):
        tecla.keyval = keyval
        tecla.state = estado
        assert app.tecla(app, tecla)
        esperar()
        assert app.em_foco and not app.abas.get_show_tabs()

    primeira = app.pagina()
    pressionar(Gdk.KEY_T)
    segunda = app.pagina()
    assert primeira != segunda
    pressionar(Gdk.KEY_Tab, ctrl)
    assert app.pagina() == primeira
    pressionar(Gdk.KEY_ISO_Left_Tab)
    assert app.pagina() == segunda
    esquerdo = segunda.ativo
    pressionar(Gdk.KEY_Right)
    direito = segunda.ativo
    assert direito.get_parent().get_orientation() == Gtk.Orientation.HORIZONTAL
    assert direito.get_parent().get_child2() == direito
    pressionar(Gdk.KEY_Down)
    inferior = segunda.ativo
    assert inferior.get_parent().get_orientation() == Gtk.Orientation.VERTICAL
    assert inferior.get_parent().get_child2() == inferior
    pressionar(Gdk.KEY_P)
    assert segunda.ativo == esquerdo
    pressionar(Gdk.KEY_P)
    assert segunda.ativo == direito
    pressionar(Gdk.KEY_Tab, ctrl)
    pressionar(Gdk.KEY_Tab, ctrl)
    assert app.get_focus() == direito
    tecla.keyval = Gdk.KEY_F11
    tecla.state = Gdk.ModifierType(0)
    assert app.tecla(app, tecla)
    assert app.abas.get_show_tabs() and app.get_titlebar().get_visible()
    assert not app.arraste.get_visible()
    assert app.lateral.get_visible() and not app.rotulos[0].get_visible()
    assert not app.rodape.get_visible()
    app.imagem("")
    assert not tema.preferencias()["imagem"]
    assert (app.cor,app.brilho)==("Lavanda",35)
    itens = [Item(str(i), "Instalado", "Descrição", "Informação") for i in range(26)]
    itens.append(Item("Teste", "Disponível", "Edição", "Detalhes", atualizar="teste.amd64" if sistema.GERENCIADOR == "DNF" else "teste:amd64"))
    with patch("resumo.consultar", return_value=(itens, "Teste")):
        app.abrir("Pacotes")
        esperar()
        coluna = app.paginas.get_visible_child().get_child().get_child()
        painel = next(w for w in coluna.get_children() if isinstance(w, Painel))
        painel.proxima.clicked()
        assert painel.indice == 25
        painel.busca.set_text("edicao")
        esperar()
        assert painel.indice == 0 and painel.resultados == itens[-1:]
        abrir, detalhes = painel.lista.get_children()[0].get_children()
        abrir.clicked()
        assert detalhes.get_visible()
        acao = detalhes.get_children()[1]
        with patch.object(app, "confirmar", return_value=False) as confirmar, patch.object(app, "nova") as nova:
            acao.clicked()
            nova.assert_not_called()
            confirmar.return_value = True
            acao.clicked()
            nova.assert_called_once_with(sistema.comando_pacote("Atualizar", "teste.amd64" if sistema.GERENCIADOR == "DNF" else "teste:amd64"))
        painel.filtros.set_active(1)
        assert not painel.resultados
    app.nova(["/usr/bin/true"])
    esperar()
    assert not app.pagina().ativo.erro
    app.resize(560,600)
    app.abrir("Aparência")
    foto("estreita")
    app.categorias["Tipografia"].clicked()
    foto("tipografia")
    app.seletor_fonte.clicked()
    esperar()
    seletores = [w for w in Gtk.Window.list_toplevels() if isinstance(w, Gtk.FontChooserDialog)]
    assert seletores and seletores[0].get_visible()
    seletores[0].response(Gtk.ResponseType.CANCEL)
    esperar()
    app.destroy()
