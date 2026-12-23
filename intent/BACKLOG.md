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
| demo-e-acabamento-ui | Onda 4 — Demo de Ata e Acabamento da UI (exemplo de ata estático e rotulado #29, participantes `2`/`3`/`4+` #37, fontes locais com licença e título #36, Nits do player #99/#100, `error_message` sem jargão e 2 Nits da #51) | 3 | 3 | 3 | 3 | 3.00 | intent (G1 pronto) · Issue [#101](https://github.com/afcc2000/cras-atas/issues/101), [PR #102](https://github.com/afcc2000/cras-atas/pull/102) sincronizado com `release/confianca-e-ergonomia-ui` @ `bddcead5`, aguardando merge do G1 pelo Maestro → Arquiteto no G2; base `sandbox/demo-e-acabamento-ui` criada de `sandbox/confianca-e-ergonomia-ui` em `6deca3ce` |

> **Justificativa de ordenação (Onda 3 — `confianca-e-ergonomia-ui`):** Com a estimativa formal do Arquiteto no G2 (`esforço = 4`, `risk:high`), a onda fica em `WSJF = 3.00`, abaixo das entregas já em fila de promoção G5. A ordem de execução não segue só o WSJF: a integração de `sandbox/acesso-mobile` (#51, decisão do Maestro) é pré-requisito de todas as fatias, e a onda só vai à `main` depois da Onda 2 e junto com a #51 ou depois dela. **Estado real da Onda 3:** `G4` 100% concluído em `sandbox/confianca-e-ergonomia-ui` (`6deca3ce`, só docs após o PASS de `2a0cd5aa`) — fatias e docs mergeados nos PRs #84–#98; QA deu **PASS** em `2a0cd5aa` (`648 passed, 1 skipped`; `59 checks` estáticos; `ruff`/higiene/diff check limpos; banco `PASS novo`/`PASS anterior`). O pacote de release `v0.2.4-confianca-e-ergonomia-ui` está nesta branch e aguarda aprovação humana de `@afcc2000` (**G5**), com a recomendação do Caminho C (PR único `sandbox/confianca-e-ergonomia-ui` → `main`) em `Docs/STATE.md`.
>
> **Estado real da `acesso-mobile` (#51):** todas as fatias `M1`–`M6` + `M1b` foram mergeadas em `sandbox/acesso-mobile` (`f7eac9ce`), inclusive `M6`/PR #78 (guia `Docs/ACESSO-MOBILE.md`, `qa:pass`); o código e o guia foram integrados à Onda 3 por `O0` (PR #87 → `a87818b7`) e pela sincronia (PR #95 → `b4bae49b`). O pacote de release próprio, PR #93 (`release/acesso-mobile` @ `9135d367`), permanece aberto; no Caminho C ele é superseded e sua seção `0.2.3-acesso-mobile` já está preservada no `CHANGELOG.md` da Onda 3.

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

### Itens novos e próximos (fora do pacote da Onda 3)

- **Onda 4 — `demo-e-acabamento-ui` (Issue [#101](https://github.com/afcc2000/cras-atas/issues/101), G1 no [PR #102](https://github.com/afcc2000/cras-atas/pull/102) sincronizado com `release/confianca-e-ergonomia-ui` @ `bddcead5`, WSJF prévio `3.00`, esforço `3 (est.)`):** #29 (parte restante: exemplo de ata estático, fictício, somente leitura e claramente rotulado, em 1 clique, sem backend nem Histórico), #37 (seleção rápida de participantes `2`, `3`, `4+`, `"não sei"` nos dois formulários; mapeamento de `4+` e riscos de forçar 4 vozes em reuniões com 5+ pessoas ou perder 1 participante/número exato acima de 4 registrados para o Arquiteto no G2), #36 (fontes locais com **licença de redistribuição registrada como requisito** e título usando "Cras Atas" + benefício sem promessa de privacidade absoluta enquanto a #35 estiver aberta), **#99** (erro de mídia atrasado da mesma reunião não aparece sobre áudio já tocando — review do PR #97), **#100** (zoom 200%: refocar a fala 1 após o erro de áudio reaparecer — review do PR #97), mensagens `error_message` do backend sem jargão de motor (`asr_cohere.py`, `worker.py`, exibidas em `views.js`) e os 2 Nits herdados da #51 (`ensurePaired({quiet:true})` não zera `state.paired` em `401`; comentário `"sem token"` em `scripts/start-local.ps1:6`). **As issues #99 e #100 estão abertas**; o PR #102 está em draft, sem código, e aguarda o merge do G1 para o Arquiteto iniciar o G2.
- **Onda 5:** #27 (instalador/primeiro uso) — próxima onda depois da Onda 4.
- **Em paralelo (ainda NÃO iniciado):** #48 — spike de diarização em avaliação; não começou e depende de decisão do André sobre gravação real em PT-BR e esforço do Arquiteto.
- **Decisão do André:** #35 (nome do produto com o Hodius).

### Pendências da Onda 2 registradas

- **(a) Incluída como item pequeno da Onda 3 e concluída:** opções avançadas reabrem ao voltar à aba (`frontend/js/app.js:300`, review do PR #80); critérios `CA-P80.1` a `CA-P80.3` em `intent/confianca-e-ergonomia-ui/intent.md`; implementado na F1 (PR #92).
- **(b) Transferida para a Onda 4:** `error_message` do backend ainda cita nomes técnicos de motor (`backend/cras_atas/services/asr_cohere.py:60-64`, `backend/cras_atas/services/worker.py:78-90`), exibidas em `frontend/js/views.js:429/438`; agora está no escopo de `demo-e-acabamento-ui` (Issue #101 / PR #102).

> **Detalhamento WSJF por item — Onda 1 (`ata-confiavel` · Issue #50):** consolidado `4.67` com esforço `3 (est.)`; itens `#28`, `#33`, `#30` e `#32` concluídos em G4 (detalhamento original no PR #52); pacote `v0.2.1` no PR #66 aguardando G5.
