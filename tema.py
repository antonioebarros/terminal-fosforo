import json
import re
import os
import tempfile
from pathlib import Path

CORES = dict(Menta="#96E6BC", Gelo="#99D5FF", Lavanda="#C6B4FF", Rosa="#FFADCA",
             Damasco="#FFBE93", Mel="#F1D581", Prata="#DEDDE0")
ARQUIVO = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home()/".config")/"terminal-fosforo"/"aparencia.json"


FUNDO_TERMINAL = "#101113"
TEXTO_TERMINAL = "#F5F3ED"


# Diretórios, símbolo do prompt e links, na ordem dos códigos ANSI 34, 93 e 36.
HARMONIAS = {
    "Menta":   ("#A7C8FF", "#FFD29F", "#85DEDE"),
    "Gelo":    ("#C9B8FF", "#FFD09B", "#82E2CF"),
    "Lavanda": ("#93DCCC", "#FFCAAA", "#94D9FA"),
    "Rosa":    ("#AFCAFF", "#F7DD92", "#88E2D1"),
    "Damasco": ("#A9CAFA", "#F8E49F", "#8ADFCC"),
    "Mel":     ("#BCBEFF", "#FFBDA2", "#87E0D6"),
    "Prata":   ("#ACCBEE", "#EDD09F", "#A1D9CC"),
}


def destaque(cor):
    return CORES.get(cor, cor)


def paleta_ansi(cor):
    pastas, simbolo, links = HARMONIAS.get(cor, HARMONIAS["Prata"])
    return [
        FUNDO_TERMINAL, "#FF8989", "#96E6BC", "#F1D581",
        pastas, "#D7AEFF", links, "#DEDDE0",
        "#92949C", "#FFADAD", "#B2F5CD", simbolo,
        pastas, "#E5C9FF", destaque(cor), TEXTO_TERMINAL,
    ]


PADRAO = dict(cor="Menta", brilho=50, transparencia=0, vidro=False,
              intensidade=50, imagem="", foco=False, fonte="Monospace 11",
              privado=False, ocultar_usuario=False, ocultar_maquina=False, abreviar_pasta=False,
              copia_temporaria=False, bloquear_logs=False, sem_rolagem=False,
              animar_cursor=True, compacta=False, densa=False, estado=True, faixa=50, opacidade=28,
              tamanho_retrato=60, ficha=True, retrato="", campos="Sistema,Kernel,Shell,Processador,Memória,Ligado")


def preferencias():
    opcoes = PADRAO.copy()
    try:
        origem = ARQUIVO
        if not origem.exists() and origem.parent.name == "terminal-fosforo":
            origem = origem.parent.parent / "fosforo" / "aparencia.json"
        dados = json.loads(origem.read_text())
        if isinstance(dados, dict):
            cor = dados.get("cor")
            if not isinstance(cor, str) or not (cor in CORES or re.fullmatch(r"#[0-9a-fA-F]{6}", cor)):
                return opcoes
            if (type(dados.get("brilho")) is not int
                    or not 0 <= dados["brilho"] <= 100):
                return opcoes
            dados.setdefault("faixa", dados["brilho"])
            for chave, padrao in PADRAO.items():
                valor = dados.get(chave)
                if type(valor) is not type(padrao):
                    continue
                if type(valor) is int and not 0 <= valor <= 100:
                    continue
                opcoes[chave] = valor
    except (OSError, ValueError):
        pass
    return opcoes


def carregar():
    dados = preferencias()
    return dados["cor"], dados["brilho"]


def salvar(cor, brilho, **extras):
    temporario = None
    try:
        ARQUIVO.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile("w", dir=ARQUIVO.parent, delete=False) as f:
            temporario = Path(f.name)
            json.dump(dict(cor=cor, brilho=brilho, **extras), f)
        os.replace(temporario, ARQUIVO)
        temporario = None
        return True
    except OSError:
        return False
    finally:
        if temporario:
            temporario.unlink(missing_ok=True)


def css(cor, brilho):
    regras = Path(__file__).with_name("tema.css").read_text()
    for nome, hexcode in CORES.items():
        regras += f"#{nome} {{background:{hexcode}; color:#111315;}}"
    return regras.replace("ACENTO", destaque(cor)).replace("HALO", str(.38*brilho/50))
