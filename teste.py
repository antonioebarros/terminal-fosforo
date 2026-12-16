import unittest
from unittest.mock import patch
from pathlib import Path
import tempfile
import resumo
import subprocess
import volume
import sistema
import tema


def luminancia(cor):
    rgb = [int(cor[i:i+2], 16)/255 for i in (1, 3, 5)]
    return sum(p * (v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4)
               for p,v in zip((.2126,.7152,.0722), rgb))


class Testes(unittest.TestCase):
    def test_preferencias(self):
        with tempfile.TemporaryDirectory() as pasta, patch.object(tema, "ARQUIVO", Path(pasta)/"prefs"):
            for dados in ("{", "null", '{"cor":"Gelo","brilho":101}', '{"cor":[],"brilho":5}'):
                tema.ARQUIVO.write_text(dados)
                self.assertEqual(tema.carregar(), ("Menta", 50))
            self.assertTrue(tema.salvar("Lavanda", 35))
            self.assertEqual(tema.carregar(), ("Lavanda", 35))

    def test_privacidade(self):
        with tempfile.TemporaryDirectory() as pasta, patch.object(tema, "ARQUIVO", Path(pasta)/"novo"/"prefs"):
            self.assertFalse(tema.preferencias()["privado"])
            self.assertTrue(tema.salvar("Gelo", 50, privado=True))
            self.assertTrue(tema.preferencias()["privado"])
            self.assertEqual(tema.ARQUIVO.stat().st_mode & 0o077, 0)
            self.assertEqual(tema.ARQUIVO.parent.stat().st_mode & 0o077, 0)
            with patch("tema.os.replace", side_effect=OSError):
                self.assertFalse(tema.salvar("Menta", 50))
            self.assertEqual(list(tema.ARQUIVO.parent.iterdir()), [tema.ARQUIVO])
            self.assertTrue(tema.preferencias()["privado"])

    def test_migracao_visual(self):
        with tempfile.TemporaryDirectory() as pasta, patch.object(tema, "ARQUIVO", Path(pasta)/"prefs"):
            tema.salvar("Damasco", 79)
            preferencias = tema.preferencias()
            self.assertEqual(preferencias["faixa"], 79)
            self.assertEqual(preferencias["opacidade"], 28)
            tema.salvar("#ABCDEF", 20, faixa=60)
            self.assertEqual(tema.preferencias()["faixa"], 60)
            self.assertEqual(tema.paleta_ansi(tema.carregar()[0])[14], "#ABCDEF")

    def test_apt(self):
        for entrada in ("--help", "a b", "curl-", "curl+", "a;id", ""):
            self.assertRaises(ValueError, sistema.comando_apt, "Instalar", entrada)
        self.assertEqual(sistema.comando_apt("Atualizar","curl")[-2:], ["--only-upgrade","curl"])

    @patch.object(sistema, "GERENCIADOR", "DNF")
    @patch("resumo.ler")
    def test_dnf(self, ler):
        ler.side_effect = [["editor.x86_64 2-1 updates"], ["editor\tx86_64\t1-1\tEditor"]]
        itens, _ = resumo.consultar("Pacotes")
        self.assertEqual(itens[0].atualizar, "editor.x86_64")
        self.assertEqual(sistema.comando_pacote("Atualizar", itens[0].atualizar),
                         ["/usr/bin/sudo", "/usr/bin/dnf", "upgrade", "editor.x86_64"])
        self.assertRaises(ValueError, sistema.comando_pacote, "Instalar", "--help")

    def test_ansi(self):
        for nome, destaque in tema.CORES.items():
            paleta = tema.paleta_ansi(nome)
            self.assertEqual(len(paleta), 16)
            self.assertEqual(paleta[14], destaque)
            self.assertEqual(paleta[4], paleta[12])
            self.assertEqual(len({destaque, paleta[4], paleta[11], tema.TEXTO_TERMINAL}), 4)
            for cor in paleta[1:]:
                contraste = (luminancia(cor)+.05)/(luminancia(tema.FUNDO_TERMINAL)+.05)
                self.assertGreaterEqual(contraste, 4.5)

    def test_contraste(self):
        for fundo in ("#101113","#1c1d20","#323437"):
            for cor in ("#F5F3ED","#B3B3B6",*tema.CORES.values()):
                self.assertGreaterEqual((luminancia(cor)+.05)/(luminancia(fundo)+.05),4.5)


class Resumos(unittest.TestCase):
    @patch("resumo.ler")
    def test_volume(self, ler):
        ler.return_value = ['{"blockdevices":[{"name":"sda1","type":"part","size":1024,'
                            '"fstype":"ext4","mountpoint":"/","label":null,"tran":null,'
                            '"fsused":250,"fssize":1000,"fsavail":700}]}']
        itens, _ = resumo.consultar("Armazenamento")
        self.assertEqual(itens[0].nome, "Sistema")
        self.assertEqual(itens[0].uso, .25)
        self.assertEqual(itens[0].montagem, "Montados")
        self.assertIn("700 B livres", itens[0].descricao)

    @patch("resumo.ler")
    @patch.object(sistema, "GERENCIADOR", "APT")
    def test_atualizacoes(self, ler):
        ler.side_effect = [["abc/stable 2 amd64 [upgradable from: 1]"],
                           ["installed\tabc\tamd64\t1\tEditor",
                            "config-files\txyz\ti386\t1\tRemovido"]]
        itens, _ = resumo.consultar("Pacotes")
        self.assertEqual(len(itens), 1)
        self.assertEqual(itens[0].estado, "Atualização disponível")
        self.assertEqual(itens[0].atualizar, "abc:amd64")

    @patch("resumo.ler")
    def test_servico(self, ler):
        ler.return_value = ["cups.service loaded failed failed Printer"]
        itens, _ = resumo.consultar("Serviços")
        self.assertEqual(itens[0].estado, "Falha")
        self.assertEqual(itens[0].nome, "Impressão")

    @patch("resumo.shutil.which", return_value=None)
    def test_sem_motores(self, _):
        itens, aviso = resumo.consultar("Contêineres")
        self.assertFalse(itens)
        self.assertIn("não foram encontrados", aviso)

    @patch("resumo.ler")
    def test_rede(self, ler):
        ler.return_value = ['[{"ifname":"lo","flags":["LOOPBACK"]},{"flags":["UP"],"ifname":"eth0",'
                            '"operstate":"UP","addr_info":[{"local":"192.0.2.1","scope":"global"}]}]']
        itens, _ = resumo.consultar("Rede")
        self.assertEqual([i.descricao for i in itens], ["192.0.2.1"])


class ConsultasLocais(unittest.TestCase):
    def test_sensores(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)/"hwmon0"
            pasta.mkdir()
            (pasta/"name").write_text("coretemp")
            (pasta/"temp1_input").write_text("47500")
            (pasta/"temp1_label").write_text("Core 1")
            (pasta/"temp2_input").write_text("erro")
            itens = list(resumo.sensores(Path(tmp)))
            self.assertEqual(len(itens), 1)
            self.assertIn("Núcleo 1", itens[0].nome)
            self.assertEqual(itens[0].descricao, "47,5 °C")

    @patch("resumo.ler")
    def test_registros(self, ler):
        ler.return_value = [
            '{"__REALTIME_TIMESTAMP":"2000000","MESSAGE":"olá","PRIORITY":"6"}',
            '{"__REALTIME_TIMESTAMP":"1000000","MESSAGE":[42],"PRIORITY":"3"}']
        itens, _ = resumo.consultar("Registros")
        self.assertEqual([i.estado for i in itens], ["Informação", "Erro"])
        self.assertIn("binária", itens[1].descricao)

    @patch("resumo.ler")
    def test_firewall(self, ler):
        ler.side_effect = [["Id=ufw.service", "LoadState=loaded", "ActiveState=inactive"],
                           ["grupo"], ["usuário"]]
        itens, _ = resumo.consultar("Segurança")
        self.assertEqual(itens[0].descricao, "Serviço inativo")

    @patch("sistema.subprocess.run")
    def test_permissoes(self, executar):
        executar.return_value.returncode = 0
        executar.return_value.stdout = "ok"
        sistema.consultar("Segurança", "Permissões de um caminho", "um arquivo")
        self.assertEqual(executar.call_args.args[0], ["stat", "-L", "--", str(Path.home()/"um arquivo")])


class VolumeDados(unittest.TestCase):
    def setUp(self):
        self.bruto = Path("/dev/exemplo")
        self.mapa = Path("/dev/mapper/luks-exemplo")
        self.montado = volume.FECHAR, self.bruto, self.mapa
        self.aberto = volume.MONTAR, self.bruto, self.mapa

    def test_perfil_privado(self):
        with tempfile.TemporaryDirectory() as d, patch.object(volume, "PERFIL", Path(d)/"perfil"):
            arquivo = volume.PERFIL
            arquivo.write_text('{"luks":"00000000-0000-0000-0000-000000000001",'
                               '"ext4":"00000000-0000-0000-0000-000000000002","mapa":"luks-exemplo"}')
            arquivo.chmod(0o600)
            self.assertEqual(volume.perfil()["mapa"], "luks-exemplo")
            with patch("volume.saida", return_value="{}"):
                self.assertRaisesRegex(ValueError, "mudou", volume.verificar, {"mapa": "outro"})
            arquivo.chmod(0o644)
            self.assertRaises(ValueError, volume.perfil)
            arquivo.chmod(0o600)
            arquivo.rename(Path(d)/"outro")
            arquivo.symlink_to("outro")
            self.assertRaises(OSError, volume.perfil)

    def test_identidade(self):
        p = {"luks": "fora", "ext4": "dentro", "mapa": self.mapa.name}
        bruto = dict(name="exemplo", uuid="fora", fstype="crypto_LUKS", pkname=None)
        interno = dict(name=self.mapa.name, uuid="dentro", type="crypt", label="dados",
                       fstype="ext4", pkname="exemplo", mountpoints=[])
        self.assertEqual(volume.identificar(p, [bruto])[1], volume.ABRIR)
        self.assertEqual(volume.identificar(p, [bruto, interno])[1], volume.MONTAR)
        for alteracao in (dict(uuid="outro"), dict(mountpoints=["/"]), dict(fstype="LVM2_member")):
            self.assertRaises(ValueError, volume.identificar, p, [bruto, interno | alteracao])

    @patch("volume.sudo")
    @patch("volume.verificar")
    @patch("volume.dependencias", return_value=["servico"])
    def test_ocupado(self, _, verificar, sudo):
        verificar.return_value = self.montado
        self.assertRaises(ValueError, volume.executar, volume.FECHAR)
        sudo.assert_not_called()

    @patch("volume.sudo")
    @patch("volume.verificar")
    @patch("volume.livre")
    def test_desmontagem_recusada(self, livre, verificar, sudo):
        verificar.return_value = self.montado
        sudo.side_effect = [None, subprocess.CalledProcessError(32, "umount")]
        self.assertRaises(subprocess.CalledProcessError, volume.executar, volume.FECHAR)
        self.assertEqual(livre.call_count, 2)
        self.assertEqual(sudo.call_args.args, ("/usr/bin/umount", str(volume.DESTINO)))

    @patch("volume.sudo")
    @patch("volume.verificar")
    @patch("volume.livre")
    @patch("builtins.print")
    def test_fechar(self, _, livre, verificar, sudo):
        verificar.side_effect = [self.montado, self.montado, self.aberto]
        volume.executar(volume.FECHAR)
        sudo.assert_called_with("/usr/sbin/cryptsetup", "close", self.mapa.name)

    @patch("volume.sudo")
    @patch("volume.verificar")
    @patch("volume.subprocess.run")
    @patch("builtins.print")
    def test_abrir(self, _, run, verificar, sudo):
        fechado = volume.ABRIR, self.bruto, self.mapa
        verificar.side_effect = [fechado, fechado, self.aberto, self.aberto, self.montado]
        volume.executar(volume.ABRIR)
        self.assertEqual(sudo.call_args_list[1].args[1], "open")
        sudo.assert_called_with("/usr/bin/mount", "-t", "ext4", "-o", "rw,nosuid,nodev,relatime",
                                str(self.mapa), str(volume.DESTINO))


if __name__ == "__main__":
    unittest.main()
