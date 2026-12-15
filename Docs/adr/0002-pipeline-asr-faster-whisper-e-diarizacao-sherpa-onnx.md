# ADR-0002: Pipeline ASR PT-BR (`faster-whisper` CPU int8), Decodificação (`imageio-ffmpeg`) e Diarização (`sherpa-onnx`) sem PyAV, sem CUDA e sem Token Fechado

- **Status:** Revisado (Gate G3 rev. 2 — `mvp-cras-atas`, substitui `PyAV` por `imageio-ffmpeg` após bloqueio do Smart App Control observado no PR #6)
- **Data:** 2026-12-14 *(revisão G3 rev. 2 em 2026-12-14 13:34 -03:00)*
- **Contexto:** `intent/mvp-cras-atas/spec.md` · `intent/mvp-cras-atas/plan.md` · Issue [#1](https://github.com/afcc2000/cras-atas/issues/1) · Evidência de bloqueio: [PR #6](https://github.com/afcc2000/cras-atas/pull/6)

## Contexto

O `intent.md` exige transcrição em **PT-BR** e **diarização de falantes** 100% com modelos open-source executando localmente em Windows 11 sem GPU NVIDIA/CUDA (Intel Core Ultra 9 288V, 32 GB RAM). Além disso, o pipeline deve funcionar em modo autônomo na sandbox e no PC do usuário **sem exigir token pessoal fechado** (como `HF_TOKEN` em repositórios gated), **sem privilégios de administrador** e **sem instalar `ffmpeg.exe` manualmente**.

Durante a validação da F1 ([PR #6](https://github.com/afcc2000/cras-atas/pull/6)), verificou-se empiricamente que o host Windows 11 opera com **Smart App Control em enforcement (`VerifiedAndReputablePolicyState=1`)**, o qual bloqueia o carregamento das DLLs nativas do `PyAV` (`av==19.1.0`):

```text
ImportError: DLL load failed while importing _bundle: Uma política de Controle de Aplicativo bloqueou este arquivo.
```

O mesmo bloqueio afeta `import faster_whisper`, pois `faster_whisper/__init__.py` importa `faster_whisper.audio`, que executa `import av` no topo do módulo — embora o pacote inteiro (`faster-whisper==1.2.1`) use `av` **exclusivamente** na função `decode_audio()` (nunca chamada quando já fornecemos um `np.ndarray` `float32` 16 kHz mono). Em contrapartida, `numpy`, `pydantic_core`, `ctranslate2`, `onnxruntime`, `sherpa_onnx` e `tokenizers` carregam normalmente sob Smart App Control.

### Evidência empírica de probes neste host Windows 11 (`VerifiedAndReputablePolicyState=1`)

| Candidato open-source | Smart App Control | `.wav` | `.mp3` | `.m4a` (iOS) | `.webm` (Android) | `.ogg` (Opus/Vorbis) | Observação |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `PyAV` (`av==19.1.0`) | **Bloqueado** (`_bundle` DLL) | — | — | — | — | — | Inviável sem desativar política de segurança (proibido) |
| `soundfile` (`0.14.0`) | Passou | OK | OK | **Falha** (`LibsndfileError`) | **Falha** (`LibsndfileError`) | OK | Não cobre `.m4a` nem `.webm` (formatos primários mobile) |
| `miniaudio` (`1.73`) | Passou | OK | OK | **Falha** (`DecodeError`) | **Falha** (`DecodeError`) | **Falha** (Opus) | Não cobre `.m4a`, `.webm` nem `.ogg` Opus |
| **`imageio-ffmpeg` (`0.8.2` · FFmpeg `9.0.2-essentials`)** | **Passou (`RC=0`)** | **OK** | **OK** | **OK** | **OK** | **OK** (Opus & Vorbis) | Wheel PyPI multiplataforma (`win_amd64`, `manylinux_2_28_x86_64`, `macosx_*`), trava por SHA-256 no `uv.lock`, suporta `IMAGEIO_FFMPEG_EXE` |

Adicionalmente, validou-se em ambiente isolado com `[tool.uv] exclude-dependencies = ["av"]` (`uv.lock` sem `av`, `importlib.util.find_spec("av") is None`) que o fluxo completo `imageio-ffmpeg` → `faster-whisper` (`tiny` CPU `int8`, `vad_filter=True`, `word_timestamps=True`) → `sherpa-onnx` (`model.int8.onnx` + `nemo_en_titanet_small.onnx`, `threshold=0.55`, `num_clusters=-1`) executa ponta a ponta sobre um `.webm` sintético PT-BR de 54,43 s com 2 falantes em ~24 s, transcrevendo PT-BR e separando exatamente **2 falantes** (`speakers=[0, 1]`) em todos os turnos.

## Decisão

Adotar um pipeline modular em 4 estágios rodando 100% em CPU x64 **sem PyAV**, sem CUDA e sem `HF_TOKEN`:

1. **Decodificação universal (`imageio-ffmpeg` ≥ 0.5 via subprocesso isolado `shell=False`):**
   - `pyproject.toml` remove `av`, adiciona `"imageio-ffmpeg>=0.5"` e declara `[tool.uv] exclude-dependencies = ["av"]` — eliminando completamente `PyAV` de `uv.lock` e `.venv`.
   - `backend/cras_atas/services/audio.py` resolve o executável via `imageio_ffmpeg.get_ffmpeg_exe()` (que honra automaticamente a variável de ambiente opcional `IMAGEIO_FFMPEG_EXE` caso o operador queira apontar para um `ffmpeg.exe` local/assinado específico) e invoca FFmpeg com `subprocess.run(..., shell=False)` (lista fixa de argumentos, `-nostdin`, `-v error`, timeout controlado, caminho UUID v4 seguro):
     - **Probe rápido no upload:** `-t 1 -vn -ac 1 -ar 16000 -f f32le pipe:1` valida que o arquivo contém stream de áudio decodificável antes de enfileirar o job, sem decodificar arquivos longos duas vezes;
     - **Decodificação completa:** `-vn -ac 1 -ar 16000 -f f32le pipe:1` produz array NumPy 1D `float32` 16 kHz mono + duração exata, cobrindo 100% dos 5 formatos contratados (`.m4a`, `.mp3`, `.wav`, `.webm`, `.ogg`) e rejeitando arquivos corrompidos (`returncode != 0`).
2. **Transcrição PT-BR (`faster-whisper` sobre CTranslate2, desacoplado de `PyAV`):**
   - `backend/cras_atas/services/asr.py` registra, antes de importar `faster_whisper.WhisperModel`, um adaptador mínimo e explícito (`install_faster_whisper_audio_adapter()`) em `sys.modules["faster_whisper.audio"]` expondo `pad_or_trim` (NumPy puro, 10 linhas) e `decode_audio` delegando para `cras_atas.services.audio.decode_to_pcm16k_mono`.
   - `FasterWhisperASR` passa sempre o `np.ndarray` já decodificado em 16 kHz mono `float32` para `WhisperModel(..., device="cpu", compute_type="int8", cpu_threads=..., download_root=...)` com `language="pt"`, `vad_filter=True` e `word_timestamps=True`.
   - Modelo padrão: `small` (~244 MB, ~4×–6× tempo real em CPU Core Ultra 9); configurável via `CRAS_WHISPER_MODEL` para `medium` (~769 MB), `large-v3-turbo` (~809 MB) ou `tiny` (~75 MB, para testes automatizados).
3. **Diarização (`sherpa-onnx` `OfflineSpeakerDiarization` sobre ONNX Runtime CPU):**
   - Segmentação: `sherpa-onnx-pyannote-segmentation-3-0/model.int8.onnx` (~1,5 MB) baixado de GitHub Releases públicos de `k2-fsa/sherpa-onnx` (`speaker-segmentation-models`);
   - Embedding vocal: `nemo_en_titanet_small.onnx` (~40 MB) baixado de `speaker-recongition-models`;
   - Clusterização: `FastClusteringConfig(num_clusters=-1, threshold=0.55)` com suporte opcional a `expected_speakers`.
4. **Alinhamento temporal determinístico:** cada palavra/segmento do ASR recebe o falante de maior sobreposição temporal nos intervalos da diarização, mesclando turnos consecutivos do mesmo falante (`gap <= 1.2s`) e normalizando rótulos na ordem de aparição (`SPEAKER_01` → `Falante 1`).

Os pesos dos modelos são armazenados em cache compartilhado fora do Git (`%LOCALAPPDATA%\cras-atas\models` no Windows / `~/.cache/cras-atas/models` no Linux, ou `./data/models` se já populado) via `scripts/download-models.ps1` com verificação SHA-256. O fixture sintético PT-BR de 2 falantes (`tests/fixtures/generate_synthetic_meeting.py`) usa Windows SAPI (`Microsoft Maria Desktop`, fallback `espeak-ng -v pt-br` no Linux) + filtros core do `imageio-ffmpeg` (`-af asetrate=16000*0.76,aresample=16000,atempo=1.315`), sem PyAV e sem áudios reais.

## Alternativas descartadas

1. **`PyAV` (`av`):**
   - *Motivo da rejeição:* bloqueado em runtime pelo Smart App Control do Windows 11 (`VerifiedAndReputablePolicyState=1`, `DLL load failed while importing _bundle`). Contornar ou desativar o Smart App Control é expressamente vedado.
2. **`soundfile` (`libsndfile`) ou `miniaudio` como decoder principal:**
   - *Motivo da rejeição:* embora ambos carreguem sob Smart App Control, falham empiricamente em `.m4a` (iOS Safari `MediaRecorder` / gravador nativo iPhone) e `.webm` (Android Chrome `MediaRecorder`), inviabilizando `RF-02` e `RF-03` sem cortar formatos centrais do produto.
3. **Windows Media Foundation (`mfreadwrite.dll`) via `ctypes`/COM:**
   - *Motivo da rejeição:* específico de Windows (não roda no CI Linux do GitHub Actions), exige codecs opcionais da Microsoft Store para WebM/Opus e adiciona código C/COM frágil sem ganho frente ao `imageio-ffmpeg` já validado.
4. **`pyannote.audio` via HuggingFace Hub (`pyannote/speaker-diarization-3.1`):**
   - *Motivo da rejeição:* exige conta pessoal, aceite manual de licença em repositórios gated, `HF_TOKEN` em runtime e PyTorch (~2,5 GB+).
5. **`whisper.cpp` (compilação local / CLI) ou `sherpa-onnx` Whisper em substituição ao `faster-whisper`:**
   - *Motivo da rejeição:* `faster-whisper` sobre CTranslate2 já funciona 100% sob Smart App Control, possui `word_timestamps=True`, `vad_filter=True` (Silero VAD) e suporte nativo a `small`/`medium`/`large-v3-turbo` int8 em PT-BR; substituir o ASR inteiro aumentaria risco e retrabalho sem necessidade, já que o único acoplamento do `faster-whisper` ao `PyAV` é um módulo de 100 linhas (`faster_whisper/audio.py`).
6. **OpenVINO / DirectML na Intel Arc 140V já na v1:**
   - *Motivo da rejeição:* CTranslate2 `int8` + ONNX Runtime CPU já entregam desempenho excelente no Intel Core Ultra 9 288V com estabilidade superior; aceleração OpenVINO segue como otimização pós-MVP.

## Consequências

- **Positivas:** 100% compatível com Smart App Control ativo neste host Windows 11; zero `PyAV` no `uv.lock` e na `.venv`; cobertura integral dos 5 formatos contratados (`.wav`, `.mp3`, `.m4a`, `.webm`, `.ogg`) no Windows e no CI Linux; zero instalação manual de `ffmpeg.exe`; zero CUDA, zero PyTorch, zero `HF_TOKEN`; isolamento de processo no decode FFmpeg (`subprocess`, libera memória imediatamente ao terminar o decode).
- **Negativas / Trade-offs e mitigações:**
  1. **Assinatura do binário `imageio-ffmpeg`:** `Get-AuthenticodeSignature` reporta `NotSigned` para `ffmpeg-win-x86_64-v9.0.2.exe`; o executável passa no Smart App Control via reputação em nuvem da Microsoft (como `ctranslate2`, `onnxruntime` e `sherpa_onnx`). *Mitigação:* versão e SHA-256 travados no `uv.lock` (`imageio-ffmpeg==0.8.2`, já validado empiricamente neste host) + suporte nativo à variável `IMAGEIO_FFMPEG_EXE` para apontar a um `ffmpeg.exe` alternativo sem alterar código.
  2. **Adaptador `faster_whisper.audio` em `asr.py`:** depende do contrato interno mínimo de `faster_whisper/audio.py` (`decode_audio` e `pad_or_trim`). *Mitigação:* versão `faster-whisper==1.2.1` travada em `uv.lock`, teste unitário verificando `importlib.util.find_spec("av") is None` e teste real `ml_e2e` garantindo `WhisperModel.transcribe(samples)` funcional a cada revisão.
  3. **Diarização em sala reverberante / crosstalk:** mitigada por `expected_speakers` opcional, `threshold` configurável e renomeação rápida na UI (`RF-06`).
