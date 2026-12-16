# Terminal Fósforo

Aplicativo Linux em Python 3, GTK 3 e VTE 2.91. Para iniciar no Debian 13, execute na pasta do projeto em uma sessão gráfica.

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
| Ctrl + Shift + C / V | Copiar ou colar |

Os atalhos funcionam nos modos Padrão e Foco. A navegação entre abas é circular e preserva o painel ativo de cada aba. Em janelas estreitas, abra o menu superior para acessar Aparência. As preferências ficam em `$XDG_CONFIG_HOME/terminal-fosforo/aparencia.json` ou `~/.config/terminal-fosforo/aparencia.json`.
### Resumo do sistema

A primeira aba mostra o resumo acima do prompt. Use **Ctrl + Shift + I** ou o botão de informações para alternar o resumo em qualquer aba. Os dados são locais e atualizados ao reabrir o painel. O resumo fica fixo, fora do histórico do shell.

Em **Aparência → Resumo do sistema**, escolha os campos, ative ou desative a abertura automática e confira a prévia. **Imagem do resumo** aceita PNG, JPEG e WebP. O aplicativo preserva as proporções e a transparência e guarda o caminho local. **Usar símbolo** restaura as cinco barras do Fósforo. O papel de parede é independente.

### Fonte do terminal

Em **Aparência → Fonte e estilo do terminal**, selecione uma fonte instalada, ajuste o tamanho de 6 a 72 pontos e escolha o peso. O botão de desfazer restaura Monospace 11. O VTE usa a variante disponível mais próxima do peso selecionado. O itálico depende das sequências ANSI emitidas pelos programas. Prefira fontes monoespaçadas para alinhar colunas. As mudanças afetam todas as sessões e ficam salvas.

### Fundo e modo de abertura

Em **Aparência**, escolha uma imagem PNG, JPEG ou WebP. O terminal centraliza a foto e recorta as bordas para preencher a área sem distorção. O aplicativo guarda o caminho local. Se o arquivo ficar indisponível, o fundo volta ao grafite.

**Vidro fosco** desfoca a imagem de fundo e adiciona uma camada clara discreta. O controle de intensidade ajusta os dois efeitos. A transparência deixa o desktop aparecer atrás do terminal em sessões com compositor. O desfoque da área de trabalho depende do ambiente gráfico. As letras permanecem opacas.

Em **Ao iniciar**, escolha Padrão ou Foco. F11 oculta ou restaura os menus, a barra de título, as abas e a barra de estado sem fechar as sessões. A escolha de inicialização permanece independente da alternância por F11.

### Consultas do sistema

Pacotes, Serviços, Contêineres, Armazenamento e Rede abrem em **Visão geral**. Clique em **Consultar** para atualizar os dados. A busca ignora acentos e percorre todas as páginas, inclusive os detalhes técnicos. Filtre por tipo ou estado e clique numa linha para expandi-la. A lista mostra até 25 itens por página.

Em Armazenamento, as barras mostram a fração usada de cada sistema de arquivos com dados disponíveis. Discos físicos e volumes podem representar o mesmo espaço. Em Rede, o estado indica a conexão da interface local. O aplicativo não testa o acesso à internet.

O menu **Visão geral** também dá acesso às consultas em texto e às operações do APT. Em Pacotes, expanda uma linha com atualização disponível e clique em **Atualizar**. Após a confirmação, digite a senha do sudo na aba APT se solicitada. Também é possível escolher uma operação e informar o nome do pacote. Confira o comando antes de executar. A aba do APT usa sudo e mantém a saída até o fechamento. A lista de atualizações usa o índice local. As consultas opcionais dependem dos utilitários instalados e das permissões do usuário. SMART exige smartctl. A configuração de rede usa nmcli. Os canais Nix e fontes Homebrew aparecem quando os executáveis correspondentes estão no PATH.

Serviços, contêineres, armazenamento e rede permitem consultas. Perfis personalizados, edição livre de temas e alterações de rede e serviços ficam para etapas futuras.

## Verificação

Execute `python3 teste.py` para testar preferências, argumentos do APT e contraste de cores sólidas. Em uma sessão gráfica com VTE instalado, execute `SHELL=/bin/sh /usr/bin/python3 teste_gui.py`. O teste usa preferências temporárias e salva capturas fosforo-*.png no diretório temporário.

## Capturas de teste

![Terminal](docs/fosforo-terminal.png)

![Aparência](docs/fosforo-estreita.png)

### Disco LUKS dados

O perfil opcional em `~/.config/terminal-fosforo/luks.json` guarda somente os UUIDs externo e interno e o nome do mapeamento. O perfil deste computador fica fora do Git. Os controles são específicos para um volume LUKS com ext4 de rótulo dados, montado em `/media/<usuário>/dados`. Não há alterações no fstab ou no crypttab.

Em Armazenamento, expanda **dados**. Quando bloqueado, escolha **Desbloquear e montar**. Se já estiver aberto, escolha **Montar** ou **Bloquear**. A aba Disco recebe as solicitações do sudo e do cryptsetup. Volte a Armazenamento para consultar o resultado, inclusive se a montagem falhar depois do desbloqueio.

**Desmontar e bloquear** fica indisponível quando há contêineres ativos do Podman do usuário usando o caminho. Antes de desmontar, o programa verifica novamente o Podman e consulta o fuser. Uma desmontagem normal precisa concluir para que o bloqueio prossiga. Não há encerramento automático de processos nem desmontagem forçada. Esses testes não detectam todos os serviços ociosos, outros usuários ou dependências futuras. Confira os consumidores antes de confirmar. Uma falha no fechamento pode deixar o volume desmontado e desbloqueado.
