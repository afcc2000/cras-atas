# Plano de Implementação (G3): Onda 1 — Confiabilidade da Ata Extrativa e Eliminação de Falhas Silenciosas (`ata-confiavel`)

- **Slug:** `ata-confiavel`
- **Issue:** [#50](https://github.com/afcc2000/cras-atas/issues/50) (`Refs #28, #33, #30, #32`)
- **Base aprovada (G2):** `sandbox/ata-confiavel` · SHA `4e4812e23bb222a7707c564ac45164428cc0b89d` (PR #55 mergeado)
- **Artefatos vinculantes:** [`intent.md`](intent.md), [`spec.md`](spec.md), [`spec-kit.yaml`](spec-kit.yaml), [ADR-0003](../../Docs/adr/0003-motor-ata-extrativo-local-e-adaptador-llm-opcional.md), [ADR-0005](../../Docs/adr/0005-persistencia-local-sqlite-exclusao-lgpd-e-prontidao-play-store.md)
- **Risco:** `baixo` (`risk:low`) · **Esforço:** `2` · **WSJF:** `7.00` · **Zero migração SQLite e zero novas dependências** (`pyproject.toml` e `uv.lock` permanecem **inalterados**)
- **Data:** 2026-12-21 · **Autor:** Arquiteto (Gate G3)

---

## 1. Arquivos que mudam

| Caminho | Ação | Fatia | Responsabilidade resumida |
| --- | --- | --- | --- |
| `backend/cras_atas/services/minutes.py` | alterado | `A1` | Extração por frase em PT-BR (`#28`): expansão de decisões (`fica decidido`, `aprovado`, `combinado`), filtro de aberturas/saudações, remoção de `\bvamos\b` solto, suporte a `fico responsável por`, exclusividade decisão vs. ação por frase, e resumo em 3ª pessoa 100% factual |
| `tests/unit/test_minutes_extraction.py` | novo | `A1` | Regressão dedicada do roteiro sintético PT-BR de 2 vozes (`#28`): decisão capturada, zero falso positivo de abertura, ação com responsável e prazo, resumo em 3ª pessoa, anti-alucinação |
| `backend/cras_atas/services/export.py` | alterado | `A2` | Formatação de `created_at` em `dd/mm/aaaa às HH:MM` no fuso local (`#32`) e escape Markdown mínimo seguro (mantendo `html.escape` + `[` `]` e removendo escapes supérfluos de `-`, `.`, `!`, `+` no texto corrido) |
| `tests/unit/test_minutes_and_export.py` | alterado | `A2` | Testes de conversão de data UTC/offset → `pt-BR` local determinístico (`#32`), texto limpo (`quarta-feira`, `materiais.`), preservação anti-XSS `<script>` e `\[link\]` |
| `backend/cras_atas/schemas.py` | alterado | `A3` | `ErrorCode.NO_SPEECH_DETECTED = "no_speech_detected"` (`#30`) e `ReprocessRequest.reset_expected_speakers: bool = False` (`#33`) |
| `backend/cras_atas/db.py` | alterado | `A3` | `prepare_reprocess` preserva `expected_speakers` via `COALESCE(?, expected_speakers)` quando `reset_expected_speakers=False` (`#33`) |
| `backend/cras_atas/routes/meetings.py` | alterado | `A3` | Repassa `reset_expected_speakers` em `POST /api/v1/meetings/{id}/reprocess` (`#33`) |
| `backend/cras_atas/services/worker.py` | alterado | `A3` | Encerra imediatamente após ASR quando `0` segmentos úteis (`no_speech_detected`), preservando áudio e `duration_sec` sem gerar ata vazia (`#30`) |
| `tests/unit/test_db_and_lgpd.py` | alterado | `A3` | Testes de preservação, sobrescrita explícita e reset de `expected_speakers` em `prepare_reprocess` (`#33`) |
| `tests/unit/test_meetings_api.py` | alterado | `A3` | Atualiza `test_reprocess_without_body_uses_auto_speakers` para validar preservação (`#33`) + novos testes de `no_speech_detected` (`#30`) preservando áudio/reprocesso/delete |
| `frontend/js/views.js` | alterado | `A4` | `statusLabel` exibe `"Nenhuma fala detectada"` no Histórico e `renderProcessingCard` exibe aviso orientativo dedicado + atalho `"Gravar ou importar outro áudio"` (`#30`, zero `innerHTML`) |
| `tests/integration/test_fullstack_e2e.py` | alterado | `A4` | Validação full-stack da Onda 1: Markdown `pt-BR` sem escapes supérfluos (`#32`), extração confiável (`#28`), preservação de `expected_speakers` no reprocesso (`#33`) e fluxo completo de áudio sem fala (`#30`) |

> **Invariante de isolamento:** interseção vazia entre todos os pares de fatias (`A1`, `A2`, `A3`, `A4`). Note que `#33` e `#30` (backend) foram agrupados na fatia `A3` justamente porque compartilham `backend/cras_atas/schemas.py` e `tests/unit/test_meetings_api.py`, evitando qualquer conflito paralelo entre Devs! Da mesma forma, os novos testes de `#28` ficam em `tests/unit/test_minutes_extraction.py` para não colidir com `tests/unit/test_minutes_and_export.py` (pertencente à fatia `A2`).

---

## 2. Ordem do trabalho (DAG em 2 Levas)

```mermaid
flowchart LR
    subgraph L1["Leva 1 (3 fatias em paralelo · 0 conflitos)"]
        A1["A1 · Senior (Dev-1)<br/>#28 Ata extrativa PT-BR<br/>minutes.py + test_minutes_extraction.py"]
        A2["A2 · Padrao (Dev-2)<br/>#32 Export Markdown pt-BR<br/>export.py + test_minutes_and_export.py"]
        A3["A3 · Padrao (Dev-3)<br/>#33 + #30 Backend<br/>schemas/db/meetings/worker + unit tests"]
    end
    subgraph L2["Leva 2 (Fechamento e integracao)"]
        A4["A4 · Padrao (Dev-2)<br/>#30 UI (views.js) + Full-Stack E2E"]
    end

    A1 --> A4
    A2 --> A4
    A3 --> A4
```

---

## 3. Fatias

| Fatia | Leva | Perfil do Dev | Depende de | Risco | Arquivos (exatos) | Escopo objetivo | Testes que provam |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **A1** | 1 | `sênior` (Dev-1) | — | baixo | `backend/cras_atas/services/minutes.py`, `tests/unit/test_minutes_extraction.py` (novo) | Corrigir `#28` (P0) no `LocalExtractiveMinutesGenerator`: quebra por frase preservando `segment.id`, filtro de aberturas/saudações/condução, expansão de `_DECISION_PATTERN` (`fica decidido`, `aprovado`, `combinado`, etc.), remoção do `\bvamos\b` solto em `_ACTION_PATTERN` + suporte a `fico/fica/ficou responsável por`, exclusividade decisão vs. ação por frase, atribuição precisa de responsável/prazo e síntese de `summary` em 3ª pessoa 100% factual (compatível com propagação de renomeação e com o teste existente de frase neutra em 3ª pessoa). | `uv run ruff check backend tests`; `uv run pytest tests/unit/test_minutes_extraction.py tests/unit/test_minutes_and_export.py tests/unit/test_meetings_api.py -v` |
| **A2** | 1 | `padrão` (Dev-2) | — | baixo | `backend/cras_atas/services/export.py`, `tests/unit/test_minutes_and_export.py` | Corrigir `#32` (P1) no `render_minutes_markdown`: formatar `created_at` em `dd/mm/aaaa às HH:MM` no fuso local (helper `_format_created_at(value, tz=None)` para determinismo de teste; manter ISO-8601 em `render_minutes_json`) e reduzir `_escape_markdown` ao mínimo seguro (manter `html.escape` + `\`, `` ` ``, `*`, `_`, `[`, `]`, `~`, `|` + escape de marcador de bloco apenas no início de linha; remover escape inline de `-`, `.`, `!`, `+`, `(`, `)`, `#`, `>`). | `uv run ruff check backend tests`; `uv run pytest tests/unit/test_minutes_and_export.py -v` |
| **A3** | 1 | `padrão` (Dev-3) | — | baixo | `backend/cras_atas/schemas.py`, `backend/cras_atas/db.py`, `backend/cras_atas/routes/meetings.py`, `backend/cras_atas/services/worker.py`, `tests/unit/test_db_and_lgpd.py`, `tests/unit/test_meetings_api.py` | Corrigir `#33` (P1): `COALESCE(?, expected_speakers)` em `db.prepare_reprocess` + flag opcional `reset_expected_speakers: bool = False` em `ReprocessRequest` e rota `/reprocess`, atualizando o teste legado `test_reprocess_without_body_uses_auto_speakers`. Corrigir `#30` (P1 backend): `ErrorCode.NO_SPEECH_DETECTED = "no_speech_detected"`, detecção de `0` segmentos úteis logo após `asr.transcribe()` no `MeetingWorker._run_pipeline`, pulando diarização/ata e preservando áudio e `duration_sec`. | `uv run ruff check backend tests`; `uv run pytest tests/unit/test_db_and_lgpd.py tests/unit/test_meetings_api.py tests/unit/test_auth_and_config.py -v` |
| **A4** | 2 | `padrão` (Dev-2) | `A1`, `A2`, `A3` | baixo | `frontend/js/views.js`, `tests/integration/test_fullstack_e2e.py` | Concluir `#30` na UI (`statusLabel` exibindo `"Nenhuma fala detectada"` no Histórico e `renderProcessingCard` exibindo card orientativo dedicado + botão `"Processar novamente"` + link `"Gravar ou importar outro áudio"` + `"Excluir definitivamente"`, zero `innerHTML`) e validar integração ponta a ponta das 4 correções em `test_fullstack_e2e.py`. | `uv run ruff check backend tests`; `uv run pytest tests/unit tests/integration/test_fullstack_e2e.py -v`; `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-frontend-static.ps1 -Stage all`; `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-hygiene.ps1` |

---

## 4. Contratos e assinaturas exatas entre fatias

### 4.1 `backend/cras_atas/services/minutes.py` (`A1`)
- Assinatura pública preservada: `LocalExtractiveMinutesGenerator.generate(self, meeting: MeetingSummaryOut, speakers: list[SpeakerOut], segments: list[SegmentOut]) -> MinutesOut` (implementa `MinutesGeneratorProtocol`).
- Invariantes obrigatórios:
  1. `segments == []` → retorna `MinutesOut(provider=MinutesProvider.LOCAL_EXTRACTIVE, summary="", topics_and_decisions=[], action_items=[])` (preserva `test_empty_sections_stay_empty_in_data_and_render_literal_placeholder`).
  2. Segmento neutro já em 3ª pessoa sem decisões/ações (ex.: `"A equipe conversou sobre o calendário."`) → `topics_and_decisions == []`, `action_items == []`, `summary == "A equipe conversou sobre o calendário."` (preserva `test_extractor_does_not_create_items_without_explicit_commitment`).
  3. Frase de abertura/saudação (`"Bom dia pessoal, vamos começar a reunião de hoje."`) → **nunca** entra em `action_items`.
  4. Frase de decisão explícita (`"Fica decidido que vamos aprovar o orçamento."`, `"Ficou decidido que o piloto começa em março."`, `"Aprovamos a proposta."`, `"Combinamos entregar na sexta."`) → entra em `topics_and_decisions` com `evidence_segment_ids=[segment.id]` e **não** entra em `action_items`.
  5. Frase de compromisso/ação (`"Eu fico responsável por enviar o cronograma até quarta-feira."`, `"Vou preparar a pauta até sexta-feira."`, `"Falante 2 vai preparar a pauta para o encontro."`) → entra em `action_items` com `owner_speaker_key`, `owner_label` (ex.: `"Falante 1"` / `"Falante 2"`), `due_context` sem pontuação terminal (ex.: `"até quarta-feira"`), e `evidence_segment_ids=[segment.id]`.
  6. Resumo (`summary`): em 3ª pessoa, sem concatenação crua de 1ª pessoa (`"eu fico"`, `"eu acho"`, `"eu vou"`, `"vamos começar"`), usando `display_name` dos falantes (para compatibilidade com `db.update_speakers_and_propagate`) e `0` fatos inventados.

### 4.2 `backend/cras_atas/services/export.py` (`A2`)
- Assinaturas públicas preservadas:
  - `render_minutes_markdown(meeting, speakers, segments, minutes, include_transcript=False) -> str`
  - `render_minutes_json(meeting, speakers, segments, minutes, include_transcript=False) -> str` (mantém `meeting.created_at` em ISO-8601)
  - `safe_export_filename(title, ext="md") -> str`
- Novo helper interno testável:
  - `_format_created_at(value: str | None, *, tz: tzinfo | None = None) -> str`
    - Quando `value` é ISO-8601 com offset/UTC (ex.: `"2026-12-17T18:32:52+00:00"` ou `"2026-12-17T18:32:52Z"`): converte via `dt.astimezone(tz)` (`tz=None` usa o fuso local do SO) e retorna `f"{local_dt:%d/%m/%Y} às {local_dt:%H:%M}"` (ex. com `UTC-3`: `"17/12/2026 às 15:32"`).
    - Quando `value` é ISO-8601 naive: formata `dd/mm/aaaa às HH:MM` sem alterar a hora.
    - Quando vazio/inválido: fallback seguro sem lançar exceção.
- `_escape_markdown(value: str | None) -> str`:
  - `html.escape(value, quote=False)` + escape inline apenas de `\`, `` ` ``, `*`, `_`, `[`, `]`, `~`, `|` + escape de marcadores de bloco Markdown (`#`, `>`, `-`, `+`, `*`, `1.`) somente no início de linha.
  - Garantias: `"quarta-feira"` e `"materiais."` saem **sem** `\`; `"<script>alert(1)</script> [link](https://bad.invalid)"` produz `&lt;script&gt;` e `\[link\]`.

### 4.3 `schemas.py`, `db.py`, `routes/meetings.py`, `worker.py` (`A3`)
- `schemas.py`:
  - `ErrorCode.NO_SPEECH_DETECTED = "no_speech_detected"`
  - `ReprocessRequest.reset_expected_speakers: bool = False`
- `db.py`:
  - `prepare_reprocess(self, meeting_id: str, expected_speakers: int | None = None, asr_provider: ASRProvider | str | None = None, *, reset_expected_speakers: bool = False) -> MeetingSummaryOut | None`
  - Se `reset_expected_speakers and expected_speakers is None`: grava `expected_speakers = NULL`.
  - Caso contrário: `expected_speakers = COALESCE(?, expected_speakers)`.
  - Schema SQLite (`SCHEMA_SQL`, `EXPECTED_COLUMNS`): **0 alterações**.
- `worker.py`:
  - Constante pública: `NO_SPEECH_DETECTED_MESSAGE = "Nenhuma fala detectada neste áudio. Verifique o microfone, o volume da gravação ou se o arquivo contém vozes e tente reprocessar ou enviar outro áudio."`
  - Logo após `asr_segments = self._get_asr(provider).transcribe(samples, TARGET_SAMPLE_RATE)`: se `not any(seg.text and seg.text.strip() for seg in asr_segments)`, chama `self._fail(meeting_id, job_id, started, ErrorCode.NO_SPEECH_DETECTED, NO_SPEECH_DETECTED_MESSAGE, exc_info=False, asr_provider=str(provider), asr_model=asr_model)` e retorna imediatamente.

### 4.4 `frontend/js/views.js` (`A4`)
- Em `statusLabel(meeting)`:
  ```js
  if (meeting.status === "failed" && meeting.error_code === "no_speech_detected") {
    return "Nenhuma fala detectada";
  }
  ```
- Em `renderProcessingCard(meeting, { onReprocess, onDelete })`:
  - Detecta `const noSpeech = failed && meeting.error_code === "no_speech_detected";`
  - Quando `noSpeech`:
    - Título `<h2>`: `"Nenhuma fala detectada"`
    - Aviso `.notice` (sem `is-error` alarmista de crash técnico, `role="status"`): `meeting.error_message` (ou texto orientativo padrão sobre microfone/volume/arquivo).
    - Ações: `"Processar novamente"` (`.btn-primary`), link `"Gravar ou importar outro áudio"` (`href="#/gravar"`, `.button-link`) e `"Excluir definitivamente"`.
  - Zero `innerHTML`, 100% construído via `el(...)`.

---

## 5. Testes que provam

| RF / CA | Teste | Comando (Windows PowerShell 5.1) | Resultado esperado |
| --- | --- | --- | --- |
| `RF-01` / `CA-28.1`..`CA-28.5` | Regressão com transcrição sintética PT-BR de 2 vozes (`"fica decidido que vamos aprovar o orçamento"`, abertura de reunião, `"eu fico responsável por enviar o cronograma até quarta-feira"`, resumo em 3ª pessoa, `evidence_segment_ids`, frase neutra) | `uv run pytest tests/unit/test_minutes_extraction.py tests/unit/test_minutes_and_export.py -v` | Exit 0; decisão capturada sem duplicação em ações; 0 falso positivo de abertura; ação com responsável e prazo `"até quarta-feira"`; resumo em 3ª pessoa sem `"eu fico"`/`"eu acho"`/`"vamos começar"` crus; 0 regressão nos testes existentes. |
| `RF-02` / `CA-33.1`..`CA-33.3` | Preservação de `expected_speakers` sem body, com `{}` e com `{"expected_speakers": null}`; sobrescrita com valor válido (`1..20`); limpeza explícita com `reset_expected_speakers=true` | `uv run pytest tests/unit/test_db_and_lgpd.py tests/unit/test_meetings_api.py -k reprocess -v` | Exit 0; `diarizer.expected == [4]` quando omitido/`null`, `[2]` quando sobrescrito, `[None]` somente com `reset_expected_speakers=True`; `EXPECTED_COLUMNS` intacto. |
| `RF-03` / `CA-30.1`..`CA-30.3` | Áudio com `FakeASR([])` e segmentos em branco retorna `status="failed"`, `error_code="no_speech_detected"`, `minutes=None`, áudio preservado, diarizador não chamado; reunião com `>= 1` segmento conclui normalmente | `uv run pytest tests/unit/test_meetings_api.py -k "no_speech or completes_pipeline" -v` | Exit 0; `error_code == "no_speech_detected"`, áudio mantido para reprocessar/excluir, 0 falsos alertas em reuniões válidas. |
| `RF-04` / `CA-32.1`..`CA-32.3` | Conversão determinística de ISO/UTC para `dd/mm/aaaa às HH:MM` (fuso local), texto comum sem `\-`/`\.` (`quarta-feira`, `materiais.`), proteção anti-XSS (`&lt;script&gt;`, `\[link\]`) e JSON preservando ISO-8601 | `uv run pytest tests/unit/test_minutes_and_export.py -v` | Exit 0; 0 timestamps ISO/UTC crus no Markdown; 0 escapes supérfluos; proteção HTML/link intacta. |
| Integração Onda 1 + UI `#30` + Higiene | Suíte completa unitária + full-stack E2E (`uvicorn` real) + auditoria estática frontend + higiene de repositório público | `uv run ruff check backend tests; uv run pytest tests/unit tests/integration/test_fullstack_e2e.py -v; powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-frontend-static.ps1 -Stage all; powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-hygiene.ps1` | Exit 0 em todos os comandos; `pyproject.toml` e `uv.lock` inalterados. |

---

## 6. Riscos, mitigações e alternativas não escolhidas

| Risco | Severidade | Fatia | Mitigação |
| --- | --- | --- | --- |
| **Heurística de `#28` quebrar testes existentes (`test_minutes_and_export.py`, `test_meetings_api.py`, `test_fullstack_e2e.py`)** | Médio | `A1` | Contrato explícito na seção 4.1 preserva frase neutra em 3ª pessoa, lista vazia `[]`, propagação de `display_name` em renomeação e `ACTION_SEGMENTS`; `A1` roda toda a suíte unitária antes do PR. |
| **Teste de fuso horário (`#32`) passar no Windows (`-03:00`) e falhar no GitHub Actions (UTC)** | Médio | `A2` | `_format_created_at(value, tz=None)` aceita `timezone(timedelta(hours=-3))` injetado nos testes unitários, garantindo 100% determinismo em qualquer SO/CI. |
| **Atenção ao escape reduzido (`#32`) reintroduzir XSS ou link injection** | Médio | `A2` | `html.escape(value, quote=False)` e escape de `[` `]` / `` ` `` / `*` / `_` / `~` / `|` permanecem obrigatórios e validados por `test_renderer_escapes_html_and_markdown_from_transcript`. |
| **Teste legado `test_reprocess_without_body_uses_auto_speakers` falhar ao corrigir `#33`** | Baixo | `A3` | Atualização explícita planejada na própria fatia `A3` (era o comportamento defeituoso reportado na issue `#33`). |
| **Conflito futuro de merge em `frontend/js/views.js` com a frente paralela `acesso-mobile`** | Baixo | `A4` | Alteração em `views.js` mantida cirúrgica e restrita a `statusLabel` e `renderProcessingCard`. |

- **Alternativas não escolhidas:** colocar `#33` e `#30` em fatias paralelas distintas (colidiriam em `schemas.py` e `test_meetings_api.py`); criar novo enum `MeetingStatus.NO_SPEECH` ou coluna SQLite (complexidade e migração desnecessárias).

---

## 7. Rollback

- **Por fatia em `sandbox/ata-confiavel`:**
  ```powershell
  git revert -m 1 <sha-do-merge-da-fatia>
  ```
- **Rollback integral da Onda 1 ao estado pós-G2 (`4e4812e23bb222a7707c564ac45164428cc0b89d`):**
  ```powershell
  git revert --no-commit 4e4812e23bb222a7707c564ac45164428cc0b89d..HEAD; git commit -m "revert: rollback ata-confiavel wave 1 slices"
  ```
- Sem migração de banco de dados nem novas dependências: rollback é 100% limpo e imediato sem afetar `.\data\` nem `uv.lock`.
