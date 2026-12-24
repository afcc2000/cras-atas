# Especificação Técnica (G2): Estudo comparativo de separação de vozes (`avaliar-diarizacao`)

- **Issue viva:** [#163](https://github.com/afcc2000/cras-atas/issues/163) (`Refs #48`)
- **Intent aprovado (G1):** [`intent.md`](intent.md), PR #165, merge `20cc67c7`
- **Base dos documentos:** `sandbox/avaliar-diarizacao` @ `20cc67c7c5219edd7f48ab7a681e0d6da5b34353`
- **Código lido (só leitura):** `backend/cras_atas/services/diarization.py`, `services/alignment.py`, `services/asr.py`, `services/models.py`, `services/onnx_telemetry.py`, `config.py`, `scripts/download-models.ps1`, `scripts/run_minutes_eval.py`, `tests/fixtures/generate_synthetic_meeting.py`, ADR-0002
- **Fontes externas conferidas em 24/12/2026, sem baixar modelo:** cartões e listas de arquivos na Hugging Face (com SHA-256 dos arquivos LFS), releases do `k2-fsa/sherpa-onnx` (com SHA-256 publicado pelo GitHub) e código do `sherpa-onnx` no tag `v2.0.4`
- **ADRs novos:** nenhum (o estudo não muda o app) · **Data:** 2026-12-24 · **Autor:** Arquiteto (G2)

> **Resumo**
>
> 1. O estudo roda **fora do app**: código e lock próprios, modelos e áudio em cache fora do Git. `pyproject.toml` e `uv.lock` da raiz não mudam.
> 2. **Vozes:** o PC tem só **2** vozes PT-BR (Maria e Daniel). Com 4 vozes Piper pt_BR de licença livre, chegam a **6 vozes PT-BR confirmadas**. Para 8 ou mais, a fonte é o **Supertonic 3** (10 vozes, pesos OpenRAIL-M, "português" sem variante declarada), aceito só se passar na checagem de vozes distintas. Sem ele, a faixa "5–8" vira **"5–6"** e o relatório diz isso.
> 3. **Protocolo:** DER com collar de **±0,25 s** em cada fronteira e **sobreposição contada**; 9 gravações de medição de **6 min**; **3 repetições**, cada uma num processo novo; **8 threads**; pico de RAM pelo working set do Windows; gate de RAM numa gravação de **8 vozes com 60 min**.
> 4. **Comparação justa:** cada candidato calibra **um** parâmetro, numa grade de **11 pontos**, em **4 gravações só de calibração**, com a mesma regra de escolha.
> 5. **Tempo no PC:** **2,5 a 5,5 h de CPU** em etapas de no máximo 2 h, retomáveis; mais 0,5 a 2 h com os opcionais.
> 6. **Régua mantida.** Oito pontos ficam para o Maestro decidir antes de medir (seção "Pontos de atenção"), entre eles o export oficial do Nemotron que o `sherpa-onnx` publicou em 21/12/2026.

## Requisitos funcionais

| RF | Requisito | Trecho do intent |
| --- | --- | --- |
| RF-01 | Gerar um corpus sintético PT-BR reproduzível: roteiros fictícios versionados, áudio 16 kHz mono gerado no PC (não versionado), gabarito RTTM por construção e manifesto com o SHA-256 de cada WAV. | "Áudio do estudo"; "O gerador, o roteiro e o gabarito ficam reproduzíveis" |
| RF-02 | Medição com **9 gravações** de 6 min: duas de 2 vozes, duas de 3, duas de 4 e, na faixa 5–8, uma de 5, uma de 6 e uma de 8. Estresse opcional com 10 vozes, fora da média. Calibração com 4 gravações separadas (D4). | "Faixas de vozes… Mínimo: 6 gravações"; "Caso de estresse opcional" |
| RF-03 | Antes de qualquer medição, provar que as vozes são distintas, com um embedding neutro que não é nenhum dos candidatos (D3). | "vozes fictícias geradas localmente"; pedido do Maestro |
| RF-04 | Rodar A, B e C no mesmo áudio, na mesma máquina e com as mesmas threads. Rodada principal no modo automático (sem número de falantes). Rodada secundária com o número de falantes informado, só para A e B (C não aceita esse dado). | "Igualdade de condições" |
| RF-05 | Calibrar o parâmetro de cada candidato no conjunto de calibração, com a mesma regra para todos (D5). A também é medida com 0,55, como está no app. | "limiar 0,55"; pedido do Maestro |
| RF-06 | Medir DER e componentes, JER, acerto de falante por palavra e por turno, erro do número de falantes, tempo de parede, RTF, tempo de carga, pico de RAM, download, disco e número de arquivos (D6). | "Medidas" 1 a 5 |
| RF-07 | Registrar licença, proveniência, versão e SHA-256 de cada arquivo baixado, e a operação no PC: offline, sem GPU, sem conta, dependência ou binário novo, Smart App Control, telemetria (D7). | "Medidas" 6 e 7 |
| RF-08 | Aplicar a régua do intent **sem mudança** e escrever `Docs/avaliacoes/diarizacao/relatorio.md` com a recomendação ao André (D9). | "Régua"; "Resultado esperado" |
| RF-09 | Execução por etapas retomáveis, com checagem de PC ocioso e na tomada antes de cada medição (D8). | pedido do Maestro (encaixe sem atrapalhar as outras fatias) |

## Requisitos não funcionais

- **Fora da produção:** nada entra em `pyproject.toml`, `uv.lock`, `backend/`, `frontend/`, `.github/` ou nos testes do app. O que for novo (métricas, `soundfile`) fica num ambiente só do estudo, com lock e hashes próprios. A, B e as palavras do ASR podem rodar no ambiente do app como ele está, sem mudar nada nele.
- **Integridade:** todo arquivo baixado passa por `.part`, SHA-256 e rename atômico, como em `services/models.py`. Hash diferente para a etapa; não há nova tentativa automática nem troca de fonte. URLs fixas: release do GitHub ou `resolve/<commit>` da Hugging Face. Depois da etapa E0, tudo roda offline (`HF_HUB_OFFLINE=1`).
- **Segurança:** o `diarize.py` do export C é lido antes de rodar (sem rede, sem `subprocess`, sem escrita fora da saída) e fica fixado por commit e hash. Nenhum arquivo baixado é executado fora do runner do estudo. Sem conta, token ou segredo.
- **LGPD e privacidade:** nenhuma gravação real, nenhuma voz de pessoa da equipe, nenhum dado pessoal; nomes do roteiro fictícios. Áudio não sai da máquina e não vai para o repositório. Resultados sem caminho local, nome do PC, usuário, IP ou e-mail; o PC é descrito só como no intent e na ADR-0002.
- **Telemetria:** o runner liga `ORT_DISABLE_TELEMETRY=1` e chama o mesmo desligamento do app onde o ONNX Runtime é usado direto (C). O ORT dentro do `sherpa-onnx` continua como já documentado em `Docs/PRIVACY.md`; o relatório registra isso por candidato.
- **Observabilidade:** um JSON por execução, com etapa, candidato, parâmetro, gravação, repetição, threads, tempos, RAM, CPU ociosa antes, tomada, versões (`python`, `sherpa-onnx`, `onnxruntime`, `numpy`), SHA-256 dos modelos e do WAV, início em UTC, status e motivo da falha. Falha (erro, falta de memória, bloqueio do Smart App Control) vira resultado "falhou" com o motivo, nunca some.
- **Carga no PC:** 8 threads ocupam a CPU inteira. As etapas pesadas só rodam em janela combinada com o Maestro, sem testes dos Devs em paralelo.

## Design

### D1. Onde fica cada coisa

Nomes finais no G3; a divisão abaixo é a decisão.

| O quê | Onde | Versionado |
| --- | --- | --- |
| Código do estudo (gerador, runner, pontuação, relatório) e ambiente próprio com lock | pasta própria em `scripts/` (sugestão: `scripts/diarization_eval/`), fora de `tests/` para o `pytest` do app não coletar | sim |
| Roteiros fictícios e lista de vozes | `tests/fixtures/diarization_eval/` (mesmo padrão de `minutes_eval/`) | sim |
| Relatório, manifesto de modelos e vozes com SHA-256, gabaritos RTTM, palavras congeladas e resultados JSON | `Docs/avaliacoes/diarizacao/` | sim |
| Modelos, pacotes de voz e áudio gerado | cache do estudo fora do Git, configurável por variável de ambiente | não |

A e B usam a própria classe `SherpaOnnxDiarizer` do app, sem alteração, e o alinhamento de palavras usa `align_transcript_and_diarization`. Assim, "A" é a stack como ela roda no app. C usa o `diarize.py` do export no commit fixado. O código novo também passa no `ruff` e no `verify-hygiene.ps1` do CI.

### D2. Ambiente

- Versões iguais às do app para o que já existe nele: `sherpa-onnx` 2.0.4, `onnxruntime` 1.32.0, `numpy` 2.5.5 e o mesmo `faster-whisper`, com `av` excluído (Smart App Control, ADR-0002). Assim não entra binário novo nesses pacotes.
- Novos, só no estudo: `pyannote.metrics` (MIT; DER e JER) e `soundfile` (o `diarize.py` do C o importa no topo; traz a `libsndfile`, binário novo). Versões e hashes fixados no lock do estudo no G3.
- TTS sem motor novo: Piper e Supertonic rodam pelo `OfflineTts` do mesmo `sherpa-onnx` 2.0.4 (`OfflineTtsVitsModelConfig` e `OfflineTtsSupertonicModelConfig`, conferidos no tag). Maria por SAPI, como o fixture atual; Daniel pela API WinRT `Windows.Media.SpeechSynthesis` no PowerShell 5.1, sem instalar nada. Reamostragem com o FFmpeg do `imageio-ffmpeg`, que o app já usa, ou com o `scipy` que vem com as métricas.

### D3. Vozes

**Vozes que dá para gerar no PC, sem nuvem:**

| Voz | Origem | Licença (fonte oficial) | Situação |
| --- | --- | --- | --- |
| Maria (F) | Windows, SAPI e OneCore | uso local do Windows; já usada nos fixtures; áudio não versionado | confirmada PT-BR |
| Daniel (M) | Windows, só OneCore (WinRT) | idem | confirmada PT-BR |
| `cadu-medium` | Piper pt_BR, release `tts-models` do `sherpa-onnx` | dataset CC0; repo de vozes MIT | confirmada PT-BR |
| `faber-medium` | idem | dataset CC0; repo MIT | confirmada PT-BR |
| `jeff-medium` | idem | dataset CC0; repo MIT | confirmada PT-BR |
| `edresson-low` | idem | dataset CC BY 4.0 (atribuição); base `rdh` CC0 | confirmada PT-BR |
| Supertonic 3, `sid` 0 a 9 (5 F, 5 M) | `sherpa-onnx-supertonic-3-tts-int8-2026-05-11`, `lang=pt` | pesos BigScience OpenRAIL-M (uso permitido, com restrições de uso a repassar se redistribuir); código MIT | **português sem variante declarada**; entra só se passar na checagem |

**Total:** 6 vozes PT-BR confirmadas; até 16 com o Supertonic. O gênero só é declarado para Maria e Daniel (Daniel pelo nome do pacote do Windows) e para os estilos do Supertonic; o das quatro Piper não está nos cartões, e a etapa E1 registra o F0 mediano de cada voz.

**Descartadas:** `dii` e `miro` pt_BR (CC BY-NC-ND 4.0, não comercial); vozes pt_PT (não são PT-BR); Kokoro `pf_dora`, `pm_alex`, `pm_santa` (Apache-2.0, mas no `sherpa-onnx` 2.0.4 o `lang` do Kokoro é ignorado e o idioma vem do léxico, que no pacote é só inglês e chinês: pronúncia PT-BR não garantida); `vits-coqui-pt-cv` (sem SHA-256 publicado, licença não conferida); vozes de nuvem (saem da máquina).

**Checagem de vozes distintas (etapa E1, antes de qualquer medição):**
1. Cada voz lê as mesmas 20 frases fictícias, que não aparecem nos roteiros.
2. Embedding **neutro**, que não é candidato: `wespeaker_en_voxceleb_resnet34_LM.onnx` (D7). TitaNet e Nemotron ficam de fora da checagem para não favorecer A, B ou C.
3. Um par de vozes é **distinto** se a AUC entre "similaridade dentro da mesma voz" e "similaridade entre as duas vozes" for **≥ 0,95**.
4. Entrada gulosa, em ordem fixa: as 6 confirmadas primeiro, depois Supertonic `sid` 0 a 9. Uma voz entra se for distinta de todas as já aceitas.
5. Inteligibilidade: o `faster-whisper` `small` transcreve as 20 frases; voz com WER acima de 20% sai.
6. O relatório publica a matriz de AUC, o WER e o F0 mediano por voz.

**Alocação:** as vozes confirmadas que passarem vão primeiro para a **medição**; o Supertonic completa a medição até 8 e forma a **calibração** com vozes diferentes das da medição, quando houver 14 ou mais vozes aceitas. Se não houver, a calibração repete vozes da medição com roteiros diferentes, e o relatório declara.

**Se não chegar a 8 vozes distintas** (Supertonic recusado ou reprovado):
- a faixa "5–8" vira **"5–6"**: a gravação de 8 vozes é trocada por uma segunda de 6, e o relatório diz que o cenário de 7 e 8 vozes não foi medido;
- o gate de RAM e de tempo de "8 vozes" usa a gravação longa com 6 vozes distintas mais 2 variações de tom declaradas, porque custo não depende de as vozes serem distintas; a DER dessa gravação sai à parte e não entra na média;
- o estresse de 10 vozes não roda.

**Variar o tom da mesma voz** (como o fixture atual faz para o "Falante 2") não entra na medição principal: mudar tom e velocidade mantém parte do timbre e pode juntar ou separar vozes de um jeito artificial, a favor ou contra um candidato sem que dê para saber. Só vale no caso acima, declarado.

### D4. Corpus

**Gravações:**

| Conjunto | Gravações | Duração | Uso |
| --- | --- | --- | --- |
| Calibração | 4: com 2, 3, 4 e 6 vozes | 4 min cada (16 min) | só para escolher o parâmetro (D5) |
| Medição | 9: 2, 2, 3, 3, 4, 4, 5, 6, 8 vozes | 6 min cada (54 min) | DER, acertos, tempo, número de falantes |
| Estresse (opcional) | 1: 10 vozes | 6 min | fora da média |
| RAM (gate) | 1: 8 vozes | 60 min | pico de RAM e tempo longo |
| RAM informativa (opcional) | 1: 8 vozes | 120 min | compara com a estimativa de 2 h do cartão do C |

**Roteiros:** reunião fictícia de equipe de CRAS, sem dado pessoal, com textos diferentes na calibração e na medição. Turnos de 1,5 a 15 s; pausas de 0,2 a 1,0 s entre turnos; uma voz coordena (25% a 35% da fala) e cada outra voz tem pelo menos 6% da fala e 3 turnos. A gravação longa pode reaproveitar falas já sintetizadas em outra ordem, declarado, porque mede custo.

**Sobreposição:** 8% ± 2% do tempo de fala, de dois tipos: respostas curtas ("certo", "isso", 0,3 a 0,8 s) por cima da fala de outra voz e começo de turno antes do fim do anterior (0,3 a 1,2 s). Nunca mais de 2 vozes ao mesmo tempo.

**Mixagem:** tudo em 16 kHz mono. Cada voz normalizada a −26 dBFS de fala ativa, com desvio fixo de ±3 dB por voz (semente fixa), para lembrar distâncias diferentes. Ruído rosa estacionário 30 dB abaixo do nível médio da fala, com semente fixa, para não deixar silêncio digital. Sem reverberação (limitação declarada). WAV PCM 16 bits.

**Gabarito por construção:** cada fala sintetizada tem a fala ativa detectada por energia em quadros de 10 ms (limiar 35 dB abaixo do pico da fala), as pontas aparadas e as pausas internas de 0,5 s ou mais viram cortes (mesmo valor do `min_duration_off` do app). O RTTM usa ids anônimos de voz (`V01`, `V02`…). O gerador grava o manifesto com o SHA-256 de cada WAV; mesma semente e mesmos pacotes de voz geram o mesmo áudio.

### D5. Candidatos e calibração

| Candidato | Arquivos | Parâmetro calibrado | Padrão | Grade (11 pontos) | Fixos |
| --- | --- | --- | --- | --- | --- |
| A (stack atual) | segmentação `pyannote-segmentation-3-0` int8 + `nemo_en_titanet_small.onnx` | `threshold` do `FastClustering` | 0,55 | 0,30 a 0,80, passo 0,05 | `min_duration_on` 0,3; `min_duration_off` 0,5; `num_clusters=-1` |
| B (TitaNet-Large) | mesma segmentação + `nemo_en_titanet_large.onnx` | `threshold` | 0,55 | 0,30 a 0,80, passo 0,05 | iguais a A |
| C (Nemotron, export `joosthel`) | `model.int8.onnx` + `preprocessor_core.onnx` + `constants.npz` | limiar de atividade por falante | 0,50 | 0,30 a 0,70, passo 0,04 | padrões do export; modo offline em blocos de 30,4 s |

**Regra única de escolha:**
1. Rodar cada ponto da grade nas 4 gravações de calibração, no modo automático.
2. Escolher o ponto de **menor DER macro** (protocolo principal da D6).
3. Diferença menor que 0,1 ponto percentual conta como empate; no empate, fica o ponto mais perto do padrão do candidato.
4. Se o melhor ponto cair na ponta da grade, a grade cresce **uma vez** 3 pontos para aquele lado, com o mesmo passo, e a regra roda de novo.
5. A curva inteira (DER por ponto) vai para o relatório.

Os parâmetros não têm o mesmo significado (distância de agrupamento em A e B, probabilidade de fala em C); o justo aqui é ter o mesmo número de pontos, o mesmo conjunto e a mesma regra. Na medição rodam: **A com 0,55** (como no app), **A calibrada** (se o ponto for diferente de 0,55), **B calibrada** e **C calibrada**.

### D6. Protocolo de medição

- **DER principal:** `pyannote.metrics` `DiarizationErrorRate(collar=0.5, skip_overlap=False)`. No `pyannote.metrics` o `collar` é a largura total, então `0.5` = **±0,25 s em cada fronteira** do gabarito, igual ao `md-eval -c 0.25` do NIST. Sobreposição contada; UEM = arquivo inteiro; mapeamento ótimo de falantes por gravação. Componentes: miss, alarme falso e confusão.
- **Médias:** DER macro por faixa = média das gravações da faixa; **DER macro geral = média das 4 faixas** (2, 3, 4, 5–8), como na régua. DER micro (ponderada pelo tempo) só como apoio.
- **DER secundárias:** collar 0 com sobreposição (protocolo dos cartões da NVIDIA e do export; só para olhar de longe os números publicados) e ±0,25 s sem sobreposição (isola o efeito da fala sobreposta). **JER:** `JaccardErrorRate(collar=0.5, skip_overlap=False)`.
- **Palavras congeladas:** o `faster-whisper` `small` int8 transcreve cada gravação de medição **uma vez**, com a configuração do app (`language="pt"`, `vad_filter=True`, `word_timestamps=True`). O JSON fica versionado e é o mesmo para todos os candidatos.
- **Acerto por palavra:** falante de referência = voz do gabarito com maior sobreposição com a palavra. Palavra sem fala no gabarito, ou com metade ou mais do tempo em sobreposição, fica fora e é contada à parte. Falante da hipótese = o que `align_transcript_and_diarization` dá, com o mesmo mapeamento ótimo da DER. Acerto = palavras certas ÷ palavras avaliadas.
- **Acerto por turno:** turno = uma fala do roteiro. Falante da hipótese no turno = rótulo mapeado com mais tempo de fala dentro do turno; turno sem fala na hipótese conta como erro. Não depende do ASR.
- **Limite de "não piorar" (palavra e turno, cada um):** o candidato não pode ficar mais de **1,0 ponto percentual** abaixo da referência na média macro, nem mais de **2,0 pontos** abaixo em nenhuma faixa. O relatório diz também a direção (melhora, igual, piora).
- **Número de falantes:** rótulos distintos na saída bruta da diarização; erro = |detectado − real| por gravação, média por faixa e macro. Como apoio, o número de rótulos que recebem ao menos uma palavra depois do alinhamento (o que aparece na ata).
- **Tempo:** cada execução num **processo novo**. `t_carga` = criar os objetos do modelo; `t_proc` = diarizar as amostras já em memória (decodificação do áudio fora da conta, igual para todos); RTF = `t_proc` ÷ duração. Relógio `time.perf_counter`. **3 repetições**; vale a **mediana**, e a primeira execução sai à parte. Gate de tempo: soma de `t_carga + t_proc` nas 9 gravações contra A com 0,55. Gate de RTF: pior gravação, com `t_carga + t_proc`.
- **Cache frio e quente:** limpar o cache de arquivos do Windows exige mudar o sistema e fica de fora. A primeira execução do candidato na sessão é relatada como aproximação de cache frio, declarada; a mediana das 3 é o cache quente.
- **Threads:** **8** para todos, o valor de `effective_cpu_threads` do app neste PC (`min(8, cpu_count)`). A e B: `num_threads=8` na segmentação e no embedding, como `from_settings`. C: `intra_op_num_threads=8`. Apoio: 1 thread só na gravação de 8 vozes (opcional).
- **RAM:** `PeakWorkingSetSize` de `GetProcessMemoryInfo` (Windows, via `ctypes`, sem dependência nova) no fim de cada processo, mais a linha de base depois de carregar o áudio e depois de carregar o modelo, e `PeakPagefileUsage` como apoio. O **gate** usa o pico do processo inteiro (com o áudio em memória, como no app) na gravação de 8 vozes com **60 min**; o acréscimo sobre a linha de base também sai no relatório.
- **Condições:** PC na tomada (`GetSystemPowerStatus`), plano de energia registrado e não alterado; CPU ociosa em 85% ou mais por 10 s antes de cada execução (`GetSystemTimes`), senão espera e tenta até 3 vezes, depois para a etapa e registra. Ordem intercalada entre candidatos (A, B, C, A, B, C…) com rotação a cada repetição e pausa de 10 s entre execuções, para nenhum candidato pegar sempre o PC mais frio.
- **Determinismo:** a DER deve sair igual nas 3 repetições; se variar, sai a mediana e a amplitude.

### D7. Downloads e integridade

| Arquivo | Bytes | SHA-256 | Fonte | Hash publicado pelo autor? |
| --- | ---: | --- | --- | --- |
| A: `sherpa-onnx-pyannote-segmentation-3-0.tar.bz2` | 6.958.444 | `24615ee884c897d9d2ba09bb4d30da6bb1b15e685065962db5b02e76e4996488` | release `speaker-segmentation-models` do `k2-fsa/sherpa-onnx` | não; já fixado pelo app |
| A: `model.int8.onnx` (dentro do pacote) | 1.540.506 | `d582f4b4c6b48205de7e0643c57df0df5615a3c176189be3fc461e9d18827b5d` | idem | não; já fixado pelo app |
| A: `nemo_en_titanet_small.onnx` | 40.257.283 | `ad4a1802485d8b34c722d2a9d04249662f2ece5d28a7a039063ca22f515a789e` | release `speaker-recongition-models` | não; já fixado pelo app |
| B: `nemo_en_titanet_large.onnx` | 101.405.493 | fixado na primeira baixa e gravado no manifesto | release `speaker-recongition-models` (2024-10-14) | **não** (como o `titanet_small` de A) |
| C: `model.int8.onnx` | 103.726.888 | `17fd04215d655d2feee413a44f96e57d4ebd96cdd9cdbdf8c26da266e08bc835` | `joosthel/Nemotron-3-Diarization-ONNX` @ `4a911fc3ca821b76a99fffd5ce5135bd1efca540` | sim (LFS da Hugging Face) |
| C: `preprocessor_core.onnx` | 135.897 | `28e815a770a8cbe47c351cd36908dd129a0b36ab31461aa8f370a369419703e1` | idem | sim (LFS) |
| C: `constants.npz` | 6.244 | `fd49737a61e90e1990f4e90a3c0088f2f3ef649860ecdaa4abc76ad2428876df` | idem | sim (LFS) |
| C: `diarize.py`, `LICENSE`, `NOTICE` | 29.205 (`diarize.py`) | fixado na baixa; `diarize.py` tem blob git `f5b301bc922208c9b7c1c3f9e9b51db803a5fdec` | idem | blob git |
| Voz: `vits-piper-pt_BR-cadu-medium.tar.bz2` | 67.207.562 | `aba78157d4b89acc17ddef15a70f4b2474f4c189d4de6035002ac7fec9d5d303` | release `tts-models` | sim (GitHub) |
| Voz: `vits-piper-pt_BR-faber-medium.tar.bz2` | 67.183.065 | `7add3f923ad6bc25ca8a192805fd1a64d1b3893e4611c4a9719545a825039a83` | idem | sim |
| Voz: `vits-piper-pt_BR-jeff-medium.tar.bz2` | 67.207.052 | `da4c870fc7b20600c74261b3e1dd1c816da2ce063e18c46e1f2cd86dea88f3f0` | idem | sim |
| Voz: `vits-piper-pt_BR-edresson-low.tar.bz2` | 67.081.775 | `670569e755cc48cda0a2f6a3ccba0698815566297069961edcd5f7daaf3d47a5` | idem | sim |
| Voz: `sherpa-onnx-supertonic-3-tts-int8-2026-05-11.tar.bz2` | 128.774.318 | `82fa96f91c4ef8abaae3a14a3f4153facf88bed821d1f7331cec2700f432c427` | idem | sim |
| Checagem: `wespeaker_en_voxceleb_resnet34_LM.onnx` | 26.530.589 | `ce2c5db3fb2c438f1d58de35577c951bc27ea0d41ef74968de4a480a1a59e39b` | release `speaker-recongition-models` | sim |

- **Download do estudo:** cerca de **630 MB** de modelos e vozes (A sai do cache do app, se existir; senão mais ~47 MB), além dos pacotes Python do ambiente do estudo. **Disco:** até ~2 GB com pacotes extraídos e ~0,5 GB de áudio gerado, tudo no cache do estudo.
- **Download por candidato, para a régua:** A ~47 MB; B ~108 MB (segmentação + TitaNet-Large); C ~104 MB (os quatro arquivos usados). O `model.onnx` fp32 de ~397 MB do C não é baixado.
- Os pacotes Piper trazem `espeak-ng-data` (GPL-3.0). Ele só gera o áudio de teste, fica no cache e não entra no produto nem no repositório.

### D8. Etapas e previsão de tempo no PC

Previsão, não medida: vem do RTF publicado do C (0,008 a 0,026 num i9-13900HX em Linux), do tempo da ADR-0002 para o app e do tamanho relativo dos embeddings, com folga larga para um notebook. A primeira gravação da E4 mede o RTF real e o runner refaz a previsão das etapas seguintes antes de continuar. Cada etapa grava o que terminou e, ao recomeçar, pula as execuções cujos insumos têm o mesmo SHA-256.

| Etapa | O que faz | CPU | Tempo previsto |
| --- | --- | --- | --- |
| E0 | Baixar e conferir SHA-256; montar o ambiente do estudo | rede, CPU baixa | 5 a 15 min |
| E1 | Checagem de vozes (D3) | média | 5 a 10 min |
| E2 | Gerar corpus, gabaritos e manifesto | média | 10 a 30 min |
| E3 | Palavras congeladas (ASR `small`) | alta | 10 a 20 min |
| E4 | Calibração: 3 candidatos × 11 pontos × 16 min de áudio | alta (8 threads) | 30 a 95 min |
| E5 | Medição: 4 rodadas × 9 gravações × 3 repetições (pode ir em 3 janelas, uma por repetição) | alta | 65 a 140 min |
| E6 | Gate de RAM: 60 min de áudio com A (0,55), B e C | alta | 10 a 35 min |
| **Total obrigatório** | | | **cerca de 2,5 a 5,5 h** |
| E7 (opcional) | 120 min informativos; 1 thread; número de falantes informado (A e B); estresse de 10 vozes | alta | 35 a 110 min |
| E8 | Relatório | baixa | sem carga relevante |

E0 pode rodar a qualquer hora. E1 e E2 podem rodar com o PC em uso leve. E3 a E7 precisam do PC só para o estudo (janela combinada; noite é o melhor encaixe).

### D9. Relatório

`Docs/avaliacoes/diarizacao/relatorio.md`, com tudo o que a seção "Resultado esperado" do intent pede, mais:
- curva de calibração por candidato e ponto escolhido;
- comparação contra **A com 0,55** e contra **A calibrada**, lado a lado;
- matriz de vozes distintas, WER e F0 por voz; vozes usadas em cada gravação e quanto da fala é do Supertonic;
- manifesto com versões e SHA-256 (D7); atribuições: CC BY 4.0 (dataset do `edresson`, WeSpeaker VoxCeleb e TitaNet-Large pelo cartão da Hugging Face), aviso e cópia da OpenMDW 1.1 (C) e da OpenRAIL-M (Supertonic), caso algo seja redistribuído (o estudo não redistribui modelos);
- régua aplicada ponto a ponto e recomendação ao André.

## Critérios de aceite do estudo (para o G3 virar testes)

| CA | Critério | RF |
| --- | --- | --- |
| CA-DIAR-01 | Mesmo roteiro, semente e pacotes geram WAVs com o mesmo SHA-256; o RTTM bate com as falas do roteiro. | RF-01 |
| CA-DIAR-02 | A pontuação reproduz à mão um caso pequeno conhecido (collar ±0,25 s, sobreposição contada, componentes da DER). | RF-06 |
| CA-DIAR-03 | Hash diferente em qualquer arquivo para a E0 e nada roda. | RF-07 |
| CA-DIAR-04 | Nenhum arquivo de `pyproject.toml`, `uv.lock`, `backend/`, `frontend/`, `.github/` ou `tests/` (fora das fixtures novas) muda. | RNF |
| CA-DIAR-05 | Resultados JSON sem caminho absoluto, nome do PC, usuário, IP ou e-mail; `verify-hygiene.ps1` passa. | RNF |
| CA-DIAR-06 | Cada vaga de voz da medição tem AUC ≥ 0,95 contra as outras, ou o relatório declara a faixa reduzida. | RF-03 |
| CA-DIAR-07 | Os três candidatos seguem a mesma regra de calibração, e a curva inteira está no relatório. | RF-05 |
| CA-DIAR-08 | O relatório aplica a régua sem mudança e cada candidato tem passa ou falha por porta, com o número. | RF-08 |

## Decisões e alternativas descartadas

- **Sem ADR:** o estudo não muda arquitetura, contratos nem dependências do app. Uma adoção futura vira feature com ADR própria.
- **Um parâmetro por candidato:** calibrar também `min_duration_on/off` ou o tamanho de bloco do C daria mais graus de liberdade a quem tem mais botões e sobreajuste num conjunto pequeno. Descartado.
- **Embedding de checagem neutro:** usar o TitaNet para checar as vozes favoreceria A e B. Descartado.
- **Tom da mesma voz na medição principal:** descartado (D3).
- **Kokoro, `dii`, `miro`, pt_PT, Coqui, nuvem:** descartados (D3).
- **DER feita à mão:** `pyannote.metrics` (MIT) é a referência usual e evita erro de conta; o `md-eval` do NIST exige Perl. Descartado.
- **Limpar o cache do Windows para cache frio:** exige mudar o sistema. Descartado e declarado.
- **Gravações de 10 min:** 6 min ficam dentro da sugestão do intent (5 a 10), dão turnos suficientes e cabem nas janelas do PC; a gravação longa cobre a memória.
- **Export oficial do Nemotron no `sherpa-onnx`:** não é candidato do intent; vai para decisão do Maestro (ponto 7).

## Pontos de atenção

**Para o Maestro decidir antes de medir.** A régua do intent foi mantida como está; nada abaixo foi aplicado por conta própria.

1. **Referência da régua:** "stack atual" é A com 0,55 (como no app) ou A calibrada? Proposta: a régua vale contra A com 0,55, que é o texto literal, e o relatório mostra também contra A calibrada. Se B só passar contra A com 0,55, o relatório diz que o ganho veio do limiar, não do embedding.
2. **Piso da DER:** no áudio sintético a DER de A pode sair baixa (por exemplo, 4%). Aí "3 pontos" fica impossível e "20% de redução relativa" vira menos de 1 ponto, perto da diferença entre duas gravações da mesma faixa. Opções: manter, ou exigir também uma diferença absoluta mínima (por exemplo, 1 ponto).
3. **"≤ 2× o tempo da stack atual":** o embedding de B é ~2,5× maior (101 MB contra 40 MB) e B pode reprovar só no tempo, com RTF ainda longe de 0,5. Opções: manter, ou valer só o RTF ≤ 0,5.
4. **Unidade e soma do download:** a régua diz "≤ 150 MB" por candidato. C sozinho tem ~104 MB; se C entrar como motor opcional ao lado de A, o usuário baixa ~151 MB (144 MiB). Decidir MB ou MiB e se o limite é por candidato ou pelo total instalado.
5. **Duração do gate de RAM:** fixei 60 min com 8 vozes; 120 min fica informativo. Se as reuniões passarem de 1 h com frequência, o Maestro pode pedir 120 min.
6. **"Proveniência verificável com SHA-256":** B não tem SHA-256 publicado pelo autor, como o `titanet_small` que o app já usa. Proposta: hash fixado na primeira baixa e reproduzível conta como verificável, igual para A e B.
7. **Export oficial do Nemotron no `sherpa-onnx`:** o `k2-fsa/sherpa-onnx` publicou em 21/12/2026 `sherpa-onnx-nemotron-3-diarization-int8-2026-12-21.tar.bz2` (67.813.246 bytes, SHA-256 `cbc655c4bead88b20d4b229b84db6084631a1699170d3c8c5ea38bfa3e5ccf53`, publicado pelo GitHub), exportado do checkpoint oficial da NVIDIA, no mesmo runtime do app (API `OnlineSpeakerDiarization`, com perfil de 30,4 s para gravação inteira). Ele **não está na 2.0.4** (09/12/2026; o commit `e7160abf` veio 55 commits depois) e o PyPI ainda está na 2.0.4. Licença do pacote: **não confirmada** (o modelo de origem é OpenMDW 1.1). Opções: (a) manter só o export `joosthel`, como no intent; (b) medir também como C′, se sair versão publicada do `sherpa-onnx` com ele antes da execução, só no ambiente do estudo; (c) trocar C por ele. Recomendo (a), com (b) se a versão sair.
8. **Supertonic 3 como fonte de vozes:** é "português" sem variante declarada, e a checagem objetiva não mede sotaque. Opções: aceitar como complemento declarado (recomendo; uma escuta rápida por uma pessoa é opcional) ou usar só as 6 confirmadas e a faixa "5–6".

**Riscos e dependências:**
- Poucas vozes femininas confirmadas: Maria é a única com gênero feminino declarado fora do Supertonic. Sem o Supertonic, o corpus fica quase todo com vozes de gênero não declarado ou masculino, o que pode facilitar ou dificultar a separação; o relatório registra.
- `cadu` e `jeff` foram ajustadas da mesma base (`rdh`); a checagem decide se contam como duas vozes.
- `soundfile` traz `libsndfile`, binário novo no ambiente do estudo; o Smart App Control pode bloquear. O relatório registra. Numa adoção, o app leria o áudio pelo caminho atual, sem `soundfile`.
- C é conversão de terceiro, não oficial e não endossada pela NVIDIA; se a origem ou o hash falharem, C é marcado como não recomendado. O `onnx-community/Nemotron-3-Diarization-ONNX` fica só como alternativa a validar, como o intent prevê.
- O cartão oficial do Nemotron lista hardware NVIDIA e Linux como suportados; rodar em CPU no Windows depende do export e é justamente uma das portas medidas.
- O PC é compartilhado: com 8 threads o estudo ocupa a CPU inteira e as etapas E3 a E7 precisam de janela sem testes.
- Áudio sintético não representa sala real, celular na mesa nem reverberação (ressalva do intent).

## Licenças conferidas em fonte oficial

| Item | Licença | Situação |
| --- | --- | --- |
| TitaNet-Large (`nvidia/speakerverification_en_titanet_large`) | cartão oficial da Hugging Face: CC-BY-4.0; NGC: "licença do NeMo Toolkit" (repo `NVIDIA-NeMo/NeMo`: Apache-2.0) | as duas permitem uso comercial; **não confirmado** qual vale para o ONNX do `k2-fsa`. No relatório, tratar como CC-BY-4.0 (a mais exigente, com atribuição) até confirmar |
| Nemotron 3 Diarization (modelo oficial) | cartão oficial da NVIDIA: "Use of this model is governed by the OpenMDW License Agreement, version 1.1" | confirmada |
| Export `joosthel` (C) | OpenMDW-1.1 no cartão, no `LICENSE` (texto oficial) e no cabeçalho SPDX dos `.py`; "not affiliated with, or endorsed by, NVIDIA" | licença confirmada; origem de terceiro, conferida por commit e SHA-256 |
| Export Nemotron do `sherpa-onnx` (ponto 7) | modelo de origem OpenMDW 1.1; runtime Apache-2.0 | licença do pacote **não confirmada** |
| Vozes Piper `cadu`, `faber`, `jeff` / `edresson` | datasets CC0 / CC BY 4.0; repo `rhasspy/piper-voices` MIT | confirmadas |
| Supertonic 3 | pesos BigScience OpenRAIL-M; código MIT | confirmada |
| WeSpeaker VoxCeleb (checagem) | documentação oficial do WeSpeaker: segue a licença do dataset, CC BY 4.0 | confirmada |
| `pyannote.metrics` | MIT | a reconferir na versão fixada no G3 |

## Perguntas abertas do intent

- **Collar, sobreposição, fronteiras, duração, threads e critério de memória:** respondidas na D4 e na D6.
- **Rodada secundária com o número de falantes conhecido:** incluída para A e B na E7; C não aceita esse dado.
- **Outro export do Nemotron (`onnx-community`):** só se o `joosthel` falhar na origem ou no Windows; não é medido por padrão.
- **Divergência de licença do TitaNet-Large:** carregada adiante; não confirmado qual vale para o ONNX. Antes de qualquer adoção, confirmar com a NVIDIA ou o `k2-fsa`.
- **Benchmark independente citado na #48:** fora do estudo; não reverificado.

## Risco

**Baixo.** Sem dado pessoal, sem autenticação, sem migração, sem produção e sem mudança irreversível: o estudo só cria arquivos novos de estudo e documentos, e não toca o app. Label `risk:low`.

## Esforço

**3** (confirma a estimativa do G1). Pesa a favor: tudo fora do app, TTS e diarização pelo `sherpa-onnx` que o app já usa, DER por biblioteca pronta. Pesa contra: três fontes de voz, checagem de vozes, mixagem com sobreposição, calibração e execução em janelas no PC compartilhado. `WSJF = (3 + 2 + 3) / 3 = 2.67`, sem mudança. A adoção de um motor novo não está nesse esforço.
