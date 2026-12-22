# ADR-0009: Integração de `sandbox/acesso-mobile` (#51) na Onda 3 com Resolução por Área

- **Status:** Proposto (Gate G2 — `confianca-e-ergonomia-ui`)
- **Data:** 2026-12-22
- **Contexto:** `intent/confianca-e-ergonomia-ui/intent.md` · `intent/confianca-e-ergonomia-ui/spec.md` · Issues [#83](https://github.com/afcc2000/cras-atas/issues/83) e [#51](https://github.com/afcc2000/cras-atas/issues/51) · Complementa [ADR-0007](0007-acesso-mobile-cors-api-base-e-pareamento-rapido.md) e substitui em parte [ADR-0008](0008-arquitetura-ui-mobile-entregavel-primeiro.md) (os dois chegam com a integração)

## Contexto

As frentes `sandbox/hierarquia-ata-ui` (Onda 2, `#38/#42/#44/#45/#47/#29`) e `sandbox/acesso-mobile` (`#51`, que também cobre `#39/#40/#41/#43` e refez a tela da reunião no PR #74) ramificaram do mesmo ponto (`a3c1fb61`) e implementaram **a mesma tela da reunião de dois jeitos**:

- **Onda 2:** `renderMeetingMain` único, `#entrega` criado dinamicamente, três acordeões de apoio (`apoio-participantes`, `apoio-transcricao`, `opcoes-avancadas-reuniao`), `safeDefaultReprocessProvider`, rótulos "Modo", "Imprimir / PDF", "Baixar (~340 MB) e reprocessar", contrato de teste "`id="entrega"` não existe no shell estático".
- **#51:** `#meeting-main`, `#entrega` estático no `index.html`, `#meeting-support` + `renderMeetingSupport`, `deliveryHead`/`originLabel`, `safeReprocessProvider`/`isAsrProviderReady`, `openPanels`.

O merge de teste de `9f21978` sobre `6c1573ac` conflita em 6 arquivos (`Docs/STATE.md`, `intent/BACKLOG.md`, `frontend/index.html`, `frontend/js/app.js`, `frontend/js/views.js`, `tests/integration/test_fullstack_e2e.py`) e, mais grave, **auto-mescla sem conflito** trechos que quebram em runtime (`#meeting-main`/`#entrega`/`#meeting-support` estáticos no `index.html`, `dom.delivery`/`dom.meetingMain` sem elemento, `renderDelivery` usando `meeting` indefinido). O backend não conflita.

O Maestro decidiu que a `#51` é a dona de `#39/#40/#41/#43` e entra primeiro na sandbox da Onda 3.

## Decisão

1. **Merge com histórico preservado:** `git merge --no-ff origin/sandbox/acesso-mobile` numa branch dedicada (`integ/acesso-mobile-na-onda-3`) aberta como PR para `sandbox/confianca-e-ergonomia-ui`, mergeado com *merge commit* (sem *squash* nem *rebase*). Commits futuros da `#51` (ex.: PR #78, só docs) entram por novo `--no-ff` da `sandbox/acesso-mobile` atualizada, nunca por *cherry-pick*.
2. **Resolução por área, não por bloco de conflito:**
   - **Onda 2 prevalece:** tela da reunião (estrutura, `#entrega` dinâmico, acordeões), barra de ações da ata, editor com barra fixa, modos de transcrição e reprocesso seguro, impressão (`print.css` e `beforeprint`).
   - **#51 prevalece:** conexão/offline (banner, "Tentar de novo", diálogo "Conexão com o PC", `API_BASE`, CORS), QR e pareamento (`#pair=`), medidor de nível e aviso de silêncio, seletor de arquivo próprio, foco visível por superfície e trava de ações sem servidor (`applyConnectivityLock`, `data-requires-server`).
   - Comportamentos da `#51` que tocam a tela da reunião (trava offline, manter a ata carregada em erro de rede, esconder QR ao trocar de rota) são **portados para dentro** das funções da Onda 2; funções, IDs, CSS e asserções órfãs da `#51` saem com equivalência documentada.
3. **Service Worker:** `cras-atas-shell-v4` (as duas frentes usam `v3`).
4. **Promoção:** a Onda 3 só vai à `main` junto com a `#51` ou depois dela.

## Alternativas descartadas

- **Rebase/squash da `#51` sobre a Onda 3:** perde a rastreabilidade dos PRs #58, #59, #74 e dos `qa:pass` da `#51`; descartada.
- **Resolver bloco a bloco ("ours/theirs" por hunk):** deixa a tela com duas arquiteturas e quebra em runtime nos trechos auto-mesclados; descartada.
- **#51 prevalecer na tela da reunião:** a Onda 2 já tem `qa:pass` e está no pacote do G5 (PR #82); trocar a tela invalidaria esse QA. Descartada.
- **Reimplementar `#39/#40/#41/#43` na Onda 3 sem a `#51`:** duplica trabalho já aprovado e deixaria a `#51` com conflito maior depois; contraria a decisão do Maestro.

## Consequências

### Positivas
- Uma única tela da reunião, com `qa:pass` da Onda 2, ganhando conexão/QR/medidor/seletor da `#51` sem retrabalho.
- Histórico das duas frentes preservado; rollback da integração em um `git revert -m 1`.

### Negativas / Trade-offs
- Integração é trabalho semântico de risco alto (≈440 linhas em `views.js`), exige revisão sênior e QA das duas frentes.
- A Onda 3 passa a carregar `CORS`, `API_BASE`, cookie `SameSite=None` e pareamento por ticket (`risk:high`) e herda a dependência de promoção da `#51`.
- Parte da ADR-0008 (estrutura `#meeting-main`/`#meeting-support`) fica superada; a ADR-0008 é mantida como histórico com esta nota.
