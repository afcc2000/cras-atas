# Backlog Priorizado (WSJF) — Cras Atas

Fórmula: `WSJF = (valor + urgência + redução de risco) / esforço`.
Sem estimativa formal do Arquiteto (G2), utiliza-se esforço `3 (est.)`.

| slug | título | valor 1–5 | urgência 1–5 | redução de risco 1–5 | esforço 1–5 | WSJF | status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ata-confiavel | Onda 1 — Confiabilidade da ata extrativa e eliminação de bugs silenciosos (#28, #33, #30, #32) | 5 | 5 | 4 | 2 | 7.00 | release (G5) |
| hierarquia-ata-ui | Onda 2 — Hierarquia da ata no topo, padrões seguros e UI sem jargão ASR (#38, #45, #47, #42, #44, #29 parcial) | 5 | 4 | 4 | 2 | 6.50 | release (G5) |
| cohere-transcribe-asr | Motor ASR alternativo Cohere Transcribe 2 Nano (450M, Apache 2.0) selecionável em PT-BR | 4 | 3 | 3 | 3 | 3.33 | release (G5) |
| acesso-mobile | Prontidão para uso mobile — UI responsiva, conexões celular ↔ PC local e guia de acesso pelo celular | 5 | 4 | 4 | 4 | 3.25 | build (G4) · `M1`–`M5` mergeadas (PRs #63, #58, #59, #68, #74, #67 e #81; `9f21978`); `M6` ([PR #78](https://github.com/afcc2000/cras-atas/pull/78), draft) aberta; integrada na Onda 3 pela `O0` mergeada (PR #87) |
| mvp-cras-atas | Cras Atas — MVP de reuniões presenciais em PT-BR com diarização open-source e geração de atas | 5 | 4 | 4 | 4 | 3.25 | release (G5) |
| confianca-e-ergonomia-ui | Onda 3 — Confiança na captação e processamento, ergonomia e acessibilidade da UI (integração da #51 + #39, #31, #43, #34, #40, #41, #46 e pendência da Onda 2) | 4 | 4 | 4 | 4 | 3.00 | build (G4) · G3 concluído (PR #86, `41c5fc0c`); `O0` mergeada (PR #87, `a87818b7`); Leva 1 aberta: `B1` (Dev-2) e `B2` (Dev-1) em andamento, `F1` não iniciada |
| ata-ia-assinatura | Feature nova — Ata com IA pela assinatura própria do André (Claude ou ChatGPT), opt-in e com motor local como padrão e plano B | 4 | 4 | 3 | 4 | 2.75 | intent (G1) · Issue [#105](https://github.com/afcc2000/cras-atas/issues/105), `intent/ata-ia-assinatura` → `sandbox/ata-ia-assinatura` (base `sandbox/confianca-e-ergonomia-ui` @ `6deca3ce`), `risk:high`; em paralelo à Onda 4 (`demo-e-acabamento-ui`, outra sandbox) |

> **Justificativa de ordenação (feature nova `ata-ia-assinatura`):** pedido direto de `@afcc2000` em 23/12/2026 depois de testar o app no celular: a transcrição está okay, mas a ata deve ser gerada com IA pela assinatura dele (Claude ou ChatGPT) para ter mais precisão. Com a estimativa formal do Arquiteto no G2 (`esforço = 4`, `risk:high`), o item passa a `WSJF = 2.75` (valor 4, urgência 4, redução de risco 3), abaixo de `confianca-e-ergonomia-ui` (`3.00`), de `cohere-transcribe-asr` (`3.33`), das entregas em fila de G5 e da Onda 2 já concluída (`6.50`); fica na última posição da tabela. O esforço subiu por validação de fidelidade, isolamento de processo no Windows, estado com concorrência, tela nova, CSP no app e avaliação de dois provedores. A base é `sandbox/confianca-e-ergonomia-ui` @ `6deca3ce`, em paralelo à Onda 4 (`demo-e-acabamento-ui`, outra sandbox) e sem tocar `main`. **Fora do escopo:** transcrição/ASR, áudio, melhoria do extrativo local, Ollama/embeddings, multiusuário/hospedagem e credenciais reais.

> **Justificativa de ordenação (Onda 3 — `confianca-e-ergonomia-ui`):** Com a estimativa formal do Arquiteto no G2 (`esforço = 4`, `risk:high`), a onda passa de `4.00` para `WSJF = 3.00` e fica abaixo das entregas já em fila de promoção G5 (`cohere-transcribe-asr`, `3.33`; `mvp-cras-atas`, `3.25`). O esforço subiu porque a onda agora carrega a integração de `sandbox/acesso-mobile` (#51, decisão do Maestro), uma rota nova de áudio (#46) e ETA/aviso com migração SQLite aditiva (#31). A ordem de execução não segue só o WSJF: a integração da #51 é pré-requisito de todas as fatias, e a onda só vai à `main` junto com a #51 ou depois dela (e depois da Onda 2). `#39` é `P0` e continua puxando a urgência.

## Feature nova `ata-ia-assinatura` (Issue [#105](https://github.com/afcc2000/cras-atas/issues/105) · G1)

- **Escopo:** gerar a ata com IA a partir da transcrição usando a assinatura própria Claude ou ChatGPT do André; Configurações com escolher, ver status, testar e desligar; opt-in explícito e aviso de que a transcrição/contexto saem do PC para o provedor enquanto o áudio nunca sai; indicar o motor real em cada ata; fallback automático para `local_extractive` quando a IA falha/sem login/limite/schema inválido; ata editada à mão só é substituída com confirmação; qualidade medida contra o local em corpus fictício com gabarito (0 fato sem suporte).
- **Segurança/política:** seções 8 e 9 do guia anexado (não versionado) como requisitos; app não lê, guarda nem repassa token da assinatura; uso pessoal/local na conta do André; risco de política registrado (a documentação da Anthropic restringe login Claude.ai de terceiros; o caso pessoal/local não está fechado como permitido nem proibido); API key própria segue como alternativa caso o CLI deixe de ser viável.
- **Decisões do G2:** login no CLI oficial, fora do app, para os dois provedores (Claude e ChatGPT); o dono entra na própria conta pelo CLI, e o app só executa esse CLI, sem iniciar login/logout nem ler credencial. O ChatGPT fica condicionado ao teste de isolamento do G4 (CA-ATA-10): se o modelo ainda alcançar leitura de disco, não é oferecido. Demais pontos (contrato de provedor/health/worker, permissão do celular pareado, fallback sobre ata editada, consentimento/`PRIVACY`, corpus/rubrica de avaliação e verificação manual com a conta do André sem credenciais no CI) estão na spec do G2.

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

> **Escopo aprovado:** 7 issues restantes do backlog (#39, #31, #43, #34, #40, #41, #46) + item pequeno pendente da revisão do PR #80. **Fora de escopo:** #27, #35, #36, #37, #48 e a demo em 1 clique da #29.
>
> **Decisão do Maestro no G2 (pergunta aberta 5 do intent):** `sandbox/acesso-mobile` (#51) é a dona de #39, #40, #41 e #43 e **entra primeiro** na sandbox da Onda 3 (merge `--no-ff` com resolução por área, ADR-0009). Esses quatro itens passam a ser só validação dos CAs do intent + correção do que falta (tabela em `intent/confianca-e-ergonomia-ui/spec.md` §D2). Trabalho novo: #31, #34, #46 e a pendência do PR #80.
>
> **Estado da onda:** G3 (plan) concluído ([PR #86](https://github.com/afcc2000/cras-atas/pull/86) → `41c5fc0c`) em `intent/confianca-e-ergonomia-ui/plan.md` + `spec-kit.yaml` (8 fatias em 4 levas). A `O0` (integração da #51) foi **mergeada** ([PR #87](https://github.com/afcc2000/cras-atas/pull/87) → `a87818b7`, `qa:pass`) na `sandbox/confianca-e-ergonomia-ui`. A **Leva 1 está aberta**: `B1` com o Dev-2 e `B2` com o Dev-1 **em andamento**; `F1` ainda **não iniciada**. Esforço formal por item abaixo; consolidado `4`, `risk:high`. A integração da #51 é pré-requisito de todas as fatias, independentemente do WSJF.

| item | título | valor 1–5 | urgência 1–5 | redução de risco 1–5 | esforço 1–5 | WSJF | status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| #39 | Medidor de nível de áudio ao vivo e `"Descartar"` com peso visual menor (entregue pela #51; falta texto de medidor indisponível, CA-39.3) | 5 | 5 | 5 | 1 | 15.00 | G4 · F1 (não iniciada) |
| #40 | Foco de teclado visível nos dois fundos e checkbox com alvo `>= 44 px` (entregue pela #51; falta foco no banner offline, CA-40.1) | 3 | 3 | 4 | 1 | 10.00 | G4 · F1 (não iniciada) |
| #34 | Importar áudio como ação primária da tela | 4 | 3 | 3 | 1 | 10.00 | G4 · F1 (não iniciada) |
| #41 | Botão próprio em PT-BR `"Escolher arquivo de áudio"` (entregue pela #51; falta travar envio sem arquivo, CA-41.2) | 3 | 3 | 3 | 1 | 9.00 | G4 · F1 (não iniciada) |
| Pendência PR #80 (Onda 2) | Opções avançadas não reabrem ao voltar à aba sem escolha do usuário (`frontend/js/app.js:300`) | 3 | 3 | 2 | 1 | 8.00 | G4 · F1 (não iniciada) |
| #43 | Backend inacessível: ações desabilitadas com explicação e `"Tentar de novo"` (entregue pela #51; falta explicação visível e marcar botões da Onda 2, CA-43.1) | 4 | 4 | 4 | 2 | 6.00 | G4 · F1 (não iniciada) |
| Integração #51 (pré-requisito) | Merge `--no-ff` de `sandbox/acesso-mobile` com resolução por área, testes das duas frentes e cache `cras-atas-shell-v4` | 4 | 4 | 5 | 3 | 4.33 | concluído (G4 · O0, PR #87, `a87818b7`) |
| #31 | ETA de processamento e aviso de conclusão (notificação + destaque no Histórico; 1 coluna SQLite aditiva) | 4 | 4 | 4 | 4 | 3.00 | G4 · B1 em andamento (Dev-2) |
| #46 | Player do áudio, tempos clicáveis na transcrição e remoção de `"trecho N"` (rota autenticada com `Range`) | 3 | 2 | 2 | 3 | 2.33 | G4 · B2 em andamento (Dev-1) |

### Pendências da Onda 2 registradas

- **(a) Incluída como item pequeno desta Onda 3:** opções avançadas reabrem ao voltar à aba (`frontend/js/app.js:300`, review do PR #80). Critérios `CA-P80.1` a `CA-P80.3` em `intent/confianca-e-ergonomia-ui/intent.md`.
- **(b) Apenas registrada como item futuro (fora da Onda 3, sem WSJF atribuído):** `error_message` do backend ainda cita nomes técnicos de motor — `backend/cras_atas/services/asr_cohere.py:60-64` (`"Modelo Cohere Transcribe … ou use o faster-whisper"`, `"Falha ao transcrever … com o Cohere Transcribe"`) e `backend/cras_atas/services/worker.py:78-83` (`ASR_MODEL_UNAVAILABLE_MESSAGE` com `-IncludeCohere`/`motor padrao`, `ASR_FAILED_MESSAGE`), exibidas ao usuário em `frontend/js/views.js:365`. Reescrever essas mensagens em PT-BR claro sem jargão de motor, em onda futura.

> **Detalhamento WSJF por item — Onda 1 (`ata-confiavel` · Issue #50):** consolidado `4.67` com esforço `3 (est.)`; itens `#28`, `#33`, `#30` e `#32` concluídos em G4 (detalhamento original no PR #52).
