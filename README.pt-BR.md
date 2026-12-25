# Chess Coach

[English](README.md) | **Português**

Treinador de xadrez que roda no seu computador, do iniciante ao avançado. Você joga, entende seus erros e treina em cima deles. Depois de instalado, funciona sem internet (só importar partidas de outros sites precisa dela), e suas partidas ficam só na sua máquina.

![Uma partida com o treinador explicando um erro](docs/images/coach.png)

> A interface está em português, inglês, espanhol, francês e alemão. Ela começa no idioma do seu navegador, e você pode trocar quando quiser em **Aparência**. As traduções ainda estão em andamento e podem ter erros: se achar algum ou quiser melhorá-las, [contribua](#traduções).

## Por que foi feito

O Chess Coach começou como um projeto pessoal, feito para ajudar o autor a treinar xadrez durante as férias. A ideia é ter um só lugar que feche o ciclo inteiro: jogar, ver o que deu errado e por quê, e depois treinar exatamente aquilo. Ele é gratuito e de código aberto para que qualquer pessoa possa baixar e fazer o mesmo.

## Instalar

### Windows, do jeito fácil

Na página de [Releases](https://github.com/xToshiro/chess-coach/releases/latest) há dois arquivos. Nenhum precisa de Python.

- **`ChessCoachSetup.exe`** (recomendado): instalador. Você escolhe onde instalar, onde guardar suas partidas, os atalhos, se é só para você ou para todos do computador, a cópia no OneDrive e o aviso de versão nova.
- **`ChessCoach.exe`**: o programa avulso, sem instalação. Basta dar dois cliques.

> **Sobre alarmes falsos.** O Microsoft Defender chegou a bloquear o `ChessCoach.exe` da versão 2.8.2. A Microsoft analisou o arquivo em 25/12/2026, concluiu que não é malware e removeu a detecção. Se ele ainda for bloqueado, atualize o Defender e baixe de novo. Como os arquivos ainda não têm [assinatura digital](#política-de-assinatura-de-código), versões novas e outros antivírus podem voltar a dar alarme falso. Não desligue o antivírus: [avise aqui](https://github.com/xToshiro/chess-coach/issues).

Os arquivos não têm assinatura digital, então o Windows pode mostrar o aviso "O Windows protegeu o computador". Se você baixou desta página, escolha **Mais informações > Executar assim mesmo**.

#### Conferir o download

Cada versão traz a hash SHA-256 dos arquivos, em `SHA256SUMS.txt` e nas notas da versão. Para calcular a do arquivo que você baixou, use no PowerShell:

```powershell
Get-FileHash .\ChessCoachSetup.exe
```

Se o resultado for igual, o arquivo é o que o GitHub gerou. Quando houver um link do VirusTotal nas notas, ele abre o relatório daquele mesmo arquivo. Um ou outro antivírus pode dar alarme falso em programas sem assinatura.

### Pelo código (Windows, Linux e macOS)

1. Tenha o [Python](https://www.python.org/downloads/) 3.9 ou mais novo. No Windows, se ele faltar, o `ChessCoach.bat` oferece a instalação.
2. Baixe este projeto em **Code > Download ZIP** e extraia a pasta (ou use `git clone`).
3. Abra:
   - **Windows:** dois cliques em `ChessCoach.bat`
   - **Linux e macOS:** `sh chess-coach.sh`

### Na primeira vez

O navegador abre logo e mostra o que falta: as dependências (só na versão pelo código) e o download do [Stockfish 19](https://stockfishchess.org/) oficial, que pode levar alguns minutos. Enquanto ele baixa, você já pode fazer a configuração inicial e usar o que não depende do motor. Uma janelinha mostra que o programa está rodando (no Linux, no macOS e na versão pelo código, é o terminal). Para encerrar, feche-a: a partida em andamento fica salva, e o relógio para até você voltar.

Na versão pelo código, as dependências ficam em `.chess-coach`, na sua pasta de usuário, e não dentro do projeto. Assim você pode copiar ou sincronizar a pasta do projeto entre computadores: cada um prepara o próprio ambiente na primeira vez e o recria se algo quebrar.

## Tutorial

### 1. Conte quem você é

Na primeira vez, escolha o idioma, seu nome, um avatar, seu nível (Iniciante, Casual, Intermediário ou Avançado) e seu objetivo, que define as metas iniciais. A tela **Início** passa a sugerir um treino diário: problemas, uma abertura e uma partida.

![Tela inicial](docs/images/home.png)

Em **Mudar metas**, defina quantos problemas, aberturas e partidas quer por dia e quantos dias por semana.

Se mais gente usa o computador, clique no seu nome no menu lateral, ou em **Trocar usuário**, e depois em **Novo usuário**. Cada um tem suas partidas, seu nível, seu rating, suas metas e seu progresso. Não há senha: os usuários servem para organizar o treino, não para escondê-lo.

![Tela de usuários](docs/images/users.png)

### 2. Jogue uma partida

Abra **Jogar** e escolha o modo, o adversário, a cor e o ritmo.

- **Treinador:** comentários sobre seus lances, dicas em dois passos e voltar jogadas. Não vale rating.
- **Versus:** sem ajuda até o fim. Vale rating.

São dez adversários, de 400 de rating até o Stockfish com força máxima. Na mesma página dá para baixar outros motores livres de força máxima (Berserk, PlentyChess e Reckless), cada um da página oficial do autor.

![Escolha do modo e do adversário](docs/images/play.png)

Durante a partida com o treinador:

| Botão | O que faz |
| --- | --- |
| **Dica** | Dá uma pista. Aperte de novo para uma mais direta |
| **Explicar** | Explica a posição: vantagens, problemas, ameaças e plano |
| **Voltar lance** | Desfaz sua jogada |
| **Checkpoint** | Marca o momento para você voltar e tentar outra continuação |
| **Mostrar barra** | Mostra a barra de avaliação em tempo real |
| **Tentar de novo** | Refaz o lance que o treinador acabou de criticar |

Para planejar no tabuleiro, arraste com o **botão direito** para desenhar uma seta, ou clique com ele numa casa para marcá-la com um círculo. Repita para apagar um desenho, ou clique com o botão esquerdo no tabuleiro para apagar todos. Funciona em todos os tabuleiros.

### 3. Revise

No fim, clique em **Revisar partida**. Você vê sua precisão, o gráfico da partida e os momentos decisivos. **Próximo erro** percorre suas falhas, e **Jogar daqui** retoma a partida de qualquer posição. Seus erros viram problemas.

![Revisão da partida](docs/images/review.png)

### 4. Treine com problemas

**Problemas** mistura táticas conferidas pelo Stockfish com posições das suas próprias partidas, que voltam de tempos em tempos com revisão espaçada. Se você erra, o tabuleiro mostra a resposta do adversário e deixa tentar de novo. Há também o treino contra o relógio: 3 ou 5 minutos, e três erros encerram.

Escolha o tipo que quer treinar: xeque-mate, ganhar material, **sacrifício**, **cálculo longo** (quatro lances ou mais), garfo, cravada, espeto, ataque descoberto, lance silencioso, defesa, rei preso (mate do corredor e sufocado), promoção ou táticas de final. O **Variado** mistura todos.

![Um problema criado a partir de um erro seu](docs/images/puzzle.png)

### 5. Aprenda aberturas e finais

**Aberturas** traz 69 linhas para brancas e pretas, agrupadas por família, com busca e filtros por cor e nível. *Aprender* mostra cada lance e *Praticar* pede que você se lembre. As linhas voltam para revisão: no dia seguinte se você errar, e cada vez mais espaçadas quando acerta.

**Explorador de mestres**, dentro de Aberturas, mostra o que os mestres jogaram em cada posição e com que resultado, com partidas de exemplo. Os dados são do Lichess. As principais aberturas já vêm com o programa e as posições visitadas ficam guardadas, então funcionam sem internet. As outras são buscadas no Lichess, que recebe só os lances do tabuleiro.

**Lições** traz dez aulas curtas sobre estruturas de peões, torres, bispos, ataque ao roque e finais, com lances para você encontrar.

**Finais** traz 21 posições para jogar contra o motor: mates básicos, rei e peões, torres, dama e bispos.

![Aberturas](docs/images/openings.png)

### 6. Acompanhe seu progresso

**Progresso** mostra a evolução da precisão, o desempenho por fase, os erros mais comuns, os pontos fortes, o que melhorar e um diário de treino.

![Tela de progresso](docs/images/progress.png)

### 7. Deixe do seu jeito

Em **Aparência**, escolha um tema escuro (Índigo, Grafite), um claro (Claro, Papel) ou o Automático, que segue o do sistema. O tabuleiro tem seis conjuntos de cores, e qualquer um combina com qualquer tema. O idioma também é escolhido ali. As escolhas ficam guardadas em cada usuário.

![Tela de aparência no tema claro](docs/images/themes.png)

Se outro programa já usa a porta 8765, escolha outra em **Sobre > Endereço local**. Se a porta estiver ocupada, o programa procura outra livre sozinho.

### E mais

- **Suas partidas do chess.com e do Lichess:** em **Análise**, escreva seu usuário e importe as últimas partidas. O treinador revisa, e seus erros viram problemas. Só o nome de usuário é enviado, e só para o site escolhido.
- **Análise** também tem um tabuleiro livre com o motor e aceita PGN e FEN.
- **Histórico:** todas as partidas salvas, para continuar ou revisar.
- **Sobre** mostra a versão, o repositório, a licença e os créditos.
- **Chess960:** jogue a partir de uma posição inicial sorteada.

*As fotos usam partidas de demonstração.*

## Jogar com um amigo

1. Em **Jogar > Convidar amigo**, escolha a cor e crie o convite.
2. Envie o link. Os dois precisam estar na mesma rede.
3. Se o firewall do Windows perguntar, permita o acesso em **redes privadas**.

Se o link não abrir no outro aparelho, confira se a rede não é de visitantes, porque muitas bloqueiam a conversa entre aparelhos. A partida fica no computador de quem convidou, que precisa continuar com o programa aberto. Durante o jogo não há dicas nem voltar lance. Depois, dá para revisar com o treinador.

O acesso pela rede só existe enquanto a sala está aberta e mostra apenas a partida. A conexão não é criptografada, então use em redes em que você confia. Para escolher outro endereço, defina a variável `CHESS_COACH_LAN`.

## Seus dados

Tudo fica em arquivos no seu computador, sem banco de dados para instalar. A versão pelo código usa a pasta `games/` dentro do projeto. O `.exe` usa `.chess-coach\games`, na sua pasta de usuário, ou a pasta `games` que estiver ao lado dele. Os usuários adicionais ficam em `usuarios/`, dentro dessa pasta. Para fazer backup ou trocar de computador, copie essa pasta. Para guardar em outro lugar, defina a variável `CHESS_COACH_DATA`.

## Sobre rating e precisão

A precisão e a classificação dos lances são estimativas próprias, baseadas na avaliação do Stockfish. Elas não equivalem às notas de outros sites. O rating usa o sistema Glicko, um por modalidade, é uma estimativa deste programa e não equivale ao de sites ou da FIDE. O rating de cada adversário é a faixa que ele representa. De propósito, eles jogam cerca de 100 a 250 pontos acima dela (`scripts/measure_bots.py`), então o seu rating aqui tende a ficar abaixo do que você teria em outro lugar.

## Atualizar

Ao abrir, o programa pergunta ao GitHub qual é a última versão e avisa no **Início** se houver uma mais nova. Em **Sobre**, dá para procurar na hora. Suas partidas e seu perfil não são enviados, e a versão nova não é baixada sozinha. Dá para desligar o aviso no **Sobre**.

- **Com o instalador:** baixe o novo, feche o programa e instale por cima. Suas escolhas são lembradas.
- **Com o `ChessCoach.exe`:** baixe o novo, feche o programa e coloque o arquivo no lugar do antigo.
- **Pelo código:** use `git pull`, ou baixe o ZIP de novo e copie sua pasta `games/` para a nova.

Suas partidas continuam salvas.

## Onde ficam seus dados

O **Sobre** mostra a pasta e tem um botão para abri-la.

| Como você usa | Pasta |
| --- | --- |
| Instalador | `Documentos\Chess Coach`, ou a que você escolher |
| `ChessCoach.exe` avulso | `.chess-coach\games`, na sua pasta de usuário |
| Pelo código | `games/`, na pasta do projeto |

Se você já usava o programa avulso, o instalado traz uma cópia das suas partidas na primeira abertura. Os motores e os livros baixados ficam em `.chess-coach`, fora de Documentos, para não ocupar seu OneDrive.

**Cópia no OneDrive:** se a pasta já estiver no OneDrive, ela é sincronizada pelo Windows. Se não, ligue a cópia diária no instalador ou no **Sobre**; cada cópia traz o histórico inteiro, e as 7 mais recentes ficam em `Chess Coach\backup`. Para recuperar, feche o programa e extraia o `.zip` na pasta dos seus dados.

**Suas partidas não têm prazo:** ficam guardadas até você apagar. **Desinstalar** também não as apaga.

## Livros de abertura (opcional)

O programa funciona sem eles. Com um livro no formato Polyglot (`.bin`), os adversários variam mais as aberturas e a análise mostra os lances mais jogados.

A configuração inicial já oferece baixar três livros (13 MB no total) de um [repositório de terceiros](https://github.com/michaeldv/donna_opening_books). Desmarque a opção se não quiser.

Depois, em **Início** > **Livros de abertura**, você pode baixar os que faltarem, trocar o livro em uso ou clicar em **Escolher arquivo** para usar outro que já tenha.

Também dá para copiar o arquivo para a pasta mostrada na página (`books/polyglot/` no projeto, ou `.chess-coach\books\polyglot` na sua pasta de usuário com o `.exe`).

Esses arquivos não acompanham o projeto porque a licença deles não foi confirmada: o programa só os busca na página de origem quando você pede.

## Desenvolvimento

Use o Python do ambiente criado na primeira abertura: `~/.chess-coach/venv/bin/python` ou, no Windows, `%USERPROFILE%\.chess-coach\venv\Scripts\python.exe`.

```
python -m unittest                      # testes, usam o Stockfish instalado
python scripts/generate_puzzles.py      # acrescenta problemas ao pacote
python tests/check_colors.py            # confere o contraste de cada tema e tabuleiro
python scripts/texts.py es             # lista os textos sem tradução para o espanhol
python scripts/build_exe.py             # gera o executável (exige pyinstaller)
python scripts/build_setup.py           # gera o instalador do Windows (exige Inno Setup 6)
python scripts/build_store.py           # gera o pacote da Microsoft Store (exige o SDK do Windows)
python scripts/verify_files.py <arquivos> # hashes e links do VirusTotal, usado ao publicar
python app/coach_cli.py live            # posição atual no terminal
python app/coach_cli.py fen "<FEN>"     # analisa uma posição
```

| Caminho | Conteúdo |
| --- | --- |
| `app/server.py` | API e sessões |
| `app/store.py` | usuários e dados salvos |
| `app/coach.py` | classificação e explicação dos lances |
| `app/progress.py` | estatísticas e diário |
| `app/lan.py` | partidas na rede local |
| `app/online.py` | partidas públicas do chess.com e do Lichess |
| `app/rating.py` | rating por modalidade |
| `app/engine.py` | Stockfish e adversários |
| `app/rivals.py` | outros motores, baixados a pedido |
| `app/explorer.py` | partidas de mestres do Lichess (as que vêm prontas são feitas com `scripts/build_masters.py`) |
| `app/lessons.py` | lições guiadas |
| `app/installer.py` | download do Stockfish |
| `app/paths.py`, `app/prefs.py` | pastas dos dados, preferências e cópia no OneDrive |
| `app/content.py` | adversários, aberturas e finais |
| `app/static/` | interface, sem etapa de build |
| `app/static/lang/` | traduções, um arquivo por idioma |
| `app/opening_names.py` | nomes das aberturas em cada idioma |

### Traduções

As traduções ainda estão em andamento e não foram revisadas por falantes nativos. Se achar um erro, [abra uma issue](https://github.com/xToshiro/chess-coach/issues) ou envie um pull request com a correção.

Os textos são escritos em português no código, e cada arquivo de `app/static/lang/` leva esses textos para outro idioma. O que está entre chaves, como `{0}` ou `{san}`, é preenchido pelo programa e deve ser mantido. Para corrigir uma tradução, edite o arquivo e recarregue a página. Para acrescentar um idioma, copie um dos arquivos, traduza o lado direito, inclua o idioma em `LANGS`, no `app/static/i18n.js`, e nos testes, e rode `python scripts/texts.py` com o código dele para ver o que falta. Os nomes das aberturas ficam em inglês até entrarem em `app/opening_names.py`.

## Política de privacidade

O programa não tem conta, propaganda nem rastreamento, e o autor não recebe seus dados. A [política de privacidade](PRIVACY.pt-BR.md) lista cada uso da internet.

## Política de assinatura de código

Os arquivos ainda **não são assinados**. O projeto pretende pedir a assinatura gratuita para código aberto da [SignPath Foundation](https://signpath.org/). Estas são as regras adotadas:

- Os arquivos publicados são gerados pelo [GitHub Actions](.github/workflows/release.yml), a partir do código deste repositório. Nada é compilado à mão.
- Autor, revisor e aprovador: [@xToshiro](https://github.com/xToshiro). Contribuições de outras pessoas são revisadas antes de entrar.
- Cada versão precisa da aprovação do responsável antes de ser assinada.
- Só são assinados os arquivos deste projeto. Os motores e os livros são de terceiros e não acompanham o programa.

## Créditos

- [Stockfish](https://stockfishchess.org/) (GPL-3.0), baixado do projeto oficial
- Opcionais: [Berserk](https://github.com/jhonnold/berserk) e [PlentyChess](https://github.com/Yoshie2000/PlentyChess) (GPL-3.0), [Reckless](https://github.com/codedeliveryservice/Reckless) (AGPL-3.0), baixados de cada projeto
- [python-chess](https://github.com/niklasf/python-chess) (GPL-3.0) e as peças de Colin M.L. Burnett incluídas nele
- [chess-openings](https://github.com/lichess-org/chess-openings) do Lichess (CC0)

Licença: [GPL-3.0](LICENSE).
