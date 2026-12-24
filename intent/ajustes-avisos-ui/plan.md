# Plano (G3): Ajustes de avisos e texto da UI (`ajustes-avisos-ui`)

> **NÃO APROVAR AINDA.** Só falta o que depende do merge da `F2` (#105, PR #159): o SHA, os trechos de `app.js` que a revisão dela vai mudar (seções 4.2, 4.3 e 4.5) e a troca de status. O resto está conferido. Lista na seção 8.

| Campo | Valor |
| --- | --- |
| Issue | #161 (`Refs #133, #147, #148`) |
| Spec aprovada (G2) | [`spec.md`](spec.md), PR #166, merge `9548a40f89f6066b813c4eca0b9fd8de8118662d` |
| Código lido | `F2`, PR #159 @ `e9eb1a076cfbe1b4765ab579e044ead28f9a264b`. O head ainda vai mudar: a revisão pediu correções em `app.js` |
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
| `frontend/js/app.js` | alterado | Três funções novas e cinco pontos ajustados (seção 4) |
| `frontend/index.html` | alterado | Só a `meta description` (linha 8) |
| `frontend/manifest.webmanifest` | alterado | Só a `description` (linha 5) |
| `frontend/sw.js` | alterado | `CACHE_NAME` (linha 3): `v9` para `v10` |
| `README.md` | alterado | Linha 3 (CA-148.3): trocar só "sem GPU NVIDIA, CUDA, conta de nuvem ou telemetria". O começo da linha e a frase final sobre a ata com IA ficam |
| `Docs/PRIVACY.md` | alterado | **CA-148.4:** parágrafo novo logo depois da linha 48, na seção "Telemetria do ONNX Runtime". **CA-148.5:** na linha 71, fim da seção "Pareamento, CORS e dados guardados no navegador", trocar só a frase "O aplicativo não foi projetado para enviar dados a serviços de publicidade, analytics ou telemetria."; as frases vizinhas (ata com IA e Service Worker) ficam |
| `tests/unit/test_frontend_shell_cache.py` | alterado | `EXPECTED_CACHE_NAME` e a sequência no docstring ("ajustes = v10") |
| `tests/unit/test_frontend_avisos.py` | novo | Testes estáticos |
| `tests/integration/test_frontend_alerts_browser.py` | novo | Testes de navegador |

Linhas do `README.md` e do `PRIVACY.md`: as da sandbox já com o A0 (`2d24b1c3`). As demais: `e9eb1a07`.

Não mudam: `views.js`, `ai-text.js`, `api.js`, CSS, backend, `pyproject.toml`, `uv.lock`, `browser_harness.py` e os demais testes. **Se um teste que já existe quebrar, o erro é do código novo:** não edite o teste.

## 2. Ordem do trabalho

1. **Sync (A0)**, depois do merge da `F2`: branch `integ/ajustes-ata-ia-sync-<data>`, `git merge --no-ff origin/sandbox/ata-ia-assinatura`, PR para `sandbox/ajustes-avisos-ui`. Hoje o merge não dá conflito, nem com a `sandbox/ata-ia-assinatura` (`2d24b1c3`) nem com a `F2` (`e9eb1a07`). Se aparecer em `Docs/STATE.md` ou `intent/BACKLOG.md`, manter os dois lados. Em qualquer outro arquivo, parar e avisar o Maestro.
2. **G3 final:** o Arquiteto fecha a seção 8 sobre o merge da `F2`. Não precisa esperar o A0.
3. **Fatia única (A1):** testes novos primeiro, falhando pelo motivo certo; depois `app.js`; depois os textos; o cache por último.
4. CI verde, QA, depois Revisor, merge do André e G4.

**Não espera a `Q2` nem a `M1`.** O visual (#115) começa depois da A1.

**CI:** resolvido. O `ci.yml` que monitora `sandbox/ajustes-avisos-ui` está na `sandbox/ata-ia-assinatura` (PR #170, autorizado pelo André) e vem no A0, cujo próprio PR já roda o CI. Nenhuma fatia deste plano edita `.github/`. Se o CI não rodar na A1, parar e avisar o Maestro.

**Número do cache:** `v10` vale se a sandbox estiver em `v9` quando a A1 abrir. Se não estiver, use o seguinte ao que estiver lá e avise no PR. Nunca reuse um número.

## 3. Fatias

| Fatia | Arquivos | Depende de | Risco | Perfil |
| --- | --- | --- | --- | --- |
| **A0** Sync | merge da `sandbox/ata-ia-assinatura`, sem edição própria | `F2` mergeada | baixo | padrão (Dev-2 ou Dev-3) |
| **A1** Avisos, pareamento e textos | todos os da seção 1 | A0 e G3 final | baixo | padrão (**Dev-2 ou Dev-3**) |

Uma fatia só porque a #133 e a #147 mexem no mesmo arquivo, a #148 é só texto e tudo usa um único número de cache. Dividir criaria três filas de revisão para cerca de 100 linhas de código.

## 4. Contratos da A1 (`frontend/js/app.js`)

As linhas são do `e9eb1a07` e mudam quando a `F2` for corrigida: **vale o nome da função.** Os trechos abaixo foram montados numa cópia local descartável e passaram nos testes estáticos atuais que leem essas funções e nos casos da seção 5.

**Em aberto até o SHA novo da `F2`: 4.2, 4.3 e os literais de gerar e reprocessar da 4.5.** A [revisão da `F2`](https://github.com/afcc2000/cras-atas/pull/159#pullrequestreview-6498575268) pediu mudanças nestes pontos:

- gerar e reprocessar quando o `/health` ainda não respondeu (`handleReprocess`, `handleRegenerate`);
- o consentimento de gravação na mesma situação: a A1 não mexe nele, mas as linhas mudam;
- o `before` de `handleRegenerate`, que pode estar velho quando um `409` é seguido de queda de conexão.

O comportamento pedido pela spec (N1 a N10) não depende dessas mudanças. O que pode mudar é o lugar exato de cada trecho.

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

### 4.2. `handleReprocess` (linha 1895), em aberto

1. **Conferir, não refazer.** A `F2` já sai da função quando a pessoa foi para outra reunião durante a espera do `/health`, e já lê `detail` depois da espera.
2. No `catch`: com `!isCurrentMeeting(meeting.id)`, `showMeetingAlert(meetingFailureText("reprocess", meeting.title, error))`. Senão, o `showAlert` de hoje, igual.

### 4.3. `handleRegenerate` (linha 2032), em aberto

1. Logo depois da guarda da saúde, **antes** do diálogo: `const { title } = state.detail.meeting;` e `const before = state.detail.minutes;`. Remova o `const before` de depois do diálogo. Se a `F2` passar a reler a reunião antes do segundo envio, `before` segue o que ela fizer; o `title` continua lido aqui.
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

Todos presentes em `e9eb1a07`, com as quantidades abaixo. Não renomeie nem reformate:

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
| RF-05 | `test_generate_dialog_survives_going_back`: voltar no navegador com o diálogo de gerar aberto e confirmar, com resposta `500` | Um envio, N7, nenhum `TypeError` |
| RF-06 | `test_pairing_link_only_confirms_with_the_server`: as quatro linhas da tabela do D3, com `auth_required: true` | Aviso e anúncio exatos. Com a rede caída, "já está pareado" nunca é escrito |

- **Já coberto pela `F2`, não repetir:** `/health` retido, reprocessar A e abrir a B (`test_reprocess_waiting_for_health_stays_with_its_meeting`).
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

### 5.4. O que já foi visto

Em cópias locais descartáveis, com os trechos da seção 4:

| Conferência | `192ebe3f` | `e9eb1a07` | SHA novo da `F2` |
| --- | --- | --- | --- |
| 23 casos de navegador (17 de avisos, 4 de pareamento, 2 de borda), 1280x800 | ok | ok | falta |
| Os mesmos 23 casos, 390x844 | ok | não repetido | falta |
| 27 testes estáticos atuais (`replace_minutes`, `ai_minutes`, `wave4_finish`, `wave3_integration`, `shell_cache`), sem edição | ok | ok | falta |
| 2 de navegador da Onda 4 e os 8 de `test_frontend_ai_minutes_browser.py` | ok | não repetido | falta |
| 9 casos de controle com o `app.js` sem a mudança: o defeito aparece | ok | não repetido | falta |

Entre os dois SHAs, o código do app só mudou em `handleReprocess`. A suíte completa não foi rodada. Isso confere o desenho e não substitui a bateria do Dev e do QA.

## 6. Riscos

| Risco | O que protege |
| --- | --- |
| **Passo mais arriscado:** a ordem das respostas em `handleRegenerate` | Seção 4.3, literais da 4.5 e os testes de navegador da Onda 4 e da `F2` |
| Aviso esperar para sempre | Todo diálogo do app fecha com `close()`, que dispara o evento; o Esc também |
| Dois pedidos pendentes com um diálogo aberto | Aparece o último, como já acontece com qualquer aviso |
| A `F2` mudar `app.js` antes do merge | Seções 4.2, 4.3 e 4.5 em aberto; a seção 8 repete as conferências no SHA novo |
| Conflito futuro na linha 3 do `README.md` e no `Docs/PRIVACY.md`, quando esta linha se juntar com `sandbox/demo-e-acabamento-ui` | As três frases da #148 são as mesmas nas duas. Na união, manter a frase da #148 **e** a frase da ata com IA. O teste da frase exata acusa se uma se perder |
| Troca futura do `onnxruntime` tornar a frase falsa | O teste de versões falha e pede nova conferência |

Alternativas descartadas: ver a `spec.md`. Três PRs, um por issue, foi descartado pela razão da seção 3.

## 7. Rollback

Um comando, num PR para a sandbox:

```powershell
git revert -m 1 <merge-da-A1>
```

No mesmo PR, `CACHE_NAME` recebe um número **novo** (por exemplo, `v11`), nunca o `v9`, senão o celular continua com a versão desfeita. Não há dado, banco nem configuração a restaurar.

## 8. Reconferência para o G3 final

**Já conferido:**

| Item | Resultado |
| --- | --- |
| Linhas dos textos | `index.html` 8, `manifest.webmanifest` 5, `sw.js` 3, `README.md` 3, `PRIVACY.md` 48 e 71 |
| Cache | `F2` em `v9`, com o teste e o docstring iguais. A1 usa `v10` |
| Textos da #148 | Só em `sandbox/demo-e-acabamento-ui`; a A1 escreve (tabela do início, item 3) |
| Correção da #158 | Já na `sandbox/ata-ia-assinatura` |
| Versões | `onnxruntime` 1.32.0 e `sherpa-onnx` 2.0.4 no `uv.lock` e no `PRIVACY.md`. A conferência do CA-148.4 continua valendo |
| CI desta sandbox | Autorizado; vem no A0 |
| Conflitos do A0 | Nenhum hoje |

**Falta, tudo preso ao merge da `F2`:**

1. SHA do merge e diferença do `app.js` em relação ao `e9eb1a07`.
2. Linhas da seção 4, trechos da 4.2 e da 4.3 e literais da 4.5.
3. Repetir as conferências da seção 5.4.
4. `code_read_at`, `base_sha`, `locked_at` e `status` do `spec-kit.yaml`, e `Docs/STATE.md`.
5. Tirar o aviso do topo e pedir o G3.
