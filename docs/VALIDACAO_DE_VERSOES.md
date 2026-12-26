# Versões de referência e versões não verificadas

Hashes conhecidos identificam os executáveis de referência já avaliados. Um
hash diferente, isoladamente, não comprova corrupção ou incompatibilidade.

Para os títulos e versões com perfil existente, o launcher permite executáveis
desconhecidos quando o parser do carregador confirma uma estrutura ELF/SELF
suportada, os segmentos necessários estão disponíveis e a entrada está em um
segmento executável. Metadados, arquivos obrigatórios e módulos continuam sendo
verificados. Arquivos incompletos, estruturas não suportadas e títulos ou versões
sem perfil continuam bloqueados.

## Aviso ao usuário

Quando algum executável não corresponde a uma referência conhecida, a tela
inicial e o resultado da validação mostram:

> Este dump não foi validado nem testado pelo desenvolvedor. Use por sua conta
> e risco: podem ocorrer problemas, sem garantia de suporte.

O botão muda para **Jogar mesmo assim**. Depois que o mesmo dump já passou por
essa verificação uma vez, `Play Knack II.exe` e `--play` iniciam direto. O aviso é
traduzido em PT/EN/RU/ZH.

## Layout e diagnóstico

Hashes conhecidos de `game.elf` continuam selecionando o layout correspondente.
Se o hash for desconhecido, nenhuma opção gráfica é bloqueada pelo launcher. O
runtime procura no executável, em qualquer endereço, o código de resolução, de
proporção da câmera e de suavização, e aplica 1440p/4K, ultrawide e suavização
desligada onde o encontrar. Se não encontrar o de resolução, o jogo inicia em 1080p
e avisa na tela por alguns segundos; sem os outros dois, só aquela opção não tem
efeito.

O supervisor usa a mesma validação do launcher. `session.json` registra:

- `verification_status`: `reference` ou `unverified`.
- `unverified_executables`: nomes dos executáveis desconhecidos.
- `executable_hashes`: hashes efetivamente encontrados.
- `executable_layout_verified`: se o layout foi identificado por hash conhecido.

O log também mostra aviso de versão não verificada. Reconhecer um hash de
referência não equivale a certificar campanha completa ou qualidade em todo hardware.

## Escopo da mudança

Política solicitada para permitir teste de variantes legítimas como a da issue
#26. Não muda ABI, preparação/linking, runtime nativo, GPU, áudio, perfis JSON ou
caminhos de saves. O caso do relator ainda exige teste prático com o candidato.
