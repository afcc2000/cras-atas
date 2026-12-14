# ADR-0002: Pipeline ASR PT-BR (`faster-whisper` CPU int8) e Diarização (`sherpa-onnx`) sem CUDA e sem Token Fechado

- **Status:** Proposto (Gate G2 — `mvp-cras-atas`)
- **Data:** 2026-12-14
- **Contexto:** `intent/mvp-cras-atas/spec.md` · Issue [#1](https://github.com/afcc2000/cras-atas/issues/1)

## Contexto

O `intent.md` exige transcrição em **PT-BR** e **diarização de falantes** 100% com modelos open-source executando localmente em Windows 11 sem GPU NVIDIA/CUDA (Intel Core Ultra 9 288V, 32 GB RAM). Além disso, o pipeline deve funcionar em modo autônomo na sandbox e no PC do usuário **sem exigir token pessoal fechado** (como `HF_TOKEN` em repositórios gated) e **sem instalar `ffmpeg.exe` manualmente**.

## Decisão

Adotar um pipeline modular em 4 estágios rodando 100% em CPU x64 via wheels pré-compilados:

1. **Decodificação universal (`PyAV` / `av`):** decodifica `.m4a`, `.mp3`, `.wav`, `.webm` e `.ogg` direto para PCM 16 kHz mono `float32` usando as bibliotecas FFmpeg embutidas no wheel do `PyAV` (dependência nativa do `faster-whisper`).
2. **Transcrição PT-BR (`faster-whisper` sobre CTranslate2):** `device="cpu"`, `compute_type="int8"`, `language="pt"`, `vad_filter=True`, `word_timestamps=True`. Modelo padrão: `small` (~244 MB, ~4×–6× tempo real em CPU Core Ultra 9); configurável via `CRAS_WHISPER_MODEL` para `medium` (~769 MB), `large-v3-turbo` (~809 MB, máxima precisão em PT-BR) ou `tiny` (~75 MB, para testes automatizados).
3. **Diarização (`sherpa-onnx` `OfflineSpeakerDiarization` sobre ONNX Runtime CPU):**
   - Segmentação: `sherpa-onnx-pyannote-segmentation-3-0` (`model.int8.onnx`, ~1,5 MB) baixado de GitHub Releases públicos de `k2-fsa/sherpa-onnx` (`speaker-segmentation-models`);
   - Embedding vocal: `nemo_en_titanet_small.onnx` (~40 MB, acústica independente de idioma) baixado de `speaker-recongition-models` (alternativa configurável: `3dspeaker_speech_eres2net_base_sv_zh-cn_3dspeaker_16k.onnx`);
   - Clusterização: `FastClusteringConfig(num_clusters=-1, threshold=0.55)` com suporte opcional a `expected_speakers`.
4. **Alinhamento temporal determinístico:** cada palavra/segmento do ASR recebe o falante de maior sobreposição temporal nos intervalos da diarização, mesclando turnos consecutivos do mesmo falante (`gap <= 1.2s`) e normalizando rótulos na ordem de aparição (`SPEAKER_01` → `Falante 1`).

Os pesos dos modelos são armazenados exclusivamente em `./data/models/` (ignorado pelo Git) e baixados via `scripts/download-models.ps1` com validação SHA-256.

## Alternativas descartadas

1. **`pyannote.audio` via HuggingFace Hub (`pyannote/speaker-diarization-3.1`):**
   - *Motivo da rejeição:* exige conta pessoal, aceite manual de licença em múltiplos repositórios gated e variável `HF_TOKEN` em runtime, além de puxar PyTorch (~2,5 GB+) pesado para CPU Windows. Quebraria a reprodutibilidade zero-atrito e introduziria risco de manuseio de credencial.
2. **`whisper.cpp` (compilação local / CLI):**
   - *Motivo da rejeição:* exige gerenciar binário nativo separado + processo externo e não oferece diarização integrada com a mesma maturidade de embeddings ONNX do `sherpa-onnx` (`tinydiarize` é limitado a 2 falantes e experimental para PT-BR).
3. **OpenVINO / DirectML na Intel Arc 140V já na v1:**
   - *Motivo da rejeição:* CTranslate2 int8 + ONNX Runtime CPU já entregam desempenho excelente (4×–6× tempo real no Intel Core Ultra 9 288V com 32 GB RAM) com estabilidade superior e risco mínimo de bugs de driver de GPU integrada; aceleração OpenVINO pode ser avaliada como otimização pós-MVP sem alterar a interface dos adaptadores `asr.py`/`diarization.py`.

## Consequências

- **Positivas:** zero CUDA, zero PyTorch, zero `HF_TOKEN` fechado, zero `ffmpeg.exe` no PATH; pegada total de dependências e modelos enxuta (~300 MB no perfil padrão `small` + ONNX); execução rápida e previsível em Windows 11 e Linux CI.
- **Negativas / Trade-offs:** em salas muito reverberantes ou com falas sobrepostas (*crosstalk*), a precisão de separação de falantes pode ser menor que em áudio de microfones individuais (mitigado por `expected_speakers` opcional, `threshold` configurável e renomeação rápida na UI).
