import tempfile
import time
from pathlib import Path
from terminal_fosforo import Fosforo, Gtk, Gdk, tema


def esperar():
    fim = time.monotonic()+.24
    while time.monotonic()<fim:
        Gtk.main_iteration_do(False)
        time.sleep(.002)


def foto(nome):
    esperar()
    win = app.get_window()
    captura = Gdk.pixbuf_get_from_window(win,0,0,win.get_width(),win.get_height())
    captura.savev(
        str(Path(tempfile.gettempdir())/f"fosforo-{nome}.png"), "png", [], [])
    return captura


with tempfile.TemporaryDirectory() as pasta:
    tema.ARQUIVO = Path(pasta)/"teste.json"
    app = Fosforo()
    esperar()
    t = app.pagina().ativo
    assert t.pid > 0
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
            captura = Gdk.pixbuf_get_from_window(win, 300, 500, 600, 100)
            alfa = round((100 - valor) * 2.55)
            amostras = captura.get_pixels()[3::4]
            # A divisória dos painéis é opaca.
            assert sum(abs(a-alfa) <= 1 for a in amostras) > len(amostras)*.97
            app.abrir("Aparência")
    app.selecionar("Lavanda")
    app.escala.set_value(35)
    app.imagem(str(Path(__file__).resolve().parent / "design/previa.png"))
    app.vidro.set_active(True)
    app.intensidade.set_value(65)
    app.transparencia.set_value(20)
    app.inicial.set_active(1)
    app.destroy()
    app = Fosforo()
    assert app.pagina().ativo.get_font().to_string() == fonte
    assert app.em_foco and not app.lateral.get_visible() and not app.abas.get_show_tabs()
    assert app.opcoes["intensidade"] == 65 and app.opcoes["transparencia"] == 20
    assert app.fundo.imagem and app.vidro.get_active()
    foco = foto("foco")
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
    tecla.keyval = Gdk.KEY_F11
    tecla.state = Gdk.ModifierType(0)
    assert app.tecla(app, tecla)
    assert app.abas.get_show_tabs() and app.get_titlebar().get_visible()
    app.imagem("")
    assert not tema.preferencias()["imagem"]
    assert (app.cor,app.brilho)==("Lavanda",35)
    app.abrir("Pacotes")
    esperar()
    app.nova(["/usr/bin/true"])
    esperar()
    assert not app.pagina().ativo.erro
    app.resize(560,600)
    app.abrir("Aparência")
    foto("estreita")
    app.paginas.get_visible_child().get_vadjustment().set_value(460)
    foto("tipografia")
    app.seletor_fonte.clicked()
    esperar()
    seletores = [w for w in Gtk.Window.list_toplevels() if isinstance(w, Gtk.FontChooserDialog)]
    assert seletores and seletores[0].get_visible()
    seletores[0].response(Gtk.ResponseType.CANCEL)
    esperar()
    app.destroy()
