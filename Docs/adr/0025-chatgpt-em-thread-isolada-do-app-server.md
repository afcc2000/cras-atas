# ADR-0025: ChatGPT sem ferramentas, em thread isolada do `codex app-server`, com pasta e login próprios do app

- **Status:** Proposto (vale com o merge por `@afcc2000`; o login novo depende da resposta dele ao ponto 40 da spec)
- **Data:** 2027-01-02
- **Contexto:** correção do risco aceito na [ADR-0024](0024-chatgpt-mantido-com-ferramentas-e-aborto.md) · [D15 de `ata-ia-assinatura`](../../intent/ata-ia-assinatura/spec.md#d15-chatgpt-sem-ferramentas-emenda-g2-2027-01-02) · Issues [#105](https://github.com/afcc2000/cras-atas/issues/105), [#263](https://github.com/afcc2000/cras-atas/issues/263) e [#273](https://github.com/afcc2000/cras-atas/issues/273) · **Quando integrada**, revê a D2, a D3, a D4 e a D12 no ChatGPT e substitui a ADR-0024

## Contexto

Com `codex exec`, todo modelo do Codex `0.180.0` recebe ferramentas, o `AGENTS.md` global do usuário e um caminho do PC. O que segura é o app abortar no primeiro evento de ferramenta, e o dono aceitou esse risco só na sandbox (ADR-0024). Em 02/01/2027 `@afcc2000` respondeu "Pode" à proposta de mudar a conversa com o ChatGPT para ele não receber ferramentas e, depois, abrir a escolha de modelo.

Uma sonda offline (servidor falso, login fictício) mediu duas saídas ([comentário no PR #265](https://github.com/afcc2000/cras-atas/pull/265#issuecomment-8257730325)) e repetiu a primeira, em 02/01, com os argumentos planejados.

## Decisão

1. A ata do ChatGPT sai por **`codex app-server`**, numa thread efêmera isolada (`isolatedDynamicTools: true`, sem ferramentas dinâmicas nem ambientes), um processo por chamada.
2. O app usa **`CODEX_HOME` próprio** em `%LOCALAPPDATA%\cras-atas\chatgpt-codex-home`, em toda chamada ao `codex`, com **login próprio** pelo fluxo de código de aparelho que já existe (D12). Nunca usa nem lê `~/.codex`. O `auth.json` é escrito e lido só pelo Codex.
3. **Falha fechada:** versão diferente de `0.180.0`, pasta com `config.toml` ou `.env`, configuração do Codex para o PC inteiro (`%ProgramData%\OpenAI\Codex`), ou `thread/start` que não confirme o isolamento, sem ferramentas nem arquivos de instrução → o ChatGPT não gera e mostra o motivo. Não há volta para o `codex exec`.
4. **Segunda barreira:** a vigia passa a aceitar só uma lista fechada de eventos e encerra o processo em qualquer outro, inclusive qualquer pedido do servidor ao app.
5. A lista **Modelo** do ChatGPT só abre depois dos itens 1 a 4 integrados.

Detalhes, textos e critérios na D15.

## Alternativas descartadas

| Alternativa | Por que não |
| --- | --- |
| `codex exec` com catálogo de modelos sem ferramentas (`model_catalog_json`) | Depende de campos internos do catálogo e de uma chave fora da documentação; nada confirma o isolamento antes do envio; cada lista nova de modelos refaz o catálogo. Também pede pasta e login próprios |
| Thread isolada usando `~/.codex` (sem login novo) | O `config.toml` do usuário continua mandando: na sonda, um endereço trocado ali mudou o destino do pedido, mesmo com o provedor fixado |
| Manter o aceite da ADR-0024 | O pedido continua com ferramentas; o dono pediu a correção |
| Falar com o servidor da OpenAI direto do app | Exigiria ler o token; o app só usa o login do programa oficial |

## Consequências

- O dono entra no ChatGPT uma vez por este app (PC ou celular) e aceita o aviso novo. O login do Codex do terminal não muda.
- O pedido sai sem ferramentas, sem `AGENTS.md`, sem caminho local e sem nome de usuário do Windows (medido com servidor falso).
- O app passa a depender de uma **API experimental** e de uma versão exata: o Codex que se atualizar sozinho deixa o ChatGPT parado, com motivo na tela, até nova prova e nova fatia.
- A pasta própria guarda credencial. Desconectar é desligar e apagar a pasta, ou encerrar as sessões na conta ChatGPT.
- O ChatGPT continua `experimental` (D10); esta ADR não o torna `ready` nem autoriza `main`.

## Como voltar

Reverter os PRs da correção na ordem inversa e, se quiser, apagar a pasta própria com `Remove-Item -Recurse -Force "$env:LOCALAPPDATA\cras-atas\chatgpt-codex-home"`. O app volta ao `codex exec` com o risco da ADR-0024.

## Não verificado

O comportamento do servidor real com o login da assinatura. Só o teste do dono com reunião fictícia ([#273](https://github.com/afcc2000/cras-atas/issues/273), item B2) responde.
