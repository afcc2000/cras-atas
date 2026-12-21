# Especificação Técnica (G2): Onda 1 — Confiabilidade da Ata Extrativa e Eliminação de Falhas Silenciosas (`ata-confiavel`)

- **Slug:** `ata-confiavel`
- **Issue:** [#50](https://github.com/afcc2000/cras-atas/issues/50) (`Refs #28, #33, #30, #32`)
- **Intent aprovado (G1):** [`intent/ata-confiavel/intent.md`](intent.md) (PR #52 mergeado em `sandbox/ata-confiavel` · SHA `00ef6a01bff220ae3c52ff4eb64da7ac432bba2a`)
- **Branch base isolada:** `sandbox/ata-confiavel` (derivada de `v0.2.0` · `a3c1fb6120aefdc8997104e76b19ce79b3877891`; `main` preservada sob trava G5)
- **ADRs relacionados:** [ADR-0003](../../Docs/adr/0003-motor-ata-extrativo-local-e-adaptador-llm-opcional.md), [ADR-0005](../../Docs/adr/0005-persistencia-local-sqlite-exclusao-lgpd-e-prontidao-play-store.md) (sem novo ADR necessário; as 4 correções operam integralmente dentro da arquitetura já decidida)
- **Data:** 2026-12-21 · **Autor:** Arquiteto (Gate G2)

---

## Requisitos funcionais

Cada requisito é rastreável ao [`intent.md`](intent.md), às issues `#28`, `#33`, `#30`, `#32` e aos critérios de sucesso `CA-28.*`, `CA-33.*`, `CA-30.*`, `CA-32.*`.

| ID | Requisito | Origem / Rastreabilidade | Critério de verificação (testável) |
| --- | --- | --- | --- |
| **RF-01** | **Extração confiável de decisões, ações reais e resumo em 3ª pessoa no motor local (`#28` — `P0`):** Refinar `LocalExtractiveMinutesGenerator` (`backend/cras_atas/services/minutes.py`) mantendo execução 100% offline, determinística e anti-alucinação (`evidence_segment_ids` reais): (a) segmentar cada fala por frase antes de classificar; (b) expandir marcadores explícitos de decisão em PT-BR (`fica decidido`, `ficou decidido`, `decidimos`, `decidiu-se`, `aprovado/aprovada/aprovamos`, `combinado/combinamos`, `acordado/acordamos/foi acordado`, `definido/definimos`, `deliberamos/deliberado`, `fechamos que`, `optamos por`); (c) filtrar saudações, aberturas e falas de condução de reunião para não entrarem como ações falsas; (d) remover `\bvamos\b` isolado do padrão de ações, exigindo compromisso explícito de responsabilidade (`fico/fica/ficou/ficará/estou/está responsável por`, `me comprometo`, `assumo`, `responsável será/é`) ou auxiliar + verbo acionável de entrega (excluindo condução como `vamos começar/iniciar/encerrar`); (e) garantir exclusividade por frase entre decisão e ação (frase de decisão não é duplicada como ação); (f) atribuir `owner_speaker_key`/`owner_label` em compromissos de 1ª pessoa (`eu fico responsável`, `fico responsável`, `vou <verbo>`, etc.) ou nominais e extrair `due_context` limpo; (g) gerar `summary` em terceira pessoa sem concatenação crua de falas em primeira pessoa e com zero fatos inventados. | `intent.md` Problema 1 · Issue #28 · CA-28.1..CA-28.5 | Teste de regressão com o roteiro sintético PT-BR de 2 vozes confirma: `"fica decidido que vamos aprovar o orçamento"` em `topics_and_decisions` (e ausente de `action_items`); abertura da reunião ausente de `action_items`; `"eu fico responsável por enviar o cronograma até quarta-feira"` em `action_items` com `owner_speaker_key`, `owner_label` e `due_context="até quarta-feira"`; `summary` em 3ª pessoa sem `"eu fico"`/`"eu acho"`/`"vamos começar"` crus; todos os `evidence_segment_ids` válidos. |
| **RF-02** | **Preservação de `expected_speakers` e metadados no reprocessamento (`#33` — `P1`):** Alterar `Database.prepare_reprocess` (`backend/cras_atas/db.py`) e `POST /api/v1/meetings/{id}/reprocess` (`backend/cras_atas/routes/meetings.py`, `schemas.py`) para que omitir `expected_speakers` ou enviá-lo como `null` **preserve** o valor salvo anteriormente na reunião (`COALESCE(?, expected_speakers)`), mantendo o mesmo padrão já adotado em `asr_provider`. Quando um novo inteiro válido (`1..20`) for informado, o novo valor sobrescreve e persiste. Todos os demais metadados do usuário (`title`, `source_type`, `consent_confirmed_at`, `audio_mime`, `audio_bytes`, e `asr_provider` quando omitido) permanecem preservados. Limpeza explícita para detecção automática só ocorre mediante flag opcional explícita `reset_expected_speakers: bool = False`. | `intent.md` Problema 2 · Issue #33 · CA-33.1..CA-33.3 | Testes unitários em `test_db_and_lgpd.py` e `test_meetings_api.py` confirmam: (1) `POST /reprocess` sem body, com `{}` e com `{"expected_speakers": null}` preserva `expected_speakers=4` e encaminha `[4]` ao diarizador; (2) `POST /reprocess` com `{"expected_speakers": 2}` atualiza para `2` e encaminha `[2]`; (3) `reset_expected_speakers=True` limpa para `None`. |
| **RF-03** | **Detecção e aviso explícito para áudio sem fala (`#30` — `P1`):** No `MeetingWorker._run_pipeline` (`backend/cras_atas/services/worker.py`), quando a transcrição retornar `0` segmentos de fala com texto útil (`not any(seg.text.strip() for seg in asr_segments)`), interromper antes de diarização/ata sem gerar ata fantasma vazia, preservar o áudio bruto e `duration_sec`, e encerrar a reunião com `status = MeetingStatus.FAILED`, `error_code = ErrorCode.NO_SPEECH_DETECTED` (`"no_speech_detected"`) e `error_message` clara e acionável em PT-BR. Na interface (`frontend/js/views.js`), exibir `"Nenhuma fala detectada"` no Histórico e um card orientativo dedicado na tela da reunião (sem parecer erro interno do app), instruindo a verificar microfone/volume/arquivo e oferecendo `"Processar novamente"`, `"Gravar ou importar outro áudio"` (`#/gravar`) e `"Excluir definitivamente"`. | `intent.md` Problema 3, Pergunta aberta 2 · Issue #30 · CA-30.1..CA-30.3 | Teste em `test_meetings_api.py` com `FakeASR([])` e com segmentos em branco confirma `status="failed"`, `error_code="no_speech_detected"`, `minutes=None`, `segments=[]`, áudio preservado, diarizador/gerador não chamados, `POST /reprocess` e `DELETE` funcionando; reuniões com `>= 1` segmento seguem concluindo normalmente sem alerta indevido. |
| **RF-04** | **Exportação Markdown em `pt-BR` com fuso local e escape mínimo seguro (`#32` — `P1`):** Em `backend/cras_atas/services/export.py`: (a) formatar `meeting.created_at` na seção `## Cabeçalho` do Markdown no padrão brasileiro em fuso horário local **`dd/mm/aaaa às HH:MM`** (ex.: `17/12/2026 às 15:32`), eliminando timestamps ISO/UTC crus na saída humana (preservando ISO-8601 intacto em `render_minutes_json`); (b) reduzir `_escape_markdown` ao mínimo seguro necessário — manter `html.escape(..., quote=False)` para bloquear HTML/XSS e escapar inline apenas os metacaracteres que corrompem formatação ou links (`\`, `` ` ``, `*`, `_`, `[`, `]`, `~`, `|`), removendo o escape irrestrito de `-`, `.`, `!`, `+`, `(`, `)`, `#`, `>` no texto corrido e escapando marcadores de bloco apenas no início de linha quando necessário. | `intent.md` Problema 4 · Issue #32 · CA-32.1..CA-32.3 | Testes em `test_minutes_and_export.py` confirmam: data convertida para fuso local no formato `dd/mm/aaaa às HH:MM` (sem `T18:32:52+00:00` nem `\-`/`\+`); `"quarta-feira"` e `"materiais."` saem sem barras invertidas; `<script>` continua escapado como `&lt;script&gt;` e `[link](...)` como `\[link\]`; 5 seções obrigatórias e `render_minutes_json` preservados. |

---

## Requisitos não funcionais

| Categoria | Requisito | Medida / Verificação |
| --- | --- | --- |
| **Fidelidade factual e anti-alucinação (`RNF-07`)** | O motor `local_extractive` permanece 100% offline, determinístico e sem dependência de LLM/GPU. Nenhum fato, nome, decisão ou prazo ausente da transcrição pode ser introduzido; todo item de `topics_and_decisions` e `action_items` carrega `evidence_segment_ids` reais existentes nos segmentos; quando não houver decisão/ação explícita, a lista permanece vazia (renderizando `"Nenhuma registrada na transcrição"`). | Testes unitários validam `evidence_segment_ids <= valid_ids`, lista vazia em reuniões neutras e ausência de conteúdo fabricado no resumo. |
| **Segurança e prevenção de XSS / Markdown injection** | `export.py` mantém `html.escape(value, quote=False)` e escape de colchetes `[` `]` / backticks / asteriscos / underscores / til, impedindo renderização de `<script>` ou links Markdown injetados. No frontend (`views.js`), o aviso de `#30` usa exclusivamente `el()` (`createElement` + `textContent`), zero `innerHTML`. | `test_renderer_escapes_html_and_markdown_from_transcript`, `test_frontend_static_and_contracts.py` e `scripts/verify-frontend-static.ps1 -Stage all`. |
| **LGPD e higiene de repositório público** | Zero alteração no protocolo de exclusão definitiva (`DELETE /api/v1/meetings/{id}`, `secure_delete=ON`, `wal_checkpoint(TRUNCATE)`). Reuniões encerradas com `no_speech_detected` mantêm o áudio apenas em `./data/audio/<id>/` (ignorado pelo Git) e podem ser excluídas definitivamente com 1 confirmação. Logs estruturados continuam sem texto falado, nomes ou segredos (`logging_utils.py`). Todos os testes usam exclusivamente texto/áudio sintético. | `scripts/verify-hygiene.ps1` exit 0; teste confirma ausência de texto da transcrição em `app.log` e exclusão limpa de reunião `no_speech_detected`. |
| **Compatibilidade de esquema e desempenho** | **Zero migração de schema SQLite** (`EXPECTED_COLUMNS` inalterado em `db.py` e `test_db_and_lgpd.py`); **zero nova dependência** em `pyproject.toml`/`uv.lock`. Áudio sem fala retorna imediatamente após o ASR sem gastar CPU em diarização/ata. | `test_schema_has_exact_columns_and_indexes` passa intacto; suíte completa `uv run pytest tests/unit -v` e `uv run ruff check backend tests` sem regressões. |
| **Marca Cras e acessibilidade (`WCAG 2.2 AA`)** | O estado `"Nenhuma fala detectada"` na UI (`views.js`) usa tokens Cras (`#E4E8EB` / `#0F1113` / `#43494F`), aviso claro com `role="status"` / `role="alert"` apropriado sem cor decorativa fora dos tokens, contraste `>= 4.5:1`, alvos de toque `>= 44 px` e linguagem simples em PT-BR sem jargão técnico. | `scripts/verify-frontend-static.ps1 -Stage all` + revisão de contraste e semântica ARIA. |

---

## Design

### 1. Motor de ata extrativa confiável (`backend/cras_atas/services/minutes.py` · `#28`)

#### Diagnóstico do código atual
1. `_DECISION_PATTERN` cobre `ficou decidido`, mas omite `fica decidido`, `aprovado/aprovada`, `combinado/combinamos`, `definido`, `fechamos que`.
2. `_ACTION_PATTERN` inclui `\bvamos\b` solto — capturando aberturas (`"Bom dia, vamos começar a reunião"`) e decisões coletivas (`"fica decidido que vamos aprovar o orçamento"`) como ações falsas.
3. `_ACTION_PATTERN` não reconhece compromissos de responsabilidade (`"eu fico responsável por..."`, `"fica responsável por..."`, `"ficou responsável por..."`).
4. O loop atual avalia `utterance` inteiro e testa `if _DECISION_PATTERN` e `if _ACTION_PATTERN` independentemente, duplicando decisões como ações.
5. `_summary_from_segments` seleciona e concatena até 3 frases literais em 1ª pessoa sem filtrar saudações nem transpor para 3ª pessoa.

#### Novo fluxo determinístico por frase

```mermaid
flowchart TD
    S["Segmentos ordenados<br/>(seq_index, start_sec, id)"] --> SP["Quebrar cada segmento em frases<br/>preservando segment.id e speaker_key"]
    SP --> FILT{"Frase puramente fatica<br/>(saudacao / abertura / encerramento)<br/>sem decisao nem compromisso?"}
    FILT -- "Sim" --> SKIP["Ignorar para acoes e<br/>despriorizar no resumo"]
    FILT -- "Nao" --> DEC{"Casa com _DECISION_PATTERN?"}
    DEC -- "Sim" --> ADD_DEC["Adicionar em topics_and_decisions<br/>(evidence=[segment.id])<br/>Nao duplicar em action_items"]
    DEC -- "Nao" --> ACT{"Casa com _ACTION_PATTERN<br/>(responsabilidade ou verbo acionavel<br/>sem conducao de reuniao)?"}
    ACT -- "Sim" --> OWN["Extrair owner (1a pessoa ou nominal)<br/>e due_context limpo"] --> ADD_ACT["Adicionar em action_items<br/>(evidence=[segment.id])"]
    ACT -- "Nao" --> INFO["Candidata substantiva para resumo"]
    ADD_DEC --> SUM["Sintetizar summary em 3a pessoa<br/>(fatos extraidos + contexto substantivo,<br/>sem 1a pessoa crua e 0 invencao)"]
    ADD_ACT --> SUM
    INFO --> SUM
```

#### Regras exatas de extração (`minutes.py`)
1. **Quebra em frases (`_split_sentences`):** divide em pontuação terminal `(?<=[.!?])\s+` (e `;` seguido de espaço quando separa cláusulas independentes com >= 3 palavras), preservando a ordem `(seq_index, sentence_index)` e o `segment.id` de origem.
2. **Filtro de abertura / condução (`_OPENING_OR_META_PATTERN`):** identifica falas fáticas ou de condução sem entregável:
   - Saudações/encerramentos: `^(?:ol[aá]|oi|bom dia|boa tarde|boa noite|pessoal|obrigad[oa]|valeu|tudo bem|certo|perfeito|ent[aã]o|beleza)[\s,!.:-]*$` ou frases cuja cláusula principal seja apenas `"vamos começar"`, `"vamos iniciar"`, `"vamos abrir a reunião"`, `"podemos começar"`, `"vamos dar início"`, `"encerramos por aqui"`, `"vamos encerrar"`, `"passando para o próximo ponto"`.
   - **Salvaguarda:** se a frase contiver saudação seguida de conteúdo real separado por vírgula/ponto (ex.: `"Bom dia, fica decidido que..."`), o prefixo fático não bloqueia a classificação da decisão/ação!
3. **Decisões (`_DECISION_PATTERN`):**
   - `\b(?:fica decidido|ficou decidido|decidimos|decidiu-se|foi decidido|acordamos|foi acordado|ficou acordado|aprovamos|foi aprovad[oa]|ficou aprovad[oa]|est[aá] aprovad[oa]|combinamos|ficou combinado|fica combinado|definimos|foi definid[oa]|ficou definid[oa]|deliberamos|foi deliberad[oa]|fechamos que|optamos por)\b`
   - Uma frase que casa com `_DECISION_PATTERN` entra em `topics_and_decisions` com `evidence_segment_ids=[segment.id]` e **não** entra em `action_items` (exclusividade por frase).
4. **Ações (`_ACTION_PATTERN`):**
   - **Nunca** casa `\bvamos\b` solto.
   - Casa apenas quando há compromisso explícito:
     1. Responsabilidade explícita: `\b(?:fico|fica|ficou|ficar[aá]|estou|est[aá])\s+respons[aá]vel\s+por\b`, `\b(?:me comprometo|comprometo-me|assumo(?:\s+a|\s+o)?)\b`, `\brespons[aá]vel\s+(?:ser[aá]|[eé])\b`;
     2. Auxiliar + verbo acionável de entrega (excluindo condução de reunião): `\b(?:vou|irei|devo|preciso|precisa|vai|deve|ir[aá]|iremos|vamos)\s+(?:enviar|mandar|preparar|revisar|rever|validar|entregar|organizar|agendar|compartilhar|concluir|atualizar|publicar|levantar|contratar|pagar|avisar|confirmar|documentar|criar|ajustar|corrigir|apresentar|alinhar|negociar|solicitar|emitir|fechar\s+(?:o|a|os|as)?\s*(?:contrato|proposta|or[cç]amento|pedido))\b`;
     3. Compromisso direto conjugado em 1ª pessoa com objeto de entrega: `\b(?:envio|enviarei|preparo|prepararei|reviso|revisarei|valido|validarei|entrego|entregarei|agendo|agendarei|compartilho|compartilharei)\b`.
   - Deduplicação simples por frase normalizada (casefold) dentro de cada lista.
5. **Responsável (`_explicit_owner`) e Prazo (`_extract_due_context`):**
   - `_FIRST_PERSON_ACTION` expandido para incluir `\b(?:eu\s+)?(?:fico|estou)\s+respons[aá]vel\b`, `\b(?:vou|irei|me comprometo|comprometo-me|assumo|devo|preciso)\b` e verbos de entrega em 1ª pessoa do singular (`envio`, `enviarei`, `preparo`, `prepararei`, etc.) — **sem** incluir `vamos` genérico para não atribuir ação coletiva a um único falante sem evidência! Quando a frase tem 1ª pessoa do singular explícita, atribui `(segment_speaker.speaker_key, segment_speaker.display_name)`.
   - Compromisso nominal: `<Nome> (?:fica|ficou|ficará|vai|deve|precisa|assume|está responsável)` ou `responsável (?:será|é) <Nome>` → atribui ao falante correspondente.
   - Caso contrário: `(None, "A definir")`.
   - `_extract_due_context` limpa pontuação final (`.,;:!?`) para devolver ex.: `"até quarta-feira"` em vez de `"até quarta-feira."`.
6. **Resumo executivo em terceira pessoa (`_build_third_person_summary`):**
   - Se não houver segmentos: retorna `""` (preserva compatibilidade defensiva).
   - Se não houver decisões nem ações e todas as frases substantivas selecionadas já estiverem em 3ª pessoa (sem pronomes/verbos de 1ª pessoa `eu`, `meu/minha`, `nós`, `nosso/nossa`, `fico`, `vou`, `acho`, `estou`, `preciso`, `vamos`, `decidimos`, `aprovamos`, `combinamos`, `envio`, `preparo`, `entrego`): retorna a seleção limpa (preservando 100% o contrato de `test_extractor_does_not_create_items_without_explicit_commitment` para `"A equipe conversou sobre o calendário."`).
   - Caso haja decisões, ações ou falas em 1ª pessoa: monta uma síntese concisa e 100% factual em 3ª pessoa (até ~3 cláusulas, <= 20.000 chars) a partir das evidências reais:
     1. **Decisões:** transforma determinística e conservadoramente cláusulas de decisão em voz impessoal (ex.: `"Fica decidido que vamos aprovar o orçamento."` → `"Ficou decidido aprovar o orçamento."` ou `"Foi decidido: aprovar o orçamento."`, removendo `que vamos`/`que nós vamos` sem alterar o objeto factual);
     2. **Ações:** resume os encaminhamentos citando o `owner_label` em 3ª pessoa (ex.: `"Falante 1 ficou responsável por enviar o cronograma até quarta-feira."` — se `owner_label` for `"A definir"`, usa `"Foi definido encaminhamento para ..."`). Usar `speaker.display_name` garante que `db.update_speakers_and_propagate` atualize automaticamente o resumo ao renomear falantes!
     3. **Contexto substantivo (quando não houver decisões nem ações, mas houver falas em 1ª pessoa):** enquadra em 3ª pessoa atribuída ao falante (ex.: `"Falante 1 registrou que ..."` com normalização conservadora de `"eu "`/`"acho que "` inicial), eliminando concatenação crua de 1ª pessoa sem inventar nenhum termo novo.

### 2. Preservação de `expected_speakers` no reprocessamento (`backend/cras_atas/db.py`, `routes/meetings.py`, `schemas.py` · `#33`)

- **`ReprocessRequest` (`schemas.py`):**
  ```python
  class ReprocessRequest(_Model):
      expected_speakers: ExpectedSpeakers | None = None
      asr_provider: ASRProvider | None = None
      reset_expected_speakers: bool = False
  ```
- **`Database.prepare_reprocess` (`db.py`):**
  ```python
  def prepare_reprocess(
      self,
      meeting_id: str,
      expected_speakers: int | None = None,
      asr_provider: ASRProvider | str | None = None,
      *,
      reset_expected_speakers: bool = False,
  ) -> MeetingSummaryOut | None:
  ```
  - Quando `reset_expected_speakers=False` (padrão):
    ```sql
    UPDATE meetings
       SET status = ?, progress_pct = 0, error_code = NULL, error_message = NULL,
           expected_speakers = COALESCE(?, expected_speakers),
           asr_provider = COALESCE(?, asr_provider),
           updated_at = ?
     WHERE id = ?
    ```
  - Quando `reset_expected_speakers=True` e `expected_speakers is None`: limpa `expected_speakers = NULL` explicitamente.
- **`POST /api/v1/meetings/{meeting_id}/reprocess` (`routes/meetings.py`):**
  - Passa `expected_speakers`, `asr_provider` e `reset_expected_speakers` para `db.prepare_reprocess(...)`.
  - Mantém exatamente o status `202 Accepted` e response `ReprocessResponse(id=..., status=MeetingStatus.RECEIVED)`.
  - Preserva `title`, `source_type`, `consent_confirmed_at`, `audio_mime`, `audio_bytes`, `audio_path` e `expected_speakers` salvo quando não sobrescrito.

### 3. Tratamento de áudio sem fala (`backend/cras_atas/schemas.py`, `services/worker.py`, `frontend/js/views.js` · `#30`)

#### Decisão de modelagem (Resposta à Pergunta aberta 2)
Modelar `"nenhuma fala detectada"` como **estado terminal `status = MeetingStatus.FAILED`** com código específico **`ErrorCode.NO_SPEECH_DETECTED = "no_speech_detected"`** e mensagem estática em PT-BR:
```python
NO_SPEECH_DETECTED_MESSAGE = (
    "Nenhuma fala detectada neste áudio. Verifique o microfone, o volume da gravação "
    "ou se o arquivo contém vozes e tente reprocessar ou enviar outro áudio."
)
```

#### Fluxo no `MeetingWorker._run_pipeline`
1. Decodifica o áudio (`_decoder`) e grava `duration_sec`.
2. Executa `asr_segments = self._get_asr(provider).transcribe(samples, TARGET_SAMPLE_RATE)`.
3. **Verificação de fala útil:**
   ```python
   has_speech = any(seg.text and seg.text.strip() for seg in asr_segments)
   if not has_speech:
       self._fail(
           meeting_id,
           job_id,
           started,
           ErrorCode.NO_SPEECH_DETECTED,
           NO_SPEECH_DETECTED_MESSAGE,
           exc_info=False,
           **asr_fields,
       )
       return
   ```
4. **Consequências limpas garantidas automaticamente:**
   - Diarização e gerador de ata não são chamados (economia de CPU).
   - Nenhuma ata vazia/fantasma é persistida (`minutes = None`, `segments = []`, `speakers = []`).
   - O áudio bruto permanece em `./data/audio/<meeting_id>/` (permitindo `POST /reprocess` com outro motor ASR ou `DELETE` LGPD).
   - `GET /export` retorna `404 minutes_not_ready` e `POST /minutes/regenerate` retorna `409 minutes_not_ready` (sem exportar documento vazio enganoso).
   - `GET /status` e `GET /meetings/{id}` expõem `status: "failed"`, `error_code: "no_speech_detected"`, `error_message: "..."`.
   - Zero alteração no schema SQLite (`EXPECTED_COLUMNS` inalterado) e zero alteração no enum `MeetingStatus` (`ACTIVE_STATUSES` e polling inalterados).

#### Exibição na UI (`frontend/js/views.js`)
- Em `statusLabel(meeting)` (lista do Histórico):
  - Se `meeting.status === "failed" && meeting.error_code === "no_speech_detected"` → retorna **`"Nenhuma fala detectada"`** (nunca `"Ata pronta"` nem `"Falhou"` genérico).
- Em `renderProcessingCard(meeting, handlers)` (tela da Reunião):
  - Se `meeting.status === "failed" && meeting.error_code === "no_speech_detected"`:
    - Título: **`"Nenhuma fala detectada"`** (em vez de `"O processamento falhou"`).
    - Mensagem orientativa (classe `.notice`, sem alarmismo de crash): `meeting.error_message` ou texto padrão explicando como verificar microfone, volume ou arquivo.
    - Ações claras: **`"Processar novamente"`** (ou tentar com motor alternativo se desejar), link **`"Gravar ou importar outro áudio"`** (`#/gravar`, `.button-link`), e `"Excluir definitivamente"`.

### 4. Exportação Markdown legível em `pt-BR` e fuso local (`backend/cras_atas/services/export.py` · `#32`)

#### Formatação da data/hora (`_format_created_at`)
- Parseia `meeting.created_at` com `datetime.fromisoformat(value)` (Python 3.12 suporta diretamente sufixo `Z` e offsets `±HH:MM`).
- Se `dt.tzinfo is not None`: converte para o fuso local da máquina com `dt = dt.astimezone()` (aceitando parâmetro opcional `tz` em helper interno para determinismo nos testes unitários!).
- Formata como **`f"{dt:%d/%m/%Y} às {dt:%H:%M}"`** (ex.: `17/12/2026 às 15:32`).
- Se `meeting.created_at` estiver vazio ou malformado: fallback seguro para `EMPTY_SECTION_PLACEHOLDER` ou texto sanitizado sem quebrar.
- Em `render_minutes_markdown`:
  ```python
  f"- **Data e hora:** {_format_created_at(meeting.created_at)}"
  ```
  (sem passar por escape de hífen/ponto/mais, e já livre de HTML).
- Em `render_minutes_json`: mantém `meeting.created_at` em ISO-8601 (formato de máquina inalterado).

#### Escape Markdown mínimo seguro (`_escape_markdown`)
- **Problema atual:** `_MARKDOWN_SPECIALS = re.compile(r"([\\`*_{}\[\]()#+.!|>~-])")` escapa `-`, `.`, `!`, `+`, `(`, `)`, `#`, `>` em toda ocorrência, gerando `quarta\-feira`, `materiais\.`, `R\$ 100\.00`, `2026\-12\-17`.
- **Nova regra:**
  1. `escaped = html.escape(value, quote=False)` — mantém 100% da proteção contra HTML/XSS (`<script>` → `&lt;script&gt;`, `&` → `&amp;`).
  2. Escape inline restrito aos metacaracteres de ênfase/código/link/tabela:
     `_INLINE_MARKDOWN_SPECIALS = re.compile(r"([\\`*_[\]~|])")`
     → preserva `r"\[link\]"` (impede injeção de links `[texto](url)` porque os colchetes ficam escapados!), preserva proteção contra negrito/itálico/código/tachado acidental, e **deixa intactos** `-`, `.`, `!`, `+`, `(`, `)`, `#`, `>`, `:`, `/` no meio das frases!
  3. Escape contextual de bloco **apenas no início de linha** (caso o texto contenha `\n`):
     `_LINE_START_MARKDOWN = re.compile(r"(?m)^(\s{0,3})(#{1,6}(?=\s|$)|>|[-+*](?=\s)|(\d+)\.(?=\s))")`
     evitando que uma quebra de linha interna crie um título `#`, citação `>` ou sublista acidental no documento Markdown.
  4. **Resultado em texto real e WhatsApp:**
     - `"Ficou decidido aprovar o orçamento de materiais."` → `Ficou decidido aprovar o orçamento de materiais.` (`0` barras invertidas)
     - `"Enviar o cronograma até quarta-feira."` → `Enviar o cronograma até quarta-feira.` (`0` barras invertidas)
     - `"<script>alert(1)</script> [link](https://bad.invalid)"` → `&lt;script&gt;alert(1)&lt;/script&gt; \[link\](https://bad.invalid)` (seguro contra HTML e link injection!).

---

## Decisões e alternativas descartadas

1. **Modelar áudio sem fala (`#30`) como `status="failed"` + `error_code="no_speech_detected"` em vez de novo valor em `MeetingStatus` ou `status="completed"` silencioso:**
   - *Alternativa descartada A (`MeetingStatus.NO_SPEECH`):* exigiria alterar enum travado em `test_auth_and_config.py`, polling em `app.js`, rotas de regeneração/reprocesso e vários testes integrados sem ganho real.
   - *Alternativa descartada B (`status="completed"` + campo novo `warning_code`):* exigiria migração de schema SQLite (`ALTER TABLE meetings`), quebraria `EXPECTED_COLUMNS` em `test_db_and_lgpd.py` e faria consumidores que verificam `status == "completed"` tratarem uma reunião sem fala como concluída com ata pronta.
   - *Escolha adotada:* `status="failed"` + `error_code="no_speech_detected"` reutiliza a infraestrutura existente de preservação de áudio e reprocessamento, bloqueia exportação/regeneração de ata vazia, exige `0` migração de banco e permitecopy/visual dedicados em `views.js`.
2. **Preservar `expected_speakers` quando `None` em `prepare_reprocess` (`#33`) via `COALESCE` (mesmo padrão de `asr_provider`), com `reset_expected_speakers: bool = False` opcional:**
   - *Alternativa descartada:* diferenciar apenas campo omitido vs. `null` via `model_fields_set`. Como o próprio `frontend/js/api.js` hoje envia `{ expected_speakers: expectedSpeakers }` com `null` quando não informado, diferenciar só ausência de chave ainda deixaria clientes que enviam `null` zerarem o campo acidentalmente. `COALESCE` + flag explícita `reset_expected_speakers` protege todos os clientes (UI, curl, scripts).
3. **Aprimorar extração determinística em `minutes.py` (`#28`) em vez de exigir LLM externo:**
   - *Motivo:* respeita o princípio 100% local/offline e `RNF-07` (anti-alucinação) do [ADR-0003](../../Docs/adr/0003-motor-ata-extrativo-local-e-adaptador-llm-opcional.md), mantendo latência de milissegundos em CPU sem API paga nem envio de dados pessoais para nuvem.
4. **Converter `created_at` para fuso local apenas na exportação Markdown (`#32`), mantendo ISO-8601 no SQLite, API e JSON:**
   - *Motivo:* preserva busca por data no SQLite (`db.py`), ordenação cronológica e contratos JSON/REST, corrigindo exatamente a leitura humana em `.md` e colagem no WhatsApp.

---

## Pontos de atenção

1. **Teste legado a atualizar deliberadamente no `#33`:** `tests/unit/test_meetings_api.py::test_reprocess_without_body_uses_auto_speakers` afirma hoje `assert diarizer.expected == [None]` para uma reunião criada com `expected_speakers=4`. Esse teste documentava o comportamento anterior corrigido por `#33` e deve ser atualizado no G3/G4 para validar a preservação (`[4]`), acrescido de teste explícito de sobrescrita e de `reset_expected_speakers=True`.
2. **Testes existentes a preservar integralmente no `#28` e `#32`:**
   - `tests/unit/test_minutes_and_export.py::test_extractor_does_not_create_items_without_explicit_commitment` espera `minutes.summary == "A equipe conversou sobre o calendário."` para segmento neutro já em 3ª pessoa.
   - `tests/unit/test_minutes_and_export.py::test_empty_sections_stay_empty_in_data_and_render_literal_placeholder` testa `LocalExtractiveMinutesGenerator().generate(..., [])` diretamente — o tratamento `no_speech_detected` fica no `MeetingWorker`, preservando o comportamento defensivo do gerador/exportador.
   - `tests/unit/test_minutes_and_export.py::test_renderer_escapes_html_and_markdown_from_transcript` exige `&lt;script&gt;` e `r"\[link\]"` — preservados na nova regra de escape mínimo.
   - `tests/unit/test_meetings_api.py::test_speaker_rename_propagates_to_segments_minutes_and_export` usa `ACTION_SEGMENTS` (`"Eu vou enviar o relatorio ate amanha."` e `"Decidimos adiar a entrega."`) e espera `"Falante 1"` em `action_items[].owner_label` e propagação completa para `"André"` — totalmente compatível com o novo extrator e com o resumo em 3ª pessoa usando `display_name`.
3. **Convergência limpa com a frente paralela `acesso-mobile` (`#51`):**
   - `ata-confiavel` altera apenas 1 arquivo em comum com `acesso-mobile`: `frontend/js/views.js` (exclusivamente em `statusLabel` e `renderProcessingCard` para o estado `no_speech_detected`). Manter a alteração cirúrgica e isolada nessas duas funções minimiza conflitos no merge futuro.
4. **Determinismo de fuso horário nos testes de `#32`:**
   - Como o GitHub Actions roda em UTC e o Windows local roda em `America/Sao_Paulo` (`-03:00`), o helper de formatação de data em `export.py` deve aceitar fuso opcional injetável (default `None` → fuso local do sistema) para que os testes unitários validem a conversão de UTC para `-03:00` de forma determinística tanto no Windows local quanto no CI!
5. **Nota sobre patch externo citado na issue `#28`:**
   - A issue `#28` menciona um patch local fora do repositório (`workspace/proactivity/...`); no G4, a implementação será escrita diretamente no repositório `afcc2000/cras-atas` seguindo integralmente esta spec e os padrões de lint/testes do projeto, sem depender de arquivos externos.

---

## Perguntas abertas do intent

1. **Posicionamento do rótulo quando uma reunião real não contiver verbos explícitos de decisão/ação (`#28`):** **Confirmada.** Mantém-se o marcador honesto `"Nenhuma registrada na transcrição"` (zero alucinação), com edição manual rápida sempre disponível na interface.
2. **Semântica exata do estado `"nenhuma fala detectada"` (`#30`):** **Respondida.** Modelado como `status = "failed"` com `ErrorCode.NO_SPEECH_DETECTED` (`"no_speech_detected"`), áudio preservado para reprocessar ou excluir, bloqueio de exportação/ata fantasma vazia, zero alteração de schema SQLite e copy/visual dedicados e não alarmistas em `frontend/js/views.js`.
3. **Promoção futura à `main`:** **Carregada adiante (Gate G5).** A Onda 1 segue isolada em `sandbox/ata-confiavel` até aprovação humana explícita de `@afcc2000` no G5.

---

## Risco

- **Classificação:** **`baixo` (`risk:low`)**
- **Justificativa:** As 4 alterações são localizadas, determinísticas, 100% reversíveis e não alteram autenticação, rede/CORS, schema SQLite, exclusão LGPD, download de modelos ou dependências Python. Os únicos pontos sensíveis — anti-alucinação em `minutes.py` e sanitização anti-XSS/Markdown em `export.py` — possuem contratos claros e cobertura direta por testes unitários determinísticos de regressão.

---

## Esforço

- **Esforço estimado (1–5):** **`2`**
- **Justificativa:** Quatro correções cirúrgicas bem delimitadas e paralelizáveis em módulos independentes (`minutes.py`, `db.py` + `routes/meetings.py`, `worker.py` + `views.js`, `export.py`), com alta coesão e suíte de testes rápida em Python puro (`uv run pytest tests/unit -v`, sem precisar baixar novos modelos ML).
- **WSJF recalibrado (`intent/BACKLOG.md`):** `(5 + 5 + 4) / 2 = 7.00` (valor `5`, urgência `5`, redução de risco `4`, esforço `2`).
