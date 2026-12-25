# Especificação Técnica — Motor ASR Alternativo Cohere Transcribe 2 Nano (450M) (`cohere-transcribe-asr`)

- **Slug:** `cohere-transcribe-asr`
- **Issue viva:** [#17](https://github.com/afcc2000/cras-atas/issues/17)
- **Branch base isolada:** `sandbox/cohere-transcribe-asr` (derivada de `v0.1.0-mvp` @ `85cbcdaa`)
- **Artefato de entrada (G1):** [intent/cohere-transcribe-asr/intent.md](intent.md) (SHA `c1f0efbd`)
- **ADRs relacionados:** [ADR-0006](../../Docs/adr/0006-asr-alternativo-cohere-transcribe.md) (novo) · [ADR-0002](../../Docs/adr/0002-pipeline-asr-faster-whisper-e-diarizacao-sherpa-onnx.md) · [ADR-0005](../../Docs/adr/0005-persistencia-local-sqlite-exclusao-lgpd-e-prontidao-play-store.md)
- **Data:** 2026-12-15

---

## 1. Requisitos funcionais (rastreáveis ao `intent.md`)

| ID | Requisito técnico | Origem no `intent.md` | Critérios de sucesso |
| --- | --- | --- | --- |
| **RF-01** | **Seleção de motor ASR com `faster-whisper` padrão seguro:** suportar `CRAS_ASR_PROVIDER=faster_whisper \| cohere_transcribe` (default `faster_whisper`), seleção opcional por reunião em `POST /api/v1/meetings` (`asr_provider`) e troca no reprocessamento em `POST /api/v1/meetings/{meeting_id}/reprocess` (`asr_provider`). Quando omitido, usa o padrão configurado do servidor (`faster_whisper`). | `intent.md` § RF-01 | `CA-01` |
| **RF-02** | **Transcrição local PT-BR com *word timestamps* alinháveis:** implementar `CohereTranscribeASR` (conformando `ASRProtocol`) usando `whisperian/cohere-transcribe-2.0-nano-onnx` (`0f160e83...`) em `onnxruntime` CPU + NumPy puro + `tokenizers`, consumindo o mesmo array `float32` 16 kHz mono produzido por `imageio-ffmpeg` (`.m4a`, `.mp3`, `.wav`, `.webm`, `.ogg`), com chunking de até 35 s e emissão de `RawASRSegment` com `WordTimestamp` monotônicos compatíveis com `alignment.py`. | `intent.md` § RF-02 | `CA-02`, `CA-03` |
| **RF-03** | **Continuidade integral do pipeline pós-ASR:** manter inalterados o contrato `ASRProtocol`, a diarização `SherpaOnnxDiarizer`, o alinhamento `align_transcript_and_diarization()`, a renomeação global transacional (`PATCH /speakers`), o gerador de ata anti-alucinação (`local_extractive` e `openai_compatible`), edição manual (`PATCH /minutes`), exportação (`GET /export`) e exclusão definitiva LGPD (`DELETE /meetings/{id}`). | `intent.md` § RF-03 | `CA-02`, `CA-03`, `CA-01` |
| **RF-04** | **Visibilidade do motor utilizado e estado de preparo/disponibilidade:** persistir `asr_provider` na tabela `meetings`, expor `asr_provider` em `MeetingSummaryOut`, expor `asr_provider` e `asr_providers[]` (com `ready`, `is_default`, `download_size_mb`) em `GET /api/v1/health`, exibir seletor + dica de estado na PWA (Importação e Diálogo de Consentimento), rótulo do motor no cabeçalho da reunião e disponibilidade na aba Privacidade, além de estágio claro durante o preparo/download inicial (`preparing_model` ou mensagem clara). | `intent.md` § RF-04 | `CA-06`, `CA-05` |
| **RF-05** | **Cache local compartilhado sob demanda:** baixar e restaurar o bundle Cohere exclusivamente em `<models_dir>/cohere-transcribe-2.0-nano/` (`%LOCALAPPDATA%\cras-atas\models\cohere-transcribe-2.0-nano\` no Windows; `~/.cache/cras-atas/models/cohere-transcribe-2.0-nano/` no Linux) via `scripts/download-models.ps1 -IncludeCohere`, `python -m cras_atas.services.models download --include-cohere`, ou sob demanda na primeira execução com `cohere_transcribe` (quando `CRAS_COHERE_AUTO_DOWNLOAD=true`), sem baixar nada para usuários que usam apenas `faster-whisper`. | `intent.md` § RF-05 | `CA-04`, `CA-01` |
| **RF-06** | **Resiliência, erro claro e recuperação sem perda de áudio:** quando o modelo Cohere estiver ausente (com `CRAS_COHERE_AUTO_DOWNLOAD=false` ou sem internet/falha SHA-256) ou ocorrer falha de inferência ASR, marcar a reunião como `failed` com `error_code` específico (`asr_model_unavailable` ou `asr_failed`) e `error_message` acionável em português, **preservar 100% do arquivo de áudio bruto** e oferecer na PWA botão imediato **"Processar com faster-whisper (padrão)"** (além de **"Tentar novamente"**). | `intent.md` § RF-06 | `CA-05` |

---

## 2. Requisitos não funcionais

| ID | Categoria | Especificação verificável | Origem |
| --- | --- | --- | --- |
| **RNF-01** | Desempenho e hardware | 100% CPU x64 sem CUDA/GPU NVIDIA (referência: Intel Core Ultra 9 288V, 32 GB RAM, Intel Arc 140V). Probe empírico validou `RTFx = 6,69×`–`10,02×` tempo real e carga de sessões em `1,18 s`. Worker mantém `max_workers=1` e no máximo **um** motor ASR instanciado em memória por vez (descarrega o motor anterior ao trocar de provider entre reuniões). | `intent.md` RNF-01 |
| **RNF-02** | Windows Smart App Control | Zero nova dependência de runtime nativa no `uv.lock`; reutiliza exclusivamente `onnxruntime==1.32.0`, `tokenizers==0.23.3`, `numpy==2.5.5` e `imageio-ffmpeg==0.8.2` já homologados sob `VerifiedAndReputablePolicyState = 1`. Proibido `av`/`PyAV`, `torch` ou executáveis externos não assinados. | `intent.md` RNF-02 |
| **RNF-03** | Licença e operação offline | Pesos e código sob licença **Apache 2.0** (`CohereLabs/cohere-transcribe-2.0-nano` → `whisperian/cohere-transcribe-2.0-nano-onnx` @ `0f160e83...`), `gated=False`, zero `HF_TOKEN`. Após o cache local estar populado, `CohereTranscribeASR` executa **100% offline** sem nenhuma requisição de rede; telemetria do ONNX Runtime explicitamente desativada (`ort.disable_telemetry_events()`). | `intent.md` RNF-03 |
| **RNF-04** | Design System Cras e WCAG 2.2 AA | Controles adicionados à PWA (`<select>`, `.field-hint`, botão de recuperação, metadado na tela da reunião e na aba Privacidade) seguem *"O Amanhecer do Corvo"*: tokens de `tokens.css` (Preto Corvo `#07080A`, Branco Gelo `#E4E8EB`/`#F2F5F7`), `Roboto Flex`, alvos `>= 56px` (`--target-primary`), foco visível `2px solid currentColor`, contraste `>= 4.5:1`, zero `innerHTML`/`outerHTML`, `prefers-reduced-motion` preservado e aprovação integral em `scripts/verify-frontend-static.ps1 -Stage all`. | `intent.md` RNF-04 |
| **RNF-05** | Segurança, LGPD e higiene | Downloads restritos a URLs `https://` fixas com commit SHA imutável e validação dupla de **SHA-256** (arquivo compactado + restaurado), proteção anti-path-traversal na restauração e escrita atômica `.part` → `os.replace()`. `/api/v1/health` e erros da API nunca expõem caminhos locais, tokens ou stack traces; logs estruturados registram apenas `meeting_id`, `asr_provider`, `asr_model`, `duration_ms`, `error_code` (nunca texto transcrito). Zero binários de modelo (`.onnx`, `.onnx.data`, `.bsgz`, `.f32`, `.safetensors`) versionados no Git; `scripts/verify-hygiene.ps1` `exit 0`. | `intent.md` RNF-05 |
| **RNF-06** | Compatibilidade e zero regressão | Clientes que não enviam `asr_provider` continuam operando identicamente sobre `faster-whisper`. Migração de banco SQLite existente é aditiva e idempotente (`ALTER TABLE`). Todos os testes unitários (209 existentes + novos testes do motor Cohere, atualizando explicitamente as 3 asserções estritas de campos/colunas mapeadas na § 3.7) e `ml_e2e` passam sem regressão. | `intent.md` RNF-06 |

---

## 3. Design da solução

### 3.1 Arquitetura e fluxo de dados

```mermaid
flowchart LR
  PWA["PWA Cras (index.html / app.js / views.js)"] -->|POST /meetings (asr_provider opcional)| API["FastAPI routes/meetings.py"]
  PWA -->|POST /reprocess (asr_provider opcional)| API
  PWA -->|GET /health| HEALTH["routes/health.py"]
  API --> DB[("SQLite local\nmeetings.asr_provider")]
  API --> WORKER["MeetingWorker (max_workers=1)"]
  WORKER --> DECODE["audio.py (imageio-ffmpeg)\nPCM float32 16kHz mono"]
  DECODE --> FACTORY{"create_asr(provider)"}
  FACTORY -->|faster_whisper (padrão)| FW["FasterWhisperASR\n(CTranslate2 CPU int8)"]
  FACTORY -->|cohere_transcribe| COH["CohereTranscribeASR\n(ORT CPU + NumPy STFT + WordAligner)"]
  COH -.->|cache sob demanda + SHA-256| CACHE[("%LOCALAPPDATA%\\cras-atas\\models\ncohere-transcribe-2.0-nano\\")]
  FW --> RAW["list[RawASRSegment]\n(com WordTimestamp)"]
  COH --> RAW
  DECODE --> DIAR["SherpaOnnxDiarizer"]
  RAW --> ALIGN["alignment.py\n(inalterado)"]
  DIAR --> ALIGN
  ALIGN --> MIN["minutes.py → SQLite → Exportação"]
```

### 3.2 Configuração (`backend/cras_atas/config.py` e `.env.example`)

Novas constantes e campos em `Settings` (prefixo `CRAS_`):

| Variável `.env` | Campo `Settings` | Tipo | Padrão | Regra |
| --- | --- | --- | --- | --- |
| `CRAS_ASR_PROVIDER` | `asr_provider` | `Literal["faster_whisper", "cohere_transcribe"]` | `"faster_whisper"` | Motor ASR padrão do servidor quando o cliente não especifica na requisição. |
| `CRAS_COHERE_TRANSCRIPT_MODE` | `cohere_transcript_mode` | `Literal["verbatim", "clean"]` | `"verbatim"` | Modo de saída do Cohere Transcribe 2 Nano. Padrão `"verbatim"` preserva fidelidade literal para atas anti-alucinação. |
| `CRAS_COHERE_AUTO_DOWNLOAD` | `cohere_auto_download` | `bool` | `True` | Quando `True`, baixa automaticamente o bundle Cohere no cache compartilhado na primeira execução em que `cohere_transcribe` for requisitado. Quando `False`, exige provisionamento prévio via `scripts/download-models.ps1 -IncludeCohere` e falha imediatamente com `asr_model_unavailable`. |

Constantes e helpers adicionados a `config.py`:

- `COHERE_MODEL_DIRNAME = "cohere-transcribe-2.0-nano"`
- `COHERE_MODEL_NAME = "cohere-transcribe-2.0-nano"`
- `COHERE_DOWNLOAD_SIZE_MB = 340`
- `COHERE_REQUIRED_FILES`: tupla relativa dos 11 arquivos obrigatórios restaurados no diretório `<models_dir>/cohere-transcribe-2.0-nano/`:
  - `config.json`, `processor_config.json`, `frontend.f32`, `tokenizer.json`,
  - `encoder/model_with_timestamps.onnx`, `encoder/model.onnx.data`,
  - `cache_init/model.onnx`, `cache_init/model.onnx.data`,
  - `decoder/model.onnx`, `decoder/model.onnx.data`,
  - `alignment/model.onnx`, `alignment_tokenizer/tokenizer.json`, `alignment_tokenizer/tokenizer_config.json` (13 arquivos contando `config.json` e `processor_config.json`).
- `Settings.cohere_model_dir() -> Path`: retorna `self.resolve_models_dir() / COHERE_MODEL_DIRNAME`.
- `Settings.is_cohere_ready() -> bool`: retorna `True` se todos os arquivos de `COHERE_REQUIRED_FILES` existem e têm tamanho `> 0` (checagem rápida de metadados de arquivo para `/api/v1/health`, sem hashing pesado a cada poll; a verificação SHA-256 completa ocorre no download/restauração).
- `Settings.effective_asr_model(provider: str | None = None) -> str`: retorna `self.whisper_model` para `faster_whisper` e `COHERE_MODEL_NAME` para `cohere_transcribe`.

> **Atenção a `resolve_models_dir()`:** a precedência existente (`CRAS_MODELS_DIR` > `./data/models` se já populado com modelos de diarização > `%LOCALAPPDATA%\cras-atas\models`) é preservada integralmente. Tanto `whisper/` quanto `cohere-transcribe-2.0-nano/` residem sob o mesmo `resolve_models_dir()`.

### 3.3 Manifesto de modelo, download e verificação SHA-256 (`services/models.py` e `scripts/download-models.ps1`)

Fonte pública imutável (Apache 2.0, `gated=False`, zero `HF_TOKEN`):
- **Repositório:** `whisperian/cohere-transcribe-2.0-nano-onnx`
- **Commit fixado:** `0f160e8363f4febc59b4d8524a12239995f25b5f`
- **Base URL:** `https://huggingface.co/whisperian/cohere-transcribe-2.0-nano-onnx/resolve/0f160e8363f4febc59b4d8524a12239995f25b5f`

| Arquivo restaurado no cache | Asset remoto | Codificação | Bytes download | SHA-256 (asset) | SHA-256 (restaurado) |
| --- | --- | --- | ---: | --- | --- |
| `encoder/model_with_timestamps.onnx` | `encoder/model_with_timestamps.onnx` | `raw` | `525 031` | `0978b13c...3e28fb` | idêntico |
| `encoder/model.onnx.data` | `encoder/model.onnx.data.bsgz` | `byte-shuffle-gzip-v1` | `205 877 976` | `c1bbe196...4d4ea9` | `1d7d711f...0b8f1` (`339 908 608 B`) |
| `cache_init/model.onnx` | `cache_init/model.onnx` | `raw` | `11 955` | `a890b3b7...7b888` | idêntico |
| `cache_init/model.onnx.data` | `cache_init/model.onnx.data.bsgz` | `byte-shuffle-gzip-v1` | `4 206 269` | `95a43b71...213cc6` | `dd3593f0...3187ab` (`4 874 240 B`) |
| `decoder/model.onnx` | `decoder/model.onnx` | `raw` | `235 381` | `29a52b7c...e3a8fa` | idêntico |
| `decoder/model.onnx.data` | `decoder/model.onnx.data.bsgz` | `byte-shuffle-gzip-v1` | `70 880 047` | `eedfd7c6...0c6225` | `71b41f9a...3d3ae6` (`142 659 584 B`) |
| `alignment/model.onnx` | `alignment/model.onnx` | `raw` | `53 866 384` | `e8d96f56...9797a7` | idêntico |
| `frontend.f32` | `frontend.f32` | `raw` | `133 184` | `9146ac7c...176f9f` | idêntico |
| `tokenizer.json` | `tokenizer.json` | `raw` | `1 816 684` | `e1d0e811...54fee5` | idêntico |
| `alignment_tokenizer/tokenizer.json` | `alignment_tokenizer/tokenizer.json` | `raw` | `1 639 617` | `f8cc0473...b1587` | idêntico |
| `alignment_tokenizer/tokenizer_config.json` | `alignment_tokenizer/tokenizer_config.json` | `raw` | `269` | `0c661b8a...c75f68` | idêntico |
| Metadados + licença (`config.json`, `processor_config.json`, `LICENSE`, `NOTICE.md`) | mesmos nomes | `raw` | `~25 KB` | SHA-256 fixado no módulo | idêntico |

*(Os hashes completos de 64 caracteres serão fixados em `services/models.py` no G3/G4 — obtidos integralmente no probe de G2 e reproduzíveis a partir de `config.json` do commit `0f160e83...`.)*

Regras de `ensure_cohere_model(models_dir: Path, downloader: Downloader | None = None) -> Path`:
- Idempotente: se um arquivo restaurado já existe com tamanho e SHA-256 esperados, pula download e restauração;
- Para arquivos `byte-shuffle-gzip-v1`, lê em blocos de `1 048 576 B` (`1 MiB`), desfaz o *4-byte transpose* (`np.frombuffer(..., uint8).reshape(4, -1).T.tobytes()`), valida SHA-256 e tamanho exato no arquivo `.part` e faz `os.replace()` atômico;
- Rejeita qualquer caminho relativo fora de `<models_dir>/cohere-transcribe-2.0-nano/` (anti-path-traversal);
- Remove `.part` e diretórios temporários em `finally` em caso de falha de rede ou SHA-256 divergente, lançando `ModelError`;
- `scripts/download-models.ps1` adiciona `-IncludeCohere` (switch, padrão `$false`) e `-SkipDiarization` (opcional) invocando `uv run --locked python -m cras_atas.services.models download --models-dir <root> --skip-whisper --include-cohere` (evitando duplicar lógica de desempacotamento `.bsgz` em PowerShell!).

### 3.4 Motor `CohereTranscribeASR` (`backend/cras_atas/services/asr_cohere.py`) e Factory (`asr.py`)

1. **`backend/cras_atas/services/asr.py`:**
   - Mantém `ASRProtocol`, `FasterWhisperASR` e `install_faster_whisper_audio_adapter()` sem quebra de assinatura.
   - Adiciona exceções tipadas:
     - `class ASRError(RuntimeError): code = ErrorCode.ASR_FAILED`
     - `class ASRModelUnavailableError(ASRError): code = ErrorCode.ASR_MODEL_UNAVAILABLE`
   - Adiciona `create_asr(provider: ASRProvider | str, settings: Settings) -> ASRProtocol`:
     - `"faster_whisper"` → `FasterWhisperASR.from_settings(settings)`
     - `"cohere_transcribe"` → `CohereTranscribeASR.from_settings(settings)`
     - qualquer outro valor → `ValueError`.
2. **`backend/cras_atas/services/asr_cohere.py`:**
   - **Zero import de `av` ou `torch`** (verificado em teste unitário).
   - **Extração Log-Mel (`extract_log_mel_features`):** NumPy puro (`float32`), `n_fft=512`, `win_length=400`, `hop_length=160`, `feature_bins=128`, `preemphasis=0.97`, `dither=1e-5` (RNG determinístico com semente `count`), *center-pad* de `256` zeros, janela Hann centralizada em `512` amostras e banco Mel lidos de `frontend.f32`, `log(power @ mel.T + 2**-24)`, normalização por média e desvio-padrão amostral (`valid_frames - 1`) mascarada.
   - **Chunking (`chunk_audio`):** janelas de até `560 000` amostras (`35,0 s`), buscando o mínimo de energia RMS em janelas de `1 600` amostras (`100 ms`) nos últimos `5,0 s` (`80 000` amostras). Chunks residuais `< 320` amostras (`20 ms`) são descartados com segurança.
   - **Carregamento sob demanda (`_load_runtime`):**
     - Protegido por `threading.Lock`;
     - Se `not is_cohere_ready()`:
       - Se `auto_download=False` → lança `ASRModelUnavailableError` com mensagem indicando como baixar (`scripts/download-models.ps1 -IncludeCohere`) ou usar `faster-whisper`;
       - Se `auto_download=True` → invoca `ensure_cohere_model(models_dir)`; em `ModelError` / `OSError`, converte em `ASRModelUnavailableError` (sem expor caminhos nem stack trace).
     - Carrega as 4 sessões ONNX Runtime (`CPUExecutionProvider`, `ORT_ENABLE_ALL`, `enable_cpu_mem_arena` ativo apenas no `decoder/model.onnx`), `tokenizer.json`, `alignment_tokenizer/tokenizer.json`, `frontend.f32` e `processor_config.json`.
   - **Transcrição e *word timestamps* (`transcribe`):**
     - Valida `sample_rate == 16000` e `audio.size > 0` (`AudioDecodeError` se vazio);
     - Por chunk: executa encoder (`model_with_timestamps.onnx`) → `cache_init` → loop guloso do `decoder` com KV-cache (prompt PT `verbatim` `[13764, 7, 4, 5, 221, 149]` ou `clean` `[13764, 7, 4, 5, 222, 149]`, limite `max_length=512`) → `alignment/model.onnx` → `CohereWordAligner.align(...)`;
     - Normaliza cada palavra para `WordTimestamp(start, end, word, probability=None)` com `word = (" " + token if idx > 0 else token)` e `start <= end`, garantindo compatibilidade direta com `alignment.py` linha 139;
     - Garante timestamps monotônicos entre chunks (`offset_sec`) e emite `list[RawASRSegment]`.
   - **Método `close()`:** limpa referências às sessões ONNX Runtime para liberar memória imediatamente quando o `MeetingWorker` alternar para `faster_whisper`.

### 3.5 Modelo de dados e migração SQLite (`backend/cras_atas/db.py`)

- **Tabela `meetings`:** adicionar coluna `asr_provider TEXT NOT NULL DEFAULT 'faster_whisper'`.
  - **Migração idempotente em `Database.init_db()`:** após `executescript(SCHEMA_SQL)`, consultar `PRAGMA table_info(meetings)`. Se `"asr_provider"` não estiver presente (banco criado pela `v0.1.0-mvp`), executar `ALTER TABLE meetings ADD COLUMN asr_provider TEXT NOT NULL DEFAULT 'faster_whisper'`.
- **Métodos atualizados (100% retrocompatíveis com argumentos default):**
  - `create_meeting(..., asr_provider: ASRProvider | str = ASRProvider.FASTER_WHISPER) -> MeetingSummaryOut`
  - `prepare_reprocess(meeting_id: str, expected_speakers: int | None = None, asr_provider: ASRProvider | str | None = None) -> MeetingSummaryOut | None` — quando `asr_provider is not None`, atualiza `meetings.asr_provider`; quando `None`, mantém o valor já gravado na reunião.
  - `processing_jobs.asr_model`: registra `"small"`/`"tiny"`/... (para `faster_whisper`) ou `"cohere-transcribe-2.0-nano"` (para `cohere_transcribe`) — **sem alterar as colunas de `processing_jobs`**.

### 3.6 Contratos de API (`/api/v1/*`) e `MeetingWorker`

1. **`schemas.py`:**
   - `class ASRProvider(StrEnum)`:
     - `FASTER_WHISPER = "faster_whisper"`
     - `COHERE_TRANSCRIBE = "cohere_transcribe"`
   - `MeetingStatus`: adicionar `PREPARING_MODEL = "preparing_model"` (incluído em `ACTIVE_STATUSES`, `STAGE_PROGRESS[PREPARING_MODEL] = 25`, `STAGE_LABELS[PREPARING_MODEL] = "Preparando modelo de transcrição"`). Emitido pelo worker **somente** quando `asr_provider == "cohere_transcribe"` e o cache ainda não está populado (evitando alterar a sequência de estados do fluxo `faster_whisper` já testado!).
   - `ErrorCode`: adicionar `ASR_MODEL_UNAVAILABLE = "asr_model_unavailable"` e `ASR_FAILED = "asr_failed"`.
   - `ASRProviderStatusOut(_Model)`:
     ```json
     {
       "id": "cohere_transcribe",
       "label": "Cohere Transcribe 2 Nano (450M)",
       "model": "cohere-transcribe-2.0-nano",
       "ready": false,
       "is_default": false,
       "download_size_mb": 340
     }
     ```
   - `HealthResponse`: mantém todos os 9 campos existentes e acrescenta **2 campos aditivos**:
     - `asr_provider: ASRProvider` (padrão configurado no servidor);
     - `asr_providers: list[ASRProviderStatusOut]` (sempre na ordem `[faster_whisper, cohere_transcribe]`, zero caminhos locais).
     - Regra de `status`: `"ok"` se `diarization_ready and disk_free_mb > 0` e (se `asr_provider == "cohere_transcribe"` e `not cohere_auto_download`, então `cohere_ready` deve ser `True`); caso contrário `"degraded"`. **No padrão `faster_whisper`, a ausência do modelo Cohere nunca degrada `/api/v1/health`.**
   - `MeetingSummaryOut`: acrescenta `asr_provider: ASRProvider = ASRProvider.FASTER_WHISPER`.
   - `ReprocessRequest`: acrescenta `asr_provider: ASRProvider | None = None`.

2. **Rotas (`routes/meetings.py`):**
   - `POST /api/v1/meetings`: aceita `asr_provider: Annotated[ASRProvider | None, Form()] = None`. Se `None`, usa `ASRProvider(settings.asr_provider)`. Valores inválidos retornam HTTP `400` (`validation_error`).
   - `POST /api/v1/meetings/{meeting_id}/reprocess`: repassa `payload.asr_provider` para `db.prepare_reprocess(...)`.

3. **Worker (`services/worker.py`):**
   - Mantém assinatura retrocompatível `MeetingWorker(settings, db, *, asr=None, diarizer=None, minutes_generator=None, decoder=None, asr_factory=None)`.
   - Quando `asr` foi injetado diretamente (testes unitários existentes com `FakeASR`), usa o `asr` injetado independentemente do provider (zero quebra nos testes!).
   - No modo de produção (`asr is None`), resolve o provider a partir de `record["asr_provider"]`:
     - Se `provider == ASRProvider.COHERE_TRANSCRIBE` e `not settings.is_cohere_ready()` e `settings.cohere_auto_download`: avança para `MeetingStatus.PREPARING_MODEL` antes de baixar/carregar o modelo;
     - Mantém cache de 1 único motor ativo `(self._active_asr_provider, self._active_asr)`: se o provider mudar entre jobs, chama `close()` no motor anterior antes de instanciar o novo;
     - Captura `ASRModelUnavailableError` → `_fail(..., ErrorCode.ASR_MODEL_UNAVAILABLE, message)` com mensagem clara em português ("Modelo Cohere Transcribe 2 Nano indisponível. Baixe os pesos ou processe com faster-whisper (padrão).");
     - Captura `ASRError` → `_fail(..., ErrorCode.ASR_FAILED, message)` com mensagem clara preservando o áudio.
   - Em `create_job(...)`, grava `asr_model = settings.effective_asr_model(provider)`.
   - Nos logs estruturados (`meeting_processed`, `meeting_failed`), inclui `asr_provider=str(provider)` (nunca texto transcrito).

### 3.7 Interface PWA (`frontend/`)

Alterações cirúrgicas, 100% aderentes a *"O Amanhecer do Corvo"* e `verify-frontend-static.ps1 -Stage all` (zero `innerHTML`, `createElement` + `textContent`):

1. **`frontend/index.html`:**
   - Em `#import-form` (logo após `#import-speakers`):
     - `<label for="import-asr-provider">Motor de transcrição</label>`
     - `<select id="import-asr-provider" name="asr_provider" aria-describedby="import-asr-hint">` com `faster_whisper` (*"faster-whisper (padrão local)"*) e `cohere_transcribe` (*"Cohere Transcribe 2 Nano (450M · PT-BR)"*);
     - `<p id="import-asr-hint" class="field-hint">…</p>` atualizado conforme `health.asr_providers`.
   - Em `#consent-dialog` (logo após `#consent-speakers`):
     - mesmo `<select id="consent-asr-provider">` + `<p id="consent-asr-hint" class="field-hint">`.
2. **`frontend/js/recorder.js` e `frontend/js/api.js`:**
   - `buildMeetingFormData({ ..., asrProvider = null })`: anexa `asr_provider` ao `FormData` somente quando informado;
   - `reprocessMeeting(meetingId, { expectedSpeakers = null, asrProvider = null, signal } = {})`: inclui `asr_provider` no JSON apenas quando `asrProvider !== null` (mantendo compatibilidade com testes de contrato que comparam payload).
3. **`frontend/js/views.js` e `frontend/js/app.js`:**
   - Sincroniza valor default dos `<select>` com `health.asr_provider` (fallback `faster_whisper`) e atualiza o `.field-hint` com o status real (`"Pronto no PC"` vs `"Baixa ~340 MB no primeiro uso — 100% local após o download"`).
   - `meetingHeader(meeting)`: exibe `<dt>Motor de transcrição</dt><dd>…</dd>`.
   - `renderProcessingCard(meeting, handlers)`:
     - Quando `failed` e `meeting.asr_provider === "cohere_transcribe"`, renderiza botão primário **"Processar com faster-whisper (padrão)"** (chama `onReprocess(meeting, btn, { asrProvider: "faster_whisper" })`) e botão secundário **"Tentar novamente com Cohere"** (`{ asrProvider: "cohere_transcribe" }`).
   - Tela da reunião concluída (`completed`): inclui um `<details class="card screen-only">` discreto (*"Reprocessar com outro motor de transcrição"*) permitindo alternar entre `faster-whisper` e `Cohere Transcribe 2 Nano` usando o áudio preservado (`POST /reprocess`), com diálogo de confirmação quando houver edições manuais na ata.
   - `renderPrivacyRuntime(dl, health)`: exibe o motor padrão e a disponibilidade de ambos os motores locais sem expor caminhos.
   - **Nota sobre `tests/unit` existentes (transparência de contrato):** 3 testes de contrato estrito (`test_auth_and_config.py::test_schema_contract_constants_and_validation`, `test_health_and_auth_routes.py::test_health_reports_public_status_without_secrets_or_paths` e `test_db_and_lgpd.py::EXPECTED_COLUMNS`) validam conjuntos fechados de campos/colunas e deverão ser atualizados na mesma fatia que adicionar os campos aditivos (`asr_provider` / `asr_providers`), mantendo 100% das asserções originais intactas e acrescentando novos casos para ambos os motores.

---

## 4. Decisões e alternativas descartadas

Todas as decisões arquiteturais de checkpoint, runtime, extração de features, alinhamento temporal e dependências estão registradas em **[ADR-0006](../../Docs/adr/0006-asr-alternativo-cohere-transcribe.md)**. Resumo das alternativas descartadas:

1. **`sherpa-onnx` para Cohere 2 Nano:** wheel PyPI atual (`2.0.4`) precede o PR `#4481` e não expõe *word timestamps*.
2. **`transformers` + `torch` CPU:** >2 GB de novas dependências, maior latência/RAM e risco sob Windows Smart App Control.
3. **`onnx-community/cohere-transcribe-2.0-nano-ONNX`:** maior download em `q4` (~519 MB) e sem manifesto SHA-256/`frontend.f32` voltado a Python.
4. **`onnx-asr` (`0.13.0`):** sem suporte a `cohere_asr_v2`.
5. **GGUF / binários C++ externos ou API comercial Cohere:** risco de Smart App Control ou quebra do requisito 100% offline/local.

---

## 5. Pontos de atenção

1. **Origem comunitária do export ONNX (`whisperian/cohere-transcribe-2.0-nano-onnx`):** embora licenciado em Apache 2.0 e validado empiricamente (0 erros em 23/23 áudios PT-BR no benchmark do export + 11/11 keywords e 4/4 turnos no probe local), não é publicado pela organização `CohereLabs`. **Mitigação obrigatória:** fixação em commit SHA imutável (`0f160e8363f4febc59b4d8524a12239995f25b5f`), verificação criptográfica SHA-256 em 100% dos arquivos baixados e restaurados, e preservação do `faster-whisper` como padrão seguro e fallback de 1 clique.
2. **Declaração explícita em `pyproject.toml`:** `onnxruntime==1.32.0` e `tokenizers==0.23.3` já estão travados no `uv.lock` (como dependências transitivas de `faster-whisper` / `sherpa-onnx`), mas passam a ser importados diretamente por `asr_cohere.py`. No G3/G4, recomenda-se declará-los explicitamente em `[project].dependencies` (`"onnxruntime>=1.28"`, `"tokenizers>=0.21"`) sem alterar as versões já travadas e homologadas no `uv.lock`.
3. **Sem conflito de políticas:** não foi identificado conflito entre privacidade/LGPD, Windows Smart App Control, licença Apache 2.0 e requisitos do `intent.md`.
4. **Cobertura no CI Linux (GitHub Actions):** o CI executa testes unitários e `ruff` sem baixar os 340 MB de modelos (usando fakes/mocks determinísticos de sessões ORT); a validação real `ml_e2e` com `CohereTranscribeASR` roda no host Windows 11 local (com cache compartilhado `%LOCALAPPDATA%\cras-atas\models`), espelhando o padrão já adotado para `faster-whisper` em `tests/integration/test_ml_pipeline_e2e.py`.

---

## 6. Perguntas abertas do `intent.md`

| Pergunta / Risco no `intent.md` | Resolução no G2 |
| --- | --- |
| **R1 — Disponibilidade e formato de checkpoint CPU/ONNX para `CohereLabs/cohere-transcribe-2.0-nano`** | **Respondida (validada empiricamente):** `whisperian/cohere-transcribe-2.0-nano-onnx` (`0f160e83...`, Apache 2.0, `gated=False`, SHA-256 verificado) roda diretamente em `onnxruntime==1.32.0` + `tokenizers==0.23.3` + `numpy==2.5.5` (STFT em NumPy puro, sem `torch`), atingindo `6,69×`–`10,02×` tempo real em CPU. Registrado em ADR-0006. |
| **R2 — Windows Smart App Control em novas dependências Python** | **Respondida (zero novas dependências):** probe real com `VerifiedAndReputablePolicyState = 1` confirmou `RC=0` sem adicionar nenhuma wheel nativa nova (`av=None`, `torch=None`). |
| **R3 — Alinhamento de *word timestamps* com `alignment.py` e `sherpa-onnx`** | **Respondida (validada empiricamente):** os dois *alignment heads* nativos (`encoder/model_with_timestamps.onnx` + `alignment/model.onnx` + CTC Viterbi + DP `_place_word_boundaries`) emitem `WordTimestamp` monotônicos com espaço inicial normalizado; `align_transcript_and_diarization()` separou 100% dos 4 turnos de 2 falantes sem nenhuma mudança em `alignment.py`. |
| **Premissa 4 — Escopo da seleção na UI** | **Respondida:** seletor `<select>` simples na importação e no diálogo de gravação (pré-selecionado no padrão `faster_whisper`), visibilidade no detalhe da reunião e aba Privacidade, botão de fallback 1-clique para `faster-whisper` em falhas e opção discreta de reprocessar com outro motor em reuniões concluídas. |

---

## 7. Risco

- **Classificação:** **`alto`** (`risk:high`)
- **Justificativa:**
  1. Manipula **dado pessoal sensível** sob LGPD (áudio de voz e transcrições de reuniões presenciais), exigindo garantia estrita de operação offline pós-cache, ausência de telemetria e logs sem conteúdo de fala;
  2. Executa **migração aditiva de banco SQLite** (`ALTER TABLE meetings ADD COLUMN asr_provider`) sobre bancos existentes do `v0.1.0-mvp`;
  3. Introduz **download/desempacotamento de pesos de repositório comunitário** (`whisperian/cohere-transcribe-2.0-nano-onnx`) e novo pipeline de inferência ONNX Runtime no caminho crítico sob **Windows 11 Smart App Control ativo**.

---

## 8. Esforço (WSJF)

- **Esforço estimado:** **`3`** (escala 1–5)
  - *Justificativa:* risco tecnológico central já eliminado pelos probes (zero nova dependência nativa, `ASRProtocol` e `alignment.py` intactos); implementação limpa em 3 blocos bem isoláveis no G3/G4: (1) download/verificação SHA-256 + `CohereTranscribeASR` (NumPy STFT + ORT + `WordAligner`); (2) `Settings`, migração SQLite, `MeetingWorker` multi-provider, `/health` e rotas `/meetings`; (3) UI Cras na PWA + testes unitários, `ml_e2e` e browser.
- **WSJF recalculado:** `(valor 4 + urgência 3 + redução de risco 3) / esforço 3` = **`3.33`** (confirmado sobre a estimativa inicial de G1).
