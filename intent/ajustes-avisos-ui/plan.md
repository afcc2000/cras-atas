# Plano (G3): Ajustes de avisos e texto da UI (`ajustes-avisos-ui`)

> **RASCUNHO. Não aprovar ainda.** A versão final sai depois do merge da `F2` (#105, PR #159). A seção 8 lista o que será reconferido.

| Campo | Valor |
| --- | --- |
| Issue | #161 (`Refs #133, #147, #148`) |
| Spec aprovada (G2) | [`spec.md`](spec.md), PR #166, merge `9548a40f89f6066b813c4eca0b9fd8de8118662d` |
| Código lido | `F2`, PR #159 @ `192ebe3f8b91a1d5c4dd64d695d86012c8ba128b` |
| Risco, esforço, WSJF | baixo, 2, 3.50 |
| Data e autoria | 24/12/2026, Arquiteto (IA), para aprovação no G3 |

**Em uma frase:** um sync mecânico e depois **uma só fatia**, num só PR, com os três ajustes e os testes.

Quem implementa precisa deste arquivo, da `spec.md` e do `spec-kit.yaml`. **Texto de tela: copiar da spec, da tabela N1 a N10, sem mudar palavra.** Se algo não bater com o código, pare e devolva ao Maestro.

### Spec × código e decisões depois da spec

| # | Ponto | Como o plano resolve |
| --- | --- | --- |
| 1 | A spec pedia o ok do Maestro para o `manifest.webmanifest` | **Aprovado pelo Maestro em 24/12/2026.** A `description` recebe a mesma frase do CA-148.1, nesta fatia, com teste estático |
| 2 | A spec diz que os testes `U` rodam no CI | Os dois tipos rodam: o workflow executa `tests/unit` e `tests/integration`, e o teste de navegador é obrigatório lá. Só falta o CI monitorar esta sandbox (seção 2) |
| 3 | A correção de telemetria (#158) e os textos dos CA-148.3 a 148.5 estão indo antes para `sandbox/demo-e-acabamento-ui` | Depois do sync, **conferir, não refazer**: se a frase exata já estiver lá, a fatia só acrescenta o teste. Se estiver diferente da frase do intent, parar e avisar o Maestro |

## 1. Arquivos que mudam

**Fora desta lista, não mexe.**

| Caminho | Ação | O que muda |
| --- | --- | --- |
| `frontend/js/app.js` | alterado | Três funções novas e cinco pontos ajustados (seção 4) |
| `frontend/index.html` | alterado | Só a `meta description` (linha 8) |
| `frontend/manifest.webmanifest` | alterado | Só a `description` (linha 5) |
| `frontend/sw.js` | alterado | `CACHE_NAME` (linha 3): `v9` para `v10` |
| `README.md` | alterado ou só conferido | Linha 3 (CA-148.3) |
| `Docs/PRIVACY.md` | alterado ou só conferido | Frase do CA-148.4 depois do parágrafo que linka o documento da Microsoft; frase do CA-148.5 em "Eventos que não ocorrem automaticamente" |
| `tests/unit/test_frontend_shell_cache.py` | alterado | `EXPECTED_CACHE_NAME` e a sequência no docstring ("ajustes = v10") |
| `tests/unit/test_frontend_avisos.py` | novo | Testes estáticos |
| `tests/integration/test_frontend_alerts_browser.py` | novo | Testes de navegador |

Não mudam: `views.js`, `ai-text.js`, `api.js`, CSS, backend, `pyproject.toml`, `uv.lock`, `browser_harness.py` e os demais testes. **Se um teste que já existe quebrar, o erro é do código novo:** não edite o teste.

## 2. Ordem do trabalho

1. **Sync (A0)**, depois do merge da `F2`: branch `integ/ajustes-ata-ia-sync-<data>`, `git merge --no-ff origin/sandbox/ata-ia-assinatura`, PR para `sandbox/ajustes-avisos-ui`. Conflito esperado só em `Docs/STATE.md` e `intent/BACKLOG.md`: manter os dois lados.
2. **G3 final:** o Arquiteto reconfere as citações e tira o "RASCUNHO".
3. **Fatia única (A1):** testes novos primeiro, falhando pelo motivo certo; depois `app.js`; depois os textos; o cache por último.
4. Revisor, QA, merge e G4.

**Não espera a `Q2` nem a `M1`.** O visual (#115) começa depois da A1.

**Dependência externa:** o CI não monitora `sandbox/ajustes-avisos-ui`, e a autorização para mudar `.github/` está com o André. Nenhuma fatia deste plano toca em `.github/`. Sem essa mudança, Dev e QA rodam a bateria completa da seção 5 e colam o resultado no PR.

**Número do cache:** `v10` vale se a sandbox estiver em `v9` quando a A1 abrir. Se não estiver, use o seguinte ao que estiver lá e avise no PR. Nunca reuse um número.

## 3. Fatias

| Fatia | Arquivos | Depende de | Risco | Perfil |
| --- | --- | --- | --- | --- |
| **A0** Sync | merge da `sandbox/ata-ia-assinatura`, sem edição própria | `F2` mergeada | baixo | padrão (Dev-2 ou Dev-3) |
| **A1** Avisos, pareamento e textos | todos os da seção 1 | A0 e G3 final | baixo | padrão (**Dev-2 ou Dev-3**) |

Uma fatia só porque a #133 e a #147 mexem no mesmo arquivo, a #148 é só texto e tudo usa um único número de cache. Dividir criaria três filas de revisão para cerca de 100 linhas de código.

## 4. Contratos da A1 (`frontend/js/app.js`)

As linhas são do `192ebe3f`. Os trechos abaixo foram montados numa cópia local descartável e passaram nos testes estáticos atuais que leem essas funções e nos casos da seção 5.

### 4.1. Funções novas, logo depois de `clearAlert` (linha 265)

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

### 4.2. `handleReprocess` (linha 1895)

1. A guarda da saúde vira `if (!(await ensureHealth()) || !isCurrentMeeting(meeting.id)) { return; }`.
2. No `catch`: com `!isCurrentMeeting(meeting.id)`, `showMeetingAlert(meetingFailureText("reprocess", meeting.title, error))`. Senão, o `showAlert` de hoje, igual.

### 4.3. `handleRegenerate` (linha 2030)

1. Logo depois da guarda da saúde, **antes** do diálogo: `const { title } = state.detail.meeting;` e `const before = state.detail.minutes;`. Remova o `const before` de depois do diálogo.
2. No `409 minutes_edited`, a guarda que hoje só faz `return` vira:

   ```js
   if (!isCurrentMeeting(meetingId) || !state.detail || document.querySelector("dialog[open]")) {
     showMeetingAlert(meetingFailureText("regenerate", title, error));
     return;
   }
   ```

3. **Antes** da guarda `if (!isCurrentMeeting(meetingId) || !state.detail) { return; }` que vem depois do envio:

   ```js
   if (result.outcome === "kept" && !isCurrentMeeting(meetingId)) {
     showMeetingAlert(meetingKeptText(title, result.ai_error));
     return;
   }
   ```

   O bloco `if (result.outcome === "kept") {` que já existe continua onde está.
4. No último `catch`:
   - depois de `await recoverRegenerate(meetingId, before, error);`, se `!isCurrentMeeting(meetingId)`, mostrar o N6 com `showMeetingAlert`;
   - antes do ramo de `ai_busy` e `minutes_changed`, um ramo novo `else if (!isCurrentMeeting(meetingId))` com `showMeetingAlert(meetingFailureText("regenerate", title, error))`;
   - os ramos com A na tela ficam iguais.

`recoverRegenerate`, `keepOpenEditor` e `replaceMinutesPrompt` não mudam.

### 4.4. `ensurePaired` (linha 1004) e `pairWithTicket` (linha 925)

- `ensurePaired`: `let confirmed = false;` antes do `try`; `confirmed = true;` logo depois de `state.paired = true;`; `return confirmed;` no fim; o retorno antecipado vira `return false;`. O resto não muda: só o `401` zera `state.paired`, e o modo `quiet` continua sem `showAlert` nem `clearAlert`.
- `pairWithTicket`: `const confirmed = await ensurePaired({ quiet: true });` e a condição passa a começar por `confirmed`, no lugar de `state.paired`.

### 4.5. Literais que os testes atuais prendem

Não renomeie nem reformate:

- `async function ensurePaired({ quiet = false } = {}) {`, `await ensurePaired({ quiet: true })`, `dom.alert.dataset.source === "pair-ticket"` e `clearAlert()`;
- as 4 ocorrências de `replaceMinutesPrompt(`, as 2 de `views.confirmWithDialog(` em `handleRegenerate` e a única em `handleReprocess`;
- `error.status !== 409 || error.code !== "minutes_edited"` e os 2 envios de `regenerateMinutes`, com `force` só no segundo;
- `showAlert(keptMinutesText(aiProvider(), result.ai_error));`, `await recoverRegenerate(meetingId, before, error);` e `showAlert(errorMessage(failure, "Não foi possível gerar a ata."));`;
- nada de `state.editing` nos últimos `catch`, e o HTML de `#app-alert` como está.

## 5. Testes que provam

### 5.1. Navegador: `tests/integration/test_frontend_alerts_browser.py`

Aproveite `browser_harness`, `COMMON_JS` e `AiMockApi`, **sem editar nenhum deles**. Uma subclasse de `AiMockApi` só acrescenta `POST /auth/pair` com `200`. Rode em 390x844 e 1280x800, com **no máximo 3 casos por abertura do navegador** (o limite do harness é 30 s).

| RF | Teste | Resultado esperado |
| --- | --- | --- |
| RF-01, 02, 04 | `test_late_failure_names_its_meeting`: pedido de A retido, abrir a B, editar e digitar, soltar a resposta. Casos N1 a N10; N7 com `500`, `404` e `429`; N1 também no Histórico | Texto exato em `#app-alert`; rota da B; editor aberto com o texto digitado; nenhum diálogo; um envio, sem `force`; sem rolagem lateral |
| RF-03 | `test_conflict_waits_for_the_open_dialog`: "Excluir definitivamente" aberto e chega o `409`. Cancelar e confirmar | Diálogo igual e aviso oculto enquanto ele está aberto. Cancelar: N1. Confirmar: um `DELETE`, sem aviso. Nunca `force` |
| RF-05 | `test_success_elsewhere_stays_silent`: sucesso e `fallback` de A com a B aberta | Sem aviso; editor da B intacto |
| RF-05 | `test_dialogs_follow_the_meeting_on_screen`: `/health` retido, reprocessar A, abrir a B, soltar; e voltar no navegador com o diálogo de gerar aberto e confirmar, com resposta `500` | Primeiro: nenhum diálogo e nenhum envio. Segundo: um envio, N7, nenhum `TypeError` |
| RF-06 | `test_pairing_link_only_confirms_with_the_server`: as quatro linhas da tabela do D3, com `auth_required: true` | Aviso e anúncio exatos. Com a rede caída, "já está pareado" nunca é escrito |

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
uv run ruff check backend tests
uv run pytest tests/unit tests/integration -m "not ml_e2e" -q
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-frontend-static.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-hygiene.ps1
```

Esperado: tudo verde. No PR, mostre também que os testes de navegador novos **falham** sem a mudança do `app.js`.

### 5.4. O que já foi visto neste rascunho

Numa cópia local do `192ebe3f`, com os trechos da seção 4:

- os 23 casos de navegador (17 de avisos, 4 de pareamento, 2 de borda) deram o resultado esperado, incluindo os textos N1 a N10, em 1280x800 e em 390x844;
- os 27 testes estáticos atuais de `replace_minutes`, `ai_minutes`, `wave4_finish`, `wave3_integration` e `shell_cache` passaram sem edição, e também os 2 de navegador da Onda 4 sobre diálogo aberto e resposta atrasada e os 8 de `test_frontend_ai_minutes_browser.py` (`F2`);
- com o `app.js` atual, os 9 casos usados como controle mostraram o defeito, incluindo "já está pareado" com a rede caída.

Isso confere o desenho. Não substitui a bateria do Dev e do QA.

## 6. Riscos

| Risco | O que protege |
| --- | --- |
| **Passo mais arriscado:** a ordem das respostas em `handleRegenerate` | Seção 4.3, literais da 4.5 e os testes de navegador da Onda 4 e da `F2` |
| Aviso esperar para sempre | Todo diálogo do app fecha com `close()`, que dispara o evento; o Esc também |
| Dois pedidos pendentes com um diálogo aberto | Aparece o último, como já acontece com qualquer aviso |
| Conflito com a correção de telemetria que chega por outra sandbox | "Conferir, não refazer", com teste da frase exata |
| Troca futura do `onnxruntime` tornar a frase falsa | O teste de versões falha e pede nova conferência |

Alternativas descartadas: ver a `spec.md`. Três PRs, um por issue, foi descartado pela razão da seção 3.

## 7. Rollback

Um comando, num PR para a sandbox:

```powershell
git revert -m 1 <merge-da-A1>
```

No mesmo PR, `CACHE_NAME` recebe um número **novo** (por exemplo, `v11`), nunca o `v9`, senão o celular continua com a versão desfeita. Não há dado, banco nem configuração a restaurar.

## 8. Reconferir antes do G3 final

1. `F2` mergeada: SHA do merge e diferença do `app.js` em relação ao `192ebe3f`.
2. Linhas citadas nas seções 1 e 4 e a lista da 4.5.
3. Número do cache na sandbox depois do A0.
4. O que já veio pronto da #148 e da #158 pela `sandbox/demo-e-acabamento-ui`.
5. Versão do `onnxruntime` no `uv.lock`: a conferência do CA-148.4 vale para a 1.32.0.
6. Resposta do André sobre o CI desta sandbox.
7. `base_sha`, `locked_at` e `status` do `spec-kit.yaml`.
