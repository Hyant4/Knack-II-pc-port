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
