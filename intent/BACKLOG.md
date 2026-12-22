# Backlog Priorizado (WSJF) — Cras Atas

Fórmula: `WSJF = (valor + urgência + redução de risco) / esforço`.
Sem estimativa formal do Arquiteto (G2), utiliza-se esforço `3 (est.)`.

| slug | título | valor 1–5 | urgência 1–5 | redução de risco 1–5 | esforço 1–5 | WSJF | status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ata-confiavel | Onda 1 — Confiabilidade da ata extrativa e eliminação de bugs silenciosos (#28, #33, #30, #32) | 5 | 5 | 4 | 2 | 7.00 | release (G5) |
| hierarquia-ata-ui | Onda 2 — Hierarquia da ata no topo, padrões seguros e UI sem jargão ASR (#38, #45, #47, #42, #44, #29 parcial) | 5 | 4 | 4 | 2 | 6.50 | release (G5) |
| confianca-e-ergonomia-ui | Onda 3 — Confiança na captação e processamento, ergonomia e acessibilidade da UI (#39, #31, #43, #34, #40, #41, #46 e pendência da Onda 2) | 4 | 4 | 4 | 3 (est.) | 4.00 | G1 (intent) |
| cohere-transcribe-asr | Motor ASR alternativo Cohere Transcribe 2 Nano (450M, Apache 2.0) selecionável em PT-BR | 4 | 3 | 3 | 3 | 3.33 | release (G5) |
| mvp-cras-atas | Cras Atas — MVP de reuniões presenciais em PT-BR com diarização open-source e geração de atas | 5 | 4 | 4 | 4 | 3.25 | release (G5) |

> **Justificativa de ordenação (Onda 3 — `confianca-e-ergonomia-ui`):** Fica entre a Onda 2 (`hierarquia-ata-ui`, `WSJF = 6.50`, já em fila de promoção G5) e as entregas históricas já concluídas (`cohere-transcribe-asr`, `3.33`; `mvp-cras-atas`, `3.25`) porque é a próxima onda do backlog aprovado por `@afcc2000` e ainda não tem estimativa formal do Arquiteto; o esforço inicial é `3 (est.)` e será recalculado no G2 (risco de subir se #31/#46 exigirem mudança de backend). `#39` é `P0` e puxa a urgência da onda.

> **Justificativa de ordenação (Onda 2):** Com a estimativa formal do Arquiteto no G2 (`esforço = 2`, `risk:low`, alterações 100% restritas à PWA sem mudança de backend/API/SQLite), `hierarquia-ata-ui` passa a `WSJF = 6.50`, posicionando-se imediatamente após a Onda 1 (`ata-confiavel`, `WSJF = 7.00`, já com `G4` concluído em `9489eb51`) e acima das entregas anteriores já em fila de promoção G5 (`cohere-transcribe-asr` e `mvp-cras-atas`).

## Detalhamento WSJF por item — Onda 2 (`hierarquia-ata-ui` · Issue #69)

> **Corte explícito de escopo (#29):** Na Onda 2 entra **apenas** ocultar o jargão técnico do motor ASR no fluxo principal (opções avançadas recolhidas por padrão + rótulos em linguagem de benefício). A *"demo interativa em 1 clique na primeira tela"* está **fora de escopo desta onda**. Itens `#27`, `#35`, `#36`, `#37`, `#48` e `#51` também permanecem fora do escopo desta rodada.
>
> **Estado da onda:** `G4` 100% concluído em `sandbox/hierarquia-ata-ui` (`17b253fe`); pacote de release `v0.2.2-hierarquia-ata-ui` em `release/hierarquia-ata-ui` → `sandbox/hierarquia-ata-ui`, aguardando aprovação humana de `@afcc2000` (**G5**). Promoção à `main`: ver **Caminhos de promoção** em `Docs/STATE.md` e `CHANGELOG.md`; recomendação **Caminho A** (merge do PR #82 na sandbox e 1 novo PR `sandbox/hierarquia-ata-ui` → `main`); alternativa **Caminho B** (um PR para `main` por sandbox, na ordem MVP → Cohere → Onda 1 → Onda 2).

| item | título | valor 1–5 | urgência 1–5 | redução de risco 1–5 | esforço 1–5 | WSJF | status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| #42 | Reprocessar com padrão seguro (não pré-selecionar motor que baixa `~340 MB`) | 4 | 4 | 5 | 1 | 13.00 | concluído (G4 · H2) |
| #45 | `"Compartilhar"` como ação primária no mobile e download em PT-BR claro sem jargão `.md` | 5 | 4 | 3 | 1 | 12.00 | concluído (G4 · H1/H3) |
| #44 | Ações destrutivas com peso visual menor no Histórico e durante o processamento | 3 | 4 | 5 | 1 | 12.00 | concluído (G4 · H1/H2/H3) |
| #29 (corte) | Primeira tela: ocultar jargão técnico do motor ASR em opções avançadas (*sem demo em 1 clique*) | 4 | 4 | 4 | 1 | 12.00 | concluído (G4 · H1/H2/H3) |
| #47 | Editar ata: barra de Salvar e Cancelar acessível sem rolar o formulário inteiro | 4 | 3 | 3 | 1 | 10.00 | concluído (G4 · H1/H3) |
| #38 | Ata primeiro na tela da reunião (entregável no topo, ações fixas sem rolagem e sem metadados duplicados) | 5 | 5 | 4 | 2 | 7.00 | concluído (G4 · H1/H3) |

## Detalhamento WSJF por item — Onda 3 (`confianca-e-ergonomia-ui` · Issue #83)

> **Escopo aprovado:** 7 issues restantes do backlog (#39, #31, #43, #34, #40, #41, #46) + item pequeno pendente da revisão do PR #80. **Fora de escopo:** #27, #35, #36, #37, #48, #51 (frente paralela `acesso-mobile`) e a demo em 1 clique da #29. A sobreposição de #39/#40/#41/#43 com `sandbox/acesso-mobile` está mapeada em `intent/confianca-e-ergonomia-ui/intent.md` (se #51 for integrada antes, esses itens são validados sem retrabalho).
>
> **Estado da onda:** G1 (intent) aberto em `intent/confianca-e-ergonomia-ui/intent.md` sobre `sandbox/confianca-e-ergonomia-ui`, ramificada de `release/hierarquia-ata-ui` (`3581989f`, docs da Onda 2 inclusos). Esforço de todos os itens: `3 (est.)` até o G2.

| item | título | valor 1–5 | urgência 1–5 | redução de risco 1–5 | esforço 1–5 | WSJF | status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| #39 | Medidor de nível de áudio ao vivo e `"Descartar"` com peso visual menor | 5 | 5 | 5 | 3 (est.) | 5.00 | G1 (intent) |
| #31 | ETA de processamento e aviso de conclusão (notificação + destaque no Histórico) | 4 | 4 | 4 | 3 (est.) | 4.00 | G1 (intent) |
| #43 | Backend inacessível: ações desabilitadas com explicação e `"Tentar de novo"` (sobrepõe #51) | 4 | 4 | 4 | 3 (est.) | 4.00 | G1 (intent) |
| #34 | Importar áudio como ação primária da tela | 4 | 3 | 3 | 3 (est.) | 3.33 | G1 (intent) |
| #40 | Foco de teclado visível nos dois fundos e checkbox com alvo `>= 44 px` (parte do alvo já existe; sobrepõe #51) | 3 | 3 | 4 | 3 (est.) | 3.33 | G1 (intent) |
| #41 | Botão próprio em PT-BR `"Escolher arquivo de áudio"` (sobrepõe #51) | 3 | 3 | 3 | 3 (est.) | 3.00 | G1 (intent) |
| Pendência PR #80 (Onda 2) | Opções avançadas não reabrem ao voltar à aba sem escolha do usuário (`frontend/js/app.js:300`) | 3 | 3 | 2 | 3 (est.) | 2.67 | G1 (intent) |
| #46 | Player do áudio, tempos clicáveis na transcrição e remoção de `"trecho N"` (depende de backend para o áudio) | 3 | 2 | 2 | 3 (est.) | 2.33 | G1 (intent) |

### Pendências da Onda 2 registradas

- **(a) Incluída como item pequeno desta Onda 3:** opções avançadas reabrem ao voltar à aba (`frontend/js/app.js:300`, review do PR #80). Critérios `CA-P80.1` a `CA-P80.3` em `intent/confianca-e-ergonomia-ui/intent.md`.
- **(b) Apenas registrada como item futuro (fora da Onda 3, sem WSJF atribuído):** `error_message` do backend ainda cita nomes técnicos de motor — `backend/cras_atas/services/asr_cohere.py:60-64` (`"Modelo Cohere Transcribe … ou use o faster-whisper"`, `"Falha ao transcrever … com o Cohere Transcribe"`) e `backend/cras_atas/services/worker.py:78-83` (`ASR_MODEL_UNAVAILABLE_MESSAGE` com `-IncludeCohere`/`motor padrao`, `ASR_FAILED_MESSAGE`), exibidas ao usuário em `frontend/js/views.js:365`. Reescrever essas mensagens em PT-BR claro sem jargão de motor, em onda futura.

> **Detalhamento WSJF por item — Onda 1 (`ata-confiavel` · Issue #50):** consolidado `4.67` com esforço `3 (est.)`; itens `#28`, `#33`, `#30` e `#32` concluídos em G4 (detalhamento original no PR #52).
