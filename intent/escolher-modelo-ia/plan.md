# Plano de implementação (G3): Escolher o modelo da ata, etapa 1 (Claude)

- **Slug:** `escolher-modelo-ia` · **Issue:** [#263](https://github.com/afcc2000/cras-atas/issues/263)
- **Spec:** [`spec.md`](spec.md) · **ADR:** [ADR-0022](../../Docs/adr/0022-modelo-da-ata-escolhido-pelo-app.md) · **Spec-kit:** [`spec-kit.yaml`](spec-kit.yaml)
- **Base lida:** `sandbox/visual-liquid-glass` @ `789de9e84fdbe25f73d367d3817cfd6dd32e96ea`. Números de linha e nomes abaixo são dessa base.
- **Data:** 2026-12-31 · **Autor:** Arquiteto

> Este plano foi escrito no mesmo PR da spec (PA-8). **Só vale se a spec for aceita como está.** Este plano cobre a etapa 1. A etapa 2 (ChatGPT) está na [seção 12 do plano da ata](../ata-ia-assinatura/plan.md#12-emenda-g3-02012027-chatgpt-sem-ferramentas-e-escolha-de-modelo), fatia `I4`, e só começa depois do isolamento do ChatGPT ([ADR-0025](../../Docs/adr/0025-chatgpt-em-thread-isolada-do-app-server.md)).
>
> **Emenda 1 (2026-12-31):** entram na lista arquivos que comparam resposta, colunas, log ou relatório inteiros. **M1:** `test_ai_only_minutes.py` e `local.json` (passos 8 e 9), conferidos em `feat/escolher-modelo-m1` @ `fa13c52`. **M2:** `test_ai_minutes_flow.py` e `test_ai_minutes_e2e.py` (passo 11), achados com um protótipo descartável da M2. Também entra na tabela Textos o aviso de escolha salva (M3). Spec, contratos e critérios não mudam.

## Regras que valem em todas as fatias

Valem para M1, M2 e M3. A etapa 2 segue o [plano da ata, seção 12](../ata-ia-assinatura/plan.md#12-emenda-g3-02012027-chatgpt-sem-ferramentas-e-escolha-de-modelo).

1. **O caminho do ChatGPT não muda.** Não editar `codex_call_args`, `_call_codex`, `_CodexWatcher`, `classify_message`, `MESSAGE_TABLE`, o login nem o `app-server`. O cartão do ChatGPT não ganha nada.
2. Nada decide a PA-1.
3. Nenhum argumento atual sai da chamada. O único argumento novo é `--model`, como item separado, sem shell.
4. Só CLI falso (`tests/fixtures/fake_ai_cli.py`) e dados fictícios. Nenhuma chamada a provedor real.
5. Log sem nome de modelo. O valor do `.env` não aparece em Ajustes, erro nem log.
6. Não mudar `AIStatus`, o texto do aviso de consentimento nem `CRAS_AI_CLAUDE_LOGIN`.
7. `Docs/STATE.md` pode receber a nota de andamento da fatia, fora da lista e da contagem de arquivos (a M1 e a M3 já a anotam). No conflito, merge da base e manter as duas notas.

## Contratos (valem para M1, M2 e M3)

### Constantes e funções em `services/ai/contracts.py` (M1)

```python
MODEL_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}(\[1m\])?")   # usar sempre fullmatch
CLAUDE_ALIASES = ("opus", "sonnet", "haiku")
MODEL_OPTIONS = {("claude", "2.1.332"): CLAUDE_ALIASES}

def model_options(profiles, provider) -> tuple[str, ...]:
    """() se o perfil não for ExperimentalProfile ou a versão exata não estiver na tabela."""

def stored_model_name(value: str | None) -> str | None:
    """None para vazio, mais de 128 caracteres, espaço ou controle, ou cara de caminho:
    contém '\\', começa por '/', '~' ou '.', ou por letra de unidade ('X:'). Senão, o valor."""

class ConnectorError(Exception):
    def __init__(self, code, *, model_unavailable: str | None = None) -> None:
        ...  # self.model_unavailable = model_unavailable; args continua só (code.value,)
```

### API (M1 declara em `schemas.py`; M2 preenche; M3 consome)

```jsonc
// GET /api/v1/ai, POST check, POST test, PUT model: cada item de providers[] (M2, services/ai/settings.py)
{ "model": null, "model_options": ["opus","sonnet","haiku"],
  "model_managed_by_env": false, "model_unavailable": null }
// ChatGPT na etapa 1: sempre null, [], false, null

// PUT /api/v1/ai/{provider}/model      corpo: {"model": "opus"} ou {"model": null}
// resposta: o mesmo AIStateOut de PUT /active

// MinutesOut:                 "model_requested": "default" | nome | null, "model_reported": nome | null
// MeetingDetailResponse:      "model_unavailable": nome | "default" | "env" | null
// MinutesRegenerateResponse:  "model_unavailable": nome | "default" | "env" | null
// Erro novo: ErrorCode.AI_MODEL_INVALID = "ai_model_invalid",
//            400, "Este modelo não está na lista. Atualize a tela."
```

### Textos (M3; a API devolve só códigos e nomes)

| Onde | Texto exato |
| --- | --- |
| Rótulo do seletor | `Modelo` |
| Primeira opção | `Padrão da conta` |
| Sob o seletor | `Nomes publicados pelo programa oficial. Sua conta ou assinatura pode não oferecer todos. O consumo da conta muda conforme o modelo.` |
| Sem permissão de gerenciar | `Modelo: {nome ou Padrão da conta}` |
| Aviso depois de salvar a escolha | `Modelo do {provedor}: {nome ou Padrão da conta}.` |
| Salvo fora da lista (opção) | `{nome} (não disponível nesta versão)` |
| `.env` (`model_managed_by_env`) | `Definido no arquivo de configuração do PC.` e, se `availability != "ready"`, ` No teste experimental, deixe a variável do modelo vazia.` |
| Indisponível, nome | `O modelo {modelo} não está disponível para esta conta ou assinatura. Escolha outro modelo ou Padrão da conta em Ajustes.` |
| Indisponível, `default` | `O modelo padrão desta conta não está disponível. Escolha um modelo em Ajustes.` |
| Indisponível, `env` | `O modelo definido no arquivo de configuração do PC não está disponível para esta conta ou assinatura.` |
| Outra falha `unavailable` com modelo escolhido no app | acrescentar `Se continuar, escolha outro modelo ou Padrão da conta.` |
| Rótulo da ata | `Gerada por {provedor}[ (em teste — qualidade não avaliada)] · {modelo}[, editada por você]` |
| `{modelo}` | `model_reported`; senão `padrão da conta` (se `default`); senão `modelo pedido: {model_requested}`; senão `modelo não registrado` |
| Serviço externo | o texto atual + ` · {modelo}` antes de `, editada por você` |
| Ata local ("Gerada no PC") | sem mudança |

Na tela da reunião, o texto de indisponível vem entre `A ata não foi gerada.` e `A transcrição está salva.`; na regeração que manteve a ata, seguido de `A ata atual ficou como está.`

## Arquivos que mudam

| Caminho | Situação | Fatia |
| --- | --- | --- |
| `backend/cras_atas/services/ai/contracts.py` | alterado | M1 |
| `backend/cras_atas/schemas.py` | alterado | M1 |
| `backend/cras_atas/db.py` | alterado | M1 |
| `backend/cras_atas/services/export.py` | alterado | M1 |
| `tests/unit/test_ai_contracts.py` | alterado | M1 |
| `tests/unit/test_db_and_lgpd.py` | alterado | M1 |
| `tests/unit/test_ai_model_db.py` | novo | M1 |
| `tests/unit/test_ai_only_minutes.py` | alterado, só as 3 trocas do passo 8 | M1 |
| `Docs/avaliacoes/ata-ia/local.json` | alterado, só por regeneração (passo 9) | M1 |
| `frontend/js/api.js` | alterado | M3 |
| `frontend/js/ai-settings.js` | alterado | M3 |
| `frontend/js/ai-text.js` | alterado | M3 |
| `frontend/js/views.js` | alterado | M3 |
| `frontend/js/app.js` | alterado | M3 |
| `frontend/css/app.css` | alterado, só se o seletor precisar | M3 |
| `frontend/sw.js` | alterado | M3 |
| `tests/unit/test_frontend_ai_model.py` | novo | M3 |
| `tests/unit/test_frontend_ai_minutes.py` | alterado | M3 |
| `tests/unit/test_frontend_ai_settings.py` | alterado, só se a estrutura do cartão quebrar | M3 |
| `tests/unit/test_frontend_shell_cache.py` | alterado | M3 |
| `tests/integration/test_frontend_ai_minutes_browser.py` | alterado | M3 |
| `tests/integration/test_frontend_visual_browser.py` | alterado, só se a conferência visual quebrar | M3 |
| `backend/cras_atas/services/ai/connector.py` | alterado | M2 |
| `backend/cras_atas/services/ai/runtime.py` | alterado | M2 |
| `backend/cras_atas/services/ai/settings.py` | alterado | M2 |
| `backend/cras_atas/routes/ai.py` | alterado | M2 |
| `backend/cras_atas/routes/meetings.py` | alterado | M2 |
| `backend/cras_atas/services/worker.py` | alterado | M2 |
| `backend/cras_atas/services/minutes.py` | alterado | M2 |
| `backend/cras_atas/logging_utils.py` | alterado | M2 |
| `backend/cras_atas/config.py` | alterado (só comentário) | M2 |
| `.env.example` | alterado (só comentário) | M2 |
| `Docs/ATA-COM-IA.md` | alterado | M2 |
| `Docs/PRIVACY.md` | alterado | M2 |
| `tests/unit/test_ai_model_choice.py` | novo | M2 |
| `tests/unit/test_ai_routes.py` | alterado | M2 |
| `tests/unit/test_ai_docs.py` | alterado | M2 |
| `tests/unit/test_ai_minutes_flow.py` | alterado, só a linha do passo 11 | M2 |
| `tests/integration/test_ai_minutes_e2e.py` | alterado, só os campos do passo 11 | M2 |

## Ordem do trabalho

1. **Leva 1:** M1 e M3 em paralelo (nenhum arquivo em comum).
2. Integrar M1. Sozinha ela não muda tela nem chamada: só acrescenta colunas, tabela e campos nulos.
3. **Leva 2:** M2, a partir da sandbox com **M1 e a R3 da #105 integradas**.
4. Integrar M2 e **depois** M3 (antes, a ata nova sairia como `modelo não registrado`). A M3 faz merge da base, sem rebase, e roda a suíte de novo.
5. G4 e QA sobre a sandbox. Depois o André confere no PC (PA-7).

## Fatias

| Fatia | Arquivos | Depende de | Risco | Perfil do Dev | Testes da fatia |
| --- | --- | --- | --- | --- | --- |
| **M1** banco e contratos | os 9 marcados M1 | nada | alto (migração) | sênior (Dev-1) | RF-02, RF-04, RF-05, RF-11 |
| **M2** chamada, API e docs | os 17 marcados M2 | M1 integrada **e** R3 da #105 integrada | alto (argv, permissão) | sênior (Dev-1) | RF-01, RF-03 a RF-05, RF-07 a RF-10, RF-12, RF-13 |
| **M3** tela | os 13 marcados M3 | contratos acima; integra depois da M2 | médio | padrão (Dev-2) | RF-06, RF-07, RF-09, RF-10 |

**Conflito com a fatia do #266 (R3, hoje com o Dev-1):** a R3 altera `config.py`, `.env.example`, `Docs/ATA-COM-IA.md`, `Docs/ACESSO-MOBILE.md`, `Docs/PRIVACY.md`, `README.md`, `test_auth_and_config.py`, `test_ai_routes.py` e `test_ai_docs.py`. A **M2 divide com ela** `config.py`, `.env.example`, `ATA-COM-IA.md`, `PRIVACY.md`, `test_ai_routes.py` e `test_ai_docs.py`, por isso espera a R3. **M1 e M3 não dividem arquivo com a R3** e podem andar já. O Dev-1 está na R3: se o Orquestrador quiser ganhar tempo, a M3 sai primeiro com o Dev-2 e a M1 entra quando o Dev-1 liberar.

## Passos por fatia

### M1: banco e contratos

1. `contracts.py`: acrescentar o que está em [Contratos](#contratos-valem-para-m1-m2-e-m3). `ConnectorError(code)` continua funcionando.
2. `schemas.py`: `MinutesOut.model_requested` e `model_reported`; `MeetingDetailResponse.model_unavailable`; `MinutesRegenerateResponse.model_unavailable` (todos `str | None = None`); `ErrorCode.AI_MODEL_INVALID` e a entrada em `AI_HTTP_ERRORS`.
3. `db.py`:
   - `SCHEMA_SQL`: em `minutes`, depois de `from_previous_transcript`, uma linha para cada: `model_requested TEXT`, `model_reported TEXT`, `model_stamp TEXT`. Em `meetings`, depois de `minutes_skip_reason`: `minutes_skip_model TEXT`.
   - `AI_SCHEMA_SQL`: `CREATE TABLE IF NOT EXISTS ai_model_choice (provider TEXT PRIMARY KEY, model TEXT NOT NULL, updated_at TEXT NOT NULL);`. Fica fora de `TABLES`, como `ai_settings`.
   - `init_db`: um `ALTER TABLE ... ADD COLUMN` por coluna, só se `PRAGMA table_info` não a mostrar. Os novos vêm **depois de todos os `ALTER` atuais**, na ordem do `SCHEMA_SQL`, para o banco migrado ficar com as colunas na mesma ordem de um banco novo. Sem `UPDATE`, sem `DROP`.
   - Métodos novos: `get_ai_model_choice(provider) -> str | None` e `set_ai_model_choice(provider, model | None)` (`None` apaga a linha).
   - `_write_minutes`: um só `ts = now_iso()` para `updated_at` e `model_stamp`. As três colunas entram no `INSERT` **e** no `ON CONFLICT DO UPDATE SET`. `model_requested` e `model_reported` vêm do `MinutesOut` recebido; assim a edição manual (`update_minutes`, que regrava a partir de `_minutes_out`) mantém o registro.
   - `_minutes_out`: devolve `model_requested` e `model_reported` só se `model_stamp` não for nulo e for igual a `updated_at`.
   - `update_speakers_and_propagate`: no `UPDATE minutes`, acrescentar `model_stamp = CASE WHEN model_stamp = updated_at THEN ? ELSE NULL END` com o mesmo `updated_at` novo (no SQLite, o lado direito lê os valores antigos).
   - `_detach_minutes`: sem mudança (não toca `updated_at`).
   - `_write_skip(..., model: str | None = None)`: sempre grava `minutes_skip_model` (nulo quando não informado). `save_pipeline_result(..., skip_model=None)` e `set_minutes_skip(..., skip_model=None)` repassam.
   - `get_meeting_detail`: `model_unavailable = row["minutes_skip_model"]` só se `minutes_skip_reason == "unavailable"`.
4. `export.py`: `model_requested` e `model_reported` no `exclude` de `render_minutes_json`.
5. `test_ai_contracts.py`: `_base_schema()` passa a filtrar também as quatro colunas novas (a contagem vai de 6 para 10 linhas); o teste de migração espera as três colunas novas no fim de `minutes` e o fim da linha antiga vira `(None, None, 0, 0, None, None, None)`; `test_http_errors_match_plan` ganha o código novo.
6. `test_db_and_lgpd.py`: `EXPECTED_COLUMNS` (`minutes_skip_model` no fim de `meetings`; as três no fim de `minutes`). Em `_legacy_mvp_schema` e `_wave2_database`, incluir `minutes_skip_model` na lista de linhas retiradas: a contagem passa a `-5` e `-4`, e as fatias da lista a `[:-5]` e `[:-4]`.
7. `test_ai_model_db.py`: `now_iso()` tem precisão de segundo. Para imitar a versão anterior regravando a ata, o teste põe um `updated_at` diferente à mão.
8. `test_ai_only_minutes.py`: só estas três trocas; o resto do arquivo, `OLD_SCHEMA` incluído, não muda.
   - `test_failed_regenerate_without_minutes_is_not_generated`: o dicionário esperado da resposta ganha `"model_unavailable": None`.
   - `test_old_database_migrates_without_changing_minutes`: `assert after == (*before, 0)` vira `assert after == (*before, 0, None, None, None)`.
   - No mesmo teste, `assert meeting[-2:] == (None, None)` vira `assert meeting[-3:] == (None, None, None)`. Esta **não falha sozinha** e é obrigatória: com a coluna nova no fim, o `[-2:]` deixaria de conferir `minutes_requested_provider`.
9. `Docs/avaliacoes/ata-ia/local.json`: só regravando, nunca à mão, depois dos passos 1 a 4:

   ```powershell
   uv run --locked python -c "from tests.unit.test_minutes_eval import write_local_report as w; w()"
   ```

   Diferença permitida: cada uma das 10 `por_caso[].saida` ganha `"model_requested": null` e `"model_reported": null` (`git diff --numstat`: `30 10`). Textos, métricas e `folha_cega` (da QA) ficam iguais. Com qualquer outra diferença, parar e devolver ao Arquiteto. `test_minutes_eval.py` não muda.

### M2: chamada, API e docs

1. `connector.py` (só o lado Claude):
   - `_run(..., extra_env=None)`: `env = {**child_env(...), **(extra_env or {})}`. Só `_call_claude` passa.
   - `self.reported_model = None` no construtor e no começo de `_call_claude`.
   - Antes de montar os argumentos: se `self._model` existe e `MODEL_NAME.fullmatch` falha → `ConnectorError(UNAVAILABLE, model_unavailable=self._model[:64])`, sem chamar o modelo.
   - Com modelo: `extra_env={"CLAUDE_CODE_DISABLE_MODEL_ACCESS_FALLBACK": "1"}`. Sem modelo: ambiente de hoje.
   - Sucesso: `used` = chaves `str` de `payload["modelUsage"]` (se for objeto). Se o modelo é um apelido, `used` não é vazio e nenhuma chave começa por `claude-{apelido}-` → `ConnectorError(UNAVAILABLE, model_unavailable=apelido)`. Senão, candidatas = chaves que passam no `fullmatch` (e, com apelido, da família); `reported_model` = a única candidata, ou `None`.
   - Falha: se o texto contém `is not available with the Claude Pro plan` → `UNAVAILABLE` + `model_unavailable`, **antes** de `classify_message`. Senão, `code = classify_message(text)`; se `code == UNAVAILABLE` e o texto contém `There's an issue with the selected model (` → o mesmo sinal. Nos outros casos, como hoje.
   - `model_unavailable` = `self._model or "default"`.
2. `runtime.py`:
   - `_model_for(provider, profiles) -> (nome | None, "default" | "app" | "env")`. Claude: `.env` preenchido → `env`; senão a escolha do banco: sem linha → `default`; fora de `model_options(profiles, "claude")` → `ConnectorError(UNAVAILABLE, model_unavailable=escolha[:64])`; senão `app`. ChatGPT: `.env` → `env`; senão `default` (**não lê a tabela**).
   - `_connector(provider, profiles, app_model=None)`: a regra da D10 (experimental + `.env` → `turned_off`) fica igual; o modelo passado é `configured_model or app_model` (na cópia do conector injetado, `... or connector._model`). `check` não passa `app_model` nem chama `_model_for`.
   - `_run_generate`: chamar `_model_for` **dentro** do `try`; guardar o conector numa variável. Falha com `model_unavailable`: se a origem é `env`, trocar o valor por `"env"`; **não** chamar `_save_status`. Sucesso: `model_requested` = `stored_model_name(getattr(conector, "_model", None))` quando o conector passou `--model`, senão `"default"` (os conectores falsos não têm `_model`); `model_reported` = `getattr(conector, "reported_model", None)`; ambos no `model_copy` que já marca `provider_experimental`.
   - `_run_test` devolve `(código, model_unavailable)`, com a mesma troca para `"env"`. `test`: com `model_unavailable`, devolve o objeto do provedor com `status=unavailable`, o sinal e `checked_at` da tentativa (`now_iso()`), **sem gravar**.
   - `set_model_choice(provider, model | None)`: grava pelo banco.
3. `services/ai/settings.py`: `AIProviderOut` ganha `model`, `model_options`, `model_managed_by_env`, `model_unavailable`; uma função única preenche os três primeiros para `build_state` e `_record`. ChatGPT: `None`, `[]`, `False`. Claude: `model_managed_by_env` = `ai_claude_model` preenchida; `model_options` = `[]` se `is_managed_by_env`, senão `model_options(...)`; erro ao ler a escolha → `None`. Novo `AIModelRequest(_Model): model: str | None` (chave obrigatória).
4. `routes/ai.py`: `PUT /{provider}/model`, nesta ordem:
   `_require_manage` → `_provider` → corpo (como `_turn_on_body`: 4096 bytes, `400`, sem ecoar) → `is_managed_by_env` ou (Claude e `.env`) → `409 ai_managed_by_env` → se `model` não é nulo: sem opções → `409 ai_not_available`; fora da lista → `400 ai_model_invalid` → gravar → `log_event(logger, "ai_model_changed", provider=..., origin=..., model_source="app" ou "default")` → `_state`.
5. `worker.py`: `_generate_minutes` devolve também `model_unavailable` (de `ConnectorError`), repassado em `save_pipeline_result(skip_model=...)`. No caminho de `AiEpochChangedError`, sem `skip_model`. Log `minutes_skipped` ganha `model_unavailable=<bool>`.
6. `routes/meetings.py`: `_regenerate_with_ai` devolve `(resultado, model_unavailable)`; `_save_skip` repassa; a resposta traz o campo (também em `kept`, sem gravar). Nenhuma rota de reunião aceita modelo.
7. `services/minutes.py`: em `_parse_response` do serviço externo, `model_requested = stored_model_name(self.settings.llm_model)` por `model_copy`.
8. `logging_utils.py`: `model_source` e `model_unavailable` em `SAFE_FIELDS`. **Não** passar modelo de IA no campo `model`.
9. `config.py`: o comentário sobre os modelos vira "O valor não aparece em Ajustes, erro nem log; a ata gerada registra o modelo pedido." `.env.example` (linha 75): mesmo sentido, e "vazio = escolha feita em Ajustes (Claude) ou padrão da conta".
10. `Docs/ATA-COM-IA.md`: onde escolher, opções, Padrão da conta, `.env`, modelo indisponível, o que a ata registra, ChatGPT sem seletor, e a conferência da PA-7. `Docs/PRIVACY.md`: nome do modelo guardado no PC, nada novo sai dele, e o celular com permissão pode trocar o modelo. `test_ai_docs.py`: `test_docs_describe_model_choice`.
11. Dois testes atuais comparam dicionários inteiros. Só estas mudanças; o resto dos arquivos não muda:
    - `test_ai_minutes_flow.py`, `test_fallback_logs_only_codes`: o dicionário esperado do log ganha `"model_unavailable": False`.
    - `test_ai_minutes_e2e.py`: `PROVIDER_KEYS` ganha `"model"`, `"model_options"`, `"model_managed_by_env"` e `"model_unavailable"`; em `test_status_flow_for_both_providers`, o `entry` esperado ganha `"model": None, "model_options": [], "model_managed_by_env": False, "model_unavailable": None` (perfil `ready` não tem opções).

### M3: tela

1. `api.js`: `setAiModel(provider, model, { signal })` → `PUT aiProviderPath(provider, "/model")`, `PC_ONLY_HEADERS`, corpo `{ model }`.
2. `ai-settings.js`: `normalizeProvider` aceita os quatro campos, com ausente = `null`, `[]`, `false`, `null`. Em `providerItem`, o bloco do modelo aparece **só pelos dados** (`!managed_by_env && (model_managed_by_env || model_options.length || model !== null)`), sem `if` por nome de provedor. `<label>` + `<select data-ai-action="model" data-ai-provider data-requires-server>`; sem `can_manage`, texto só de leitura. Ao trocar: chamar, `applyState` com a resposta; no erro, mostrar a mensagem e redesenhar com o valor anterior. `restoreFocus` passa a achar `select` também. `checkOrTest` mostra o texto de indisponível quando vier `model_unavailable`.
3. `ai-text.js`: textos da tabela; `minutesOriginText` com o sufixo; `minutesSkippedText`, `keptMinutesText` (e `meetingKeptText` em `app.js`) recebem `model_unavailable` e se há modelo escolhido no app (do estado de Ajustes carregado; sem estado, falso).
4. `views.js` e `app.js`: passar `detail.model_unavailable`; depois de regenerar, copiar `result.model_unavailable` para `state.detail`.
5. Nomes entram na tela por `textContent` (função `el`), nunca `innerHTML`.
6. `sw.js`: próximo número de cache livre (hoje `v42` → `v43`); acertar `test_frontend_shell_cache.py`.

## Testes que provam

Comandos, na raiz do repo (a CI usa os mesmos):

```powershell
uv run ruff check backend tests
uv run pytest tests/unit -m "not ml_e2e" -q
uv run pytest tests/integration -m "not ml_e2e" -q
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-hygiene.ps1
```

Esperado em toda fatia: tudo verde, sem teste pulado por causa da mudança.

| RF | Teste | Arquivo | Esperado |
| --- | --- | --- | --- |
| RF-01 | `test_default_choice_sends_no_model_flag` | `test_ai_model_choice.py` | `argv` igual ao de `claude_call_args(model=None)`; ambiente sem a variável nova; `model_requested="default"` |
| RF-01 | `test_chosen_alias_sends_model_and_disables_fallback` | idem | `--model sonnet` no fim do `argv`, variável `=1` |
| RF-02 | `test_model_options_pinned_to_exact_version` | `test_ai_model_db.py` | 3 opções só para Claude experimental `2.1.332`; `()` para outra versão, perfil não experimental e ChatGPT |
| RF-03 | `test_choice_survives_restart_and_applies_to_next` | `test_ai_model_choice.py` | novo `Database`/app lê a escolha; processar, gerar, regenerar e testar usam; ata anterior igual |
| RF-04 | `test_model_name_format_rejects_hostile_values` | `test_ai_model_db.py` | `-x`, `a b`, `opus\n`, 65 caracteres, `a;b`, `%X%`, `"` e vazio falham; `opus`, `claude-opus-5-5`, `opus[1m]` passam |
| RF-04 | `test_put_model_refusals_in_order_without_echo` | `test_ai_model_choice.py` | cada caso dá o código da ordem; a resposta não repete o valor enviado; nada gravado |
| RF-05 | `test_minutes_record_requested_and_reported` | idem | apelido com uma chave da família; com chave extra; padrão com uma e com duas chaves |
| RF-05 | `test_model_survives_edit_rename_and_detach` | `test_ai_model_db.py` | registro igual depois de editar, renomear falante e marcar transcrição anterior |
| RF-05 | `test_external_generator_records_requested_model` | `test_ai_model_choice.py` | nome comum gravado; valor com cara de caminho vira nulo |
| RF-06 | `test_minutes_origin_shows_model_or_not_recorded` | `test_frontend_ai_model.py` + navegador | os 4 sufixos; Claude, ChatGPT, serviço externo; ata local sem mudança |
| RF-07 | `test_model_unavailable_signals` (parametrizado) | `test_ai_model_choice.py` | os dois textos do plano Pro, o 404, salvo fora da lista e `.env` inválido: sinal certo, transcrição salva, ata anterior intacta, status do provedor igual |
| RF-07 | `test_login_limit_network_keep_their_codes` | idem | sem `model_unavailable` |
| RF-08 | `test_other_family_answer_is_discarded_once` | idem | ata descartada, **uma** execução `call`, escolha mantida |
| RF-09 | `test_put_model_permission_matrix` | idem | PC com `X-Cras-Local` aceita; sem ele `403`; celular com `ai_remote_control=False`, HTTP, outra origem, sem token e Funnel `403`; pareado válido aceita; excesso `429`. Todo caso passa `ai_remote_control=` explícito |
| RF-09 | `test_meeting_routes_refuse_model_field` | idem | regenerar e `PATCH` com `model` recusam |
| RF-10 | `test_env_model_wins_and_put_is_refused` | idem | `ready` + `.env`: usa o `.env`, `PUT` `409`, nenhuma resposta nem log traz o valor; experimental + `.env`: indisponível como hoje |
| RF-11 | `test_migration_is_additive_and_old_write_hides_model` | `test_ai_model_db.py` | banco do esquema anterior abre, conteúdo idêntico, segunda abertura igual; `UPDATE` sem selo → "não registrado"; exportação JSON sem os campos |
| RF-12 | `test_docs_describe_model_choice` | `test_ai_docs.py` | as frases sobre seletor, registro, `.env` e celular existem |
| RF-13 | `test_chatgpt_argv_and_env_unchanged_with_choice_row` | `test_ai_model_choice.py` | com linha `chatgpt` posta à mão no banco: `argv` = `codex_call_args(model=None)`, ambiente = `child_env("chatgpt")`, `PUT chatgpt` `409` |
| RF-13 | suítes atuais do conector, login e runtime | `tests/unit` | verdes sem editar teste do caminho ChatGPT |
| todos | `test_logs_have_no_model_name` | `test_ai_model_choice.py` | nenhum registro contém o apelido, `claude-` ou o valor do `.env` |
| RF-06, RF-10 | cenário de navegador do seletor | `test_frontend_ai_minutes_browser.py` | escolher, recarregar, ver a escolha; celular sem permissão só lê; `.env` mostra o aviso; ChatGPT sem seletor |

**Conferência no G4 (Revisor):** `git diff 789de9e..HEAD -- backend/cras_atas/services/ai/connector.py` não toca as funções da regra 1.

**Conferência do André no PC (PA-7), depois do G4, só com transcrição fictícia:** escolher cada opção que for usar, gerar, conferir o nome no rótulo; se uma opção for recusada pela conta, conferir se a mensagem é a de modelo indisponível. Sem isso a etapa 1 não é dada por aceita.

## Riscos

| Risco | Efeito | Contenção |
| --- | --- | --- |
| **Passo mais arriscado: M2 no conector e no runtime** (mesmo caminho que manda dado de reunião) | Argumento errado, isolamento mais fraco ou ChatGPT alterado | Testes de `argv`/ambiente idênticos, regra 1, revisão do diff |
| Migração do banco local | App não abre ou perde dado | Só `ADD COLUMN` e `CREATE TABLE IF NOT EXISTS`, teste partindo do esquema anterior, cópia do arquivo do banco antes de subir (app fechado) |
| Versão anterior regrava uma ata | Modelo antigo colado em ata nova | `model_stamp` |
| Valor vindo da tela vira argumento de processo | Injeção de opção | Só nomes da lista constante; `.env` passa pelo `fullmatch`; item separado, sem shell |
| Celular pareado troca o modelo (ligado por padrão depois da R3) | Muda o consumo da conta | Mesma permissão e limite de frequência de hoje; `CRAS_AI_REMOTE_CONTROL=false` |
| Texto de recusa real diferente dos dois sinais | Mensagem genérica em vez da específica | Sufixo "escolha outro modelo…" e conferência da PA-7 |
| `modelUsage` mudar de formato | Ata sem nome enviado, ou sem a conferência de família | Versão do CLI fixada (D10); campo ausente só deixa `model_reported` vazio |

Alternativas não escolhidas (detalhe na ADR-0022): estado `AIStatus` novo (quebra a volta de versão); campo de texto livre; nomes completos fixos; gatilho no SQLite no lugar do selo; entregar ChatGPT junto (decidiria a PA-1).

## Rollback

**Sem rodar nada no banco.** As colunas e a tabela novas ficam e a versão anterior as ignora. Não remover coluna.

```powershell
# na sandbox, num branch de revert, dos merges mais novos para os mais antigos
git revert -m 1 --no-edit <merge-M3> <merge-M2> <merge-M1>
```

Depois do revert, subir o número do cache em `frontend/sw.js` e no teste (**nunca** voltar a `v42`), senão o PWA instalado fica com a tela nova. Reverter só a M2 e a M3 também funciona: a M1 sozinha não muda o comportamento.

**Sem revert:** voltar o seletor para **Padrão da conta** devolve a chamada de hoje (sem `--model`, sem a variável nova).
