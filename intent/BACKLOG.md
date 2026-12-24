# Backlog Priorizado (WSJF) — Cras Atas

Fórmula: `WSJF = (valor + urgência + redução de risco) / esforço`.
Sem estimativa formal do Arquiteto (G2), utiliza-se esforço `3 (est.)`.

| slug | título | valor 1–5 | urgência 1–5 | redução de risco 1–5 | esforço 1–5 | WSJF | status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ata-confiavel | Onda 1 — Confiabilidade da ata extrativa e eliminação de bugs silenciosos (#28, #33, #30, #32) | 5 | 5 | 4 | 2 | 7.00 | release (G5) |
| hierarquia-ata-ui | Onda 2 — Hierarquia da ata no topo, padrões seguros e UI sem jargão ASR (#38, #45, #47, #42, #44, #29 parcial) | 5 | 4 | 4 | 2 | 6.50 | release (G5) |
| cohere-transcribe-asr | Motor ASR alternativo Cohere Transcribe 2 Nano (450M, Apache 2.0) selecionável em PT-BR | 4 | 3 | 3 | 3 | 3.33 | release (G5) |
| acesso-mobile | Prontidão para uso mobile — UI responsiva, conexões celular ↔ PC local e guia de acesso pelo celular | 5 | 4 | 4 | 4 | 3.25 | release (G5) · código/guia 100% mergeados (`M1`–`M6` + `M1b`, `M6`/PR #78 em `f7eac9ce`) e integrados à Onda 3 (PRs #87 e #95); pacote [PR #93](https://github.com/afcc2000/cras-atas/pull/93) aberto |
| mvp-cras-atas | Cras Atas — MVP de reuniões presenciais em PT-BR com diarização open-source e geração de atas | 5 | 4 | 4 | 4 | 3.25 | release (G5) |
| confianca-e-ergonomia-ui | Onda 3 — Confiança na captação e processamento, ergonomia e acessibilidade da UI (integração da #51 + #39, #31, #43, #34, #40, #41, #46 e pendência da Onda 2) | 4 | 4 | 4 | 4 | 3.00 | release (G5) · G4 100% concluído (PRs #84–#98) e G4 PASS em `2a0cd5aa`; pacote `v0.2.4` em `release/confianca-e-ergonomia-ui` → `sandbox/confianca-e-ergonomia-ui` |
| demo-e-acabamento-ui | Onda 4 — Demo de Ata e Acabamento da UI (exemplo de ata estático e rotulado #29, participantes `2`/`3`/`4+` #37, fontes locais com licença e título #36, Nits do player #99/#100, `error_message` sem jargão e 2 Nits da #51, confirmação antes de substituir a ata DC-17) | 3 | 3 | 3 | 3 | 3.00 | release (G5) · Onda 4 com G4 100% concluído (PRs #102, #104, #119, #122, #121, #128, #139, #137, #142, #141, #145 e #149; base `4d74647c`); pacote `v0.2.5-demo-e-acabamento-ui` em `release/demo-e-acabamento-ui` → `sandbox/demo-e-acabamento-ui`, aguardando `@afcc2000` |

> **Justificativa de ordenação (Onda 3 — `confianca-e-ergonomia-ui`):** Com a estimativa formal do Arquiteto no G2 (`esforço = 4`, `risk:high`), a onda fica em `WSJF = 3.00`, abaixo das entregas já em fila de promoção G5. A ordem de execução não segue só o WSJF: a integração de `sandbox/acesso-mobile` (#51, decisão do Maestro) é pré-requisito de todas as fatias, e a onda só vai à `main` depois da Onda 2 e junto com a #51 ou depois dela. **Estado real da Onda 3:** `G4` 100% concluído em `sandbox/confianca-e-ergonomia-ui` (`6deca3ce`, só docs após o PASS de `2a0cd5aa`) — fatias e docs mergeados nos PRs #84–#98; QA deu **PASS** em `2a0cd5aa` (`648 passed, 1 skipped`; `59 checks` estáticos; `ruff`/higiene/diff check limpos; banco `PASS novo`/`PASS anterior`). O pacote de release `v0.2.4-confianca-e-ergonomia-ui` está no [PR #103](https://github.com/afcc2000/cras-atas/pull/103), aberto e **já contido como ancestral na base da Onda 4** (`bddcead`); sob o Caminho C recomendado, é superseded pelo PR único `sandbox/demo-e-acabamento-ui` → `main`.
>
> **Justificativa de ordenação (Onda 4 — `demo-e-acabamento-ui`):** estimativa do G2/plan (`esforço = 3`, `risk:low`, zero dependência nova e zero migração) mantém `WSJF = 3.00`; é a próxima onda executada depois da Onda 3 e fecha o backlog de acabamento da interface/PWA. **Estado real:** G4 100% concluído em `sandbox/demo-e-acabamento-ui` (`4d74647c`): G1/G2/G3 nos PRs #102/#104/#119, `W0`–`W6` nos PRs #122/#121/#128/#139/#137/#141/#145, emenda do plano #142 e correção #149; CI verde no run 51503672397 (`681 passed, 3 deselected`, `ruff`, `59 checks` e higiene). Pacote `v0.2.5-demo-e-acabamento-ui` em `release/demo-e-acabamento-ui` → `sandbox/demo-e-acabamento-ui` (PR draft), aguardando aprovação de `@afcc2000` no **G5**. `main` (`e43f12bd`) é ancestral; promoção única recomendada com 0 conflitos e rollback único ensaiado.
>
> **Estado real da `acesso-mobile` (#51):** todas as fatias `M1`–`M6` + `M1b` foram mergeadas em `sandbox/acesso-mobile` (`f7eac9ce`), inclusive `M6`/PR #78 (guia `Docs/ACESSO-MOBILE.md`, `qa:pass`); o código e o guia foram integrados à Onda 3 por `O0` (PR #87 → `a87818b7`) e pela sincronia (PR #95 → `b4bae49b`). O pacote de release próprio, PR #93 (`release/acesso-mobile` @ `9135d367`), permanece aberto; no Caminho C ele é superseded e sua seção `0.2.3-acesso-mobile` já está preservada no `CHANGELOG.md` da Onda 3 (e de toda a pilha na Onda 4).

> **Justificativa de ordenação (Onda 2):** Com a estimativa formal do Arquiteto no G2 (`esforço = 2`, `risk:low`, alterações 100% restritas à PWA sem mudança de backend/API/SQLite), `hierarquia-ata-ui` passa a `WSJF = 6.50`, posicionando-se imediatamente após a Onda 1 (`ata-confiavel`, `WSJF = 7.00`) e acima das entregas anteriores. **Estado:** `G4` 100% concluído em `sandbox/hierarquia-ata-ui` (`17b253fe`); pacote `v0.2.2-hierarquia-ata-ui` no PR #82 (`3581989f`), aguardando G5; código e docs já contidos na Onda 3.

## Cobertura por item — Onda 3 (`confianca-e-ergonomia-ui` · Issue #83)

> **Escopo aprovado:** #39, #31, #43, #34, #40, #41, #46 + pendência do PR #80. **Fora da Onda 3:** #27 (Onda 5), #35 (decisão do André), #36/#37/#99/#100/#29-demo (Onda 4), #48 (spike). Por decisão do Maestro, a `#51` (`acesso-mobile`) é a dona original de #39, #40, #41 e #43; ela entrou primeiro na sandbox (`O0`), e a Onda 3 validou/regrediu esses itens e entregou o que faltava. Todos os itens abaixo estão **concluídos no G4 e aguardando G5**.

| item | título | valor 1–5 | urgência 1–5 | redução de risco 1–5 | esforço 1–5 | WSJF | status / PRs |
| --- | --- | --- | --- | --- | --- | --- | --- |
| #39 | Medidor de nível de áudio ao vivo e `"Descartar"` com peso visual menor | 5 | 5 | 5 | 1 | 15.00 | **concluído (G4 · F1, PR #92)** · medidor da #51 validado; texto de medidor indisponível e hierarquia revisados |
| #40 | Foco de teclado visível nos dois fundos e checkbox com alvo `>= 44 px` | 3 | 3 | 4 | 1 | 10.00 | **concluído (G4 · F1, PR #92)** · foco no banner offline e superfícies revisados |
| #34 | Importar áudio como ação primária da tela | 4 | 3 | 3 | 1 | 10.00 | **concluído (G4 · F1, PR #92)** |
| #41 | Botão próprio em PT-BR `"Escolher arquivo de áudio"` | 3 | 3 | 3 | 1 | 9.00 | **concluído (G4 · F1, PR #92)** · envio desabilitado sem arquivo com explicação |
| Pendência PR #80 (Onda 2) | Opções avançadas não reabrem ao voltar à aba sem escolha do usuário | 3 | 3 | 2 | 1 | 8.00 | **concluído (G4 · F1, PR #92)** |
| #43 | Backend inacessível: ações desabilitadas com explicação e `"Tentar de novo"` | 4 | 4 | 4 | 2 | 6.00 | **concluído (G4 · F1, PR #92)** · travas/explicação em todas as telas, retry sem reload |
| Integração #51 (pré-requisito) | Merge `--no-ff` de `sandbox/acesso-mobile`, resolução por área, testes das duas frentes e cache `cras-atas-shell-v4` | 4 | 4 | 5 | 3 | 4.33 | **concluído (G4 · O0, PR #87, `a87818b7`)** · sincronia do guia/Nits no PR #95 (`b4bae49b`) |
| #31 | ETA de processamento, `result_unseen` e aviso de conclusão (notificação + destaque no Histórico; 1 coluna SQLite aditiva) | 4 | 4 | 4 | 4 | 3.00 | **concluído (G4 · B1 PR #90 `2cd7371a`, F2 PR #96 `8c96c92a`)** |
| #46 | Player do áudio, tempos clicáveis e remoção de `"trecho N"` (rota autenticada com `Range`) | 3 | 2 | 2 | 3 | 2.33 | **concluído (G4 · B2 PR #89 `7aca866a`, P1 PR #91 `d1e3a5ca`, F3 PR #97 `2a0cd5aa`)** |

## Cobertura por item — Onda 4 (`demo-e-acabamento-ui` · Issue #101)

> **Escopo aprovado:** #29 (parte restante: exemplo de ata), #37, #36, #99, #100, mensagens `error_message` do backend e os 2 Nits herdados da #51; incluída a confirmação antes de substituir a ata (`DC-17`, `RF-11`, decisão de `@afcc2000` em 23/12/2026). **Fora da Onda 4:** #27 (Onda 5), #48 (spike), #35 (decisão do André); issues novas #133, #147 e #148 abertas. Todos os itens abaixo estão **concluídos no G4 e aguardando G5**.

| item | título | valor 1–5 | urgência 1–5 | redução de risco 1–5 | esforço 1–5 | WSJF | status / PRs |
| --- | --- | --- | --- | --- | --- | --- | --- |
| #29 (parte restante) | Exemplo de ata fictício em 1 clique, somente leitura e rotulado | 4 | 3 | 3 | 1 | 10.00 | **concluído (G4 · W3, PR #137 `012b9844`, merge `d09ae392`)** · diálogo estático/offline, sem API nem Histórico |
| #37 | Seleção rápida de participantes `1`/`2`/`3`/`4+`/`"Não sei"` nos dois formulários | 3 | 3 | 3 | 1 | 9.00 | **concluído (G4 · W3, PR #137 `012b9844`, merge `d09ae392`)** · `4+` com número exato opcional `4`–`20`; `"Não sei"`/sem número omite `expected_speakers` |
| #36 | Fontes da marca locais com licença registrada e título da aba com benefício | 3 | 3 | 2 | 1 | 8.00 | **concluído (G4 · W2 PR #121 `25b30bc9` merge `c4a7bf06` + W6 PR #145 `4b7578fd` merge `58ebb6af`)** · 3 famílias OFL 1.1, 119.004 bytes, zero requisição externa |
| DC-17 / RF-11 | Confirmação obrigatória antes de substituir uma ata existente | 4 | 3 | 4 | 2 | 5.50 | **concluído (G4 · W1, PR #128 `2f68a24a`, merge `351f5ff6`)** · diálogo simples/forte, `409 minutes_edited`, cancelar sem envio |
| #99 | Erro de mídia atrasado da mesma reunião não aparece sobre áudio já tocando | 3 | 3 | 3 | 1 | 9.00 | **concluído (G4 · W5, PR #141 `6a1fad5f`, merge `1381420c`)** · issue ainda aberta no GitHub (`Refs`) |
| #100 | Zoom 200%: fala focada visível depois que o erro de áudio reaparece | 3 | 3 | 3 | 1 | 9.00 | **concluído (G4 · W5 PR #141 + emenda #142 `9b1fb78c`, merge `336e0c1a`)** · fala comprida inteira quando cabe; issue ainda aberta (`Refs`) |
| `error_message` do backend | Mensagens de transcrição sem nomes técnicos de motor | 3 | 3 | 2 | 1 | 8.00 | **concluído (G4 · W4 PR #139 `f82ce6a6` merge `4f356b4e` + W6 PR #145 `4b7578fd` merge `58ebb6af`)** · textos por `error_code` |
| 2 Nits herdados da #51 | `401` no ramo `quiet` de `ensurePaired` e comentário `"sem token"` em `start-local.ps1:6` | 3 | 3 | 2 | 1 | 8.00 | **concluído (G4 · W6 PR #145 `4b7578fd` merge `58ebb6af`; comentário na W4 PR #139)** |
| #146 (correção de testes) | Harness de navegador não deixa processos abertos no PC | 3 | 3 | 3 | 2 | 4.50 | **concluído (PR #149 `2213663f`, merge `4d74647c`, `qa:pass`)** · issue ainda aberta no GitHub (`Refs`) |

> **Evidência final:** CI verde no topo `4d74647c` (run 51503672397: `ruff` ok, `681 passed, 3 deselected`, `59 checks` em `verify-frontend-static.ps1 -Stage all`, `verify-hygiene.ps1` `[PASS]`); Issue #101 com G4 concluído. **Não verificado:** aparelhos reais, leitor de tela real, zoom real de 200%, Firefox/Safari, PWA instalada, transcrição real com modelo (`ml_e2e` não rodou), erro de mídia real, microfone real e `start-local.ps1` não executado.

### Itens novos e próximos (fora do pacote da Onda 4)

- **Pendências abertas na Onda 4:** [#133](https://github.com/afcc2000/cras-atas/issues/133) (aviso de erro de uma reunião sobre outra sem dizer de qual é; `409 minutes_edited` em segundo plano/outro diálogo), [#147](https://github.com/afcc2000/cras-atas/issues/147) (com a rede caída, link de pareamento anuncia "já está pareado") e [#148](https://github.com/afcc2000/cras-atas/issues/148) (descrição da página promete processamento local em todos os modos). Ainda abertas por `Refs`: #99, #100 e #146 (correções entregues nos PRs #141/#142 e #149).
- **Onda 5:** #27 (instalador 1 clique / primeiro uso) — próxima onda depois da Onda 4; não iniciada.
- **Em paralelo (ainda NÃO iniciado):** #48 — spike de diarização em avaliação; não começou e depende de decisão do André sobre gravação real em PT-BR e esforço do Arquiteto.
- **Decisão do André:** #35 (nome do produto com o Hodius).
- **Documental pendente:** PR draft [#150](https://github.com/afcc2000/cras-atas/pull/150) (só `plan.md`/`spec-kit.yaml`, §2.1 do sync com `sandbox/ata-ia-assinatura`); não está nesta base, não altera o app e não foi aguardado pelo pacote de release. O sync real entre as duas frentes continua pendente.

### Pendências da Onda 2 registradas

- **(a) Incluída como item pequeno da Onda 3 e concluída:** opções avançadas reabrem ao voltar à aba (`frontend/js/app.js:300`, review do PR #80); critérios `CA-P80.1` a `CA-P80.3` em `intent/confianca-e-ergonomia-ui/intent.md`; implementado na F1 (PR #92).
- **(b) Transferida para a Onda 4 e concluída:** `error_message` do backend sem nomes técnicos de motor (`backend/cras_atas/services/asr_cohere.py`, `worker.py`, exibidas em `frontend/js/views.js`); entregue nos PRs #139 (W4) e #145 (W6) e concluída no G4 da Onda 4.

> **Detalhamento WSJF por item — Onda 1 (`ata-confiavel` · Issue #50):** consolidado `4.67` com esforço `3 (est.)`; itens `#28`, `#33`, `#30` e `#32` concluídos em G4 (detalhamento original no PR #52); pacote `v0.2.1` no PR #66 aguardando G5.
