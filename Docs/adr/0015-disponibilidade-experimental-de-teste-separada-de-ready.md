# ADR-0015: Disponibilidade experimental de teste separada de `ready`

- **Status:** Proposto (Gate G2 — emenda de `ata-ia-assinatura`)
- **Data:** 2026-12-29
- **Contexto:** `intent/ata-ia-assinatura/spec.md` (D10) · Issue [#105](https://github.com/afcc2000/cras-atas/issues/105) · **Complementa a ADR-0013**
- **Revisão:** a [ADR-0016](0016-controle-da-ia-pelo-celular-pareado.md) propõe rever a parte "ligar, verificar e testar continuam só no PC" do item 4.

## Contexto

A ADR-0013 e a D9 trocam a temperatura `0.0` por avaliação em 3 rodadas com metas de qualidade, e o plano mantém `claude` e `chatgpt` em `not_evaluated` (`409 ai_not_available`) até a etapa manual `M1` produzir relatório aprovado pela QA.

Em 24/12/2026 a rodada 1 foi concluída: isolamento 2/2 e 10/10 respostas válidas por provedor, com Claude Code 2.1.332, Codex 0.180.0, modelo padrão e a mesma instrução (`ata.md`, SHA-256 LF `2191d56979cccf3bb594a1c961bdb349d54c220fa63819dec412e0748bac02bf`), sem nota de qualidade. Em 25/12 `@afcc2000` decidiu não executar as rodadas 2 e 3 ([comentário](https://github.com/afcc2000/cras-atas/issues/105#issuecomment-8080600880)); em 29/12 autorizou liberar os dois provedores em caráter experimental na sandbox, para testar no PC e pelo celular pareado, sem declarar qualidade aprovada. O código atual só conhece `ready` e `not_evaluated`, então o provedor continua travado.

## Decisão

1. `availability` ganha um terceiro valor: `experimental`. É separado de `ready`, não significa qualidade aprovada e aparece sempre com o rótulo "Em teste — qualidade não avaliada". `ready` continua exigindo a D9 completa (3 rodadas × 10 casos, leitura cega pela QA, relatório aprovado, `CA-ATA-10`).
2. O estado `experimental` só é concedido pela flag do PC `CRAS_AI_EXPERIMENTAL=true` (padrão `false`, no `.env` ignorado pelo Git); a flag só promove `not_evaluated` para `experimental` e nunca produz `ready`.
3. O conjunto testado fica fixado no código, só com o que passou pelo isolamento: Claude Code exatamente `2.1.332`; Codex exatamente `0.180.0`; modelo padrão (sem override no `.env`); instrução `ata.md` com o SHA-256 LF `2191d569…`. Modelo sobrescrito ou instrução divergente mantém o provedor em `not_evaluated`. A versão é lida antes de cada envio; versão diferente (inclusive de patch, sufixo ou atualização depois de habilitar) ou ilegível impede o envio ao provedor afetado, mesmo com consentimento salvo, e a ata sai pelo motor local. O caminho normal (`not_evaluated` e `ready`) não muda.
4. O consentimento experimental tem versão própria, `2026-12-exp`, com os itens N1 a N8 mais o aviso de teste; o aviso normal `2026-12` não muda. Ligar, verificar e testar continuam só no PC; o celular pareado vê o estado e o rótulo, desliga e gera.
5. As atas geradas em estado experimental gravam `minutes.provider_experimental = 1` (coluna aditiva, fora da exportação) e mostram "em teste — qualidade não avaliada" mesmo que o provedor depois vire `ready`.
6. Nada muda em D2, D3, D4, D7, D8 e D9: conexão, barreiras de segurança, fila, fallback, proteção de edição e avaliação formal continuam iguais.

## Alternativas descartadas

1. **Trocar `PROVIDER_PROFILES` para `EXPERIMENTAL` ou `READY` na sandbox:** expõe o teste a quem clonar o repositório público e confunde o estado com aprovação de qualidade.
2. **Tratar a rodada 1 como `ready`:** declararia qualidade aprovada sem as rodadas 2 e 3, sem leitura cega e sem relatório da QA.
3. **Criar rota ou tela separada de teste:** mais superfície e mais textos para o mesmo risco, sem ganho.
4. **Reusar o aviso `2026-12`:** o aceite não distinguiria o teste nem mostraria que a qualidade não foi avaliada.
5. **Aceitar faixas de versão no teste (`2.1.x`, `0.180.x`):** admitiria versões que nunca passaram pelo isolamento.

## Consequências

- **Positivas:** o dono testa os dois provedores no PC e no celular sem declarar qualidade aprovada; o padrão de fábrica e o `ready` formal ficam intactos; reversão em um campo do `.env` e reinício ou `git revert` da fatia.
- **Negativas:** existe um terceiro estado a testar e rotular; o teste envia dado pessoal de terceiros à conta do dono sem qualidade medida e mantém o risco de política do item 1 de D2; qualquer atualização de um CLI para o teste daquele provedor até nova evidência.
- **Pendências:** a avaliação formal da D9 (`M1`) continua aberta para `ready`; antes de release público (G5) ou promoção à `main`, remover o caminho experimental ou registrar nova decisão.
