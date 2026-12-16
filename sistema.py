"""Consultas locais. Nenhuma entrada passa por um interpretador de comandos."""
import os
import re
import shutil
import subprocess
from pathlib import Path

CONSULTAS = {
    "Pacotes": {
        "Instalados": "dpkg-query -W",
        "Atualizações": "apt list --upgradable",
        "Repositórios": "apt-cache policy",
        "Dependências": "apt-cache depends",
    },
    "Serviços": {
        "Unidades": "systemctl list-units --all --type=service --no-pager",
        "Falhas": "systemctl --failed --type=service --no-pager",
        "Erros recentes": "journalctl -b -p err -n 100 --no-pager",
    },
    "Contêineres": {"Podman": "podman ps -a", "Docker": "docker ps -a"},
    "Armazenamento": {
        "Partições e LUKS": "lsblk -o NAME,TYPE,SIZE,FSTYPE,FSUSE%,MOUNTPOINTS",
        "Uso": "df -hT",
        "SMART": "smartctl -a",
    },
    "Rede": {
        "Interfaces": "ip -brief address",
        "DNS": "cat /etc/resolv.conf",
        "Conexões": "ss -tun",
        "Portas locais": "ss -ltun",
        "Rotas": "ip route",
        "Configuração": "nmcli device show",
    },
    "Hardware": {
        "Processador": "lscpu",
        "Dispositivos e drivers": "lspci -nnk",
        "USB": "lsusb",
        "Módulos carregados": "lsmod",
    },
    "Segurança": {
        "Identidade e grupos": "id",
        "Permissões de um caminho": "stat -L --",
    },
    "Registros": {
        "Eventos recentes": "journalctl -b -n 200 --no-pager",
        "Sistema": "journalctl --system -b -n 200 --no-pager",
        "Avisos e erros": "journalctl -b -p warning -n 200 --no-pager",
        "Kernel": "journalctl -b -k -n 200 --no-pager",
        "Inicialização anterior": "journalctl -b -1 -n 200 --no-pager",
        "Sessão do usuário": "journalctl --user -b -n 200 --no-pager",
    },
}
GERENCIADOR = "DNF" if Path("/etc/fedora-release").exists() or (
    Path("/usr/bin/dnf").exists() and not Path("/usr/bin/apt").exists()) else "APT"
if GERENCIADOR == "DNF":
    CONSULTAS["Pacotes"] = {
        "Instalados": "rpm -qa",
        "Atualizações": "dnf --cacheonly list --upgrades",
        "Repositórios": "dnf repolist",
        "Dependências": "rpm -q --requires",
    }

for nome, comando in (("Estado do UFW", "/usr/sbin/ufw status"),
                      ("Zonas ativas", "firewall-cmd --get-active-zones"),
                      ("Regras nftables", "/usr/sbin/nft list ruleset")):
    if shutil.which(comando.split()[0]):
        CONSULTAS["Segurança"][nome] = comando

for arquivo in ("syslog", "messages", "kern.log"):
    if (Path("/var/log") / arquivo).is_file():
        CONSULTAS["Registros"][arquivo] = f"tail -n 200 /var/log/{arquivo}"

if shutil.which("nix-channel"):
    CONSULTAS["Pacotes"]["Canais Nix"] = "nix-channel --list"
if shutil.which("brew"):
    CONSULTAS["Pacotes"]["Fontes Homebrew"] = "brew tap"


def pacote(nome):
    if not re.fullmatch(r"[a-z0-9][a-z0-9.+-]*[a-z0-9](?::[a-z0-9-]+)?", nome):
        raise ValueError("Informe um nome de pacote, como curl.")
    return nome


def consultar(pagina, opcao, valor=""):
    args = CONSULTAS[pagina][opcao].split()
    if opcao == "Permissões de um caminho":
        if not valor:
            raise ValueError("Informe um arquivo ou uma pasta.")
        if valor.startswith("~") and valor != "~" and not valor.startswith("~/"):
            raise ValueError("Use ~/ para indicar sua pasta pessoal.")
        caminho = Path(valor).expanduser()
        args.append(str(Path.home() / caminho))
    if opcao == "Dependências":
        args.append(pacote_rpm(valor) if GERENCIADOR == "DNF" else pacote(valor))
    if opcao == "SMART":
        if not re.fullmatch(r"/dev/[a-zA-Z0-9_-]+", valor) or not Path(valor).is_block_device():
            raise ValueError("Informe um disco existente, como /dev/sda.")
        args.append(valor)
    try:
        resultado = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, text=True, errors="replace",
                                   timeout=20, env=dict(os.environ, SYSTEMD_COLORS="0"))
    except subprocess.TimeoutExpired:
        return "⚠ A consulta excedeu 20 segundos. Tente novamente."
    except OSError as erro:
        return f"⚠ Verifique a disponibilidade de {args[0]}.\n{erro}"
    saida = resultado.stdout.strip()
    if resultado.returncode:
        return f"⚠ {args[0]} retornou o código {resultado.returncode}.\n{saida}"
    return saida or "Nenhum registro encontrado."


def comando_apt(acao, nome):
    argumentos = {"Instalar": ["install"], "Remover": ["remove"],
                  "Atualizar": ["install", "--only-upgrade"]}
    return ["/usr/bin/sudo", "/usr/bin/apt", *argumentos[acao], pacote(nome)]


def pacote_rpm(nome):
    if not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.+-]*", nome):
        raise ValueError("Informe um nome de pacote RPM válido.")
    return nome


def comando_pacote(acao, nome):
    if GERENCIADOR == "DNF":
        operacoes = {"Instalar": "install", "Remover": "remove", "Atualizar": "upgrade"}
        return ["/usr/bin/sudo", "/usr/bin/dnf", operacoes[acao], pacote_rpm(nome)]
    return comando_apt(acao, nome)
