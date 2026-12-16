"""Lista paginada compartilhada pelas consultas do sistema."""
import unicodedata
from gi.repository import Gtk, Pango


def normalizar(valor):
    return "".join(c for c in unicodedata.normalize("NFD", valor.casefold())
                   if not unicodedata.combining(c))


def rotulo(valor, classe=""):
    label = Gtk.Label(label=valor, xalign=0)
    label.set_line_wrap(True)
    label.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
    label.set_max_width_chars(40)
    if classe:
        label.get_style_context().add_class(classe)
    return label


class Painel(Gtk.Box):
    limite = 25

    def __init__(self, atualizar_pacote, operar_volume, armazenamento=False):
        self.operar_volume = operar_volume
        self.atualizar_pacote = atualizar_pacote
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.itens = []
        self.indice = 0
        self.resumo = rotulo("", "subtexto")
        self.add(self.resumo)
        self.montagem = "Todos"
        self.todos = "Todos os tipos" if armazenamento else "Todos"
        if armazenamento:
            filtros = Gtk.Box(spacing=6)
            self.add(filtros)
            for nome in ("Todos", "Montados", "Desmontados"):
                b = Gtk.Button(label=nome)
                b.get_style_context().add_class("nav")
                b.connect("clicked", self.selecionar_montagem)
                filtros.add(b)
            filtros.get_children()[0].get_style_context().add_class("ativo")
        self.filtros = Gtk.ComboBoxText()
        self.filtros.get_accessible().set_name("Filtrar por estado ou tipo")
        self.busca = Gtk.SearchEntry(placeholder_text="Buscar nesta seção")
        self.busca.set_hexpand(True)
        self.busca.set_width_chars(10)
        controles = Gtk.Box(spacing=8)
        controles.add(self.busca)
        controles.add(self.filtros)
        self.add(controles)
        self.lista = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_min_content_height(160)
        scroll.add(self.lista)
        self.rolagem = scroll.get_vadjustment()
        self.pack_start(scroll, True, True, 0)
        barra = Gtk.Box(spacing=8)
        self.total = rotulo("", "subtexto")
        barra.pack_start(self.total, True, True, 0)
        self.anterior = Gtk.Button(label="Anterior")
        self.proxima = Gtk.Button(label="Próxima")
        barra.add(self.anterior)
        barra.add(self.proxima)
        self.add(barra)
        self.anterior.connect("clicked", lambda *_: self.exibir(self.indice-self.limite))
        self.proxima.connect("clicked", lambda *_: self.exibir(self.indice+self.limite))
        self.busca.connect("search-changed", self.filtrar)
        self.filtros.connect("changed", self.filtrar)

    def selecionar_montagem(self, botao):
        self.montagem = botao.get_label()
        for b in botao.get_parent().get_children():
            ctx = b.get_style_context()
            (ctx.add_class if b == botao else ctx.remove_class)("ativo")
        self.filtros.set_active(0)
        self.filtrar()

    def carregar(self, itens, mensagem):
        estado = self.filtros.get_active_text()
        self.resumo.set_text(mensagem)
        self.filtros.remove_all()
        self.itens = [(i, normalizar(" ".join((i.nome, i.descricao, i.estado, i.detalhes))))
                      for i in itens]
        opcoes = [self.todos, *dict.fromkeys(i.estado for i in itens)]
        for valor in opcoes:
            self.filtros.append_text(valor)
        self.filtros.set_active(opcoes.index(estado) if estado in opcoes else 0)

    def filtrar(self, *_):
        estado = self.filtros.get_active_text()
        if estado is None:
            return
        termo = normalizar(self.busca.get_text().strip())
        self.resultados = [i for i, chave in self.itens if termo in chave
                           and (estado == self.todos or estado == i.estado)
                           and (self.montagem == "Todos" or self.montagem == i.montagem)]
        self.exibir(0)

    def exibir(self, inicio):
        self.indice = inicio
        fim = min(inicio+self.limite, len(self.resultados))
        self.rolagem.set_value(0)
        for filho in self.lista.get_children():
            filho.destroy()
        for item in self.resultados[inicio:fim]:
            self.lista.add(self.linha(item))
            self.lista.add(Gtk.Separator())
        self.lista.show_all()
        for botao in (self.anterior, self.proxima):
            botao.set_visible(len(self.resultados) > self.limite)
        self.anterior.set_sensitive(inicio > 0)
        self.proxima.set_sensitive(fim < len(self.resultados))
        self.total.set_text(f"{inicio+1}–{fim} de {len(self.resultados)}" if fim else
                            "Nenhum resultado para este filtro." if self.itens else "Nenhum item para mostrar.")

    def linha(self, item):
        linha = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        abrir = Gtk.ToggleButton()
        abrir.get_style_context().add_class("registro")
        abrir.get_accessible().set_name(f"{item.nome} · {item.estado} · Ver detalhes")
        linha.add(abrir)
        faixa = Gtk.Box(spacing=10)
        abrir.add(faixa)
        seta = Gtk.Image.new_from_icon_name("pan-end-symbolic", Gtk.IconSize.MENU)
        faixa.add(seta)
        topo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        titulo = Gtk.Box(spacing=8)
        titulo.pack_start(rotulo(item.nome, "nome-item"), True, True, 0)
        titulo.add(rotulo(item.estado, "luz"))
        topo.add(titulo)
        topo.add(rotulo(item.descricao, "subtexto"))
        if item.uso is not None:
            topo.add(Gtk.ProgressBar(fraction=item.uso))
        faixa.pack_start(topo, True, True, 0)
        detalhes = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        detalhes.set_margin_start(34)
        detalhes.set_margin_end(12)
        detalhes.set_margin_top(12)
        detalhes.set_margin_bottom(16)
        info = rotulo(item.detalhes, "detalhes")
        info.set_selectable(True)
        detalhes.add(info)
        if item.atualizar:
            acao = Gtk.Button(label="Atualizar")
            acao.get_style_context().add_class("principal")
            acao.set_halign(Gtk.Align.START)
            acao.get_accessible().set_name(f"Atualizar {item.nome}")
            acao.connect("clicked", lambda *_: self.atualizar_pacote(item.atualizar))
            detalhes.add(acao)
        for nome in item.acoes:
            botao = Gtk.Button(label=nome)
            botao.set_halign(Gtk.Align.START)
            botao.connect("clicked", lambda _, acao=nome: self.operar_volume(acao))
            detalhes.add(botao)
        detalhes.show_all()
        detalhes.hide()
        detalhes.set_no_show_all(True)

        def alternar(botao):
            detalhes.set_visible(botao.get_active())
            icone = "pan-down-symbolic" if botao.get_active() else "pan-end-symbolic"
            seta.set_from_icon_name(icone, Gtk.IconSize.MENU)

        abrir.connect("toggled", alternar)
        linha.add(detalhes)
        return linha
