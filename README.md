# Terminal Fósforo

Aplicativo Linux em Python 3, GTK 3 e VTE 2.91.

## Instalação por pacote

Na pasta que contém o pacote, escolha o comando da sua distribuição.

- Debian 13 — `sudo apt install ./terminal-fosforo_0.2.2-1_all.deb`
- Fedora com DNF — `sudo dnf install ./terminal-fosforo-0.2.2-1.noarch.rpm`

Abra **Terminal Fósforo** pelo menu de aplicativos ou com `terminal-fosforo`. Os pacotes não incluem configurações, imagens pessoais ou perfis de discos. A seção Pacotes usa APT no Debian e DNF no Fedora. Os recursos de disco dependem de utilitários e permissões locais.

## Gerar pacotes

No Debian, instale `dpkg-dev rpm desktop-file-utils python3-gi gir1.2-gdkpixbuf-2.0 librsvg2-common`. Execute `python3 empacotamento/gerar.py` para criar os dois formatos em `dist/`. Os argumentos opcionais `deb` e `rpm` limitam a saída a um formato. O ícone Grafite usa desenhos próprios em 16 e 24 px e permanece neutro em todas as paletas.

## Execução pelo código-fonte

Para iniciar no Debian 13, execute na pasta do projeto em uma sessão gráfica.

```sh
sudo apt install python3-gi python3-gi-cairo python3-pil gir1.2-gtk-3.0 gir1.2-vte-2.91
/usr/bin/python3 "$HOME/Terminal-Fosforo/terminal_fosforo.py"
```

Execute o aplicativo como usuário comum. Cada painel inicia o shell do usuário na pasta pessoal. Sair do último shell fecha a janela. As sessões não são restauradas.

No Bash, o arquivo local `prompt.bash` carrega `~/.bashrc` e define o prompt desta sessão com o caminho e o símbolo do usuário. Os demais shells mantêm o próprio prompt. No Bash com o prompt do Fósforo e VTE com suporte a `get_text_range_format`, a faixa acompanha o comando inteiro durante a edição. Quando ele ocupa metade da área ou mais, o fundo fica mais discreto e aparece uma linha lateral. Outros shells mantêm o destaque da linha atual. O caminho e o cursor usam a cor de destaque. O símbolo do prompt e os diretórios usam tons complementares da paleta escolhida. O texto sem cor explícita permanece branco quente.

| Atalho | Ação |
|---|---|
| F11 | Alternar entre Foco e Padrão |
| Ctrl + Shift + I | Mostrar ou ocultar o resumo do sistema na aba atual |
| Ctrl + Shift + T | Nova aba |
| Ctrl + Tab | Próxima aba |
| Ctrl + Shift + Tab | Aba anterior |
| Ctrl + Shift + → ou Ctrl + Shift + D | Dividir lado a lado, com novo painel à direita |
| Ctrl + Shift + ↓ | Dividir com novo painel embaixo |
| Ctrl + Shift + P | Alternar painel |
| Ctrl + Shift + W | Fechar painel |
| Ctrl + Shift + F | Abrir ou fechar pesquisa |
| Ctrl + Shift + C ou Ctrl + Insert | Copiar seleção |
| Ctrl + Shift + V | Colar |

Para copiar parte de um comando ou da saída, arraste sobre o trecho e use o botão de cópia na barra ou o menu do botão direito. Em programas que capturam o mouse, segure **Shift** durante o arraste. A cópia mantém as quebras de linha digitadas e junta as linhas quebradas apenas pela largura do painel. **Ctrl + C** continua disponível para interromper comandos.

No modo Foco, arraste com o botão esquerdo nos 12 pixels superiores da área do terminal para mover a janela. O ponteiro muda para indicar a faixa invisível.

Os atalhos funcionam nos modos Padrão e Foco. A navegação entre abas é circular e preserva o painel ativo de cada aba. O botão de menu alterna entre a barra lateral expandida e a compacta. Abaixo de 850 px, a barra usa ícones e o botão permite ocultá-la. As preferências ficam em `$XDG_CONFIG_HOME/terminal-fosforo/aparencia.json` ou `~/.config/terminal-fosforo/aparencia.json`.
### Aparência

Clique no ícone de paleta no canto inferior esquerdo. A prévia acompanha os ajustes e as preferências são salvas automaticamente.

- **Geral** permite configurar a abertura em modo Foco, o menu compacto, a densidade, o rodapé, a pulsação suave do cursor e a exibição inicial do resumo. A animação é limitada ao painel com foco e respeita a preferência de animações do GTK.
- **Cores** oferece sete paletas e uma cor personalizada com verificação de contraste. O brilho ambiente e a iluminação do comando são independentes. Na primeira abertura após a atualização, ambos herdam o brilho anterior.
- **Tipografia** reúne a família, o peso e o tamanho da fonte.
- **Fundo** controla a imagem, sua visibilidade, a transparência da janela e o vidro fosco.
- **Resumo** permite ajustar os dados exibidos e a imagem, inclusive o tamanho do retrato.

O botão **+** fica à esquerda das abas. À direita ficam as ferramentas de resumo, pesquisa, divisão e fechamento de painel. O rodapé mostra a pasta do painel ativo.

### Privacidade

O **Modo privado** em **Aparência → Privacidade** é opcional. A escolha é salva e pode ser desfeita sem perder os ajustes individuais.

- Oculta o usuário, o computador e o retrato no resumo e substitui o caminho do rodapé por “Modo privado”.
- Impede consultas na seção Registros e em Serviços → Erros recentes. Limpa os resultados dessas telas ao alternar a proteção. Não apaga os registros do sistema.
- Limita a 60 segundos a disponibilidade das novas cópias feitas pelos controles do Fósforo. Uma cópia posterior de outro aplicativo é preservada. Em ambientes sem suporte à cópia temporária, o aplicativo avisa em vez de recorrer à cópia comum.
- O controle de rolagem é independente e vale apenas para novos painéis. Ele não modifica o histórico do Bash ou de outros shells.

O modo privado não isola processos. A saída do terminal, outras consultas, nomes de arquivos, o papel de parede, a seleção primária do Linux, o histórico do shell e gerenciadores externos de cópias podem conter informações pessoais. O recurso não apaga cópias anteriores. Confira a janela antes de compartilhar a tela.

As preferências guardam caminhos locais em JSON. Novas pastas de preferências são criadas com acesso restrito ao usuário. Os arquivos de configuração não acompanham os instaladores.

### Resumo do sistema

A primeira aba mostra o resumo acima do prompt. Use **Ctrl + Shift + I** ou o botão de informações para alternar o resumo em qualquer aba. Os dados são locais e atualizados ao reabrir o painel. O resumo fica fixo, fora do histórico do shell.

Em **Aparência → Resumo**, escolha os campos e confira a prévia. **Imagem do resumo** aceita PNG, JPEG e WebP. O aplicativo preserva as proporções e a transparência e guarda o caminho local. **Usar símbolo** restaura as cinco barras do Fósforo. O papel de parede é independente.

### Fonte do terminal

Em **Aparência → Tipografia**, selecione uma fonte instalada, ajuste o tamanho de 6 a 72 pontos e escolha o peso. O botão de desfazer restaura Monospace 11. O VTE usa a variante disponível mais próxima do peso selecionado. O itálico depende das sequências ANSI emitidas pelos programas. Prefira fontes monoespaçadas para alinhar colunas. As mudanças afetam todas as sessões e ficam salvas.

### Fundo e modo de abertura

Em **Aparência → Fundo**, escolha uma imagem PNG, JPEG ou WebP. O terminal centraliza a foto e recorta as bordas para preencher a área sem distorção. O aplicativo guarda o caminho local. Se o arquivo ficar indisponível, o fundo volta ao grafite.

**Vidro fosco** desfoca a imagem de fundo e adiciona uma camada clara discreta. O controle de intensidade ajusta os dois efeitos. A transparência deixa o desktop aparecer atrás do terminal em sessões com compositor. O desfoque da área de trabalho depende do ambiente gráfico. As letras permanecem opacas.

Em **Aparência → Geral → Ao iniciar**, escolha Padrão ou Foco. F11 oculta ou restaura os menus, a barra de título, as abas e a barra de estado sem fechar as sessões. A escolha de inicialização permanece independente da alternância por F11.

### Consultas do sistema

Pacotes, Serviços, Contêineres, Armazenamento, Rede, Hardware, Segurança e Registros abrem em **Visão geral**. Clique em **Consultar** para atualizar os dados. A busca ignora acentos e percorre todas as páginas, inclusive os detalhes técnicos. Filtre por tipo ou estado e clique numa linha para expandi-la. A lista mostra até 25 itens por página.

Em Armazenamento, as barras mostram a fração usada de cada sistema de arquivos com dados disponíveis. Discos físicos e volumes podem representar o mesmo espaço. Em Rede, o estado indica a conexão da interface local. O aplicativo não testa o acesso à internet.

O menu **Visão geral** também dá acesso às consultas em texto e às operações do APT. Em Pacotes, expanda uma linha com atualização disponível e clique em **Atualizar**. Após a confirmação, digite a senha do sudo na aba APT se solicitada. Também é possível escolher uma operação e informar o nome do pacote. Confira o comando antes de executar. A aba do APT usa sudo e mantém a saída até o fechamento. A lista de atualizações usa o índice local. As consultas opcionais dependem dos utilitários instalados e das permissões do usuário. SMART exige smartctl. A configuração de rede usa nmcli. Os canais Nix e fontes Homebrew aparecem quando os executáveis correspondentes estão no PATH.

Serviços, contêineres, armazenamento e rede permitem consultas. Perfis personalizados, edição livre de temas e alterações de rede e serviços ficam para etapas futuras.

## Verificação

Execute `python3 teste.py` para testar preferências, argumentos do APT e contraste de cores sólidas. Em uma sessão gráfica com VTE instalado, execute `SHELL=/bin/sh /usr/bin/python3 teste_gui.py`. O teste usa preferências temporárias e mantém as capturas somente em memória. As imagens de documentação abaixo usam dados de demonstração.

## Capturas de teste

![Terminal](docs/fosforo-terminal.png)

![Aparência](docs/fosforo-estreita.png)

### Hardware, Segurança e Registros

- **Hardware** mostra leituras de temperatura, rotação e tensão disponíveis em hwmon. Clique em **Consultar** para atualizar. Para informações PCI, USB e módulos, use os pacotes opcionais pciutils, usbutils e kmod.
- **Segurança** reúne o estado dos serviços de firewall, grupos e permissões da sessão. Em **Permissões de um caminho**, use um caminho absoluto ou relativo à sua pasta pessoal. O estado de um serviço não comprova quais regras estão em vigor. Consultas restritas não pedem sudo nem alteram o sistema.
- **Registros** mostra até 200 eventos da inicialização atual em ordem decrescente, com pesquisa e filtro por gravidade. O menu oferece eventos do kernel, sessão do usuário, inicialização anterior e logs tradicionais presentes em /var/log. O acesso depende das permissões do usuário.

### Disco LUKS dados

O perfil opcional em `~/.config/terminal-fosforo/luks.json` guarda somente os UUIDs externo e interno e o nome do mapeamento. O perfil fica fora do Git. O arquivo deve pertencer ao usuário, sem permissões para grupo ou outros (por exemplo, 600). Links simbólicos não são aceitos. Se o perfil for inválido, os controles ficam indisponíveis. Os controles são específicos para um volume LUKS com ext4 de rótulo dados, montado em `/media/<usuário>/dados`. Não há alterações no fstab ou no crypttab.

Em Armazenamento, expanda **dados**. Quando bloqueado, escolha **Desbloquear e montar**. Se já estiver aberto, escolha **Montar** ou **Bloquear**. A aba Disco recebe as solicitações do sudo e do cryptsetup. Volte a Armazenamento para consultar o resultado, inclusive se a montagem falhar depois do desbloqueio.

**Desmontar e bloquear** fica indisponível quando há contêineres ativos do Podman do usuário usando o caminho. Antes de desmontar, o programa verifica novamente o Podman e consulta o fuser. Uma desmontagem normal precisa concluir para que o bloqueio prossiga. Não há encerramento automático de processos nem desmontagem forçada. Esses testes não detectam todos os serviços ociosos, outros usuários ou dependências futuras. Confira os consumidores antes de confirmar. Uma falha no fechamento pode deixar o volume desmontado e desbloqueado.
