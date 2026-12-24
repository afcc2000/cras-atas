# Plano (G3): Ajustes de avisos e texto da UI (`ajustes-avisos-ui`)

> **Pronto para G3.** A `F2` do PR #159 foi mergeada em `sandbox/ata-ia-assinatura` no SHA `b5ccefdd03ae2a9ade742f312d5923e7cf6e78ed`. Linhas, trechos e testes citados abaixo foram reconferidos nessa base. O PR continua em draft.

| Campo | Valor |
| --- | --- |
| Issue | #161 (`Refs #133, #147, #148`) |
| Spec aprovada (G2) | [`spec.md`](spec.md), PR #166, merge `9548a40f89f6066b813c4eca0b9fd8de8118662d` |
| Código lido | `sandbox/ata-ia-assinatura` @ `b5ccefdd03ae2a9ade742f312d5923e7cf6e78ed` (merge do PR #159; commit F2 `2984d98347769dd36d84d66fcdcfab0955f11f5a`) |
| Risco, esforço, WSJF | baixo, 2, 3.50 |
| Data e autoria | 24/12/2026, Arquiteto (IA), para aprovação no G3 |

**Em uma frase:** um sync mecânico e depois **uma só fatia**, num só PR, com os três ajustes e os testes.

Quem implementa precisa deste arquivo, da `spec.md` e do `spec-kit.yaml`. **Texto de tela: copiar da spec, da tabela N1 a N10, sem mudar palavra.** Se algo não bater com o código, pare e devolva ao Maestro.

### Spec × código e decisões depois da spec

| # | Ponto | Como o plano resolve |
| --- | --- | --- |
| 1 | A spec pedia o ok do Maestro para o `manifest.webmanifest` | **Aprovado pelo Maestro em 24/12/2026.** A `description` recebe a mesma frase do CA-148.1, nesta fatia, com teste estático |
| 2 | A spec diz que os testes `U` rodam no CI | Os dois tipos rodam: o workflow executa `tests/unit` e `tests/integration`, e o teste de navegador é obrigatório lá. O CI desta sandbox foi autorizado pelo André em 24/12/2026 (PR #170) e chega pelo A0 |
| 3 | Os textos dos CA-148.3 a 148.5 já existem, mas só em `sandbox/demo-e-acabamento-ui` (PR #167). O A0 não os traz | **A A1 escreve as três frases exatas do intent.** Se alguma já estiver igual na sandbox quando a A1 abrir, só conferir. Se estiver diferente da frase do intent, parar e avisar o Maestro. A correção de código da telemetria (#158) já está nas duas linhas: não mexer |

## 1. Arquivos que mudam

**Fora desta lista, não mexe.**

| Caminho | Ação | O que muda |
| --- | --- | --- |
| `frontend/js/app.js` | alterado | Três funções novas, o `import` de `aiFailureText` e ajustes em `handleReprocess`, `handleRegenerate`, `ensurePaired` e `pairWithTicket` (seção 4) |
| `frontend/index.html` | alterado | Só a `meta description` (linha 8) |
| `frontend/manifest.webmanifest` | alterado | Só a `description` (linha 5) |
| `frontend/sw.js` | alterado | `CACHE_NAME` (linha 3): `v9` para `v10` |
| `README.md` | alterado | Linha 3 (CA-148.3): trocar só "sem GPU NVIDIA, CUDA, conta de nuvem ou telemetria". O começo da linha e a frase final sobre a ata com IA ficam |
| `Docs/PRIVACY.md` | alterado | **CA-148.4:** parágrafo novo logo depois da linha 48, na seção "Telemetria do ONNX Runtime". **CA-148.5:** na linha 71, fim da seção "Pareamento, CORS e dados guardados no navegador", trocar só a frase "O aplicativo não foi projetado para enviar dados a serviços de publicidade, analytics ou telemetria."; as frases vizinhas (ata com IA e Service Worker) ficam |
| `tests/unit/test_frontend_shell_cache.py` | alterado | `EXPECTED_CACHE_NAME` e a sequência no docstring ("ajustes = v10") |
| `tests/unit/test_frontend_avisos.py` | novo | Testes estáticos |
| `tests/integration/test_frontend_alerts_browser.py` | novo | Testes de navegador |

Todas as linhas citadas para `index.html`, `manifest.webmanifest`, `sw.js`, `README.md` e `PRIVACY.md` foram reconferidas em `b5ccefdd`.

Não mudam: `views.js`, `ai-text.js`, `api.js`, CSS, backend, `pyproject.toml`, `uv.lock`, `browser_harness.py` e os demais testes. **Se um teste que já existe quebrar, o erro é do código novo:** não edite o teste.

## 2. Ordem do trabalho

1. **Sync (A0)**, com a `F2` já mergeada: branch `integ/ajustes-ata-ia-sync-<data>`, `git merge --no-ff origin/sandbox/ata-ia-assinatura` (ponta em 24/12/2026: `b5ccefdd`), PR para `sandbox/ajustes-avisos-ui`. Hoje o merge não dá conflito. Se aparecer em `Docs/STATE.md` ou `intent/BACKLOG.md`, manter os dois lados. Em qualquer outro arquivo, parar e avisar o Maestro.
2. **G3 final:** o plano foi reconferido contra a `F2` mergeada e aguarda o gate. Não precisa esperar o A0.
3. **Fatia única (A1):** testes novos primeiro, falhando pelo motivo certo; depois `app.js`; depois os textos; o cache por último.
4. CI verde, QA, depois Revisor, merge do André e G4.

**Não espera a `Q2` nem a `M1`.** O visual (#115) começa depois da A1.

**CI, gatilho:** resolvido. O `ci.yml` que monitora `sandbox/ajustes-avisos-ui` está na `sandbox/ata-ia-assinatura` (PR #170, autorizado pelo André) e vem no A0, cujo próprio PR já roda o CI. Nenhuma fatia deste plano edita `.github/`. Se o CI não rodar na A1, parar e avisar o Maestro.

**CI, tempo: precisa de decisão do André antes da A1, de preferência antes do A0.** O job tem limite de 15 min. O CI do merge da `F2` levou 14 min 53 s, e um run anterior da `F2` (`faa50e4a`) foi cortado pelo limite. O A0 roda essa mesma suíte, e a A1 soma cerca de 2,5 min (estimativa: 2 min na máquina local, e o CI é cerca de 1,3 vez mais lento). **Recomendação:** subir `timeout-minutes` de 15 para 30 num PR próprio para `sandbox/ata-ia-assinatura`, autorizado pelo André, como foi o #170; chega aqui pelo A0. Não corte teste, caso ou tamanho de tela para caber no limite.

**Número do cache:** `v10` vale se a sandbox estiver em `v9` quando a A1 abrir. Se não estiver, use o seguinte ao que estiver lá e avise no PR. Nunca reuse um número.

## 3. Fatias

| Fatia | Arquivos | Depende de | Risco | Perfil |
| --- | --- | --- | --- | --- |
| **A0** Sync | merge da `sandbox/ata-ia-assinatura`, sem edição própria | `F2` mergeada | baixo | padrão (Dev-2 ou Dev-3) |
| **A1** Avisos, pareamento e textos | todos os da seção 1 | A0 e G3 final | baixo | padrão (**Dev-2 ou Dev-3**) |

Uma fatia só porque a #133 e a #147 mexem no mesmo arquivo, a #148 é só texto e tudo usa um único número de cache. Dividir criaria três filas de revisão para cerca de 100 linhas de código.

## 4. Contratos da A1 (`frontend/js/app.js`)

As linhas são do `b5ccefdd`; se mudarem, **vale o nome da função.** Os trechos abaixo foram montados numa cópia local descartável dessa base e passaram nas conferências da seção 5.4.

**A `F2` já entrega e a A1 preserva:** a espera do `/health` em gerar, reprocessar e no consentimento de gravação, e a releitura da ata do PC depois do `409 minutes_edited`.

### 4.1. Funções novas, logo depois de `clearAlert` (linha 272)

```js
// Com um diálogo modal aberto, a página atrás dele fica inerte: o aviso espera ele fechar.
function showMeetingAlert(message) {
  const dialog = document.querySelector("dialog[open]");
  if (dialog) {
    dialog.addEventListener("close", () => showMeetingAlert(message), { once: true });
    return;
  }
  showAlert(message);
}
```

- `meetingFailureText(action, title, error)`, com `action` igual a `"regenerate"` ou `"reprocess"`: devolve N1 a N4, N6 a N10. Nesta ordem: código (`minutes_edited`, `already_processing`, `ai_busy`, `minutes_changed`), queda de conexão (`isNetworkError`) e, por fim, N7 ou N10 com o complemento.
- **Complemento:** `401` e `429` usam `errorMessage(error)`; `404`, "Essa reunião não está mais no PC."; o resto, "Abra essa reunião e tente de novo." Nunca use `error.message` do servidor.
- `meetingKeptText(title, code)`: devolve N5. O motivo vem de `aiFailureText(aiProvider(), code)`, que passa a ser importada de `ai-text.js`.
- O título entra como `“${title || "Reunião sem título"}”`.

### 4.2. `handleReprocess` (linha 1924)

1. **A `F2` já resolve a espera do `/health`** (linhas 1929 a 1933): sai se a reunião mudou durante a espera e só depois lê `detail`. Conferir, não refazer.
2. No `catch` (linha 1976), troque só o `showAlert`; o `if (button.isConnected)` fica como está:

   ```js
   if (!isCurrentMeeting(meeting.id)) {
     showMeetingAlert(meetingFailureText("reprocess", meeting.title, error));
   } else {
     showAlert(/* o de hoje, igual */);
   }
   ```

### 4.3. `handleRegenerate` (linha 2064)

Cinco mudanças. A guarda depois do `/health` (linha 2071) e a releitura da ata depois do `409` (linhas 2126 a 2131) são da `F2`: não remova, não mova e não duplique.

1. **Logo depois da guarda do `/health`, antes de `completion` e do diálogo.** Remova o `let before` que hoje vem depois do diálogo (linha 2099): se a pessoa volta no navegador com o diálogo aberto, `state.detail` já é `null` ali e a função quebra com `TypeError`.

   ```js
   const { title } = state.detail.meeting;
   let before = state.detail.minutes;
   ```

2. **Guarda do `409 minutes_edited`** (linha 2111), que hoje só faz `return`:

   ```js
   if (!isCurrentMeeting(meetingId) || !state.detail || document.querySelector("dialog[open]")) {
     showMeetingAlert(meetingFailureText("regenerate", title, error));
     return;
   }
   ```

3. **Guarda depois da releitura** (linha 2132). Nasceu na `F2` e hoje sai calada: a pessoa confirma o diálogo forte, vai para outra reunião e o pedido some sem aviso. Aqui `error` é o `409`, então o texto é o N1:

   ```js
   if (!isCurrentMeeting(meetingId)) {
     showMeetingAlert(meetingFailureText("regenerate", title, error));
     return;
   }
   ```

4. **Antes** da guarda `if (!isCurrentMeeting(meetingId) || !state.detail) { return; }` que vem depois do envio (linha 2137). O bloco `if (result.outcome === "kept") {` que já existe continua onde está.

   ```js
   if (result.outcome === "kept" && !isCurrentMeeting(meetingId)) {
     showMeetingAlert(meetingKeptText(title, result.ai_error));
     return;
   }
   ```

5. **Último `catch`** (linha 2156). Os ramos com A na tela ficam iguais:

   ```js
   if (isNetworkError(error)) {
     await recoverRegenerate(meetingId, before, error);
     if (!isCurrentMeeting(meetingId)) {
       showMeetingAlert(meetingFailureText("regenerate", title, error)); // N6
     }
   } else if (!isCurrentMeeting(meetingId)) {
     showMeetingAlert(meetingFailureText("regenerate", title, error));
   } else if (error.code === "ai_busy" || error.code === "minutes_changed") {
     // daqui em diante, igual a hoje
   ```

`recoverRegenerate`, `keepOpenEditor` e `replaceMinutesPrompt` não mudam.

### 4.4. `ensurePaired` (linha 1033) e `pairWithTicket` (linha 954)

- `ensurePaired`: `let confirmed = false;` antes do `try`; `confirmed = true;` logo depois de `state.paired = true;`; `return confirmed;` no fim; o retorno antecipado vira `return false;`. O resto não muda: só o `401` zera `state.paired`, e o modo `quiet` continua sem `showAlert` nem `clearAlert`.
- `pairWithTicket`: `const confirmed = await ensurePaired({ quiet: true });` e a condição passa a começar por `confirmed`, no lugar de `state.paired`.

### 4.5. O que os testes atuais prendem

Conferido em `b5ccefdd`, com as quantidades abaixo. Não renomeie nem reformate:

- `async function ensurePaired({ quiet = false } = {}) {`, `await ensurePaired({ quiet: true })`, `dom.alert.dataset.source === "pair-ticket"` e `clearAlert()`;
- as 4 ocorrências de `replaceMinutesPrompt(`, as 2 de `views.confirmWithDialog(` em `handleRegenerate` e a única em `handleReprocess`;
- `error.status !== 409 || error.code !== "minutes_edited"` e os 2 envios de `regenerateMinutes`, com `force: true` só no segundo;
- `showAlert(keptMinutesText(aiProvider(), result.ai_error));`, `await recoverRegenerate(meetingId, before, error);` e `showAlert(errorMessage(failure, "Não foi possível gerar a ata."));`;
- nada de `state.editing` nos últimos `catch`, e o HTML de `#app-alert` como está.

Quem prende:

- `tests/unit/test_frontend_ai_minutes.py`: `test_fallback_reason_is_shown`, `test_edited_minutes_need_confirmation`, `test_existing_minutes_get_one_dialog_with_provider_notice` e `test_results_are_announced`;
- `tests/unit/test_frontend_wave4_replace_minutes.py`: `test_replace_prompt_texts_and_single_decision_point` e `test_force_only_after_strong_prompt`;
- `tests/unit/test_frontend_wave4_finish.py`: `test_quiet_401_clears_paired`;
- `tests/integration/test_fullstack_e2e.py`: `test_fullstack_pwa_offline_event_and_pairing_review_fixes`, que prende `pairWithTicket` e `ensurePaired`. Fica em `tests/integration`: não esqueça de rodar.

**A releitura depois do `409` não tem teste estático.** Quem a protege são dois testes de navegador da `F2`: `test_conflict_then_drop_compares_with_the_server_minutes` e `test_conflict_re_read_stops_if_meeting_changed`. Rode os dois antes de abrir o PR.

## 5. Testes que provam

### 5.1. Navegador: `tests/integration/test_frontend_alerts_browser.py`

Aproveite `browser_harness`, `COMMON_JS` e `AiMockApi`, **sem editar nenhum deles**. Uma subclasse de `AiMockApi` só acrescenta `POST /auth/pair` com `200`. Rode em 390x844 e 1280x800, com **no máximo 3 casos por abertura do navegador** (o limite do harness é 30 s).

| RF | Teste | Resultado esperado |
| --- | --- | --- |
| RF-01, 02, 04 | `test_late_failure_names_its_meeting`: pedido de A retido, abrir a B, editar e digitar, soltar a resposta. Casos N1 a N10; N7 com `500`, `404` e `429`; N1 também no Histórico | Texto exato em `#app-alert`; rota da B; editor aberto com o texto digitado; nenhum diálogo; um envio, sem `force`; sem rolagem lateral |
| RF-03 | `test_conflict_waits_for_the_open_dialog`: "Excluir definitivamente" aberto e chega o `409`. Cancelar e confirmar | Diálogo igual e aviso oculto enquanto ele está aberto. Cancelar: N1. Confirmar: um `DELETE`, sem aviso. Nunca `force` |
| RF-01, 02 | `test_leaving_during_the_conflict_reread_names_its_meeting`: `409` com a A na tela e diálogo forte confirmado. Dois casos: sair para a B com a releitura (`GET` da reunião) retida; voltar no navegador com o diálogo forte aberto e confirmar | N1; um envio, sem `force`; nenhum diálogo aberto no fim |
| RF-05 | `test_success_elsewhere_stays_silent`: sucesso e `fallback` de A com a B aberta | Sem aviso; editor da B intacto |
| RF-05 | `test_generate_dialog_survives_going_back`: voltar no navegador com o diálogo de gerar aberto e confirmar, com resposta `500` | Um envio, N7, nenhum `TypeError` |
| RF-06 | `test_pairing_link_only_confirms_with_the_server`: as quatro linhas da tabela do D3, com `auth_required: true` | Aviso e anúncio exatos. Com a rede caída, "já está pareado" nunca é escrito |

- **Já coberto pela `F2`, preservar e não repetir:** `/health` retido durante reprocessamento (`test_reprocess_waiting_for_health_stays_with_its_meeting`), aviso de envio após resposta tardia (`test_notice_appears_when_health_arrives_after_the_screen` e `test_no_minutes_tap_before_health_shows_notice_first`) e releitura pós-409 antes do retry (`test_conflict_then_drop_compares_with_the_server_minutes` e `test_conflict_re_read_stops_if_meeting_changed`).
- **Queda de conexão (N6 e N9):** troque `fetch` da janela do app por um que só rejeita o `POST` de A, com `TypeError`, na hora de "soltar". O N6 leva até 5 s.
- **Rede caída no pareamento:** com o app já aberto, troque `fetch` por um que sempre rejeita e mude o hash para `#pair=ticket-ficticio`.
- **Mensagem do servidor nos erros simulados:** use um texto com "esta reuniao", para provar que ele não vaza.

### 5.2. Estáticos: `tests/unit/test_frontend_avisos.py`

| RF | Teste | Resultado esperado |
| --- | --- | --- |
| RF-07 | `test_app_description_is_true_in_every_mode` | `meta description` e `manifest.description` iguais à frase do CA-148.1; sem "processamento no seu PC" e sem "mantidos localmente" |
| RF-07 | `test_readme_and_privacy_describe_onnx_telemetry` | Frases exatas dos CA-148.3, 148.4 e 148.5; sem "conta de nuvem ou telemetria"; o título "Telemetria do ONNX Runtime" existe, e os dois links apontam para ele |
| RF-07 | `test_privacy_versions_match_the_lockfile` | As versões de `onnxruntime` e `sherpa-onnx` citadas no `PRIVACY.md` são as do `uv.lock`. A mensagem de falha manda reconferir a frase do CA-148.4 |

### 5.3. Comandos

```powershell
uv run pytest tests/unit/test_frontend_avisos.py tests/unit/test_frontend_shell_cache.py -q
uv run pytest tests/integration/test_frontend_alerts_browser.py -q
uv run pytest tests/integration/test_frontend_wave4_browser.py tests/integration/test_frontend_ai_minutes_browser.py -q
uv run pytest tests/integration/test_fullstack_e2e.py -m "not ml_e2e" -q
uv run ruff check backend tests
uv run pytest tests/unit tests/integration -m "not ml_e2e" -q
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-frontend-static.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-hygiene.ps1
```

Esperado: tudo verde. No PR, mostre também que os testes de navegador novos **falham** sem a mudança do `app.js`.

### 5.4. O que já foi visto

Em cópias locais descartáveis, com o merge `b5ccefdd` e os trechos da seção 4. Nada disso está neste PR.

| Conferência | Resultado |
| --- | --- |
| 25 casos de navegador (17 de avisos, 4 de pareamento, 2 de borda e 2 da releitura depois do `409`), 1280x800 | 25 como esperado |
| Os mesmos 25 casos, 390x844 | 25 como esperado, sem rolagem lateral nos 17 de avisos |
| Controle: os mesmos 25 casos sem a mudança, 1280x800 | O defeito aparece em 18. Os outros 7 já estão certos hoje |
| Os 160 testes atuais de `tests/unit/test_frontend_*.py`, sem edição | Passaram |
| `tests/integration/test_fullstack_e2e.py`, sem edição | 12 passaram; 1 pulado, que precisa dos modelos reais |
| `verify-frontend-static.ps1` e `ruff` | Passaram |
| Os 27 testes de navegador atuais da Onda 4 e da `F2` (`test_frontend_wave4_browser.py` e `test_frontend_ai_minutes_browser.py`), sem edição | Passaram |

**Não rodei** a suíte completa nessa cópia. Isso confere o desenho e não substitui a bateria do Dev e do QA.

## 6. Riscos

| Risco | O que protege |
| --- | --- |
| **Passo mais arriscado:** a ordem das respostas em `handleRegenerate` | Trechos exatos da 4.3, literais da 4.5 e os testes de navegador da Onda 4 e da `F2` |
| CI cortado pelo limite de 15 min no A0 ou na A1 | Decisão do André (seção 2). Run cortado não é teste falho, mas também não é CI verde: sem merge |
| Aviso esperar para sempre | Todo diálogo do app fecha com `close()`, que dispara o evento; o Esc também |
| Dois pedidos pendentes com um diálogo aberto | Aparece o último, como já acontece com qualquer aviso |
| A A1 alterar ou remover um comportamento já entregue pela `F2` | Seções 4.2, 4.3 e 4.5; os 27 testes de navegador atuais rodam sem edição (seção 5.3) |
| Conflito futuro na linha 3 do `README.md` e no `Docs/PRIVACY.md`, quando esta linha se juntar com `sandbox/demo-e-acabamento-ui` | As três frases da #148 são as mesmas nas duas. Na união, manter a frase da #148 **e** a frase da ata com IA. O teste da frase exata acusa se uma se perder |
| Troca futura do `onnxruntime` tornar a frase falsa | O teste de versões falha e pede nova conferência |

Alternativas descartadas: ver a `spec.md`. Três PRs, um por issue, foi descartado pela razão da seção 3.

## 7. Rollback

Um comando, num PR para a sandbox:

```powershell
git revert -m 1 <merge-da-A1>
```

No mesmo PR, `CACHE_NAME` recebe um número **novo** (por exemplo, `v11`), nunca o `v9`, senão o celular continua com a versão desfeita. Não há dado, banco nem configuração a restaurar.

## 8. Reconferência para o G3

**Conferido em `b5ccefdd`:**

| Item | Resultado |
| --- | --- |
| Linhas de `app.js` | `clearAlert` 272; `pairWithTicket` 954; `ensurePaired` 1033; `handleReprocess` 1924; `handleRegenerate` 2064; `recoverRegenerate` 2194 |
| O que a `F2` já resolveu | Espera do `/health` em gerar e reprocessar, e releitura da ata depois do `409`. A A1 não refaz |
| O que a `F2` trouxe de novo para a A1 | A saída calada depois da releitura (4.3, item 3). Cabe na spec (RF-01 e RF-02), com o texto N1; a spec não muda |
| Linhas dos textos | `index.html` 8, `manifest.webmanifest` 5, `sw.js` 3, `README.md` 3, `PRIVACY.md` 48 e 71 |
| Cache | `v9`, com o teste e o docstring iguais. A A1 usa `v10` |
| Textos da #148 | Só em `sandbox/demo-e-acabamento-ui`; a A1 escreve (tabela do início, item 3) |
| Correção da #158 | Já na `sandbox/ata-ia-assinatura` |
| Versões | `onnxruntime` 1.32.0 e `sherpa-onnx` 2.0.4 no `uv.lock` e no `PRIVACY.md`. A conferência do CA-148.4 continua valendo |
| Conflitos do A0 | Nenhum, simulado com esta sandbox e com esta branch |
| CI desta sandbox | Autorizado; vem no A0 |

**Aberto, fora deste plano:** o limite de 15 min do CI (seção 2). Não impede o G3; pode impedir o CI verde do A0 e da A1.

O plano está pronto para o G3. O PR continua em draft.
