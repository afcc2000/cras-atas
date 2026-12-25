# ADR-0006: Motor ASR Alternativo Cohere Transcribe 2 Nano (450M) via ONNX Runtime CPU + NumPy Puro (sem Torch, sem PyAV, sem CUDA, sem HF_TOKEN)

- **Status:** Proposto (Gate G2 — `cohere-transcribe-asr`)
- **Data:** 2026-12-15
- **Contexto:** `intent/cohere-transcribe-asr/intent.md` · `intent/cohere-transcribe-asr/spec.md` · Issue [#17](https://github.com/afcc2000/cras-atas/issues/17) · Complementa [ADR-0002](0002-pipeline-asr-faster-whisper-e-diarizacao-sherpa-onnx.md)

## Contexto

O `intent/cohere-transcribe-asr/intent.md` solicita adicionar o modelo open-source **Cohere Transcribe 2 Nano (450M)** (`CohereLabs/cohere-transcribe-2.0-nano`, licença **Apache 2.0**, 14 idiomas incluindo PT-BR e *word-level timestamps* nativos) como motor ASR **alternativo e selecionável** no **Cras Atas**, mantendo o `faster-whisper` como motor padrão seguro (*default*) e preservando integralmente:

- decodificação de áudio via `imageio-ffmpeg` (sem `PyAV`/`av`, conforme ADR-0002 rev. 2);
- diarização local via `sherpa-onnx` (`pyannote-segmentation-3-0` `int8` + `nemo_en_titanet_small.onnx`);
- alinhamento determinístico por palavra/segmento em `backend/cras_atas/services/alignment.py`;
- execução 100% local em CPU x64 no Windows 11 (Intel Core Ultra 9 288V, 32 GB RAM, Intel Arc 140V, **sem GPU NVIDIA/CUDA**), **sem `HF_TOKEN` privado** e sob **Windows 11 Smart App Control em enforcement (`VerifiedAndReputablePolicyState = 1`)**.

### Investigação empírica de checkpoints, runtimes e compatibilidade neste host

Verificou-se em 2026-12-15 via Hugging Face API, GitHub Releases (`k2-fsa/sherpa-onnx`), PyPI e probes executados diretamente neste host Windows 11 com Smart App Control ativo (`VerifiedAndReputablePolicyState = 1`) o estado real das alternativas disponíveis:

| Candidato | Licença / Acesso | Novas deps no `uv.lock` | Smart App Control | Word timestamps nativos | Resultado empírico |
| --- | --- | --- | --- | --- | --- |
| **`whisperian/cohere-transcribe-2.0-nano-onnx`** (commit `0f160e83...`) sobre **`onnxruntime` + `tokenizers` + `numpy`** (STFT em NumPy puro) | Apache 2.0 · público (`gated=False`) · SHA-256 em manifesto | **Nenhuma (0)** — reutiliza `onnxruntime==1.32.0`, `tokenizers==0.23.3`, `numpy==2.5.5` já travados | **Passou (`RC=0`)** (`av=None`, `torch=None`) | **Sim** (`encoder/model_with_timestamps.onnx` + `alignment/model.onnx` + DP) | **Validado ponta a ponta:** `339,2 MB` download (`~546 MB` restaurado), load `1,18 s`, **`6,69×`–`10,02×` tempo real em CPU**, `11/11` keywords PT-BR e `4/4` turnos diarizados corretamente |
| `k2-fsa/sherpa-onnx` (`sherpa-onnx-cohere-transcribe-2.0-nano-int8.tar.bz2`, `492 MB`) | Apache 2.0 · GitHub Releases público | Exigiria wheel > `2.0.4` (ainda **inexistente** no PyPI em 2026-12-15) | Não testável via wheel PyPI oficial | **Não** (PR `#4481` exporta apenas encoder+decoder texto-only) | **Bloqueado hoje:** suporte entrou no `main` em `2026-12-12` (PR `#4481`), após a última release PyPI (`2.0.4` de `2026-12-09`), e não expõe *word timestamps* |
| `onnx-community/cohere-transcribe-2.0-nano-ONNX` (`q4` ~`519 MB` / `q4f16` ~`355 MB`) | Apache 2.0 · público (`gated=False`) | Nenhuma (também `onnxruntime` + `tokenizers` + `numpy`) | Compatível em tese (mesmo ORT) | Sim (embutido no encoder) | **Descartado:** voltado a `Transformers.js`, ~`180 MB` maior em `q4` que o bundle compactado `whisperian` e sem tabela `frontend.f32` nem manifesto SHA-256 unificado de desempacotamento |
| `CohereLabs/cohere-transcribe-2.0-nano` oficial via `transformers` + `torch` CPU | Apache 2.0 · público (`gated=False`) | `torch` + `transformers` (`>2 GB`, DLLs nativas novas) | Alto risco de bloqueio em DLLs do `torch` + peso excessivo | Sim | **Descartado:** viola minimalismo de dependências, acrescenta >2 GB, maior latência/RAM em FP32 CPU e risco desnecessário sob Smart App Control |
| `onnx-asr` (`0.13.0`) | MIT | `onnx-asr` | — | — | **Incompatível:** não suporta arquitetura `cohere_asr_v2` |
| `gguf` (`handy-computer/*`, `ggml-org/*` via `transcribe.cpp` / `speech.cpp`) | Apache 2.0 | Binário C++ externo não assinado | Alto risco de bloqueio pelo Smart App Control | Variável | **Descartado:** reintroduziria executável nativo não assinado fora do `uv.lock` |

### Evidência literal do probe real neste host Windows 11

Executado em ambiente isolado temporário fora do Git com Python 3.12.16 e as versões exatas já travadas em `uv.lock` (`numpy==2.5.5`, `onnxruntime==1.32.0`, `tokenizers==0.23.3`, `imageio-ffmpeg==0.8.2`, `sherpa-onnx==2.0.4`, sem `av` e sem `torch`), com `VerifiedAndReputablePolicyState = 1`:

- **Imports:** `IMPORTS OK: 2.5.5 1.32.0 0.23.3 2.0.4 av= None torch= None`
- **Download + verificação SHA-256 + desempacotamento (`byte-shuffle-gzip-v1`):** `339.2 MB` em `29.07 s` (11 arquivos de modelo/tokenizer/frontend conferidos por tamanho e SHA-256 antes e após restauração).
- **Carga das 4 sessões ONNX Runtime (`CPUExecutionProvider`, `ORT_ENABLE_ALL`):** `1.18 s`.
- **Teste 1 — Áudio oficial PT-BR FLEURS (`CohereLabs/cohere-transcribe-2.0-nano`, `pt_br-1797__row_000323.wav`, `10.02 s`):**
  - Latência: **`1.50 s`** (**`RTFx = 6.69×`**);
  - Transcrição: `"Todos participam na sociedade e usam os sistemas de transporte. Quase todos também reclamam desses sistemas de transporte."` (`18` palavras com *word timestamps* monotônicos válidos).
- **Teste 2 — Reunião sintética PT-BR de 2 falantes do Cras Atas (`.webm`/Opus, `58.12 s`, `2` chunks > 35 s) + diarização `sherpa-onnx` + `alignment.py`:**
  - Latência ASR: **`5.80 s`** (**`RTFx = 10.02×`** em CPU pura);
  - Cobertura de vocabulário: **`11/11` `SCRIPT_KEYWORDS` (`100%`)**;
  - *Word timestamps*: `88` palavras, **`monotonic=True`**;
  - Alinhamento com `sherpa-onnx` + `align_transcript_and_diarization()`: **`speakers=['SPEAKER_01', 'SPEAKER_02']`**, **`aligned_segments=4`**, alternância exata `(1, 2, 1, 2)` sem vazamento de palavras entre falantes.

## Decisão

1. **Adotar o bundle ONNX Apache 2.0 `whisperian/cohere-transcribe-2.0-nano-onnx` travado em commit imutável (`0f160e8363f4febc59b4d8524a12239995f25b5f`), executando sobre `onnxruntime` + `tokenizers` + `numpy` já presentes em `uv.lock`:**
   - **Zero nova dependência Python** em `pyproject.toml` / `uv.lock` (mantendo `[tool.uv] exclude-dependencies = ["av"]` e sem adicionar `torch`, `transformers` ou binários C++).
   - **Extração de espectrograma Log-Mel 100% em NumPy puro** (`np.fft.rfft` com *center-padding* constante de `n_fft // 2`, janela Hann de 400 amostras + banco Mel de 128 bins lidos de `frontend.f32`, pré-ênfase `0.97`, *dither* determinístico `1e-5` e normalização por canal), eliminando completamente a única dependência de `torch.stft` existente no script de referência do repositório ONNX.
   - **Inferência em 4 grafos ONNX Runtime CPU** (`providers=["CPUExecutionProvider"]`, `ORT_ENABLE_ALL`, `ort.disable_telemetry_events()`, `intra_op_num_threads = settings.effective_cpu_threads`, `inter_op_num_threads = 1`):
     1. `encoder/model_with_timestamps.onnx` (+ `encoder/model.onnx.data`, Q4 `com.microsoft::MatMulNBits`): produz `last_hidden_state`, `attention_mask`, `timestamp_hidden` (camada 8) e `boundary_hidden` (camada 18);
     2. `cache_init/model.onnx` (+ `cache_init/model.onnx.data`, Q4): inicializa chaves/valores de *cross-attention* uma vez por chunk;
     3. `decoder/model.onnx` (+ `decoder/model.onnx.data`, INT8 dinâmico, `enable_cpu_mem_arena=True`): decodificação gulosa com KV-cache usando prompt oficial PT (`verbatim`: `[13764, 7, 4, 5, 221, 149]`, `clean`: `[13764, 7, 4, 5, 222, 149]`, `eos_token_id=3`, `max_length=512`);
     4. `alignment/model.onnx` (FP32, `53,9 MB`) + `alignment_tokenizer/tokenizer.json`: produz `word_timestamp_logits` e `word_boundary_logits`, alinhados via CTC Viterbi + programação dinâmica (`_place_word_boundaries`) 100% em NumPy + `tokenizers`.
   - **Chunking determinístico para áudios > 35 s:** segmentos de até `560 000` amostras (`35,0 s`), escolhendo o ponto de menor energia RMS na janela dos últimos `5,0 s` (`80 000` amostras, passo `1 600` amostras = `100 ms`), somando `offset_sec` aos *timestamps* de cada chunk.
   - **Normalização de saída para `ASRProtocol` / `alignment.py`:** cada chunk gera um `RawASRSegment` com `words: list[WordTimestamp]` onde palavras após a primeira preservam espaço inicial (`" palavra"`), respeitando a concatenação existente em `alignment.py` (`current.texts[-1] + word.word`). Caso o alinhador não consiga alinhar um trecho excepcionalmente curto, faz fallback determinístico para o intervalo do chunk (`words=[]`), garantindo sempre `start < end` e texto preservado.

2. **Provisionamento sob demanda no cache compartilhado com verificação criptográfica dupla (SHA-256):**
   - Diretório no cache compartilhado (fora do Git): `<models_dir>/cohere-transcribe-2.0-nano/` (padrão `%LOCALAPPDATA%\cras-atas\models\cohere-transcribe-2.0-nano\` no Windows e `~/.cache/cras-atas/models/cohere-transcribe-2.0-nano/` no Linux).
   - Todos os arquivos são baixados exclusivamente via HTTPS de `https://huggingface.co/whisperian/cohere-transcribe-2.0-nano-onnx/resolve/0f160e8363f4febc59b4d8524a12239995f25b5f/...` (sem `HF_TOKEN`), verificados por SHA-256 no arquivo baixado, desempacotados em memória/bloco (`.bsgz` `byte-shuffle-gzip-v1`), verificados novamente por SHA-256 no arquivo restaurado e movidos atomicamente (`.part` → `os.replace()`).
   - O arquivo `encoder/model.onnx` (texto-only) não precisa ser baixado, pois `encoder/model_with_timestamps.onnx` compartilha o mesmo `encoder/model.onnx.data` e já atende transcrição + *word timestamps* (~`339,2 MB` baixados, ~`545,6 MB` em disco). Os arquivos `LICENSE` e `NOTICE.md` (atribuição Apache 2.0 a Cohere Labs, Masterx e Hugging Face Transformers) são gravados junto ao modelo no cache.

3. **Arquitetura plugável com `faster-whisper` preservado como padrão seguro:**
   - `ASRProtocol` (`transcribe(samples, sample_rate=16000) -> list[RawASRSegment]`) permanece intacto.
   - `CRAS_ASR_PROVIDER` aceita `faster_whisper` (padrão) ou `cohere_transcribe`.
   - `MeetingWorker` mantém no máximo **um** motor ASR residente em memória por vez: ao alternar entre `faster_whisper` e `cohere_transcribe` entre jobs (já serializados por `max_workers=1`), libera o motor anterior antes de carregar o novo, evitando pico desnecessário de RAM.
   - Falha no download ou na inferência do motor alternativo nunca apaga o áudio da reunião e nunca bloqueia o reprocessamento imediato com `faster-whisper`.

## Alternativas descartadas

1. **Usar `sherpa-onnx` para o Cohere Transcribe 2 Nano agora:** descartado porque a wheel mais recente no PyPI (`2.0.4`, de 2026-12-09) precede o PR `#4481` (mergeado em 2026-12-12) e o export do `sherpa-onnx` não inclui os *alignment heads* de *word timestamps*. Pode ser revisitado em ADR futuro se uma release oficial posterior adicionar *word timestamps* nativos.
2. **Usar `transformers` + `torch` sobre `CohereLabs/cohere-transcribe-2.0-nano`:** descartado pelo peso (>2 GB), latência superior em FP32 CPU e risco de bloqueio de DLLs nativas novas sob Windows Smart App Control.
3. **Usar `onnx-community/cohere-transcribe-2.0-nano-ONNX`:** descartado por maior tamanho de download (`q4` ~519 MB vs ~339 MB compactado) e ausência de `frontend.f32` e manifesto SHA-256 de desempacotamento validados para Python CPU.
4. **Usar `gguf` / binários C++ (`transcribe.cpp`, `speech.cpp`) ou API em nuvem da Cohere:** descartados por violar compatibilidade com Smart App Control (executável nativo externo não assinado) ou garantia 100% local/offline (`RNF-03`).

## Consequências

- **Positivas:**
  - Zero novas dependências no `pyproject.toml` e `uv.lock`; 100% compatível com Windows 11 Smart App Control ativo (`VerifiedAndReputablePolicyState = 1`) e com CI Linux sem alteração de imagem.
  - Desempenho medido de `6,69×` a `10,02×` tempo real em CPU Intel (sem CUDA), com *word timestamps* nativos que se integram sem nenhuma modificação à lógica central de `alignment.py` e `sherpa-onnx`.
  - Operação 100% offline após cache populado, com integridade verificada por SHA-256 e licença Apache 2.0 de ponta a ponta.
  - Usuários que permanecerem no padrão `faster-whisper` não baixam 1 byte extra.
- **Negativas / Trade-offs e mitigações:**
  1. **Dependência de repositório comunitário no Hugging Face (`whisperian/cohere-transcribe-2.0-nano-onnx`):** embora seja Apache 2.0 derivado diretamente de `CohereLabs/cohere-transcribe-2.0-nano` e `Masterx/cohere-transcribe-2.0-nano-ONNX`, trata-se de organização comunitária (não oficial da Cohere). *Mitigação:* URL travada em commit SHA imutável (`0f160e8363f4febc59b4d8524a12239995f25b5f`), verificação SHA-256 obrigatória de todos os 11 arquivos baixados e restaurados, validação offline pós-cache e `faster-whisper` preservado como padrão seguro e fallback imediato.
  2. **Código de inferência ONNX + alinhamento CTC/DP mantido em `backend/cras_atas/services/asr_cohere.py` (~300–400 linhas):** ligeiramente mais código Python do que chamar uma biblioteca de alto nível. *Mitigação:* lógica pura em NumPy + `onnxruntime` + `tokenizers`, 100% testável unitariamente com mocks determinísticos de sessões ORT e validada por teste real `ml_e2e` em CPU.
  3. **Operador `com.microsoft::MatMulNBits` no encoder Q4:** requer `onnxruntime >= 1.28`. *Mitigação:* o projeto já trava `onnxruntime==1.32.0` em `uv.lock`, e `pyproject.toml` deve explicitar `"onnxruntime>=1.28"` (ou manter transitivo com checagem em teste de contrato — recomenda-se declarar explicitamente `"onnxruntime>=1.28"` e `"tokenizers>=0.21"` em `pyproject.toml` já que passam a ser importados diretamente pelo código da aplicação, sem alterar nenhuma versão travada no `uv.lock`).
  4. **Licença / atribuição Apache 2.0:** o código do alinhador de fronteiras de palavras em `asr_cohere.py` deriva do algoritmo aberto de `CohereAsrV2` (Cohere Labs / Hugging Face Transformers, Apache 2.0). *Mitigação:* incluir aviso de atribuição Apache 2.0 no cabeçalho do módulo e preservar `LICENSE` e `NOTICE.md` no diretório do modelo em cache.
