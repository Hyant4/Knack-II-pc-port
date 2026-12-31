# Knack II PC 0.24.1

## Português

**Corrigido**

- A física dos destroços podia parar de vez com a **Leitura antecipada da GPU** ligada, e depois de um tempo o jogo fechava sozinho com o erro `0x80000003` ([#61](https://github.com/Hyant4/Knack-II-pc-port/issues/61)). O problema começou na 0.24.0. Essa opção vem desligada; quem não a ligou não era afetado.

**Melhorado**

- "Copiar logs" agora mantém também o começo do log, com versão, configurações, placa de vídeo e driver.
- No Windows, se um breakpoint fechar o jogo, o log mostra onde ele ocorreu.

**Para atualizar no Windows:** a partir da 0.19.0, atualize pelo próprio launcher. Nas versões anteriores, baixe e extraia o ZIP inteiro em uma pasta nova. Saves e configurações são mantidos.

**O que foi testado:** o começo do jogo até a primeira missão, em um PC com Windows e RX 6650 XT. Quem relatou o problema confirmou a correção em uma placa AMD integrada. Ainda não testamos placas NVIDIA, sessões longas nem o jogo no Linux. Se algo falhar, abra uma issue e anexe o log.

**Linux:** o AppImage exige glibc 2.43 ou mais recente (como no Ubuntu 26.04) e Vulkan 1.3, e a atualização é manual. O FSR 4 não está disponível no pacote; use o FSR 3.1.

Nenhum jogo, firmware, save ou arquivo do FSR 4.1 da AMD acompanha os pacotes.

## English

**Fixed**

- Debris physics could stop for good with **Early GPU readback** turned on, and after a while the game closed by itself with error `0x80000003` ([#61](https://github.com/Hyant4/Knack-II-pc-port/issues/61)). This started in 0.24.0. The option is off by default; if you never turned it on, you were not affected.

**Improved**

- "Copy logs" now also keeps the start of the log, with the version, settings, graphics card and driver.
- On Windows, if a breakpoint closes the game, the log shows where it happened.

**To update on Windows:** from 0.19.0 or later, update in the launcher itself. From earlier versions, download and extract the whole ZIP into a new folder. Saves and settings are kept.

**What was tested:** the start of the game up to the first mission, on one Windows PC with an RX 6650 XT. The person who reported the problem confirmed the fix on integrated AMD graphics. We have not yet tested NVIDIA cards, long sessions or the game on Linux. If something fails, open an issue and attach the log.

**Linux:** the AppImage needs glibc 2.43 or later (as in Ubuntu 26.04) and Vulkan 1.3, and is updated manually. FSR 4 is not available in the package; use FSR 3.1.

No game, firmware, save data or AMD FSR 4.1 file is included.

# Knack II PC 0.24.0

## Português

**Novo**

- A opção FSR 4 agora usa o FSR 4.1 oficial da AMD no Windows ([#57](https://github.com/Hyant4/Knack-II-pc-port/pull/57)). Basta escolher FSR 4: o launcher baixa os arquivos do GitHub da AMD (35 MB), confere se são os originais e guarda. Isso acontece uma vez só. Sem internet, o jogo usa o FSR 4 anterior.
- A AMD oferece o FSR 4.1 para as placas RX 6000, 7000 e 9000, com driver recente. Ele melhora a imagem, mas pode reduzir bastante o FPS. Se você quer desempenho, use o FSR 3.1 ou deixe desligado.

**Corrigido**

- A física dos objetos soltos ficou fluida ([#58](https://github.com/Hyant4/Knack-II-pc-port/pull/58)). As relíquias que caem do Knack se moviam em um ritmo bem menor que o da tela e pareciam travadas, mesmo com o jogo a 60 FPS ou mais. Em 1440p e 4K, agora elas acompanham mais de 90% do FPS da tela. Com a placa de vídeo no limite, isso custa cerca de 2 FPS.

**Para atualizar no Windows:** a partir da 0.19.0, atualize pelo próprio launcher. Nas versões anteriores, baixe e extraia o ZIP inteiro em uma pasta nova. Saves e configurações são mantidos. Quem vem da 0.22.0 ou anterior terá o cache de shaders refeito uma vez, então podem ocorrer pequenas travadas no começo.

**O que foi testado:** em um PC com Windows e RX 6650 XT, com a edição americana. Medimos a física em uma única fase, em 1440p e 4K. Em 1080p sem limite de FPS, os objetos ainda podem ficar abaixo do ritmo da tela. Ainda não testamos o FSR 4.1 nas RX 7000 e 9000, placas NVIDIA, sessões longas nem o jogo no Linux. Se algo falhar, abra uma issue e anexe o log.

**Linux:** o AppImage exige glibc 2.43 ou mais recente (como no Ubuntu 26.04) e Vulkan 1.3, e a atualização é manual. O FSR 4 não está disponível no pacote; use o FSR 3.1.

Nenhum jogo, firmware, save ou arquivo do FSR 4.1 da AMD acompanha os pacotes.

## English

**New**

- The FSR 4 option now uses AMD's official FSR 4.1 on Windows ([#57](https://github.com/Hyant4/Knack-II-pc-port/pull/57)). Just choose FSR 4: the launcher downloads the files from AMD's GitHub (35 MB), checks that they are the originals and keeps them. This happens only once. Without internet, the game uses the previous FSR 4.
- AMD offers FSR 4.1 for RX 6000, 7000 and 9000 cards with a recent driver. It improves the image but can lower the frame rate a lot. If you want performance, use FSR 3.1 or leave it off.

**Fixed**

- The physics of loose objects is now smooth ([#58](https://github.com/Hyant4/Knack-II-pc-port/pull/58)). The relics that fall off Knack moved at a much lower rate than the screen and looked choppy, even with the game at 60 FPS or more. At 1440p and 4K they now keep up with more than 90% of the screen's frame rate. When the graphics card is at its limit, this costs about 2 FPS.

**To update on Windows:** from 0.19.0 or later, update in the launcher itself. From earlier versions, download and extract the whole ZIP into a new folder. Saves and settings are kept. Coming from 0.22.0 or earlier, the shader cache is rebuilt once, so there may be small stutters at first.

**What was tested:** on one Windows PC with an RX 6650 XT, with the American edition. The physics was measured in a single level, at 1440p and 4K. At 1080p with no frame rate limit, loose objects may still move below the screen's rate. We have not yet tested FSR 4.1 on RX 7000 and 9000 cards, NVIDIA cards, long sessions or the game on Linux. If something fails, open an issue and attach the log.

**Linux:** the AppImage needs glibc 2.43 or later (as in Ubuntu 26.04) and Vulkan 1.3, and is updated manually. FSR 4 is not available in the package; use FSR 3.1.

No game, firmware, save data or AMD FSR 4.1 file is included.

# Knack II PC 0.23.0

## Português

**Novo**

- Todas as opções agora valem para qualquer versão do jogo, mesmo que ela não esteja na lista de versões testadas ([#53](https://github.com/Hyant4/Knack-II-pc-port/issues/53)): 1440p e 4K, ultrawide, suavização desligada e limite de FPS. Se o seu dump não foi validado, o launcher mostra um aviso: ele não foi testado pelo desenvolvedor, podem ocorrer problemas e o uso é por sua conta e risco.
- `Play Knack II.exe` abre só o jogo ([#54](https://github.com/Hyant4/Knack-II-pc-port/issues/54)). O launcher fica oculto e fecha junto com o jogo. A janela só aparece quando você precisa resolver algo, como na primeira configuração ou em caso de erro.
- As vozes ficam 50% mais altas em todas as edições. Antes, isso só valia para a edição americana. Quem joga na europeia ou na chinesa vai notar a diferença; música e efeitos não mudam.

**Corrigido**

- O que você muda no menu do jogo (Insert), como a resolução interna, agora continua valendo na próxima vez que abrir ([#53](https://github.com/Hyant4/Knack-II-pc-port/issues/53)).
- A edição chinesa (CUSA08096) agora também aceita 1440p, 4K, ultrawide e suavização desligada.

Se a sua versão tiver um código diferente do esperado, o jogo abre em 1080p e mostra um aviso por alguns segundos.

**Para atualizar no Windows:** a partir da 0.19.0, atualize pelo próprio launcher. Nas versões anteriores, baixe e extraia o ZIP inteiro em uma pasta nova. Saves, configurações e o cache de shaders são mantidos.

**O que foi testado:** em um PC com Windows e RX 6650 XT, com a edição americana, inclusive simulando uma versão desconhecida. O jogo abriu em 1440p, 4K e 21:9, só nas telas iniciais. Ainda não testamos fases inteiras nesse modo, as edições europeia e chinesa rodando, placas NVIDIA nem o jogo no Linux. Se algo falhar, abra uma issue e anexe o log.

**Linux:** o AppImage exige glibc 2.43 ou mais recente (como no Ubuntu 26.04) e Vulkan 1.3, e a atualização é manual. O pacote não inclui os modelos do FSR 4; use o FSR 3.1.

Nenhum jogo, firmware ou save acompanha os pacotes.

## English

**New**

- Every option now works with any version of the game, even one that is not on the tested list ([#53](https://github.com/Hyant4/Knack-II-pc-port/issues/53)): 1440p and 4K, ultrawide, anti-aliasing off and the frame rate limit. If your dump has not been validated, the launcher shows a warning: the developer has not tested it, problems may occur and you use it at your own risk.
- `Play Knack II.exe` opens only the game ([#54](https://github.com/Hyant4/Knack-II-pc-port/issues/54)). The launcher stays hidden and closes with the game. Its window only appears when something needs you, such as the first setup or an error.
- Voices are 50% louder in every edition. Before, this only applied to the American edition. European and Chinese players will notice the difference; music and effects do not change.

**Fixed**

- What you change in the in-game menu (Insert), such as the internal resolution, is now kept the next time you open the game ([#53](https://github.com/Hyant4/Knack-II-pc-port/issues/53)).
- The Chinese edition (CUSA08096) now also accepts 1440p, 4K, ultrawide and anti-aliasing off.

If the code in your version is different from what the port expects, the game opens at 1080p and shows a notice for a few seconds.

**To update on Windows:** from 0.19.0 or later, update in the launcher itself. From earlier versions, download and extract the whole ZIP into a new folder. Saves, settings and the shader cache are kept.

**What was tested:** on one Windows PC with an RX 6650 XT, with the American edition, including a simulated unknown version. The game opened at 1440p, 4K and 21:9, on the opening screens only. We have not yet tested full levels in this mode, the European and Chinese editions running, NVIDIA cards or the game on Linux. If something fails, open an issue and attach the log.

**Linux:** the AppImage needs glibc 2.43 or later (as in Ubuntu 26.04) and Vulkan 1.3, and is updated manually. The package does not include the FSR 4 models; use FSR 3.1.

No game, firmware or save data is included.

# Knack II PC 0.22.0

## Português

**Novo**

- Limite de FPS: agora dá para escolher 30, 60, 120 ou "Sem limite", em Configurações > Vídeo. O padrão continua 60. Com VSync ligado, o jogo para na taxa do monitor. Acima de 60, a velocidade do jogo foi medida em uma fase; vídeos, puzzles e cooperativo ainda têm pouco ou nenhum teste.
- Discord Rich Presence: enquanto o jogo roda, o seu perfil mostra "Jogando Knack 2" e o tempo de sessão ([#49](https://github.com/Hyant4/Knack-II-pc-port/pull/49)). Vem ligado. Para desligar, use Configurações > Geral. Abra o Discord antes de clicar em Jogar.

**Para atualizar no Windows:** a partir da 0.19.0, atualize pelo próprio launcher. Nas versões anteriores, baixe e extraia o ZIP inteiro em uma pasta nova. Saves, configurações e o cache de shaders são mantidos.

**O que foi testado:** em um PC com Windows e RX 6650 XT, a presença no Discord apareceu, o jogo passou de 60 quadros por segundo e as cutscenes ficaram normais. Nada disso foi testado em NVIDIA ou no Linux. Se algo falhar acima de 60, volte o limite para 60 e abra uma issue com o log.

**Linux:** o AppImage exige glibc 2.43 ou mais recente (como no Ubuntu 26.04) e Vulkan 1.3, e a atualização é manual. O pacote não inclui os modelos do FSR 4; use o FSR 3.1.

Nenhum jogo, firmware ou save acompanha os pacotes.

## English

**New**

- Frame rate limit: you can now choose 30, 60, 120 or "Unlimited", in Settings > Video. The default is still 60. With VSync on, the game stops at the monitor refresh rate. Above 60, game speed was measured in one level; videos, puzzles and co-op have had little or no testing.
- Discord Rich Presence: while the game runs, your profile shows "Playing Knack 2" and the session time ([#49](https://github.com/Hyant4/Knack-II-pc-port/pull/49)). It is on by default. To turn it off, use Settings > General. Open Discord before clicking Play.

**To update on Windows:** from 0.19.0 or later, update in the launcher itself. From earlier versions, download and extract the whole ZIP into a new folder. Saves, settings and the shader cache are kept.

**What was tested:** on one Windows PC with an RX 6650 XT, Discord presence showed up, the game ran above 60 frames per second and cutscenes looked normal. None of this was tested on NVIDIA or on Linux. If something fails above 60, set the limit back to 60 and open an issue with the log.

**Linux:** the AppImage needs glibc 2.43 or later (as in Ubuntu 26.04) and Vulkan 1.3, and is updated manually. The package does not include the FSR 4 models; use FSR 3.1.

No game, firmware or save data is included.

# Knack II PC 0.21.0

## Português

**Mais desempenho**

- O jogo ficou mais leve com "Precisão da GPU" em Preciso, que é o padrão. Ele não para mais tantas vezes por quadro esperando a placa de vídeo ([#48](https://github.com/Hyant4/Knack-II-pc-port/pull/48)).
- Medido em uma RX 6650 XT, na mesma cena do capítulo 10-2, sem o limite de 60 quadros por segundo:

| Resolução interna | 0.20.0 | 0.21.0 |
|---|---|---|
| 1080p | 84 | 120 ou mais |
| 1440p | 75 | 106 |
| 4K | 43 | 50 |

O jogo continua limitado a 60. O ganho aparece onde a sua placa não chegava a 60.

**Recomendado:** deixe "Leitura antecipada da GPU" desligada, que é o padrão. Com esta versão, ela deixa o jogo mais lento.

**Para atualizar no Windows:** a partir da 0.19.0, atualize pelo próprio launcher. Nas versões anteriores, baixe e extraia o ZIP inteiro em uma pasta nova. Saves, configurações e o cache de shaders são mantidos.

**O que foi testado:** cerca de 50 minutos de jogo em um PC com Windows e RX 6650 XT, passando de fase, sem problema de imagem ou som. Ainda não testamos esta mudança em placas NVIDIA, no modo cooperativo nem com o jogo rodando no Linux. As travadas na primeira visita a cada área não mudaram. Se algo falhar, abra uma issue e anexe o log.

**Linux:** o AppImage exige glibc 2.43 ou mais recente (como no Ubuntu 26.04) e Vulkan 1.3, e a atualização é manual. O pacote não inclui os modelos do FSR 4; use o FSR 3.1.

Nenhum jogo, firmware ou save acompanha os pacotes.

## English

**Better performance**

- The game is lighter with "GPU accuracy" set to Precise, which is the default. It no longer stops as many times per frame to wait for the graphics card ([#48](https://github.com/Hyant4/Knack-II-pc-port/pull/48)).
- Measured on an RX 6650 XT, in the same chapter 10-2 scene, without the 60 frames per second limit:

| Internal resolution | 0.20.0 | 0.21.0 |
|---|---|---|
| 1080p | 84 | 120 or more |
| 1440p | 75 | 106 |
| 4K | 43 | 50 |

The game is still limited to 60. The gain shows where your card could not reach 60.

**Recommended:** keep "Early GPU readback" turned off, which is the default. In this version it makes the game slower.

**To update on Windows:** from 0.19.0 or later, update in the launcher itself. From earlier versions, download and extract the whole ZIP into a new folder. Saves, settings and the shader cache are kept.

**What was tested:** about 50 minutes of play on one Windows PC with an RX 6650 XT, completing a level, with no image or sound problems. We have not tested this change on NVIDIA cards, in co-op or with the game running on Linux. The freezes on the first visit to each area have not changed. If something fails, open an issue and attach the log.

**Linux:** the AppImage needs glibc 2.43 or later (as in Ubuntu 26.04) and Vulkan 1.3, and is updated manually. The package does not include the FSR 4 models; use FSR 3.1.

No game, firmware or save data is included.

# Knack II PC 0.20.0

## Português

**Novo**

- O launcher tem visual novo, no estilo dos menus de console: a arte do jogo ocupa a tela, os ícones ficam no topo e as configurações foram reunidas em um só lugar. As opções de antes continuam lá, nos quatro idiomas.
- Dá para navegar com mouse, teclado ou controle, e o menu tem sons. Para desligar os sons, use Configurações > Geral.
- A aba Vídeo ganhou "Compilar shaders em segundo plano", desligada por padrão. Ela reduz as travadas na primeira visita a cada área, mas objetos podem sumir por um instante ([#32](https://github.com/Hyant4/Knack-II-pc-port/issues/32), [#35](https://github.com/Hyant4/Knack-II-pc-port/issues/35)).

**Corrigido**

- No Windows, a janela de terminal não aparece mais junto com o launcher.
- "Encerrar sessão" fecha o jogo na hora, sem esperar 5 segundos. Ele não salva o progresso: salve no jogo antes.
- Ao trocar o idioma do launcher, alguns ajustes mostravam o valor errado. O valor salvo não era afetado.

**Para atualizar no Windows:** quem está na 0.19.0 pode atualizar pelo próprio launcher. Nas versões anteriores, baixe e extraia o ZIP inteiro em uma pasta nova. Saves e configurações são mantidos.

**O que foi testado:** o launcher novo e o "Encerrar sessão" com o jogo aberto, em um PC com Windows. As travadas foram medidas em uma RX 6650 XT, no mesmo trecho: de 3,4 s para 0,2 a 0,3 s. A navegação ainda não foi testada com um controle físico, nem a opção de shaders em placas NVIDIA. Se algo falhar, abra uma issue e anexe o log.

No Windows, o jogo em si é o mesmo da 0.19.0.

**Linux:** o AppImage exige glibc 2.43 ou mais recente (como no Ubuntu 26.04) e Vulkan 1.3, e a atualização é manual. O pacote não inclui os modelos do FSR 4; use o FSR 3.1. Não testamos o jogo rodando no Linux.

Nenhum jogo, firmware ou save acompanha os pacotes.

## English

**New**

- The launcher has a new look, in the style of console menus: the game art fills the screen, the icons sit at the top and the settings are now in one place. All the previous options are still there, in all four languages.
- You can navigate with a mouse, keyboard or controller, and the menu has sounds. To turn the sounds off, use Settings > General.
- The Video tab has a new option to compile shaders in the background, off by default. It reduces the freezes on the first visit to each area, but objects may briefly disappear ([#32](https://github.com/Hyant4/Knack-II-pc-port/issues/32), [#35](https://github.com/Hyant4/Knack-II-pc-port/issues/35)).

**Fixed**

- On Windows, a terminal window no longer appears with the launcher.
- "End session" closes the game right away instead of waiting 5 seconds. It does not save your progress: save in the game first.
- When changing the launcher language, some settings showed the wrong value. The saved value was not affected.

**To update on Windows:** from 0.19.0, you can update in the launcher itself. From earlier versions, download and extract the whole ZIP into a new folder. Saves and settings are kept.

**What was tested:** the new launcher and "End session" with the game open, on one Windows PC. The freezes were measured on an RX 6650 XT, in the same section: from 3.4 s to 0.2 to 0.3 s. Navigation has not been tested with a physical controller yet, nor the shader option on NVIDIA cards. If something fails, open an issue and attach the log.

On Windows, the game itself is the same as in 0.19.0.

**Linux:** the AppImage needs glibc 2.43 or later (as in Ubuntu 26.04) and Vulkan 1.3, and is updated manually. The package does not include the FSR 4 models; use FSR 3.1. We have not tested the game running on Linux.

No game, firmware or save data is included.

# Knack II PC 0.19.0

## Português

**Novo**

- No Windows, o launcher se atualiza sozinho: ele avisa quando há versão nova e, com um clique, baixa, confere, instala e reabre ([#30](https://github.com/Hyant4/Knack-II-pc-port/issues/30)). Saves, configurações e a pasta do jogo não mudam. Dá para desligar o aviso em Configurações > Geral.

**Corrigido**

- O FSR 4 virava FSR 3.1 ao entrar no jogo em 1440p ou 4K, porque faltavam os modelos dessas resoluções no pacote ([#23](https://github.com/Hyant4/Knack-II-pc-port/issues/23)).

**Este é o último download manual no Windows.** As versões anteriores não têm o atualizador: baixe e extraia o ZIP inteiro em uma pasta nova. O launcher continua usando os dados da instalação anterior.

**O que foi testado:** a atualização pelo launcher, em um PC com Windows, e o FSR 4 em 1440p e 4K em uma RX 6650 XT, em um trecho curto do jogo.

No Windows, o jogo em si é o mesmo da 0.18.9.

**Linux:** o AppImage volta nesta versão e traz também as correções da 0.18.9. Ele exige glibc 2.43 ou mais recente (como no Ubuntu 26.04) e Vulkan 1.3, e a atualização continua manual. O pacote não inclui os modelos do FSR 4; use o FSR 3.1. Conferimos a abertura do launcher, mas não o jogo rodando no Linux.

Nenhum jogo, firmware ou save acompanha os pacotes.

## English

**New**

- On Windows, the launcher updates itself: it tells you when a new version is out and, with one click, downloads, checks, installs and reopens ([#30](https://github.com/Hyant4/Knack-II-pc-port/issues/30)). Saves, settings and the game folder do not change. You can turn the check off in Settings > General.

**Fixed**

- FSR 4 switched to FSR 3.1 when entering the game at 1440p or 4K, because the package was missing the models for those resolutions ([#23](https://github.com/Hyant4/Knack-II-pc-port/issues/23)).

**This is the last manual download on Windows.** Earlier versions do not have the updater: download and extract the whole ZIP into a new folder. The launcher keeps using the data from your previous installation.

**What was tested:** updating through the launcher on one Windows PC, and FSR 4 at 1440p and 4K on an RX 6650 XT, in a short section of the game.

On Windows, the game itself is the same as in 0.18.9.

**Linux:** the AppImage is back in this version and also has the 0.18.9 fixes. It needs glibc 2.43 or later (as in Ubuntu 26.04) and Vulkan 1.3, and is still updated manually. The package does not include the FSR 4 models; use FSR 3.1. We checked that the launcher opens, but not the game running on Linux.

No game, firmware or save data is included.

# Knack II PC 0.18.9

## Português

**Corrigido**

- Vídeos do menu e das cutscenes que piscavam, aceleravam, ficavam em câmera lenta ou fora de ritmo ([#24](https://github.com/Hyant4/Knack-II-pc-port/issues/24)).
- Uma causa de fechamento nos créditos finais ([#36](https://github.com/Hyant4/Knack-II-pc-port/issues/36), [#38](https://github.com/Hyant4/Knack-II-pc-port/issues/38)).
- Três efeitos sonoros estéreo que ficavam mudos, usados nos capítulos 1, 3 a 6, 10, 11 e 13 ([#27](https://github.com/Hyant4/Knack-II-pc-port/issues/27)).

**Novo**

- No Windows, a aba Vídeo permite escolher a placa de vídeo quando há mais de uma ([#25](https://github.com/Hyant4/Knack-II-pc-port/issues/25)).
- O README explica o início direto com `--play` ([#29](https://github.com/Hyant4/Knack-II-pc-port/issues/29)) e o uso de teclado e mouse ([#31](https://github.com/Hyant4/Knack-II-pc-port/issues/31)).

**O que foi testado:** o menu e a cutscene de abertura do capítulo 1 foram conferidos no jogo, no Windows. Os créditos finais, os três efeitos e a escolha entre duas placas passaram só em testes fora do jogo. Se algo falhar, conte na issue correspondente e anexe o log.

Baixe e extraia o ZIP inteiro em uma pasta nova. O launcher continua usando os dados da instalação anterior. Esta versão inclui Windows e fontes; o AppImage mais recente para Linux é o da [0.18.7](https://github.com/Hyant4/Knack-II-pc-port/releases/tag/knack2-Version-0.18.7) e não traz estas correções. Nenhum jogo, firmware ou save acompanha os pacotes.

## English

**Fixed**

- Menu and cutscene videos that flickered, sped up, ran in slow motion or had uneven pacing ([#24](https://github.com/Hyant4/Knack-II-pc-port/issues/24)).
- One cause of the crash during the ending credits ([#36](https://github.com/Hyant4/Knack-II-pc-port/issues/36), [#38](https://github.com/Hyant4/Knack-II-pc-port/issues/38)).
- Three stereo sound effects that were silent, used in chapters 1, 3 to 6, 10, 11 and 13 ([#27](https://github.com/Hyant4/Knack-II-pc-port/issues/27)).

**New**

- On Windows, the Video tab lets you choose the graphics card when there is more than one ([#25](https://github.com/Hyant4/Knack-II-pc-port/issues/25)).
- The README covers starting the game directly with `--play` ([#29](https://github.com/Hyant4/Knack-II-pc-port/issues/29)) and keyboard and mouse controls ([#31](https://github.com/Hyant4/Knack-II-pc-port/issues/31)).

**What was tested:** the menu and the chapter 1 opening cutscene were checked in the game on Windows. The ending credits, the three effects and choosing between two cards were only tested outside the game. If something fails, please report it on the matching issue and attach the log.

Download and extract the whole ZIP into a new folder. The launcher keeps using the data from your previous installation. This version includes Windows and sources; the latest Linux AppImage is still [0.18.7](https://github.com/Hyant4/Knack-II-pc-port/releases/tag/knack2-Version-0.18.7) and does not have these fixes. No game, firmware or save data is included.

## Windows 0.18.8.1

Corrige a falha `verification_status` que interrompia o supervisor antes de abrir o jogo. O ZIP da 0.18.8 incluía uma cópia antiga de `run.py`. Este pacote inclui o script correspondente ao supervisor e ao launcher.

Baixe e extraia o ZIP inteiro em uma pasta nova. O launcher continua usando os dados de usuário da instalação anterior.

A abertura do launcher e a preparação dos dois executáveis foram verificadas no Windows com um dump americano. A edição chinesa CUSA08096 01.01 ainda aguarda reteste de boot, legendas e voz na [issue #32](https://github.com/Hyant4/Knack-II-pc-port/issues/32).

## 0.18.8 — Edição chinesa e validação regional

- Perfil experimental CUSA08096 01.01 e launcher em chinês simplificado.
- Dumps reconhecidos com versão ou hashes novos podem iniciar com aviso, sem patches específicos de versão.
- Foram executados testes automatizados e verificação do pacote Windows. Boot, legendas e voz ainda precisam de teste com o dump chinês real.
- Esta prévia inclui Windows e fontes. O AppImage 0.18.7 segue disponível na release anterior.

# Knack II PC 0.18.7

## Português

- Restaura banner, imagens do launcher e fotos do guia de controles no pacote.
- Impede empacotamento sem os recursos obrigatórios da interface.
- Corrige acentos nas notas e inclui AppImage Linux x86-64 atualizado.
- Mantém admissão de áudio comprimido até 32 MiB por segmento/voz e teto global de 128 MiB, introduzidos na 0.18.6.

Windows x64, Linux AppImage e fontes estão anexados com SHA-256. Linux continua experimental e requer glibc 2.43+ e driver Vulkan 1.3+. Testes de pacote não certificam gameplay, áudio audível ou compatibilidade universal. A cutscene longa e o retorno visual de quadros continuam sujeitos à validação correspondente.

Nenhum jogo, firmware ou save acompanha os pacotes. Extraia Windows em pasta nova e preserve seus dados de usuário. A 0.18.6 permanece no histórico; esta versão corrige seu empacotamento.

## English

- Restores the launcher hero, gameplay artwork and controller-guide photos in the package.
- Rejects packaging when required UI resources are missing.
- Corrects accented release text and includes an updated Linux x86-64 AppImage.
- Keeps the 32 MiB compressed-segment/per-voice limit and 128 MiB global budget from 0.18.6.

Windows x64, Linux AppImage and sources are attached with SHA-256. Linux remains experimental and requires glibc 2.43+ and a Vulkan 1.3+ driver. Package tests do not certify gameplay, audible audio or universal compatibility. The long cutscene and visual frame rollback still require their respective validation.

No game, firmware or save data is included. Extract Windows into a fresh directory and preserve your user data. Version 0.18.6 stays in history; this version repairs its packaging.
