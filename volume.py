"""Controle local do volume dados. Só os utilitários de sistema recebem sudo."""
import fcntl
import json
import os
import pwd
import re
import stat
import subprocess
import sys
from pathlib import Path
from uuid import UUID

PERFIL = Path.home()/".config/terminal-fosforo/luks.json"
DESTINO = Path("/media")/pwd.getpwuid(os.getuid()).pw_name/"dados"
ABRIR = "Desbloquear e montar"
MONTAR = "Montar"
FECHAR = "Desmontar e bloquear"
BLOQUEAR = "Bloquear"


def exigir(condicao, mensagem):
    if not condicao:
        raise ValueError(mensagem)


def abrir_perfil():
    fd = os.open(PERFIL, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        dados = os.fstat(fd)
        exigir(stat.S_ISREG(dados.st_mode) and dados.st_uid == os.getuid()
               and not dados.st_mode & 0o077, "O perfil LUKS deve ser um arquivo privado do usuário (600).")
        return os.fdopen(fd, encoding="utf-8")
    except (OSError, ValueError):
        os.close(fd)
        raise


def perfil():
    with abrir_perfil() as arquivo:
        texto = arquivo.read(4097)
    exigir(len(texto) <= 4096, "Perfil LUKS muito longo.")
    p = json.loads(texto)
    exigir(isinstance(p, dict) and all(isinstance(p.get(k), str) for k in ("luks", "ext4", "mapa")),
           "Perfil LUKS incompleto.")
    for chave in ("luks", "ext4"):
        exigir(str(UUID(p[chave])) == p[chave], "UUID inválido no perfil.")
    exigir(re.fullmatch(r"luks-[a-zA-Z0-9_-]+", p["mapa"]), "Mapeamento inválido.")
    return p


def identificar(p, discos):
    brutos = [d for d in discos if d.get("uuid") == p["luks"]]
    exigir(len(brutos) == 1 and brutos[0]["fstype"] == "crypto_LUKS",
           "Disco LUKS ausente ou duplicado.")
    bruto = brutos[0]
    filhos = [d for d in discos if d["pkname"] == bruto["name"]]
    existentes = [d for d in discos if d["name"] == p["mapa"] or d["uuid"] == p["ext4"]]
    if not filhos and not existentes:
        return bruto, ABRIR
    exigir(len(filhos) == 1 and filhos == existentes, "Mapeamento inesperado ou duplicado.")
    d = filhos[0]
    exigir(d["name"] == p["mapa"] and d["type"] == "crypt" and d["uuid"] == p["ext4"]
           and d["fstype"] == "ext4" and d["label"] == "dados",
           "Identidade ou formato do volume diferente do perfil.")
    pontos = d["mountpoints"]
    exigir(not pontos or pontos == [str(DESTINO)], "O volume tem outra montagem.")
    return d, FECHAR if pontos else MONTAR


def saida(*args):
    return subprocess.check_output(args, text=True, timeout=15, stdin=subprocess.DEVNULL)


def verificar(esperado=None):
    dados = saida("/usr/bin/lsblk", "-blJ", "-o",
                  "NAME,PKNAME,TYPE,FSTYPE,UUID,LABEL,MOUNTPOINTS")
    p = perfil()
    exigir(esperado is None or p == esperado, "O perfil LUKS mudou. Consulte novamente.")
    d, estado = identificar(p, json.loads(dados)["blockdevices"])
    bruto = Path("/dev/disk/by-uuid")/p["luks"]
    mapa = Path("/dev/mapper")/p["mapa"]
    exigir(bruto.is_block_device(), "Dispositivo LUKS indisponível.")
    if estado == ABRIR:
        exigir(bruto.samefile("/dev/"+d["name"]), "Identificação do disco mudou.")
    else:
        exigir(mapa.is_block_device() and mapa.samefile("/dev/disk/by-uuid/"+p["ext4"]),
               "O mapeamento mudou.")
    for pasta in (DESTINO.parent.parent, DESTINO.parent, DESTINO):
        exigir(not pasta.is_symlink(), "Caminho com link simbólico.")
        if pasta.exists() and not (pasta == DESTINO and estado == FECHAR):
            st = pasta.stat()
            exigir(pasta.is_dir() and st.st_uid == 0 and not st.st_mode & 0o022,
                   f"Permissões inesperadas em {pasta}.")
    if estado == FECHAR:
        exigir(DESTINO.is_mount() and DESTINO.stat().st_dev == mapa.stat().st_rdev,
               "Outro dispositivo ocupa o destino.")
    elif DESTINO.exists():
        exigir(not DESTINO.is_mount() and not any(DESTINO.iterdir()),
               "O destino está ocupado. Nenhum arquivo será ocultado.")
    return estado, bruto, mapa


def dependencias():
    ativos = []
    ids = saida("/usr/bin/podman", "ps", "-aq").split()
    if ids:
        formato = '{{.Name}}\t{{.State.Status}}\t{{json .Mounts}}'
        linhas = saida("/usr/bin/podman", "inspect", "--format", formato, *ids).splitlines()
        exigir(len(linhas) == len(ids), "Não foi possível conferir os contêineres.")
        for linha in linhas:
            nome, estado, montagens = linha.split("\t", 2)
            if estado in ("exited", "stopped", "created", "configured"):
                continue
            for m in json.loads(montagens) or []:
                origem = Path(m.get("Source") or "/").resolve()
                if origem.is_relative_to(DESTINO) or DESTINO.is_relative_to(origem):
                    ativos.append(nome)
                    break
    return ativos


def livre():
    ativos = dependencias()
    exigir(not ativos, "Contêineres usando dados: "+", ".join(ativos))
    r = subprocess.run(["/usr/bin/fuser", "-mM", str(DESTINO)], capture_output=True, timeout=15)
    exigir(r.returncode == 1 and not r.stderr and not r.stdout,
           "Há processos usando dados ou não foi possível verificar o uso.")


def sudo(*args):
    subprocess.run(["/usr/bin/sudo", *args], check=True)


def executar(acao, esperado=None):
    estado, bruto, mapa = verificar(esperado)
    if acao == BLOQUEAR:
        exigir(estado == MONTAR, "O disco precisa estar desmontado.")
    else:
        exigir(acao == estado, "Estado alterado. Consulte Armazenamento novamente.")
    if acao == FECHAR:
        livre()
    sudo("-v")
    exigir(verificar(esperado) == (estado, bruto, mapa), "O estado mudou durante a autorização.")
    if acao == ABRIR:
        sudo("/usr/sbin/cryptsetup", "open", "--type", "luks", str(bruto), mapa.name)
        subprocess.run(["/usr/bin/udevadm", "settle", "--timeout=10"], check=True)
    if acao in (MONTAR, ABRIR):
        exigir(verificar(esperado) == (MONTAR, bruto, mapa), "Montagem cancelada. Confira o volume.")
        if not DESTINO.exists():
            sudo("/usr/bin/mkdir", "-p", "-m", "0755", str(DESTINO))
        exigir(verificar(esperado) == (MONTAR, bruto, mapa), "Destino alterado.")
        sudo("/usr/bin/mount", "-t", "ext4", "-o", "rw,nosuid,nodev,relatime",
             str(mapa), str(DESTINO))
        exigir(verificar(esperado)[0] == FECHAR, "Confira a montagem.")
        print("dados montado em", DESTINO)
    else:
        if acao == FECHAR:
            livre()
            sudo("/usr/bin/umount", str(DESTINO))
        exigir(verificar(esperado) == (MONTAR, bruto, mapa), "O volume ainda está montado.")
        sudo("/usr/sbin/cryptsetup", "close", mapa.name)
        print("dados bloqueado.")


if __name__ == "__main__":
    try:
        with abrir_perfil() as arquivo:
            fcntl.flock(arquivo, fcntl.LOCK_EX | fcntl.LOCK_NB)
            exigir(len(sys.argv) == 2, "Informe uma ação.")
            esperado = perfil()
            exigir(os.path.samestat(os.fstat(arquivo.fileno()), PERFIL.lstat()), "Perfil substituído.")
            executar(sys.argv[1], esperado)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as erro:
        sys.exit(f"Operação interrompida. Confira o estado em Armazenamento.\n{erro}")
