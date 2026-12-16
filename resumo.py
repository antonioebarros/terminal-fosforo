"""Consultas de leitura para as listas gráficas do Fósforo."""
import json
import stat
from datetime import datetime
import os
import shutil
import volume
import sistema
import subprocess
from collections import Counter
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Item:
    nome: str
    estado: str
    descricao: str
    detalhes: str
    uso: float | None = None
    atualizar: str | None = None
    acoes: tuple = ()
    montagem: str = ""


def ler(*args):
    try:
        resultado = subprocess.run(args, capture_output=True, text=True, errors="replace",
                                   timeout=20, stdin=subprocess.DEVNULL,
                                   env=dict(os.environ, SYSTEMD_COLORS="0", LC_ALL="C.UTF-8"))
    except subprocess.TimeoutExpired:
        raise ValueError(f"{args[0]} demorou mais de 20 segundos.") from None
    except OSError:
        raise ValueError(f"Não foi possível executar {args[0]}. Verifique a instalação.") from None
    if resultado.returncode:
        raise ValueError(f"Não foi possível consultar {args[0]}. {resultado.stderr.strip()[:300]}")
    return resultado.stdout.splitlines()


def tamanho(n):
    n = float(n)
    for unidade in ("B", "KB", "MB", "GB", "TB", "PB"):
        if n < 1000 or unidade == "PB":
            return f"{n:.1f}".removesuffix(".0").replace(".", ",") + " " + unidade
        n /= 1000


def armazenamento(avisos):
    campos = "NAME,TYPE,SIZE,FSTYPE,FSSIZE,FSAVAIL,FSUSED,MOUNTPOINT,TRAN,LABEL,UUID,PKNAME,MOUNTPOINTS"
    dados = json.loads(" ".join(ler("lsblk", "-blJ", "-o", campos)))
    alvo = None
    acoes = ()
    aviso = ""
    if volume.PERFIL.exists():
        try:
            perfil = volume.perfil()
            if any(d.get("uuid") == perfil["luks"] for d in dados["blockdevices"]):
                alvo, acao = volume.identificar(perfil, dados["blockdevices"])
                if acao != volume.FECHAR:
                    aviso = f"\nDestino habitual: {volume.DESTINO}"
                ativos = volume.dependencias() if acao == volume.FECHAR else []
                if ativos:
                    aviso += "\nBloqueio indisponível. Em uso por: " + ", ".join(ativos)
                else:
                    acoes = (acao, volume.BLOQUEAR) if acao == volume.MONTAR else (acao,)
        except (KeyError, ValueError, OSError, subprocess.SubprocessError) as erro:
            avisos.append(f"Controles de dados indisponíveis. {erro}")
    locais = {"/": "Sistema", "/home": "Arquivos pessoais", "/boot": "Inicialização",
              "[SWAP]": "Memória de troca"}
    for d in dados["blockdevices"]:
        if d["type"] in ("loop", "rom") and not d["mountpoint"]:
            continue
        ponto = d["mountpoint"]
        nome = locais.get(ponto) or d["label"] or ponto or d["name"]
        tipo = {"disk": "Disco", "part": "Partição", "crypt": "Volume desbloqueado",
                "lvm": "Volume lógico"}.get(d["type"], "Volume")
        if d["fstype"] == "crypto_LUKS":
            tipo = "Criptografado"
        info = tamanho(d["size"])
        uso = None
        if d["fsused"] is not None and d["fsavail"] is not None and d["fssize"]:
            uso = min(1., int(d["fsused"]) / int(d["fssize"]))
            info = (f'{tamanho(d["fsused"])} usados de {tamanho(d["fssize"])}'
                    f' · {tamanho(d["fsavail"])} livres')
        prefixo = "/dev/mapper/" if d["type"] in ("crypt", "lvm") else "/dev/"
        detalhes = " · ".join(filter(None, [prefixo+d["name"], d["tran"], d["fstype"], ponto]))
        if not ponto and not d["label"]:
            nome = {"disk": "Disco USB" if d["tran"] == "usb" else "Disco físico",
                    "part": "Partição"}.get(d["type"], tipo) + " · " + d["name"]
        if d is alvo:
            nome = "dados"
            tipo = {volume.FECHAR: "Montado", volume.MONTAR: "Desbloqueado",
                    volume.ABRIR: "Bloqueado"}[acao]
            detalhes += aviso
        montagem = ""
        if ponto and ponto.startswith("/"):
            montagem = "Montados"
        elif d["fstype"] and d["fstype"] not in ("swap", "crypto_LUKS", "LVM2_member", "linux_raid_member"):
            montagem = "Desmontados"
        yield Item(nome, tipo, info, detalhes, uso, acoes=acoes if d is alvo else (), montagem=montagem)


def pacotes_rpm(avisos):
    novas = {}
    try:
        for linha in ler("dnf", "--cacheonly", "list", "--upgrades"):
            campos = linha.split()
            if len(campos) >= 3 and "." in campos[0]:
                novas[campos[0]] = campos[1]
    except ValueError as erro:
        avisos.append(str(erro))
    formato = r"%{NAME}\t%{ARCH}\t%{VERSION}-%{RELEASE}\t%{SUMMARY}\n"
    for linha in ler("rpm", "-qa", "--qf", formato):
        nome, arquitetura, versao, descricao = linha.split("\t", 3)
        alvo = f"{nome}.{arquitetura}"
        nova = novas.get(alvo)
        info = f"Versão instalada {versao} · {arquitetura}"
        if nova:
            info += f"\nVersão disponível {nova}"
        yield Item(nome, "Atualização disponível" if nova else "Instalado", descricao, info,
                   atualizar=alvo if nova else None)


def pacotes(avisos):
    if sistema.GERENCIADOR == "DNF":
        yield from pacotes_rpm(avisos)
        return
    novas = {}
    try:
        for linha in ler("apt", "list", "--upgradable"):
            campos = linha.split()
            if len(campos) >= 3 and "/" in campos[0]:
                novas[campos[0].split("/")[0], campos[2]] = campos[1]
    except ValueError as erro:
        avisos.append(str(erro))
    fmt = r"${db:Status-Status}\t${Package}\t${Architecture}\t${Version}\t${binary:Summary}\n"
    for linha in ler("dpkg-query", "-W", "-f="+fmt):
        estado, nome, arquitetura, versao, descricao = linha.split("\t", 4)
        if estado != "installed":
            continue
        nova = novas.get((nome, arquitetura))
        info = f"Versão instalada {versao} · {arquitetura}"
        if nova:
            info += f"\nVersão disponível {nova}"
        alvo = nome if arquitetura == "all" else f"{nome}:{arquitetura}"
        yield Item(nome, "Atualização disponível" if nova else "Instalado", descricao, info,
                   atualizar=alvo if nova else None)


def servicos(avisos):
    estados = {"active": "Ativo", "inactive": "Parado", "failed": "Falha",
               "activating": "Iniciando", "deactivating": "Parando", "reloading": "Recarregando"}
    nomes = {"cups": "Impressão", "NetworkManager": "Gerenciador de rede",
             "bluetooth": "Bluetooth", "cron": "Tarefas agendadas", "ssh": "Acesso remoto"}
    for linha in ler("systemctl", "list-units", "--type=service", "--all", "--plain",
                     "--no-legend", "--no-pager", "--full"):
        if not linha.strip():
            continue
        unidade, carga, ativo, sub, *resto = linha.split(None, 4)
        nome = unidade.removesuffix(".service")
        estado = "Em execução" if sub == "running" else estados.get(ativo, ativo)
        if carga == "not-found":
            estado = "Não encontrado"
        yield Item(nomes.get(nome, nome), estado, " ".join(resto), f"{unidade} · {carga} · {sub}")


def conteineres(avisos):
    motores = [m for m in ("docker", "podman") if shutil.which(m)]
    if not motores:
        avisos.append("Docker e Podman não foram encontrados neste computador.")
    for motor in motores:
        try:
            linhas = ler(motor, "ps", "-a", "--format",
                         "{{.Names}}\t{{.Image}}\t{{.State}}\t{{.Status}}\t{{.Ports}}\t{{.ID}}")
        except ValueError as erro:
            avisos.append(str(erro))
            continue
        for linha in linhas:
            nome, imagem, estado, status, portas, codigo = linha.split("\t")
            traduzido = {"running": "Em execução", "exited": "Parado", "paused": "Pausado",
                         "created": "Criado", "restarting": "Reiniciando"}.get(estado, estado)
            yield Item(nome, traduzido, f"{motor.title()} · {imagem}",
                       f"{codigo} · {status}\nPortas: {portas or 'nenhuma publicada'}")


def rede(avisos):
    for d in json.loads(" ".join(ler("ip", "-j", "address", "show"))):
        nome = d["ifname"]
        if "LOOPBACK" in d["flags"]:
            continue
        pasta = Path("/sys/class/net") / nome
        tipo = "Wi-Fi" if (pasta/"wireless").exists() else (
            "Cabo de rede" if nome.startswith(("en", "eth")) else "Interface de rede")
        ips = [a["local"] for a in d["addr_info"] if a["scope"] == "global"]
        estado = {"UP": "Conectada", "DOWN": "Desconectada"}.get(d["operstate"], "Estado indefinido")
        yield Item(tipo, estado, ips[0] if ips else "Sem endereço IP de escopo global",
                   " · ".join([nome, *ips]))


def sensores(raiz):
    unidades = {"temp": (1000, "°C"), "fan": (1, "RPM"), "in": (1000, "V")}
    for pasta in sorted(raiz.glob("hwmon*")):
        try:
            chip = (pasta / "name").read_text().strip()
        except OSError:
            continue
        for arquivo in sorted(pasta.glob("*_input")):
            chave = arquivo.name.removesuffix("_input")
            tipo = chave.rstrip("0123456789")
            if tipo not in unidades:
                continue
            divisor, unidade = unidades[tipo]
            try:
                valor = int(arquivo.read_text()) / divisor
            except (ValueError, OSError):
                continue
            try:
                nome = (pasta / (chave + "_label")).read_text().strip()
            except OSError:
                nome = chave
            leitura = f"{valor:g}".replace(".", ",")
            titulo = f"{chip} · {nome}"
            if chip == "coretemp":
                titulo = "Processador · " + nome.replace("Core ", "Núcleo ").replace("Package id ", "Conjunto ")
            elif chip == "acpitz":
                titulo = "Zona térmica ACPI · " + nome.replace("temp", "Sensor ")
            yield Item(titulo, "Sensor", f"{leitura} {unidade}", f"{chip} · {nome}\n{arquivo}")


def hardware(avisos):
    medidas = list(sensores(Path("/sys/class/hwmon")))
    if not medidas:
        avisos.append("Nenhum sensor disponível para leitura.")
    yield from medidas
    try:
        linhas = ler("lspci", "-vmmk")
    except ValueError:
        avisos.append("Dispositivos PCI indisponíveis. Confira o pacote pciutils.")
        linhas = []
    for grupo in "\n".join(linhas).split("\n\n"):
        dados = dict(linha.split(":\t", 1) for linha in grupo.splitlines() if ":\t" in linha)
        if not dados:
            continue
        driver = dados.get("Driver", "não informado")
        yield Item(dados.get("Device", dados.get("Slot", "Dispositivo")), "PCI",
                   f'{dados.get("Vendor", "Fabricante desconhecido")} · Driver: {driver}', grupo)
    try:
        for linha in ler("lsusb"):
            endereco, _, produto = linha.partition(" ID ")
            identificador, _, nome = produto.partition(" ")
            yield Item(nome or identificador or linha, "USB", endereco, linha)
    except ValueError:
        avisos.append("Dispositivos USB indisponíveis. Confira o pacote usbutils.")


def seguranca(avisos):
    estados = {"active": "Serviço ativo", "inactive": "Serviço inativo", "failed": "Falha no serviço"}
    try:
        linhas = ler("systemctl", "show", "--property=Id,LoadState,ActiveState",
                     "ufw.service", "firewalld.service", "nftables.service", "--no-pager")
    except ValueError:
        linhas = []
    encontrados = 0
    for bloco in "\n".join(linhas).split("\n\n"):
        dados = dict(linha.split("=", 1) for linha in bloco.splitlines() if "=" in linha)
        if not dados.get("Id") or dados.get("LoadState") == "not-found":
            continue
        encontrados += 1
        estado = estados.get(dados.get("ActiveState"), "Estado indisponível")
        yield Item(dados["Id"].removesuffix(".service"), "Firewall", estado, bloco)
    if not encontrados:
        yield Item("Firewall", "Firewall", "Estado dos serviços indisponível",
                   "Não foi possível identificar UFW, firewalld ou nftables pelo systemd.")
    avisos.append("O estado dos serviços não confirma quais regras estão em vigor.")
    grupos = ler("id", "-Gn")
    yield Item("Grupos da sessão", "Permissões", " ".join(grupos), "\n".join(ler("id")))
    for nome in ("", ".ssh", ".config", ".local"):
        caminho = Path.home() / nome
        try:
            dados = caminho.stat()
        except OSError:
            continue
        modo = stat.filemode(dados.st_mode)
        acessos = ["leitura", "gravação", "entrada"]
        descricao = ", ".join(t for t, bit in zip(acessos, (os.R_OK, os.W_OK, os.X_OK))
                              if os.access(caminho, bit))
        yield Item(nome or "Pasta pessoal", "Permissões", descricao or "Sem acesso",
                   f"{caminho}\n{modo} · {stat.S_IMODE(dados.st_mode):04o} · "
                   f"UID {dados.st_uid} · GID {dados.st_gid}")


def registros(avisos):
    prioridades = {"0": "Emergência", "1": "Alerta", "2": "Crítico", "3": "Erro",
                   "4": "Aviso", "5": "Notificação", "6": "Informação", "7": "Depuração"}
    linhas = ler("journalctl", "-b", "-r", "-n", "200", "--no-pager", "-o", "json",
                 "--output-fields=MESSAGE,PRIORITY,_SYSTEMD_UNIT,SYSLOG_IDENTIFIER,_COMM")
    avisos.append("Inicialização atual · até 200 eventos visíveis para seu usuário, do mais recente ao mais antigo.")
    for linha in linhas:
        if not linha.startswith("{"):
            continue
        dados = json.loads(linha)
        origem = dados.get("_SYSTEMD_UNIT") or dados.get("SYSLOG_IDENTIFIER") or dados.get("_COMM") or "Sistema"
        msg = dados.get("MESSAGE")
        if not isinstance(msg, str):
            msg = "Mensagem binária ou indisponível."
        msg = msg.replace("\x00", "�")
        instante = datetime.fromtimestamp(int(dados["__REALTIME_TIMESTAMP"]) / 1_000_000)
        nivel = prioridades.get(str(dados.get("PRIORITY")), "Outro")
        trecho = " ".join(msg.split())
        yield Item(f"{instante:%H:%M:%S}  ·  {origem}", nivel,
                   trecho[:155] + ("…" if len(trecho) > 155 else ""), f"{instante:%d/%m/%Y %H:%M:%S}\n{msg}")


COLETORES = {"Hardware": hardware, "Segurança": seguranca, "Registros": registros,
             "Armazenamento": armazenamento, "Pacotes": pacotes, "Serviços": servicos,
             "Contêineres": conteineres, "Rede": rede}


def consultar(nome):
    avisos = []
    itens = list(COLETORES[nome](avisos))
    if nome == "Armazenamento":
        itens.sort(key=lambda i: (i.uso is None, i.nome != "Sistema"))
    elif nome in ("Pacotes", "Serviços"):
        itens.sort(key=lambda i: i.estado not in ("Falha", "Atualização disponível"))
    contagem = Counter(i.estado for i in itens)
    if nome == "Pacotes":
        frase = f'{len(itens)} pacotes instalados'
        if not avisos:
            frase += f' · Atualizações no índice local: {contagem["Atualização disponível"]}'
    elif nome == "Armazenamento":
        frase = (
            f'Volumes com uso conhecido: {sum(i.uso is not None for i in itens)}'
            f' · Itens criptografados: {contagem["Criptografado"] + contagem["Bloqueado"]}')
    elif nome == "Rede":
        frase = f'Interfaces conectadas: {contagem["Conectada"]} · Acesso à internet não verificado'
    else:
        frase = "   ·   ".join(f"{k}: {v}" for k, v in contagem.items())
    return itens, "\n".join(filter(None, [frase, *avisos]))
