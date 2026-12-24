# Intent: Avaliar diarização (separação de vozes) — estudo comparativo (`avaliar-diarizacao`)

Autor: André (@afcc2000) · Origem: issue #48 · Status: draft

Base: `69fbd1b0b0d75b4d4ef3d719c8025683e91fbcf1` (ponta atual de `sandbox/ata-ia-assinatura`). Refs #48, #1.

## Problema

A diarização atual é `sherpa-onnx` em CPU: segmentação `pyannote-segmentation-3.0` int8 + embedding `nemo_en_titanet_small` + clustering rápido (limiar 0,55). Funciona e é leve, mas **não há erro medido em áudio de reunião em PT-BR**; os números conhecidos são benchmarks públicos em inglês (AMI, DIHARD III, CALLHOME). A pesquisa da #48 levantou dois caminhos: trocar só o embedding atual pelo **TitaNet-Large** no mesmo runtime, ou avaliar o **NVIDIA Nemotron 3 Diarization** (até 8 falantes) por um export ONNX CPU int8 de terceiros. Sem medir os três no mesmo áudio sintético e na mesma máquina, não dá para decidir com evidência.

## Pergunta do estudo

Qual das três opções separa melhor as vozes em reuniões sintéticas em PT-BR com **2, 3, 4 e 5–8 falantes** (o "4 ou mais"), com quanto custo de tempo, memória e download no PC de referência Windows 11 **sem GPU dedicada**, e com qual licença — e vale a pena trocar o motor atual ou manter?

O estudo **não troca o motor do app**. O resultado é um relatório com recomendação ao André.

## Candidatos (os da #48)

### A — Stack atual (baseline)
- `sherpa-onnx` `OfflineSpeakerDiarization` (ONNX Runtime CPU), segmentação `sherpa-onnx-pyannote-segmentation-3-0/model.int8.onnx` + embedding `nemo_en_titanet_small.onnx` + `FastClustering` (`threshold=0.55`, `num_clusters=-1`; `expected_speakers` opcional).
- **Tamanho:** arquivo de segmentação 6,64 MB (model.int8 1,47 MB; model 5,72 MB); embedding 38,4 MB. **Download total ~45 MB; em disco ~40 MB** (int8).
- **Licenças conferidas:** runtime `sherpa-onnx` Apache-2.0; o arquivo de segmentação traz `LICENSE` MIT (CNRS, 2022) no próprio pacote; `titanet_small` é coberto pela licença do NeMo Toolkit (Apache-2.0), segundo o cartão do NGC.

### B — TitaNet-Large no mesmo runtime `sherpa-onnx`
- Troca só o embedding por `nemo_en_titanet_large.onnx` (96,7 MB no release público `k2-fsa/sherpa-onnx`, tag `speaker-recongition-models`; upstream `nvidia/speakerverification_en_titanet_large`, 96,9 MB).
- **Tamanho:** download total ~103 MB (segmentação 6,64 MB + embedding 96,7 MB); em disco ~98 MB. Aumento de ~58 MB sobre a stack atual.
- **Licença:** o cartão oficial da Hugging Face de `nvidia/speakerverification_en_titanet_large` diz **CC-BY-4.0**; o cartão do NGC para `titanet_large` diz "coberta pela licença do NeMo Toolkit" (Apache-2.0). As duas são permissivas e permitem uso comercial com atribuição, mas o texto de atribuição muda: **divergência a confirmar antes de qualquer adoção** (não confirmado qual vale para o arquivo ONNX exportado pelo k2-fsa).
- O k2-fsa exporta o `titanet_large` do NeMo; o benchmark independente citado na #48 (queda de DER macro de 32,8% para 8,1% com TitaNet-L) **não foi reverificado neste G1** e não substitui a medição no nosso áudio.

### C — NVIDIA Nemotron 3 Diarization (ONNX CPU int8)
- **Modelo oficial:** `nvidia/Nemotron-3-Diarization` existe na Hugging Face (público, sem gate), ~99,2M parâmetros, até **8 falantes**, streaming e offline, licença **OpenMDW 1.1** (uso comercial e não comercial permitido, segundo o cartão oficial). Arquivos oficiais: `.nemo` 189,5 MB, `model.safetensors` 378,6 MB, GGUF q8_0 102,1 MB. **A NVIDIA não publica ONNX oficial**; os formatos oficiais dependem de NeMo/PyTorch ou de runtimes alternativos.
- **Export citado na #48:** `joosthel/Nemotron-3-Diarization-ONNX` existe, é público, declara **OpenMDW 1.1** no cartão e no `LICENSE`, e é uma **conversão de terceiros, não oficial e não endossada pela NVIDIA**. Arquivos: `model.int8.onnx` 98,9 MB (padrão), `preprocessor_core.onnx` 0,1 MB, `model.onnx` (fp32) 379,0 MB, `diarize.py` + `constants.npz`; repositório ~501 MB no total. Dependências declaradas: `numpy`, `onnxruntime` e `soundfile`. Modo offline apenas (blocos de 30,4 s), até 8 falantes, ordenação por primeira aparição; memória cresce com a duração (~8 MB/min + base de 428 MB; estimativa de ~1,4 GB para 2 h, segundo o cartão).
- **Números publicados (não medidos por nós):** cartão da NVIDIA: DER 9,25% no AMI, 12,73% no DIHARD III, 9,10% no CALLHOME; cartão do export: int8 9,248% no AMI (16 reuniões), RTF 0,026 em 1 thread e pico de 570 MB numa gravação de 17,5 min, medidos em Linux (i9-13900HX), não em Windows.
- Existe também `onnx-community/Nemotron-3-Diarization-ONNX` (OpenMDW 1.1, público), outro export comunitário; **não é um quarto candidato**: se o export da #48 falhar na origem/integridade ou no Windows, registrar o motivo e, só se o Arquiteto quiser, apontar o outro export como alternativa a validar.

### Alternativas descartadas na pesquisa da #48 (não entram no comparativo)
Licenças conferidas em fonte oficial apenas para registro; não serão medidas:

| Alternativa | Licença confirmada | Motivo do descarte (da #48) |
| --- | --- | --- |
| DiariZen (`BUTSpeechFIT/DiariZen`) | Código MIT; **pesos CC-BY-NC 4.0** (não comercial), no `MODEL_LICENSE` do repo | Pesos não comerciais |
| `pyannote/speaker-diarization-community-1` | **CC-BY-4.0**, com gate (`gated=auto`, exige conta/aceite) | PyTorch e token/conta |
| `nvidia/diar_sortformer_4spk-v1` | **CC-BY-NC-4.0** (cartão HF) | Teto de 4 falantes e licença não comercial |
| Senko (`narcotic-sh/senko`) | Código MIT; pipeline usa pyannote segmentation-3.0 e CAM++; foco em GPU/Apple | DER fraco em reunião no README (26,5% no AMI-IHM); não é candidato |

## Áudio do estudo (só sintético, PT-BR)

- **Somente áudio sintético em PT-BR**, vozes fictícias geradas localmente (ex.: TTS do Windows/FFmpeg já usados nos fixtures), roteiro fictício e gabarito de falantes/turnos conhecido por construção. **Nenhuma gravação real**, nenhum dado pessoal, nada sai da máquina.
- **Faixas de vozes:** 2, 3, 4 e 5–8 (o "4 ou mais"). Mínimo: **6 gravações** — duas de 2 vozes, uma de 3, uma de 4, uma de 5 e uma de 8 —, cada uma com várias trocas de turno e duração suficiente para medir (sugestão: 5 a 10 min por gravação; o Arquiteto fecha na spec).
- **Caso de estresse opcional:** uma gravação com 9 ou mais vozes, para expor o teto de 8 do Nemotron; fica relatada à parte e **não entra** na média principal.
- **Igualdade de condições:** todos os candidatos recebem exatamente o mesmo áudio (16 kHz mono) e o mesmo gabarito; a rodada principal é no modo automático (sem informar o número de falantes), como o usuário comum usa; uma rodada secundária com o número de falantes conhecido pode separar erro de contagem de erro de separação, se o Arquiteto incluir.
- O gerador, o roteiro e o gabarito ficam reproduzíveis no repositório; o áudio sintético pode ser gerado localmente e não precisa ser versionado.

## Medidas (mesma máquina, mesmo áudio, mesma configuração)

1. **Erro de separação de vozes:** DER (Diarization Error Rate) por gravação e média macro por faixa de vozes (2, 3, 4, 5–8), com protocolo declarado (collar de 0,25 s; sobreposição e fronteiras conforme o Arquiteto fixar) e a decomposição em miss, alarme falso e confusão de falante; JER como medida secundária, se disponível. Reportar também o **acerto de falante por turno e por palavra** (contra o gabarito / transcrição de referência).
2. **Número de falantes detectado:** erro absoluto em relação ao número real, por gravação.
3. **Tempo:** tempo de parede da diarização por gravação, RTF (tempo ÷ duração do áudio) e tempo de carga do modelo; no **PC de referência Windows 11 x64 sem GPU dedicada** (Intel Core Ultra 9 288V, 32 GB RAM, o da ADR-0002; se for outro, declarar), com o mesmo número de threads; registrar cache frio e quente quando possível.
4. **Memória:** pico de RAM (RSS) por gravação e por faixa de vozes, com a duração correspondente.
5. **Download e disco:** tamanho do download de cada candidato (MB), tamanho em disco após extração, número de arquivos e origem.
6. **Licença e proveniência:** licença confirmada em fonte oficial, exigência de atribuição, restrição comercial, gate/token, origem do export, versão e **SHA-256** dos arquivos baixados.
7. **Operação no PC:** roda offline, sem GPU dedicada, sem conta/token e sem PyTorch/CUDA no runtime; registrar qualquer dependência nova, binário novo e o comportamento sob Smart App Control, se houver; registrar qualquer telemetria nova (o ONNX Runtime tem telemetria da Microsoft desativada só em parte, como já documentado em `Docs/PRIVACY.md`).

## Régua para recomendar ou não a troca (definida antes de medir)

**Portas eliminatórias** (falha em qualquer uma = candidato não recomendado):
- Licença permite uso comercial e download/redistribuição com atribuição, confirmada em fonte oficial; proveniência verificável com SHA-256; sem conta ou token.
- Roda 100% local no Windows 11 CPU sem GPU dedicada, sem enviar áudio ou dados para fora, sem telemetria nova além da já documentada.
- Download total da diarização **≤ 150 MB** (hoje ~45 MB) e pico de RAM **≤ 1,5 GB** no cenário de 8 vozes (o Arquiteto fixa a duração na spec).
- Diarização **≤ 2× o tempo da stack atual** na mesma máquina e RTF **≤ 0,5**.

**Porta de qualidade** (comparação sempre contra a stack atual no mesmo áudio):
- DER médio macro (faixas 2, 3, 4 e 5–8) pelo menos **3 pontos percentuais absolutos menor** que o atual (ou **≥ 20% de redução relativa**) **E** nenhuma faixa pior que a atual por mais de **1 ponto percentual**;
- erro do número de falantes detectado não pior que o atual na média;
- o acerto de falante por palavra/turno deve apontar na mesma direção (não pode piorar de forma relevante; o Arquiteto fixa o limite na spec).

**Como transformar o resultado em recomendação:**
- **Nenhum candidato passa na porta de qualidade →** recomendar **manter a stack atual** e registrar o número medido.
- **TitaNet-Large passa e é o de menor custo/risco →** recomendar **trocar só o embedding**, mantendo segmentação, runtime e clustering atuais.
- **Nemotron 3 passa na porta de qualidade e o TitaNet-Large não alcança o ganho, ou o ganho do Nemotron é materialmente maior (≥ 2 pontos percentuais de DER macro além do TitaNet-Large) →** recomendar **avaliar o Nemotron como motor opcional no seletor existente**, nunca como padrão sem nova evidência; a adoção futura exige download com SHA-256, fallback para o motor atual e texto de benefício sem jargão (#29).
- **Qualquer adoção é decisão do André** depois de ler o relatório; este estudo não altera o app.

## Resultado esperado (entregável do estudo)

Um **relatório comparativo versionado no repositório** (caminho definido pelo Arquiteto na spec; sugestão: `Docs/avaliacoes/diarizacao/relatorio.md`), com:
- pergunta, candidatos, versões e SHA-256, e o que foi confirmado ou ficou não confirmado em licença/proveniência;
- descrição do corpus sintético (roteiro, faixas de vozes, gabarito) e do protocolo reproduzível;
- tabela por gravação e resumo por faixa: DER e componentes, acerto de falante por turno/palavra, número de falantes detectado, tempo, RTF, pico de RAM, download e disco;
- licença e custo de operação de cada candidato;
- limitações (áudio sintético não substitui sala real, celular na mesa, reverberação e fala sobreposta; benchmarks publicados não são medida nossa);
- **recomendação ao André**: manter a stack atual, trocar só o embedding ou adicionar o Nemotron como motor opcional, com a justificativa ponto a ponto contra a régua acima;
- dados brutos e gerador/gabarito reproduzíveis (sem áudio real e sem dados pessoais).

Nenhuma mudança no motor do app, no seletor, na UI, em contratos ou em dependências de produção durante o estudo.

## Fora de escopo

- Trocar o motor de diarização do app, torná-lo padrão ou alterar UI, seletor, contratos ou dependências de produção (qualquer adoção vira feature/ADR própria depois da decisão do André).
- Áudio real, gravações de clientes, vozes humanas reais ou dados pessoais; outros idiomas.
- Avaliar ASR/Whisper/Cohere ou a ata com IA; integrar download em instalador ou primeiro uso (#27/#154 adiado); treinar ou ajustar modelos.

## Riscos e perguntas abertas

- **Áudio sintético** (TTS local) não representa sala real, microfone de celular, reverberação e fala sobreposta; os números valem para o corpus e não prometem o desempenho no áudio real do produto (mesma ressalva da #48).
- **Export ONNX do Nemotron é de terceiros e não oficial:** validar origem, integridade (SHA-256), licença e funcionamento no Windows antes de recomendar; se não for possível confirmar, o candidato é marcado como não recomendado.
- **Licença do TitaNet-Large divergente** entre o cartão da Hugging Face (CC-BY-4.0) e o do NGC (licença do NeMo Toolkit/Apache-2.0): confirmar antes de adotar; as duas são permissivas, mas a atribuição muda.
- **Números publicados** (AMI/DIHARD/CALLHOME, RTF em Linux, memória) são referência dos autores/exportador e não foram medidos por nós; o benchmark independente citado na #48 não foi reverificado neste G1.
- **Nenhuma pergunta que só o André responda neste G1:** a decisão de adotar ou não vem depois do relatório; o Arquiteto fecha na spec o protocolo exato (collar, sobreposição, duração, threads, critério de memória) sem mudar a pergunta nem a régua.

## WSJF (prévio; gravado no BACKLOG no G1)

Valor 3, urgência 2, redução de risco 3, esforço `3 (est.)` → **WSJF = 2.67**. O estudo não altera o app e pode andar em paralelo às frentes de UI; o Arquiteto recalcula o esforço no G2. A decisão de adotar um motor novo não está incluída no esforço deste estudo.
