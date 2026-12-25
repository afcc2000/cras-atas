# Plano (G3): Estudo comparativo de separação de vozes (`avaliar-diarizacao`)

| Campo | Valor |
| --- | --- |
| Issue | #163 (`Refs #48`) |
| Spec aprovada (G2) | [`spec.md`](spec.md), PR #171, merge `1e53c54d760d8d881b65754ec0198b61bd020067`, com as 8 decisões do Maestro de 24/12/2026 |
| Código lido | `sandbox/avaliar-diarizacao` @ `1e53c54d` |
| Risco, esforço, WSJF | baixo, 3, 2.67 |
| Data e autoria | 24/12/2026, Arquiteto (IA), aprovado no G3 (PR #173) |
| Emenda 1 | 24/12/2026, Arquiteto (IA), aprovada no G3 (PR #175, merge `930ead9c`) |
| Emenda 2 | 24/12/2026, Arquiteto (IA), aprovada no G3 (PR #178, merge `4fff835e`) |
| Emenda 3 | 24/12/2026, Arquiteto (IA), aprovada no G3 (PR #179, merge `7500f4e5`) |
| Emenda 4 | 24/12/2026, Arquiteto (IA), aprovada no G3 (PR #187, merge `18638ba8`) |
| Emenda 5 | 24/12/2026, Arquiteto (IA), **para novo G3**, antes de qualquer medição |

**Em uma frase:** sete fatias de código (gerador, runner, pontuação, conferência, régua), um ensaio curto que prova o caminho inteiro e só então as medições, em janelas liberadas pelo Maestro.

Quem implementa precisa deste arquivo, da `spec.md` e do `spec-kit.yaml`. A spec manda no protocolo (vozes, corpus, DER, tempo, RAM); este plano manda em arquivos, contratos, testes e execução. Se algo não bater, pare e devolva ao Maestro.

**Nada foi baixado, instalado ou medido no G3.** Versões, tamanhos e hashes vêm de metadados públicos.

### Emenda 1: lacunas fechadas

Limites da régua, candidatos, corpus, ordem das fatias e spec não mudam. A regra fica só no lugar indicado.

| # | Ponto | Onde está a regra | Fatias |
| --- | --- | --- | --- |
| 1 | P2: falha que deu certo ao rodar de novo | 4.3 (campos) e 4.9 (regra) | S1, S3, S7 |
| 2 | P6: `ram-60` conta como informação; na faixa 5–6, conta na porta | 4.9 | S7 |
| 3 | P1 e P2: o que é medido e o que é declarado por pessoa | 4.9 e 4.10 (`declaracoes.json`) | S1, S3, S7, X1 |
| 4 | Disco depois de extrair e número de arquivos | 4.4 e 4.10 (`manifesto.json`) | S1, S7, X1 |
| 5 | Formato da matriz de AUC, WER e F0 | 4.10 (`vozes.json`) | S1, S2, S7, X2 |
| 6 | WER sai antes da entrada gulosa | 4.5 | S2 |
| 7 | Vozes de `med-6b` e `ram-60` com 6 ou 7 aceitas, e as 2 variações de tom | 4.5 | S2, S5 |
| 8 | Similaridade de cosseno | 4.5 | S2 |
| 9 | Pasta dos pacotes de voz | 4.1 | S1, S2 |
| 10 | Base da sobreposição e da fatia de cada voz | 4.5 | S5, S7 |
| 11 | Duração aceita de `ram-60`, `ram-120` e `ensaio-2` | 4.5 | S5, X2 |
| 12 | Valores de `set` | 4.5 | S1, S5 |
| 13 | Desvio de ±3 dB e "pico da fala" | 4.5 | S5 |
| 14 | SHA-256 de arquivos de texto | 4.10 | S1, S5, S7 |
| 15 | Frases soltas e falas repetidas | 4.5 | S5, S7 |
| 16 | Execução sem nenhum turno: rótulo nulo, contado como erro | 4.6 (regra), 4.7, 4.8 e 4.10 | S1, S3, S4, S6 |
| 17 | CPU ocupada: tentativas, espera e média | 5.2 | S3 |
| 18 | Unidade de `cpu_idle_before` e formato de `power_plan` | 4.3 | S1, S3 |
| 19 | Fora da tomada ou estado desconhecido | 5.2 | S3 |

### Emenda 2: empates, trechos vazios e falas do roteiro

Mesma condição: limites, candidatos, corpus, ordem das fatias e spec não mudam. As duas contas (S4 e S6) seguem a mesma regra escrita.

| # | Ponto | Onde está a regra | Fatias |
| --- | --- | --- | --- |
| 1 | Empate de tempo nos acertos por palavra e por turno | 4.6 | S4, S6 |
| 2 | Trecho de duração zero não é fala nem falante | 4.6 | S4, S6 |
| 3 | `ram-120` usa a linha de `ram-60` em `allocation()` | 4.5 | S5 |
| 4 | Duração de `ensaio-2` não é checada | 4.5 | S5 |
| 5 | Início, fim e voz de cada fala do roteiro: `R/gabaritos/<gravação>.json` | 4.5 e 4.10 | S1, S4, S5, S6, S7, X2 |
| 6 | Mapeamentos ótimos empatados entre rótulo e voz | 4.6 | S4, S6 |
| 7 | Falante por palavra: a mesma conta do app, também nos empates | 4.7 e 4.8 | S3, S6 |
| 8 | Trecho de duração zero no falante por palavra: regra do ponto 2 | 4.6 e 4.8 | S6 |

### Emenda 3: fim do desempate entre mapeamentos

Mesma condição das anteriores. Só muda a regra "Mapeamentos ótimos empatados" da 4.6, para S4 e S6, que agora dá sempre um só vencedor. Diz o que faltava: quem vence quando os trechos de um rótulo são o começo dos do outro; que início e fim menores vencem; que o trecho não é cortado no fim do WAV; e como comparar número de rótulo e id de voz. Casos 8 a 10.

### Emenda 4: resultados da E7 opcional

Mesma condição das anteriores. A E7 continua opcional.

| # | Ponto | Onde está a regra | Fatias |
| --- | --- | --- | --- |
| 1 | A X3b publica `E7-*.json` só quando a E7 rodar | 3.2 | S1 (correção), X3b |
| 2 | A E7 nunca entra nas contas da régua, e `expected_speakers` não diz se o número foi informado ao motor | 4.3 | S3, S4, S6, S7 |

**Correção da S1, em PR próprio do Dev-1** (`fix/diar-s1-e7`), separado da S3:

- **Arquivos:** só `E/isolation.py`, com o padrão `R/execucoes/E7-*.json` a mais em `SLICE_PATTERNS["X3b"]`, e `E/tests/test_diar_isolation.py`.
- **Teste:** `test_optional_stage_files_belong_to_x3b`, escrito antes e falhando: `E7-A.json` é aceito na X3b e recusado na X3a.
- **Ordem:** G3 desta emenda, merge da correção, PR da S3. O código da S3 pode ser retomado logo depois do G3, porque nenhum arquivo é comum; só o PR dela espera, e traz antes a sandbox por merge.
- A chave das execuções não muda: `isolation.py` não entra em `engine_code_sha256`.

### Emenda 5: regra dos resumos e independência da conferência

Mesma condição das anteriores: limites das portas, candidatos, corpus, ordem das fatias e spec não mudam. A S6 tirou da saída da S4 cinco regras que o plano não dizia; nelas, "0 divergências" não provava nada.

| # | Ponto | Onde está a regra | Fatias |
| --- | --- | --- | --- |
| 1 | Uma regra por valor de `summary`, e o que fazer quando falta dado | 4.6, "Resumos" | S4, S6, S7 |
| 2 | Casos 11 e 12, feitos à mão, obrigatórios nas duas contas e no relatório | 4.6 | S4, S6, S7 |
| 3 | O que faz a conferência valer sem um Dev que nunca viu `scoring/` | 4.8 e 5.4 | S6, S7, X3b |
| 4 | Quando `crosscheck.py` pode virar a conta oficial | 11 | S6, S7 |

**Ordem em que foi escrita:** a regra e o caso 11 saíram da spec e do uso no relatório e foram commitados (`cab9278`) antes da comparação com o código. O autor já tinha visto a função de resumo da S4 na Emenda 4. Depois da comparação mudaram: a forma de `with_supertonic` e `without_supertonic`, `first_s` e `ram` por gravação, o mínimo de 3 repetições, as tolerâncias, a repetição 3 e a marca de primeira execução de `med-2a` no caso 11, e o caso 12 inteiro.

**O que muda no código:**

| Fatia | Já bate | Muda |
| --- | --- | --- |
| **S4** `aggregate.py`, `score.py` | faixas, macro, `sum_s` e `rtf` com dados completos, máximo de RAM, DER fora da medição | `micro` pela mediana da DER, não pela soma das medianas de miss, alarme falso e confusão; `first_s` pelo menor `started_at_utc`, não pela ordem do arquivo; menos de 3 repetições dá nulo; RAM sem leitura é nulo, não chave ausente |
| **S6** `crosscheck.py` | o mesmo | `micro`, `first_s` e menos de 3 repetições, como na S4 |
| **S7** `gates.py`, `report.py` | portas, faixas e macro com dados completos, média simples com e sem Supertonic | `micro` soma as três repetições; "1ª execução" usa a repetição 1 sem olhar `first_of_session`; com dado faltando, a faixa, a micro e o grupo saem com o que sobrou; faltam o acréscimo de RAM (spec, D6) e, por gravação, o pico de RAM e o tempo de carga (intent, medidas 3 e 4) |

A S7 recalcula portas e relatório a partir de `runs[]` e de `execucoes/`, sem usar `summary`. Por isso nenhuma diferença acima muda uma porta, e por isso a S6 sozinha não confere o relatório: ele também passa pelos casos 11 e 12 e pelo item 10 da 5.4.

**Quem corrige, com o teste escrito antes e falhando:**

1. **Dev-3**, PR próprio da S4 (`fix/diar-s4-resumos`), só `aggregate.py`, `score.py` e os testes deles.
2. **Dev-1**, no PR da S6 (#194). Os números do teste vêm da tabela da 4.6, nunca da saída da S4.
3. **Dev-3**, no PR da S7 (#191).

Os três podem andar em paralelo depois do G3, porque nenhum arquivo é comum. Tudo entra antes da X1.

### Spec × plano: o que mudou ao detalhar

Nenhum RF, CA ou número do protocolo muda.

| # | Ponto da spec | Como o plano resolve |
| --- | --- | --- |
| 1 | D2 põe o `soundfile` no lock do estudo, porque o `diarize.py` do C o importa no topo | O `diarize.py` só **usa** o `soundfile` dentro de `main()`. O estudo importa o módulo com um substituto vazio em `sys.modules` e passa o áudio em memória. Sai um binário novo (`libsndfile`) |
| 2 | D2 fala num ambiente do estudo com tudo | Medição, vozes e ASR rodam no ambiente do app como ele está (`uv run --locked`), sem mudar nada nele. O ambiente próprio fica **só para a pontuação** |
| 3 | `pyannote.metrics` declara `scikit-learn` e `pyannote.database` | Ficam fora do lock: no código da 4.3.0, só `binary_classification.py` e `cli.py` os importam, e o estudo não usa nenhum dos dois |
| 4 | Licença do `pyannote.metrics` "a reconferir no G3" | **Reconferida: MIT** (arquivo de licença no tag da 4.3.0). Seção 7 |
| 5 | Mapeamento de falantes "o mesmo da DER" | O `optimal_mapping` público não aplica o collar. Usar a sequência da seção 4.6 |

## 1. Arquivos que mudam

**Fora desta lista, não mexe.** Tudo é novo, menos `Docs/STATE.md` e `intent/BACKLOG.md`. `backend/`, `frontend/`, `.github/`, `pyproject.toml`, `uv.lock` e os testes do app não mudam.

`E/` = `scripts/diarization_eval/` · `F/` = `tests/fixtures/diarization_eval/` · `R/` = `Docs/avaliacoes/diarizacao/`

| Caminho | Fatia | O que é |
| --- | --- | --- |
| `E/__init__.py`, `E/__main__.py` | S1 | Pacote (vazio) e CLI com **todos** os subcomandos já registrados, importados só na hora de usar |
| `E/README.md`, `E/ruff.toml` | S1 | Como rodar, parar, retomar e limpar; ruff do estudo (`extend` do `pyproject.toml` da raiz, `S101` liberado nos testes do estudo) |
| `E/contracts.py` | S1 | Tipos, chaves, grades, ids e códigos de saída (só stdlib) |
| `E/assets.json`, `E/integrity.py` | S1 | Lista fixa de downloads; download, SHA-256 e extração segura |
| `E/privacy.py`, `E/isolation.py`, `E/cleanup.py` | S1 | Trava de publicação, `check-isolation` e `clean` |
| `E/tests/conftest.py`, `E/tests/test_diar_{contracts,integrity,privacy,isolation,cleanup}.py` | S1 | Testes; o `conftest.py` bloqueia rede e aponta o cache para uma pasta temporária |
| `E/voices.py`, `E/voice_check.py`, `E/tts_sapi.ps1`, `E/tts_onecore.ps1` | S2 | Síntese por voz e checagem de vozes distintas |
| `F/vozes.json`, `F/frases-checagem.json` | S2 | Lista ordenada de vozes e as 20 frases da checagem |
| `E/tests/test_diar_{voices,voice_check}.py` | S2 | Testes |
| `E/engines.py`, `E/worker.py`, `E/runner.py`, `E/pc_state.py` | S3 | Motores A, B e C; um processo por execução; fila, janela, parada e retomada; estado do PC |
| `E/words.py`, `E/labels.py`, `E/publish.py`, `E/rehearsal.py` | S3 | Palavras congeladas, falante por palavra, consolidação dos resultados e ensaio |
| `E/tests/test_diar_{engines,runner,pc_state,labels,publish,rehearsal}.py` | S3 | Testes |
| `E/scoring/pyproject.toml`, `E/scoring/uv.lock` | S4 | Ambiente só da pontuação (seção 7) |
| `E/scoring/{__init__,score,calibration,aggregate}.py`, `E/scoring_launch.py` | S4 | DER, JER, acertos, escolha do parâmetro, médias; chamada do ambiente próprio |
| `E/scoring/tests/test_{score,calibration,aggregate}.py` | S4 | Testes |
| `E/corpus.py`, `E/groundtruth.py`, `F/roteiros/*.json` | S5 | Mixagem, gabarito e roteiros fictícios |
| `E/tests/test_diar_{corpus,groundtruth,scripts}.py` | S5 | Testes |
| `E/crosscheck.py`, `E/tests/test_diar_crosscheck.py` | S6 | Segunda conta, independente |
| `E/gates.py`, `E/report.py`, `E/tests/test_diar_{gates,report}.py` | S7 | Régua e relatório |
| `R/manifesto.json` | X1, X2 | Arquivos com SHA-256 e tamanho em disco (X1); vozes, gravações e WAVs com SHA-256 (X2) |
| `R/declaracoes.json` | X1 | Fatos de P1 e P2 declarados por pessoa, com a fonte |
| `R/vozes.json`, `R/gabaritos/*.rttm`, `R/gabaritos/*.json` | X2 | Matriz de AUC, WER e F0; gabaritos; falas do roteiro com início, fim e voz |
| `R/palavras/*.json`, `R/calibracao.json`, `R/execucoes/*.json`, `R/pontuacao.json` | X3 | Palavras congeladas, parâmetro escolhido, resultados brutos, números |
| `R/conferencia.json`, `R/regua.json`, `R/relatorio.md` | X4 | Conferência, régua e relatório |
| `Docs/STATE.md`, `intent/BACKLOG.md` | X4 | Situação do estudo (alterados) |

**Dois cuidados com o repositório:** um teste do app lê todo `scripts/**/*.py` como UTF-8 e faz o parse, então nada de BOM nem de `.venv` dentro de `scripts/`; e o `verify-hygiene.ps1` recusa texto acima de 2 MB.

## 2. Ordem do trabalho

1. **Leva 1:** `S1`. Fixa contratos e CLI, para nenhuma fatia paralela editar o mesmo arquivo.
2. **Leva 2, em paralelo:** `S2`, `S3`, `S4`. **Primeiro passo da `S4`, antes de escrever código:** montar o ambiente da pontuação e importar `pandas`, `scipy` e `pyannote.metrics` neste PC. Se o Windows bloquear, parar e avisar o Maestro (decisão 1 da seção 11).
3. **Leva 3, em paralelo:** `S5`, `S6`, `S7`.
4. **`X1`:** E0 (baixar e conferir) e o ensaio curto.
5. **`X2`:** E1 e E2. **Antes da E4**, conferir se existe versão publicada do `sherpa-onnx` com o C′ e licença confirmada (decisão 7 da spec). Se existir, o Maestro é avisado e o C′ vira emenda deste plano; se não, o relatório o cita.
6. **`X3`:** E3 a E6 (E7 opcional), só em janela liberada.
7. **`X4`:** conferência pelo QA, régua e relatório. **`X5`:** limpeza.

Cada fatia é um PR para `sandbox/avaliar-diarizacao` (`feat/diar-<fatia>` para código, `exec/diar-<fatia>` para resultados): Dev, **QA, depois Revisor**, merge commit. Testes novos primeiro, falhando pelo motivo certo.

**As fatias de código não baixam modelo nem voz.** O único download delas é o ambiente da pontuação, na `S4` (~62 MB). O que depende de modelo é provado no ensaio (`X1`); defeito achado ali vira PR de correção da fatia dona.

**Dependência externa:** o CI não monitora `sandbox/avaliar-diarizacao`, e a autorização do André de 24/12/2026 para mudar o workflow não inclui esta sandbox. Nenhuma fatia toca em `.github/`. Por isso Dev e QA rodam a **bateria local completa** (seção 6) e colam o resultado no PR.

## 3. Fatias

### 3.1. Código do estudo

| Fatia | Arquivos | Depende de | Risco | Perfil |
| --- | --- | --- | --- | --- |
| **S1** Contratos, integridade, privacidade, limpeza | linhas S1 da seção 1 | G3 aprovado | médio (apaga pasta no `clean`) | sênior (**Dev-1**) |
| **S2** Vozes e checagem | linhas S2 | S1 | baixo | padrão (**Dev-2**) |
| **S3** Runner, motores, retomada, ensaio | linhas S3 | S1 | médio (processos, tempo e RAM) | sênior (**Dev-1**) |
| **S4** Pontuação, calibração e lock | linhas S4 | S1 | médio (binários novos) | padrão (**Dev-3**) |
| **S5** Corpus, gabarito e roteiros | linhas S5 | S1, S2 | baixo | padrão (**Dev-2**) |
| **S6** Conferência independente | linhas S6 | S1 | baixo | padrão (**Dev-1**; nunca quem fez a S4) |
| **S7** Régua e relatório | linhas S7 | S1, S4 | baixo | padrão (**Dev-3**) |

"Risco" aqui é o da fatia; o do estudo é baixo (`risk:low`). Nenhum arquivo aparece em duas fatias da mesma leva.

### 3.2. Execução no PC e relatório

| Fatia | O que faz | Arquivos no PR | Depende de | Risco | Perfil |
| --- | --- | --- | --- | --- | --- |
| **X1** Preparo e ensaio | E0, `rehearsal` e declarações | `R/manifesto.json`, `R/declaracoes.json` | S1 a S7 | baixo | sênior (**Dev-1**) |
| **X2** Vozes e corpus | E1, E2 e checagem do C′ | `R/manifesto.json`, `R/vozes.json`, `R/gabaritos/`; ajuste de `F/roteiros/`, se preciso | X1 com ok do QA | baixo | sênior (**Dev-1**) |
| **X3a** Palavras e calibração | E3 e E4 | `R/palavras/`, `R/calibracao.json`, `R/execucoes/E4-*.json` | X2, **janela liberada** | médio (tempo de PC) | sênior (**Dev-1**) |
| **X3b** Medição e RAM | E5 e E6 (E7 opcional) | `R/execucoes/E5-*.json`, `E6-*.json`, `R/pontuacao.json`; `R/execucoes/E7-*.json` só se a E7 rodar | X3a **mergeada**, **janelas liberadas** | médio (tempo de PC) | sênior (**Dev-1**) |
| **X4** Relatório | régua, relatório, STATE e BACKLOG | `R/conferencia.json`, `R/regua.json`, `R/relatorio.md`, docs | X3b com conferência do QA | baixo | padrão (**Dev-3**) |
| **X5** Limpeza | `clean --apply` | nenhum (resultado na #163) | X4 mergeada e ok do QA | médio (apaga pasta) | sênior (**Dev-1**) |

**E7 na X3b:** sem E7, nenhum `E7-*.json` existe, e isso não é falta. Com E7, os arquivos entram no mesmo PR, com todas as tentativas, e o `score` roda depois deles. O `check-isolation` só olha o caminho; o QA confere que a E7 rodou pela janela (seção 5.4, item 6).

## 4. Contratos

### 4.1. Pasta de trabalho e ambientes

- `DIAR_EVAL_CACHE` é obrigatória e aponta para uma pasta **só do estudo, fora do repositório**. Sem ela, o comando sai com código 2 e explica como definir. Na criação, a pasta recebe o marcador `.diar-eval-cache`.
- Subpastas: `downloads/`, `models/`, `voices/`, `utterances/`, `wav/`, `runs/<etapa>/`, `rehearsal/`, `scoring-venv/`, `uv/`.
- **Pacote de voz:** `voices/<pacote>/`, onde `<pacote>` é o nome do arquivo sem `.tar.bz2`, igual ao campo `package` de `F/vozes.json`. Os arquivos ficam direto nessa pasta, sem repetir a pasta raiz do `.tar`. A S1 extrai, a S2 lê.
- **Pasta recusada:** igual, dentro ou acima do cache de modelos do app (`config.shared_models_root()`) ou do repositório; igual ou acima da pasta do usuário; raiz de disco. Comparar caminhos já resolvidos.
- O cache de modelos do app é **só leitura**: o runner confere o SHA-256 dos arquivos de A, copia para o cache do estudo e usa a cópia. O whisper `small` é lido onde já está.
- Pontuação: `scoring_launch.py` define `UV_PROJECT_ENVIRONMENT=<cache>/scoring-venv` e `UV_CACHE_DIR=<cache>/uv` e chama `uv run --project scripts/diarization_eval/scoring --locked --offline python -m scripts.diarization_eval.scoring.<módulo>` na raiz do repositório. Na execução, só a E0 roda sem `--offline`.
- Depois da E0, todo processo leva `HF_HUB_OFFLINE=1` e `ORT_DISABLE_TELEMETRY=1`.

### 4.2. CLI

`uv run --locked python -m scripts.diarization_eval <comando>`

| Comando | Etapa | Faz |
| --- | --- | --- |
| `prepare` / `prepare --verify-remote B` | E0 | baixa, confere e extrai; a opção baixa B de novo e só compara o hash |
| `rehearsal` | ensaio | seção 5.1 |
| `voices`, `corpus` | E1, E2 | checagem de vozes; WAVs, gabaritos e manifesto |
| `words`, `calibrate`, `measure --repetition N`, `ram`, `extras` | E3 a E7 | exigem `--window` e `--until`; `calibrate` roda a grade, pontua, escolhe e amplia a grade se preciso |
| `status`, `publish` | todas | o que falta e previsão; consolida `runs/` em `R/` |
| `score`, `crosscheck`, `gates`, `report [--check]` | E8 | números, conferência, régua, relatório |
| `check-isolation --base <ref> [--slice <fatia>]`, `clean [--apply]` | | arquivos fora da lista do estudo ou, com `--slice`, da fatia; limpeza |

Saídas: 0 ok; 1 falha inesperada; 2 uso ou pré-condição; 3 integridade; 4 janela ou estado do PC; 5 parado a pedido.

### 4.3. Execução (`RunSpec` e `RunResult`)

- `RunSpec`: `stage`, `candidate` (`A`, `B`, `C`), `variant` (`A055`, `Acal`, `Bcal`, `Ccal`, `cal`), `param` (texto com 2 casas), `recording`, `repetition`, `threads`, `expected_speakers`, `wav_sha256`, `model_sha256`, `engine_code_sha256`.
- **Chave** = SHA-256 do JSON canônico do `RunSpec` (`sort_keys=True`, separadores sem espaço, UTF-8). `engine_code_sha256` = SHA-256 de `engines.py`, `worker.py` e `contracts.py` com fim de linha normalizado para LF.
- `RunResult`: o `RunSpec`, a chave, `status` (`ok` ou `falhou`) e `reason`; `turns` (`[início, fim, falante]`, segundos com 4 casas; lista vazia é resultado válido); `t_load_s`, `t_proc_s`; memória em bytes (`base_audio`, `after_model`, `peak_working_set`, `peak_pagefile`); `cpu_idle_before`, `ac_power`, `power_plan`, `first_of_session`; versões; `started_at_utc`; `window`; `dry_run`; e os cinco campos abaixo, que alimentam a P2 (S1 define, S3 grava, S7 lê):

  | Campo | Tipo | Valor |
  | --- | --- | --- |
  | `attempt` | inteiro | 1 na primeira vez; mais 1 a cada `--retry-failed` da mesma chave |
  | `failure_kind` | texto ou nulo | nulo em `ok`; em `falhou`, um destes: `windows_block`, `out_of_memory`, `crash` (o worker morreu sem responder) ou `error` (o resto) |
  | `provider` | texto | `cpu` se todas as sessões do motor usam só CPU; senão, os nomes achados |
  | `network_attempts` | inteiro | conexões e consultas de nome feitas pelo Python do worker, contadas com `sys.addaudithook` (`socket.connect`, `socket.getaddrinfo`) |
  | `windows_build` | inteiro | `sys.getwindowsversion().build` |

- Estado do PC, lido antes de cada execução (S1 define, S3 grava; regras na seção 5.2):

  | Campo | Tipo | Valor |
  | --- | --- | --- |
  | `cpu_idle_before` | número ou nulo | %, de 0 a 100: média de CPU ociosa na janela de 10 s que liberou a execução; nulo na E4, que não espera |
  | `ac_power` | booleano | na tomada; sempre verdadeiro num resultado, porque sem tomada nada roda |
  | `power_plan` | texto | GUID do plano de energia ativo, em minúsculas e sem chaves; o nome não serve, porque muda com o idioma do Windows |

- `windows_block`: `OSError` com `winerror` 1260, 4551 ou 4556 a 4559, ou `ImportError` com o texto de `ctypes.FormatError` de um deles, ao iniciar o worker ou dentro dele.
- Todas as tentativas são publicadas em `R/execucoes/`; por chave, no máximo uma é `ok`. `S4` e `S6` leem só as `ok`. Parada a pedido e pré-condição (saídas 2 a 5) não são falha e não geram `RunResult`.
- **`expected_speakers`** é sempre o número real de vozes da gravação. Ele não diz se o número foi informado ao motor.
- **Número informado ao motor:** só na E7, em A e B, nas gravações `med-*` com 8 threads. Todo o resto é automático, inclusive `ram-120`, `estresse-10` e a rodada com 1 thread.
- **A E7 é só informação:** nenhum resultado dela entra em faixa, macro, micro, contagem de repetições, soma de tempo, P2 a P6 nem Q1 a Q5. O filtro é `stage`, nunca `expected_speakers`. `pontuacao.json` não ganha campo novo.
- Gravações: `cal-2`, `cal-3`, `cal-4`, `cal-6`; `med-2a`, `med-2b`, `med-3a`, `med-3b`, `med-4a`, `med-4b`, `med-5`, `med-6`, `med-8` (ou `med-6b`, se faltarem vozes); `ram-60`; opcionais `ram-120` e `estresse-10`; `ensaio-2`.

### 4.4. Integridade (`assets.json`, `integrity.py`)

- `assets.json` repete a tabela D7 da spec: URL fixa, bytes, SHA-256, licença e candidato. Para o C, também os blobs git dos arquivos sem LFS: `diarize.py` 29.205 B `f5b301bc922208c9b7c1c3f9e9b51db803a5fdec`; `LICENSE` 2.619 B `ec297ac5456384786644013ec196da33b916be97`; `NOTICE` 3.748 B `b427088d8139bf12a886e424c5e252278c543c6b` (SHA-1 de `"blob <bytes>\0"` mais o conteúdo).
- Baixar para `.part`, conferir tamanho e SHA-256, depois `os.replace`. Diferença: apagar o `.part`, sair com 3, sem nova tentativa nem outra fonte. `User-Agent` genérico, sem nome do projeto.
- **B** entra com `sha256: null`. A primeira baixa grava o hash em `R/manifesto.json` com `author_hash: false`; daí em diante o hash do manifesto é obrigatório. `prepare --verify-remote B`, rodado pelo QA, prova que ele se repete.
- Pacotes `.tar.bz2`: `tarfile` com `filter="data"`, numa pasta nova, sem links nem caminho fora do destino.
- **Tamanho em disco:** cada item de `assets[]` ganha `installed_bytes` (inteiro, bytes) e `installed_files` (inteiro, quantidade), medidos na E0 sobre o que fica no cache para uso; o pacote baixado não entra. Arquivo solto: `bytes` e 1. Do pacote de segmentação fica só `model.int8.onnx`, como no app; ele não vira item próprio, senão o download contaria duas vezes.
- O `diarize.py` do C é lido por uma pessoa da squad antes de rodar e só é importado se o blob git bater.

### 4.5. Vozes, corpus e gabarito

- `voices.synthesize(voice_id, text) -> (amostras float32 16 kHz mono, sha256)`, com cache por voz e texto. Piper: `noise_scale=0` e `noise_scale_w=0`. Supertonic: `GenerationConfig` com `extra` contendo `lang="pt"` e semente fixa, **atribuindo o dicionário inteiro**: no `sherpa-onnx` 2.0.4, mudar `extra` item a item é ignorado e a voz sai em inglês (achado do Dev-3 na S2, com teste). Maria por SAPI, Daniel por WinRT, os dois pelo Windows PowerShell 5.1. O texto vai por arquivo UTF-8, nunca na linha de comando.
- Checagem: um embedding por frase, similaridade de **cosseno**. AUC do par = chance de uma similaridade "mesma voz" (das duas vozes) ser maior que uma "entre as duas", com empate valendo meio.
- **Ordem da checagem:** primeiro sai a voz com WER acima de 20%; depois vem a entrada gulosa, na ordem de `F/vozes.json`, só com as que ficaram. Assim uma voz ruim não ocupa lugar nem barra outra. WER da voz = edições ÷ palavras, somadas nas 20 frases, em minúsculas e sem pontuação. F0 por autocorrelação com `numpy`, de 60 a 400 Hz, só como informação.
- **Alocação fixa**, pela ordem de entrada (1 = primeira voz aceita):

| Gravação | Vozes | Gravação | Vozes |
| --- | --- | --- | --- |
| `med-2a` / `med-2b` | 1, 2 / 3, 4 | `med-5` / `med-6` | 1 a 5 / 1 a 6 |
| `med-3a` / `med-3b` | 1, 3, 5 / 2, 4, 6 | `med-8`, `ram-60` | 1 a 8 |
| `med-4a` / `med-4b` | 1 a 4 / 3 a 6 | `estresse-10` (opcional) | 1 a 10 |
| `cal-2`, `cal-3`, `cal-4`, `cal-6`, com 14 ou mais aceitas | 9, 10; 11 a 13; 9, 11, 12, 14; 9 a 14 | as mesmas, com menos de 14 | 5, 6; 1, 4, 6; 2, 3, 5, 6; 1 a 6 |

  **Com 6 ou 7 vozes aceitas**, vale a faixa "5–6" da spec, com `med-6b` no lugar de `med-8`:
  - `med-6b`: vozes 1 a 6, como `med-6`, com outro roteiro. A sétima, se houver, fica fora da medição, declarada.
  - `ram-60`: vozes 1 a 6 mais as variações de tom das vozes 1 e 2, com os ids `V01T` e `V02T`. O filtro é o do fixture atual do app: `asetrate=16000*0.76,aresample=16000,atempo=1.315`. `allocation()` (S2) devolve `pitch_variants: {"ram-60": [1, 2]}`, com as posições; a S5 aplica o filtro.

  `ram-120`, se rodar, usa as mesmas vozes de `ram-60` e não tem linha própria: a S5 lê a entrada `ram-60` de `allocation()["recordings"]` e de `allocation()["pitch_variants"]`. **Com menos de 6 aceitas, parar e avisar o Maestro.**
- Roteiro: `{"id", "set", "seed", "coordinator", "turns": [{"slot", "text", "gap_ms", "backchannels": [{"slot", "text", "at"}]}]}`. `gap_ms` de 200 a 1000 é pausa; de −300 a −1200 é começo antecipado; `at` (0 a 1) é a posição da resposta curta dentro do turno. Números por extenso, nomes fictícios. `set` é um destes, também no manifesto: `calibracao`, `medicao`, `ram`, `ensaio`, `estresse`.
- `groundtruth.py` faz o gabarito pela D4 da spec; o "pico da fala" é o quadro de 10 ms com maior RMS daquela fala. `corpus` só aceita a gravação se ela cumprir o protocolo: a duração abaixo, sobreposição de 6% a 10%, no máximo 2 vozes juntas, coordenação de 25% a 35%, demais vozes com 6% ou mais e 3 turnos ou mais. Fora disso, sai com 2 e o número; o roteiro pode ser ajustado **até a E2 terminar, nunca depois**.

  | Gravação | Duração aceita |
  | --- | --- |
  | `cal-*` | 4 min ± 20 s |
  | `med-*`, `estresse-10` | 6 min ± 30 s |
  | `ram-60` | 60 a 65 min |
  | `ram-120` | 120 a 130 min |
  | `ensaio-2` | não é checada; "cerca de 45 s" é só o alvo do roteiro |

  `ram-60` nunca fica abaixo de 60 min: a spec mede a RAM em 60 min, e um áudio mais curto deixaria a P4 mais fácil. `ensaio-2` nunca é recusado, porque nenhum número dele sai do ensaio: a duração não gera nem aviso, e o resto do protocolo que fugir vira aviso.
- **Falas do roteiro:** `corpus` grava também `gabaritos/<gravação>.json`, ao lado do RTTM, inclusive no ensaio. Uma entrada por item de `turns[]` do roteiro, na mesma ordem; resposta curta não entra, porque não é turno (D4). `start` e `end` são os da fala já aparada, no tempo do WAV, com as pausas internas dentro. É daqui que sai o "turno" do acerto por turno, já que o RTTM corta nas pausas. DER, JER e acerto por palavra seguem no RTTM.
- **Bases das porcentagens**, sobre a fala ativa do gabarito: sobreposição = tempo com 2 vozes ÷ tempo com alguma voz; fatia de cada voz, da coordenação e do Supertonic (`supertonic_share`) = fala dela ÷ soma da fala de todas as vozes.
- **Falas repetidas:** fora de `ram-60` e `ram-120`, a mesma voz não repete o texto inteiro de um turno na mesma gravação, porque o áudio sairia idêntico e a spec só permite reaproveitar fala na gravação longa. Respostas curtas podem repetir.
- **Limitações dos roteiros, fixas no relatório (S7):** são frases soltas, sem diálogo coerente; a mesma voz repete frases dentro de turnos diferentes; `ram-60` e `ram-120` reaproveitam um banco curto de falas. Nenhuma porta muda: A, B e C recebem o mesmo áudio, as palavras são transcritas uma vez só para todos, `ram-60` mede custo e a DER dela fica fora das médias. O que muda é a leitura: o áudio é mais fácil que uma reunião real, então DER e acertos não preveem o uso real, e a diferença entre candidatos pode sair menor.
- WAV gravado com o módulo `wave`, PCM 16 bits; ruído e desvios com `numpy.random.default_rng(seed)`. Desvio de volume: um sorteio uniforme entre −3 e +3 dB por voz em cada gravação, igual do começo ao fim dela. Se alguma voz não repetir bit a bit, as falas em cache viram a referência, com SHA-256 no manifesto, e o relatório declara.

### 4.6. Pontuação e calibração (`scoring/`)

- Antes de pontuar: unir os trechos do mesmo falante que se tocam ou se cruzam, na referência e na hipótese. UEM explícito, de 0 até a duração do WAV.
- DER principal: `DiarizationErrorRate(collar=0.5, skip_overlap=False)`. O `collar` é a largura total (conferido no código da 4.3.0), logo ±0,25 s. JER com os mesmos valores.
- **Mapeamento usado nos acertos:** `ref_c, hyp_c = metric.uemify(ref, hyp, uem=uem, collar=0.5, skip_overlap=False)` e depois `metric.optimal_mapping(ref_c, hyp_c)`, sem `uem`.
- **Palavra com rótulo nulo ou sem par no mapeamento:** conta como avaliada e errada. O nulo nunca entra no mapeamento nem em `speakers_with_words`.
- **Execução `ok` sem nenhum turno:** o mapeamento é vazio; DER 100% (só miss), `speakers_found` e `speakers_with_words` 0, todas as palavras avaliadas e todos os turnos errados. Entra nas médias como qualquer outra.
- **Trecho de duração zero** (`fim <= início`, nos valores gravados em `turns`): não é fala. Sai antes de tudo (DER, JER, mapeamento, acertos, `speakers_found` e falante por palavra), como o app já faz, e continua gravado em `turns`.
- **Tempos:** no mapeamento e nos acertos, passar cada início e fim para microssegundos inteiros (o mais próximo) antes de somar. Empate é igualdade exata, e nenhum empate interrompe a pontuação. Só o falante por palavra segue outra conta, a do app (4.8).
- **Turno** = uma entrada de `turns[]` de `gabaritos/<gravação>.json` (4.5), nunca um trecho do RTTM.
- **Empate nos acertos**, para a voz do gabarito na palavra e para o rótulo no turno. Vence, nesta ordem:
  1. quem tem mais tempo no intervalo, somando os trechos;
  2. quem começa primeiro: início do primeiro trecho, já unido, com tempo em comum com o intervalo, sem cortar na borda;
  3. o menor id de voz (`V01` antes de `V02`); no turno, o id da voz pareada com o rótulo, com rótulo sem par por último.

  No turno, rótulo sem par também concorre e, se vencer, é erro. O número bruto do rótulo nunca decide, porque cada candidato numera do seu jeito. Palavra com exatamente metade do tempo em sobreposição, ou de duração zero, fica em `words_excluded`.
- **Mapeamentos ótimos empatados:** o tempo em comum é o de `ref_c` e `hyp_c`, e par sem tempo em comum não entra. Entre os mapeamentos de maior total, olhar as vozes em ordem de id. Na primeira em que diferem, voz sem par perde; entre dois rótulos, vence, nesta ordem:
  1. o de menor início ou, com inícios iguais, de menor fim, no primeiro trecho em que os dois diferem, comparando trecho a trecho na ordem do tempo;
  2. se os trechos de um são o começo dos do outro, o que tem menos trechos;
  3. se todos os trechos são iguais, o de menor número, comparado como inteiro (2 antes de 10).

  Entram todos os trechos do rótulo, com ou sem tempo em comum com a voz: já unidos, em microssegundos, sem collar e sem cortar no fim do WAV. A ordem de id de voz é a do texto (`V01`, `V01T`, `V02`), aqui e nos acertos.
- **O mapeamento escolhido vale para os acertos e para a JER.** Sem empate, a JER é o número do `JaccardErrorRate`. Com empate, é a mesma fórmula sobre `ref_c` e `hyp_c` com o mapeamento escolhido, porque a biblioteca escolheria um deles pela ordem interna. A DER não muda.
- Porcentagens guardadas sem arredondar; arredondar só no texto do relatório (2 casas).
- `choose_parameter(curve, default)`, a mesma função para A, B e C: menor DER macro das 4 gravações; pontos a menos de 0,1 ponto percentual do menor contam como empate e vence o mais perto do padrão (persistindo, a menor DER, depois o menor valor). Se o escolhido for ponta da grade, pedir 3 pontos a mais daquele lado, **uma vez**, e escolher de novo. Pontos da grade em `Decimal`, para não haver erro de soma.
- `calibracao.json` traz a curva inteira, a grade, o escolhido e o motivo. **O runner recusa a E5 se ele não estiver commitado.**

**Casos feitos à mão (CA-DIAR-02), iguais para `score.py` e `crosscheck.py`:**

| Caso | Referência | Hipótese | Resultado esperado |
| --- | --- | --- | --- |
| 1, confusão (0 a 20 s) | V01 0–10; V02 10–20 | s0 0–12; s1 12–20 | total 19,0 s; confusão 1,75 s; DER 9,2105%; JER 16,9883%. Sem collar: DER 10,0% |
| 2, sobreposição, miss e alarme falso (0 a 14 s) | V01 0–10; V02 8–12 | s0 0–10; s1 10–12; s2 12,5–13,5 | total 12,0 s; miss 1,5 s; alarme falso 1,0 s; DER 20,8333%; JER 25,0%. Sem collar: DER 21,4286% |

**Casos feitos à mão para empate e duração zero, também iguais nas duas contas:**

| Caso | Referência | Hipótese | Resultado esperado |
| --- | --- | --- | --- |
| 3, empate na palavra (0 a 8 s) | V02 0–4; V01 4–8 | s0 0–3,9; s1 3,9–8 | palavras 1–2 e 3,75–4,25: a segunda empata e fica com V02, que começa primeiro; o rótulo dela é s1 (V01), erro. Acerto 50% |
| 4, empate no turno (0 a 8 s) | V01 0–4; V02 4–8 | s1 0–2 e 4–8; s0 2–4 | s1 = V02, s0 = V01; o primeiro turno empata e fica com s1, erro. Acerto por turno 50%; JER 41,6667% |
| 5, rótulo que serve a duas vozes (0 a 14 s) | V01 0–10; V02 10–14 | s0 6,25–14 | s0 = V01; DER 73,0769%; JER 86,5385% (com s0 = V02 seria 75,0%) |
| 6, voz com dois rótulos (0 a 8 s) | V01 0–8 | s1 0–4; s0 4–8 | s1 = V01, porque começa primeiro; palavras 1–2, 2–3 e 6–7: acerto 66,6667%; por turno 100%; JER 50,0% |
| 7, duração zero (0 a 8 s) | V01 0–4; V02 4–8 | s0 0–4; s1 4–8; s2 5–5 | `speakers_found` 2; DER e JER 0% |
| 8, um rótulo é o começo do outro (0 a 8 s) | V01 0–5 | s0 0–5 e 7–8; s1 0–5 | s1 = V01, porque tem menos trechos; DER 122,2222%; JER 0% (com s0 = V01 seria 18,1818%) |
| 9, trecho além do fim do WAV (0 a 8 s) | V01 0–5 | s2 0–5 e 7–8,2; s10 0–5 e 7–8,1 | s10 = V01, porque 8,1 vem antes de 8,2; JER 18,1818% |
| 10, trechos iguais (0 a 8 s) | V01 0–5 | s2 0–5; s10 0–5 | s2 = V01, pelo número inteiro; DER 100%; JER 0% |

**Resumos (`summary`), iguais para `score.py` e `crosscheck.py`; o relatório mostra os mesmos valores:**

- **Uma entrada por rodada** com execução na E5 ou na E6: `A055`, `Acal`, `Bcal`, `Ccal`. Com a calibração de A em 0,55, `Acal` não roda nem aparece, e onde este plano pede `Acal` vale `A055`.
- **O que entra:** execuções `ok`, com `dry_run: false` e 8 threads. As gravações de medição são as de `set: medicao` no manifesto (9 no estudo), só pela E5; `ram-60`, só pela E6. Nada da E4 nem da E7.
- **Ordem da conta, para toda medida:** primeiro o número de cada execução; depois a **mediana das repetições** da gravação; só então soma ou média entre gravações. Mediana de dois valores é a média deles.
- **Falta de dado:** gravação de medição sem as **3 repetições** `ok` é "sem dado". Todo valor dela é nulo, menos `count` e `first_s`, e fica nulo todo valor que a inclui (faixa, macro, micro, grupo, soma). Nunca se faz a média ou a soma só do que sobrou. As 9 aparecem sempre, mesmo nulas. Para `ram-60` basta uma execução `ok`; sem nenhuma, a chave não aparece. Nulo não passa em porta nenhuma, com o motivo na nota.

| Valor | Regra única |
| --- | --- |
| `bands` | por medida (DER, JER, acertos por palavra e por turno, erro do número de falantes): média simples das gravações da faixa, cada uma pela mediana das repetições. A faixa sai do número real de vozes; 5 ou mais é a última |
| `macro` | média simples das 4 faixas, nunca das 9 gravações |
| `micro` | só DER: soma de DER × `total_s` ÷ soma de `total_s`, com a **mediana da DER** de cada gravação. Não usa a mediana de miss, alarme falso e confusão separados, que podem vir de repetições diferentes. O peso é o tempo de fala do gabarito (o denominador da DER), não a duração do WAV |
| `with_supertonic`, `without_supertonic` | `bands`, `macro` e `micro` com as mesmas regras, só com as gravações de `supertonic_share` acima de 0, e só com as de 0. Faixa sem gravação do grupo não aparece, e sem as 4 faixas a macro é nula. O relatório mostra a **média simples** das medianas da DER do grupo, com a contagem, porque a macro de um grupo quase nunca existe |
| `der_outside_measurement` | DER de `ram-60`, mediana se houver mais de uma repetição. Fora de faixa, macro, micro e grupos |
| tempo de uma execução | `t_load_s + t_proc_s`, somados **antes** da mediana |
| `median_s` | por gravação: mediana do tempo |
| `sum_s` (P5) | soma dos `median_s` das 9 gravações, sem `ram-60` |
| `first_s` | por gravação: tempo da execução `ok` com `first_of_session` verdadeiro; se houver mais de uma, a de menor `started_at_utc`; sem nenhuma, nulo. É a aproximação de cache frio da spec, só informação. Ela **continua** na mediana das repetições; se as 3 forem marcadas, o relatório avisa que essa mediana também é de primeira execução |
| `rtf` (P6) | por gravação: `median_s` ÷ duração do WAV no manifesto, com a carga, como na porta da spec. Entram as 9 e `ram-60`, esta identificada à parte. O "pior" é o maior das 9; `ram-60` só concorre na faixa 5–6 (4.9). O relatório diz que o número inclui a carga e mostra a mediana de `t_load_s` ao lado |
| `ram` | por gravação: o **maior** `peak_working_set` das execuções, porque pico não se suaviza. Sem leitura, nulo. A P4 usa **só** `ram-60` |
| acréscimo de RAM | só no relatório, em `ram-60`: o pico acima menos o `base_audio` da **mesma** execução. No empate de pico, o maior acréscimo |
| `repetitions` | por gravação: `count` (execuções que entraram), `der_median` e `der_range` (maior menos menor DER). O relatório mostra a amplitude quando não for zero |

- **Comparação na conferência:** porcentagens até 0,01 ponto; tempo até 0,000001 s; RTF e erro de falantes até 0,000000001; RAM e contagens exatas; nulo só é igual a nulo, e chave que só existe de um lado reprova.

**Caso 11, resumos, feito à mão e obrigatório na S4, na S6 e na S7.** Uma rodada, 9 gravações com 3 repetições na E5 e `ram-60` com 3 na E6 (no estudo é uma; aqui são três só para separar as regras), montadas assim:

- **Referência:** na gravação com `n` vozes, a voz `i` (de 0 a `n` − 1) fala de `20i` a `20i + 10,5` s, em uma fala só. Duração do WAV: 200 s; `ram-60`: 400 s. Com o collar, sobram 10 s por voz, então `total_s` = 10`n`.
- **Hipótese:** para uma DER de `d`%, a voz `i` tem um rótulo próprio de `20i` a `20i + 10,25 − d/10` s. Só há miss, e a JER é igual à DER.
- **Exceção, `med-2a` na repetição 3:** as duas vozes sem miss (`d` = 0) e o rótulo da voz 0 também de 100 a 108 s. São 8 s de alarme falso em 20 s: DER 40%, JER 22,2222%.
- **Rótulos extras:** `x` rótulos novos, um por voz a partir da primeira, de `20i + 10,3` a `20i + 10,7` s. Ficam dentro do collar: não mudam a DER, mas contam em `speakers_found`.
- **Palavras:** duas por voz, de `20i + 1` a `20i + 2` e de `20i + 10,3` a `20i + 10,7` s. A segunda é erro onde há rótulo extra.

| Gravação | `n` | DER nas repetições 1, 2, 3 (%) | `x` nas repetições | Carga + processamento, em s | Supertonic |
| --- | ---: | --- | --- | --- | --- |
| `med-2a` | 2 | 4, 10, 40 | 0 | 10+10, 1+17, 5+7 | não |
| `med-2b` | 2 | 20 | 0 | 1+9 | não |
| `med-3a` | 3 | 10 | 0 | 1+9 | não |
| `med-3b` | 3 | 30 | 0 | 1+9 | não |
| `med-4a` | 4 | 5 | 0, 1, 4 | 1+9 | não |
| `med-4b` | 4 | 15 | 0 | 1+9 | sim |
| `med-5` | 5 | 20 | 0 | 1+9 | sim |
| `med-6` | 6 | 10 | 0 | 1+9 | não |
| `med-8` | 8 | 30 | 3 | 2+38, 2+68, 2+58 | sim |
| `ram-60` | 8 | 50, 50, 20 | 0 | 4+156, 4+116, 4+176 | não |

Um valor só vale para as três repetições. `first_of_session` é verdadeiro só em `med-2a`, repetições 2 e 3, e a 3 começou **antes** da 2. `peak_working_set`, em milhões de bytes: `ram-60` 1.100, 1.490 e 1.200, com `base_audio` 100, 200 e 100; `med-8` 2.000; as outras 500.

| Valor | Esperado | O que daria com a leitura errada |
| --- | --- | --- |
| DER por faixa (2, 3, 4, 5–8) | 15, 20, 10 e 20% | faixa 2 com média das repetições: 19% |
| DER macro | 16,25% | média das 9 gravações: 16,6667% |
| DER micro | 17,8378% (66 s ÷ 370 s) | medianas de miss e alarme falso separadas, ou só a repetição 1: 17,5135%; as três repetições somadas: 18,2703%; peso pela duração: 16,6667% |
| JER | faixas e macro iguais às da DER | |
| `with_supertonic` (DER) | faixas 4: 15 e 5–8: 25; macro nula; micro 23,5294% (40 ÷ 170) | |
| `without_supertonic` (DER) | faixas 15, 20, 5 e 10; macro 12,5%; micro 13% (26 ÷ 200) | medianas separadas: micro 12,4% |
| Com e sem Supertonic no relatório | 21,6667% (3 gravações) e 14,1667% (6) | pela média das faixas: 20% e 12,5% |
| Erro de falantes | faixas 0; 0; 0,5; 1. Macro 0,375 | média das 9: 0,4444 |
| Acerto por palavra | faixas 100; 100; 93,75; 93,75. Macro 96,875% | média das 9: 96,5278% |
| Acerto por turno | 100% em tudo | |
| `sum_s` | 148 s | média das repetições: 143,3333; mediana da carga mais mediana do processamento: 145; mediana das somas por repetição: 142; só a repetição 1: 130; com `ram-60`: 308 |
| `first_s` de `med-2a` | 12 s; nulo nas outras | ordem do arquivo, ou a mediana: 18; repetição 1: 20 |
| `rtf` | `med-2a` 0,09; `med-8` 0,3 (o pior); as outras 0,05; `ram-60` 0,4, à parte | `ram-60` como pior: 0,4; maior repetição: 0,35; sem a carga: 0,29 |
| `ram` | `ram-60` 1.490.000.000 (o da P4); `med-8` 2.000.000.000; as outras 500.000.000 | mediana em `ram-60`: 1.200.000.000; P4 com o maior de todas: 2.000.000.000 |
| Acréscimo de RAM | 1.290.000.000 | menos a menor linha de base: 1.390.000.000 |
| `der_outside_measurement` | 50% | média: 40% |
| `repetitions` | 3 em todas; `der_range` 36 em `med-2a` e 30 em `ram-60`; 0 nas outras | |

**Caso 12, falta de dado, obrigatório nos mesmos três lugares.** O caso 11 sem a repetição 3 de `med-3a`:

- **Nulos:** a faixa 3, a macro e a `micro`, no geral e em `without_supertonic`, em todas as medidas; `sum_s`; `median_s`, `rtf`, `ram`, `der_median` e `der_range` de `med-3a`, com `count` 2. No relatório, a média sem Supertonic sai "sem dado".
- **Iguais ao caso 11:** as outras faixas, `with_supertonic`, `first_s` de `med-2a` e tudo de `ram-60`.
- **Leitura errada:** faixa 3 com 30% (só `med-3b`) ou 20% (mediana das duas que sobraram); `micro` 18,5%.

### 4.7. Motores, palavras e rótulos

- **A e B:** `SherpaOnnxDiarizer` do app, sem alteração, `min_duration_on=0.3`, `min_duration_off=0.5`, 8 threads. `t_load_s` inclui a criação preguiçosa do motor, forçada antes do relógio de `t_proc_s`.
- **C:** `OnnxDiarizer(pasta, threads=8, model_filename="model.int8.onnx")`, `diarize(...)` e `extract_speaker_dict(probs, limiar)`, do `diarize.py` conferido. `t_proc_s` inclui a extração. C tem teto de 8 falantes: no estresse de 10 isso é declarado.
- **Um processo por execução.** O worker mede a **própria** memória (`GetProcessMemoryInfo` do processo atual). No Windows, o `python.exe` do ambiente virtual pode ser só um lançador: o worker recebe o PID do runner por argumento, informa o próprio PID ao iniciar, e o runner encerra os dois.
- **Palavras (E3):** `create_asr` do app com whisper `small`, offline. Se o modelo não estiver no cache do app, parar e avisar; não baixar.
- **Falante por palavra (`labels.py`):** `_merge_turns(turnos, 1.2)` e `speaker_for_interval` do app, para ter o rótulo bruto de cada palavra. Um teste prova que os trechos resultantes são os mesmos de `align_transcript_and_diarization`. **Única diferença:** se não sobrar nenhum turno depois de `_merge_turns`, o rótulo é nulo. O app devolve 0 nesse caso, mas 0 também é um falante real. O app não muda. **Entrada:** os valores já gravados em `turns` (4 casas) e em `palavras/`, nunca os do motor antes de arredondar, para a S6 partir dos mesmos números.

### 4.8. Conferência independente (`crosscheck.py`)

Quem escreve **não lê `scoring/`** e não importa `pyannote`: só Python, `numpy` e os módulos da S1 (`contracts`, `privacy`). Entra com `R/gabaritos`, `R/palavras` e `R/execucoes` e recalcula:

1. DER, componentes e JER por varredura de intervalos e mapeamento ótimo exato, com a regra da D6 da spec.
2. Falante por palavra pela regra escrita, sem usar o app:
   - tirar os trechos de duração zero, ordenar por início, fim e falante, juntar consecutivos do mesmo falante com intervalo de até 1,2 s (folga de 1e-6) e não reordenar depois;
   - percorrer nessa ordem, com sobreposição = `min(fins) - max(inícios)`, trocando só se for estritamente maior: no empate fica o primeiro da lista;
   - sem sobreposição, o turno mais próximo, também o primeiro da lista no empate; sem nenhum turno, rótulo nulo;
   - **em ponto flutuante de 64 bits, sem arredondar nem passar para microssegundos**, porque é a conta do app. Exemplo: s0 0–0,3; s1 0,3–30; palavra 0,2–0,4. No papel empata, mas o app dá s1, porque `0.4 - 0.3` sai maior que `0.3 - 0.2`.
3. Mapeamento e acertos por palavra e turno, com os empates da 4.6 (rótulo nulo ou sem par no mapeamento é erro), erro de número de falantes, resumos pela regra da 4.6 e escolha do parâmetro.

Compara com `pontuacao.json` e `calibracao.json`: até **0,01 ponto percentual** nas porcentagens, igualdade exata em contagens, no parâmetro, em `mapping` e em `word_labels`. Nos resumos valem as tolerâncias da 4.6. Qualquer diferença sai com código 1 e vai para `conferencia.json`; o relatório final não sai com conferência reprovada.

**Independência: aceita com desvio declarado, sem reescrever** (Emenda 5).

- **O que segue independente:** DER, componentes, JER, mapeamento, falante por palavra e acertos. O Dev-2 escreveu essas funções antes de ter contato com `scoring/`, e elas não mudaram.
- **O que não é:** leitura dos arquivos, junção das medidas, resumos, comparação e CLI. O Dev-1 tinha lido parte de `score.py` antes de escrevê-los.
- **Por que não reescrever:** nenhum Dev está sem contato com `scoring/`, então outro autor não traria independência. O que prova a conta agora é o número escrito antes, nos casos 11 e 12, e uma terceira conta do QA (5.4, item 10).
- **Limite:** o QA também já viu a S4. Por isso a conta dele parte da regra escrita e dos resultados brutos, sem abrir nem rodar as outras duas.
- **No relatório**, em "Limitações", este texto fixo: "A segunda conta não é totalmente independente: quem escreveu a leitura dos arquivos e os resumos já tinha lido parte da primeira. Os resumos foram conferidos por casos feitos à mão e por uma conta à parte do QA."

### 4.9. Régua (`gates.py`)

Referência: `A055`. Comparar valores sem arredondar.

| Porta | Regra |
| --- | --- |
| P1 Licença e proveniência | licença permite uso comercial, SHA-256 conferido, sem conta nem token (fatos abaixo); falta de hash do autor declarada |
| P2 Operação | rodou offline, em CPU, no Windows 11, sem telemetria nova (fatos abaixo); bloqueio ou erro reprova, com o motivo, pela regra das falhas |
| P3 Download | soma dos arquivos usados ≤ 150.000.000 bytes; total ao lado de A só como informação |
| P4 RAM | pico do processo em `ram-60` ≤ 1.500.000.000 bytes (decimal, como o download); o relatório diz se o resultado mudaria em GiB |
| P5 Tempo | soma, nas 9 gravações, da mediana de `t_load_s + t_proc_s` ≤ 2× a de `A055` |
| P6 RTF | pior gravação ≤ 0,5, com `t_load_s + t_proc_s` ÷ duração: a pior das 9 de medição, cada uma pela mediana das repetições. O RTF de `ram-60` sai como informação; **só na faixa 5–6** (`med-6b`) ele também conta |
| Q1 DER | macro 3,0 pontos ou mais abaixo; **ou** 20% relativos ou mais **com** 1,0 ponto absoluto ou mais |
| Q2 Faixas | nenhuma faixa (2, 3, 4, 5–8) mais de 1,0 ponto pior |
| Q3 Número de falantes | erro médio (macro das faixas) não pior que o de `A055` |
| Q4 Palavras e Q5 Turnos | até 1,0 ponto abaixo na macro e até 2,0 em cada faixa |

**Por que a P6 tem essa exceção:** a D6 da spec mede tempo e RTF nas 9 gravações, mas a D3 manda a porta de tempo de "8 vozes" usar a gravação longa quando faltam vozes. A regra acima cumpre as duas.

**Fatos de P1 e P2.** Medido vem dos resultados, sem ninguém digitar; declarado vem de `R/declaracoes.json` (4.10), com fonte.

| Porta | Fato | Origem | Verdadeiro quando |
| --- | --- | --- | --- |
| P1 | SHA-256 conferido | medido | `assets[].sha256` preenchido em todos os arquivos do candidato |
| P1 | `commercial_license` | declarado | fonte oficial permite uso comercial e redistribuição com atribuição; em B, citar as duas licenças divergentes do intent |
| P1 | `no_account_or_token` | declarado | os arquivos foram baixados na E0 sem conta, token nem aceite |
| P2 | `offline` | medido | `network_attempts` = 0 em toda execução `ok` de E4 a E6 |
| P2 | `cpu_only` | medido | `provider` = `cpu` nas mesmas execuções |
| P2 | `windows_11` | medido | `windows_build` ≥ 22000 nas mesmas execuções |
| P2 | `no_new_telemetry` | declarado | nada além do que `Docs/PRIVACY.md` já descreve para o ONNX Runtime |

`network_attempts` não enxerga rede aberta por código nativo; por isso a telemetria é declarada, e o relatório diz isso.

**Falhas na P2.** Contam as execuções das etapas E4 a E6 com `dry_run: false`. O candidato reprova se houver qualquer uma destas:

1. uma falha `windows_block`, mesmo que tenha passado depois;
2. uma chave que terminou sem execução `ok`;
3. duas ou mais falhas com o mesmo `failure_kind`, na mesma chave ou em chaves diferentes.

Falha isolada que passou com `--retry-failed` não reprova. A nota da P2 traz a contagem, e a tabela de falhas do relatório lista todas, também as da E7, com motivo, `failure_kind`, `attempt` e se foi superada.

**Recomendação** (as portas Q também são calculadas contra `Acal`, para a decisão 1 da spec):

| Situação | Texto |
| --- | --- |
| Ninguém passa | manter a stack atual |
| B passa contra `A055`, mas não contra `Acal` | ajustar o limiar, não trocar o embedding |
| B passa contra as duas, e C não atende à linha abaixo | trocar só o embedding (TitaNet-Large) |
| C passa, **e** B não passa contra `A055` ou fica com DER macro 2,0 pontos ou mais acima da de C | avaliar o Nemotron como motor opcional no seletor, nunca padrão; se B também passou, a linha de B aparece como segunda opção |
| Alguém reprova **só** na P5, com P6 ok | destaque no topo; decisão de `@afcc2000` |

**Destaques no topo que não mudam a recomendação** (decididos no G3, seção 11), para `@afcc2000` decidir à parte:

- **Só a A calibrada melhora:** B e C não passam e a DER macro de `Acal` é menor que a de `A055`. Vale qualquer queda, sem arredondar; o texto mostra as duas DER e a diferença, em pontos, com 2 casas.
- **C passa contra `A055` e não contra `Acal`.**

O relatório sempre termina com "adoção é decisão do André".

### 4.10. Arquivos de resultado (esquemas em `contracts.py`, S1)

Todos com `schema: 1` e os SHA-256 das entradas. É por estes campos que `S4`, `S6` e `S7` trabalham em paralelo.

**SHA-256 de texto versionado** (roteiro, RTTM, JSON): sempre com fim de linha normalizado para LF, pela função única `text_sha256` de `contracts.py`, porque o Git troca o fim de linha no Windows. O `.gitattributes` não muda. WAV, modelos e tudo o que foi baixado: bytes como estão. `report --check` compara com a mesma normalização.

| Arquivo | Campos |
| --- | --- |
| `manifesto.json` | `assets[]`: `id`, `candidate` (texto ou lista: `A`, `B`, `C`, `voz`, `checagem`), `url`, `bytes`, `installed_bytes`, `installed_files`, `sha256`, `author_hash`, `license`; `voices[]`: `id` (`V01`…), `source`, `license`, `position`; `recordings[]`: `id`, `set`, `voices`, `duration` (s), `overlap` e `supertonic_share` (%), `wav_sha256`, `rttm_sha256`, `turns_sha256` (falas do roteiro), `script_sha256` |
| `declaracoes.json` | `candidates`: `A`, `B` e `C`, cada um com `commercial_license`, `no_account_or_token` e `no_new_telemetry`. Cada fato: `value` (booleano, ou nulo se não confirmado), `evidence` (lista de textos: URL oficial ou arquivo do pacote), `filled_by` (papel, texto), `checked_by` (papel, texto ou nulo), `date` (texto, `AAAA-MM-DD`) |
| `vozes.json` | `voices[]`, uma por voz de `F/vozes.json`: `id` (texto, o mesmo de lá), `speaker_id` (`V01`…, ou nulo se recusada), `wer` (número, %), `f0_hz` (número, Hz, mediana), `accepted` (booleano), `reason` (`wer`, `auc` ou nulo); `pairs[]`, um por par de vozes, também das recusadas: `a`, `b` (ids da lista), `auc` (número, 0 a 1) |
| `gabaritos/<gravação>.json` | `recording`, `wav_sha256`, `script_sha256`; `turns[]`, na ordem do roteiro: `voice` (`V01`…), `start`, `end` (s, 3 casas, como o RTTM). S1 define, S5 grava, S4 e S6 leem, S7 mostra `turns_sha256` ao lado de `rttm_sha256` |
| `calibracao.json` | por candidato: `default`, `grid[]`, `curve[]` (parâmetro, DER das 4 gravações, macro), `extended`, `chosen`, `reason` |
| `execucoes/<etapa>-<candidato>.json` | lista de `RunResult` (4.3), com todas as tentativas; na E5, também `word_labels[]` (inteiro ou nulo), um por palavra, na ordem de `palavras/<gravação>.json`; nulo só na execução sem nenhum turno (4.7) |
| `palavras/<gravação>.json` | `words[]` (início, fim, texto, segmento) |
| `pontuacao.json` | `runs[]`: rodada, gravação, repetição, `der`, `miss`, `false_alarm`, `confusion`, `total_s`, `der_no_collar`, `der_skip_overlap`, `jer`, `speakers_true`, `speakers_found`, `speakers_with_words`, `word_accuracy`, `words_scored`, `words_excluded`, `turn_accuracy`, `mapping` (rótulo para voz, só os pares); `summary` por rodada: `bands` (2, 3, 4, 5-8), `macro`, `micro`, `with_supertonic`, `without_supertonic` (cada um com `bands`, `macro` e `micro`), `time` (`recordings`, com `median_s` e `first_s`; `sum_s`), `rtf`, `ram`, `repetitions` (`count`, `der_median`, `der_range`) e `der_outside_measurement`. Regras na 4.6 |
| `conferencia.json` | item, valor oficial, valor conferido, diferença, `ok` |
| `regua.json` | candidato, porta, valor, limite, referência (`A055` ou `Acal`), `passed`, nota; `recommendation` e `highlights[]` |

- **Quem preenche `declaracoes.json`:** o Dev-1, na X1. O QA abre cada fonte no PR da X1, e só depois do ok dele entra `checked_by`. Só `value: true` passa; `false` ou nulo reprova a porta, com o motivo. Fato ausente faz `gates` sair com 2. O `report` final recusa `checked_by` nulo; o rascunho do ensaio aceita.
- **Disco no relatório:** soma de `installed_bytes` e de `installed_files` por candidato, ao lado do download. É informação, não porta.

DER, JER, WER e acertos em porcentagem (0 a 100). O RTTM usa o id da gravação e os ids `V01`….

## 5. Execução

### 5.1. Ensaio curto (`rehearsal`), antes de qualquer janela

Roda depois da E0, com aviso ao Maestro, em até cerca de 10 min. Prova o caminho inteiro com uma gravação de ~45 s e 2 vozes:

1. uma frase em cada motor de voz (SAPI, WinRT, Piper, Supertonic), sintetizada duas vezes para ver se repete;
2. corpus, gabarito, palavras e A, B e C no valor padrão, uma vez cada;
3. calibração de 2 pontos, pontuação, conferência, régua e relatório de rascunho;
4. **parada proposital** no meio de uma execução e retomada;
5. `clean` sem `--apply`, listando o que sairia.

Tudo fica em `<cache>/rehearsal/`, marcado `dry_run: true`; `publish` e o `report` final recusam esses dados. Nenhum parâmetro sai do ensaio. **Sem ensaio completo, `words`, `calibrate`, `measure`, `ram` e `extras` não rodam.**

### 5.2. Janelas

- E3 a E7 só rodam com janela liberada pelo Maestro num comentário da #163, com id, início, fim e etapas. O comando leva `--window <id> --until <data e hora>`, e o id fica gravado em cada resultado.
- O runner não começa uma execução cuja previsão passe do fim. Previsão = maior RTF já visto no candidato × duração × 1,3 + 30 s; sem medida, RTF 0,5.
- Durante a janela, nenhum teste dos Devs roda no PC. O runner pede ao Windows para não suspender só enquanto roda (`SetThreadExecutionState`), sem mudar configuração.

| Janela sugerida | Etapas | Previsão, não medida |
| --- | --- | --- |
| J1 | E3 e E4 (132 execuções; mais 12 por candidato que ampliar a grade) | 45 a 110 min |
| J2, J3, J4 | E5, uma repetição por janela (36 execuções cada) | 27 a 52 min cada |
| J5 | E6; E7 se sobrar tempo | 10 a 35 min; E7, 35 a 110 min |

Entre J1 e J2, `calibracao.json` entra por PR. E4 não mede tempo, então não espera CPU ociosa; E5, E6 e E7 esperam (D6 da spec).

**Estado do PC (`pc_state.py`), antes de cada execução:**

- **CPU ociosa:** média de 85% ou mais numa janela de 10 s. São 3 tentativas no total, com 30 s de espera entre elas. Depois da terceira, a etapa para com saída 4 e a mensagem traz as três leituras; quem roda cola a mensagem no PR da etapa.
- **Tomada:** lida depois da espera da CPU, na hora de rodar, também na E3 e na E4. Fora da tomada, ou com estado desconhecido (`ACLineStatus` diferente de 1), para na hora com saída 4, sem nova tentativa.
- Parar assim não é falha do candidato: não gera `RunResult` (4.3) e não conta na P2. O mesmo comando retoma depois.

### 5.3. Interromper e retomar

- **Parar:** Ctrl+C ou criar o arquivo `STOP` no cache. O runner encerra o worker, descarta a execução parcial, solta a trava e sai com 5. Sem perda além da execução em curso.
- Cada resultado é gravado em `.tmp` e trocado com `os.replace`: ou existe inteiro, ou não existe. Queda de energia tem o mesmo efeito de parar.
- **Retomar:** o mesmo comando, numa janela válida. Execuções `ok` com a mesma chave são puladas; `falhou` só roda de novo com `--retry-failed`, e a falha antiga fica registrada, com a sua `attempt`. A seção 4.9 diz quando ela reprova.
- `runner.lock` guarda o PID: dois runners nunca rodam juntos, e trava de PID morto é liberada. Se o runner morrer, o worker se encerra.
- **Mudou `engines.py`, `worker.py` ou `contracts.py` depois da E4:** a chave muda e as etapas E4 a E6 são refeitas. A pontuação recusa misturar versões.

### 5.4. Quem executa e quem confere

| Papel | Quem | Faz |
| --- | --- | --- |
| Executa as medições | Dev-1 | E0 a E7, `publish`, `score` |
| Confere os números | QA | roda `crosscheck.py` e refaz os resumos à parte (item 10) |
| Libera janelas | Maestro | comentário na #163 |
| Decide adoção | `@afcc2000` | depois do relatório |

**O que o QA reproduz, sem repetir tudo:**

1. SHA-256 de modelos, WAVs e gabaritos contra o manifesto.
2. `prepare --verify-remote B`: segunda baixa de B (~101 MB) com o mesmo hash.
3. `crosscheck` sobre **100%** dos resultados brutos versionados.
4. **Uma** gravação de medição, escolhida pelo QA depois da publicação, com as rodadas `A055`, `Bcal` e `Ccal`, em janela curta: DER igual; tempo até 25% diferente, senão explicar.
5. Um WAV regerado do zero com o mesmo SHA-256.
6. Ids de janela dos resultados contra os comentários da #163.
7. `report --check`: o relatório regerado é idêntico ao versionado.
8. A régua aplicada à mão a partir de `pontuacao.json`.
9. Cada fonte de `declaracoes.json`, no PR da X1.
10. Os resumos, em conta própria do QA:
    - **Antes do merge da S6 e da S7:** refaz os casos 11 e 12 à mão, pela regra da 4.6.
    - **No PR da X3b:** a partir de `runs[]` e `execucoes/`, calcula **todos** os valores de `summary` de cada rodada, sem abrir nem rodar `aggregate.py`, `crosscheck.py` ou `report.py`. Cola a conta e a comparação no PR. Diferença acima da tolerância da 4.6 para a X4.
    - **No PR da X4:** confere que as tabelas do relatório mostram os mesmos valores, porque a S7 faz a própria conta.

### 5.5. Limpeza (`X5`)

- `clean` lista o que sairia, com tamanhos, e não apaga. `clean --apply` apaga.
- **Sai:** modelos de B e C, a cópia de A, pacotes de voz, embedding de checagem, falas, WAVs, `runs/`, ensaio, ambiente e cache `uv` da pontuação. **Fica:** o que está versionado em `R/`.
- Só apaga com o marcador próprio presente e a pasta aprovada pela regra da seção 4.1. Não segue links nem junções.
- **O cache de modelos do app não é tocado:** o comando compara o SHA-256 dos arquivos de A e a lista do whisper antes e depois, e falha se algo mudar.
- Roda só depois do relatório mergeado e do ok do QA, porque sem o cache não dá para repetir uma gravação.

## 6. Testes que provam

Testes com dados pequenos, sem modelo, sem rede e sem áudio real. `T/` = `scripts/diarization_eval/tests/` · `S/` = `scripts/diarization_eval/scoring/tests/`

| Critério | Teste | Esperado |
| --- | --- | --- |
| **CA-DIAR-01** (RF-01, RF-02) | `T/test_diar_corpus.py::test_same_seed_same_wav_hash`, `::test_duration_limits`, `::test_overlap_limits`, `::test_coordinator_share_limits`, `::test_rehearsal_only_warns`, `::test_ram_120_uses_the_ram_60_voices`, `::test_turns_file_has_one_entry_per_script_turn`, `T/test_diar_groundtruth.py::test_rttm_matches_known_speech`, `T/test_diar_scripts.py::test_scripts_follow_the_protocol`, `::test_only_long_recordings_repeat_lines`, `T/test_diar_contracts.py::test_text_hash_ignores_line_endings` | falas de brinquedo: dois WAVs com o mesmo SHA-256; RTTM com erro de até 10 ms; pausa de 0,5 s vira corte; roteiros nas faixas da D4; `ram-60` com 59 min 59 s é recusada; o mesmo texto com LF ou CRLF dá o mesmo hash; fala com pausa interna é uma entrada só no arquivo de falas, e resposta curta não entra |
| **CA-DIAR-02** (RF-06) | `S/test_score.py::test_hand_case_confusion`, `S/test_score.py::test_hand_case_overlap_miss_false_alarm`, `T/test_diar_crosscheck.py::test_hand_cases_match` | os dois casos da seção 4.6, com 4 casas, nas duas contas |
| **CA-DIAR-03** (RF-07) | `T/test_diar_integrity.py::test_wrong_hash_stops_e0`, `::test_first_hash_is_pinned_for_b`, `::test_archive_stays_inside_destination`, `::test_voice_package_folder`, `::test_installed_size_counts_each_file_once`, `T/test_diar_runner.py::test_nothing_runs_without_verified_assets` | saída 3, `.part` apagado, nenhuma execução iniciada; pacote de brinquedo em `voices/<pacote>/`; só o arquivo usado conta no disco, uma vez |
| **CA-DIAR-04** | `T/test_diar_isolation.py::test_changed_paths_are_allowed`, `::test_optional_stage_files_belong_to_x3b` e `check-isolation --base origin/sandbox/avaliar-diarizacao` | só caminhos da seção 1; qualquer outro sai com 2 e o nome; `E7-*.json` aceito na X3b e recusado na X3a |
| **CA-DIAR-05** | `T/test_diar_privacy.py::test_publish_refuses_local_data`, `T/test_diar_publish.py::test_published_files_are_clean_and_small`; `verify-hygiene.ps1` | recusa caminho absoluto, nome do PC, usuário, IP e e-mail; arquivos abaixo de 2 MB |
| **CA-DIAR-06** (RF-03) | `T/test_diar_voice_check.py::test_auc_known_values`, `::test_greedy_order_and_threshold`, `::test_wer_filter_comes_first`, `::test_voices_file_has_the_contract_fields`, `::test_reduced_band_is_declared`, `T/test_diar_voices.py::test_allocation_table`, `::test_supertonic_gets_portuguese_and_seed` | AUC 0,95 entra e 0,949 não; voz com WER de 20,1% não barra outra; com 6 vozes, faixa "5–6" declarada e variações das vozes 1 e 2; com 5, para |
| **CA-DIAR-07** (RF-05) | `S/test_calibration.py::test_same_rule_for_all_candidates`, `::test_tie_prefers_default`, `::test_edge_extends_once`, `T/test_diar_report.py::test_report_has_the_full_curve` | mesma função para os três; ponta cresce uma vez só |
| **CA-DIAR-08** (RF-08) | `T/test_diar_gates.py::test_each_gate_boundary`, `::test_optional_stage_never_counts`, `::test_recommendation_table`, `::test_failure_rules`, `::test_rtf_recordings`, `::test_measured_and_declared_facts`, `T/test_diar_contracts.py::test_declarations_need_value_and_source`, `T/test_diar_report.py::test_report_has_every_gate_with_its_number`, `::test_report_lists_failures_and_disk`, `::test_report_declares_corpus_limits`, `::test_final_report_refuses_dry_run_or_failed_check` | cada porta no limite, logo acima e logo abaixo; uma linha de teste por linha da tabela 4.9; uma falha superada passa, duas iguais ou um bloqueio reprovam; `ram-60` só conta com `med-6b`; a régua sai igual com e sem a E7, com execuções no formato da S1 |
| RF-04 | `T/test_diar_engines.py::test_engines_get_the_same_input`, `::test_speaker_count_is_given_only_in_e7`, `::test_c_runs_without_soundfile`, `::test_worker_reports_cpu_network_and_windows`, `::test_windows_block_is_recognized` | mesmas amostras e threads; número de falantes informado só nos casos da 4.3; C sem `soundfile`; fatos medidos da P2 gravados |
| RF-06 | `S/test_aggregate.py::test_macro_and_bands`, `::test_word_and_turn_accuracy_known_case`, `::test_speaker_count_error`, `::test_empty_run_scores_no_word`, `::test_word_tie_goes_to_the_first_voice`, `::test_turn_tie_goes_to_the_first_label`, `::test_zero_length_turns_are_not_speakers`, `S/test_score.py::test_mapping_tie_follows_the_written_rule`, `::test_mapping_tie_has_a_single_winner`, `::test_optional_stage_stays_out_of_the_summary`, `T/test_diar_labels.py::test_labels_match_the_app_alignment`, `::test_no_turns_gives_null_labels`, `::test_labels_use_the_recorded_turns`, `T/test_diar_crosscheck.py::test_empty_run_scores_no_word`, `::test_ties_follow_the_written_rule`, `::test_mapping_tie_follows_the_written_rule`, `::test_mapping_tie_has_a_single_winner`, `::test_zero_length_turns_are_not_speakers`, `::test_word_label_ties_match_the_app`, `::test_optional_stage_stays_out_of_the_time_summary`, `T/test_diar_engines.py::test_worker_reports_its_own_peak_memory`; **Emenda 5:** `S/test_aggregate.py::test_summary_hand_case`, `::test_missing_run_gives_null_summary`, `T/test_diar_crosscheck.py::test_summary_hand_case`, `::test_missing_run_gives_null_summary`, `T/test_diar_report.py::test_summary_hand_case`, `::test_missing_run_gives_null_summary`, `::test_report_declares_crosscheck_limits` | contas à mão; E7 em `med-*` com 8 threads não muda o resumo em nenhuma das duas contas; rótulos iguais aos do app; execução sem turnos dá rótulo nulo, 0% de acerto e 0 falantes nas duas contas; casos 3 a 10 da 4.6 iguais nas duas (8 a 10 em `test_mapping_tie_has_a_single_winner`); nos empates, o rótulo da S6 é o do app (o teste pode importar o app; o `crosscheck.py`, não); casos 11 e 12 com os números da 4.6 na S4, na S6 e no relatório; texto fixo da 4.8 em "Limitações" |
| RF-09 | `T/test_diar_runner.py::test_resume_skips_finished_runs`, `::test_stop_discards_the_partial_run`, `::test_stop_ends_the_real_worker`, `::test_retry_keeps_every_attempt`, `::test_heavy_stages_need_window_and_rehearsal`, `::test_measure_needs_committed_calibration`, `T/test_diar_pc_state.py::test_power_and_idle_rules`, `::test_the_idle_limit_is_inclusive`, `::test_waits_between_attempts_and_accepts_the_third`, `::test_stops_after_three_busy_attempts`, `::test_battery_stops_without_retrying`, `::test_unknown_power_counts_as_unplugged`, `::test_stage_that_does_not_time_runs_skips_the_idle_wait`, `T/test_diar_rehearsal.py::test_rehearsal_runs_every_step` | nada repetido, nenhuma parcial, nenhum processo sobrando; 85% passa e 84,9% não; `ACLineStatus` 0 ou 255 para na primeira leitura |
| Limpeza | `T/test_diar_cleanup.py::test_dry_run_is_the_default`, `::test_refuses_app_models_repo_and_home`, `::test_does_not_follow_links` | nada fora da pasta do estudo é apagado |

**Bateria local completa, colada em todo PR:**

```powershell
uv run --locked ruff check backend tests scripts/diarization_eval
uv run --locked pytest tests/unit tests/integration -m "not ml_e2e" -q
uv run --locked pytest scripts/diarization_eval/tests -q
# a partir da S4, com UV_PROJECT_ENVIRONMENT e UV_CACHE_DIR apontando para o cache do estudo:
uv run --project scripts/diarization_eval/scoring --locked pytest scripts/diarization_eval/scoring/tests -q
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-frontend-static.ps1 -Stage all
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-hygiene.ps1
uv run --locked python -m scripts.diarization_eval check-isolation --base origin/sandbox/avaliar-diarizacao
```

Esperado: saída 0 em todos, sem `skip` novo.

## 7. Versões, hashes e licenças do ambiente da pontuação

`scripts/diarization_eval/scoring/pyproject.toml`:

```toml
[project]
name = "diarization-eval-scoring"
version = "0.0.0"
requires-python = "==3.12.*"
dependencies = ["pyannote.metrics==4.3.0", "numpy==2.5.5"]

[dependency-groups]
dev = ["pytest==9.2.0"]

[tool.uv]
package = false
no-build = true
environments = ["sys_platform == 'win32' and platform_machine == 'AMD64'"]
exclude-dependencies = ["scikit-learn", "pyannote-database"]
constraint-dependencies = [
  "pygments==2.21.0", "packaging==26.4", "pluggy==1.7.0", "iniconfig==2.3.1", "colorama==0.4.6",
]

[tool.pytest.ini_options]
pythonpath = ["../../.."]
```

Resolvido em 24/12/2026 com `uv lock`, só por metadados: **14 pacotes, 62.360.063 bytes de wheels**. O `uv.lock` da `S4` precisa trazer exatamente estas versões e hashes; se vier outra, parar.

| Pacote | Versão | Bytes | SHA-256 do wheel | Licença |
| --- | --- | ---: | --- | --- |
| `pyannote-metrics` | 4.3.0 | 52.350 | `a3c509323b285d2fb9476a9c76fe2c55cc82c5bf4d3cfe8faeff9e187ba0ead5` | MIT |
| `pyannote-core` | 6.1.0 | 57.123 | `44208a48a43d540b6a40c0ab07c1cb38c8deacfa3308de2608eb7dffa0e8cb88` | MIT |
| `numpy` (igual ao do app) | 2.5.5 | 12.580.189 | `919eb420662b0b4ba34889df503f3d5329775b0c1d5f7e5f5af4fba8315b1e30` | BSD-3-Clause e outras permissivas |
| `pandas` | 3.1.2 | 10.679.544 | `32a1b598e148b8c1ea028f3dc1324dd0d8f4d2850e968151638edf6efd31c276` | BSD-3-Clause |
| `scipy` | 1.18.1 | 36.658.278 | `5e4d44984abc0020154ea81b247adeddcc3ac5527b975ff798bd1ba0adc513c2` | BSD |
| `sortedcontainers` | 2.4.0 | 29.575 | `a163dcaede0f1c021485e957a39245190e74249897e2ae4b2aa38595db237ee0` | Apache-2.0 |
| `python-dateutil` | 4.0.0 | 92.853 | `a5e246f79eb80475e691bf93862cead98decd8a498cf53ba0516fcdc0f50dc1c` | BSD-3-Clause |
| `tzdata` | 2026.6 | 348.210 | `0a10eec6e13ef16b627fabed9a5f2ba61a62b1c67f327305f4e7e412a70b4aec` | Apache-2.0 |
| `pytest` (só testes) | 9.2.0 | 411.776 | `07acdcf88ec174f907dc01af70bf52d49b014bbab03faeeade31c96b18c2e588` | MIT |
| `pluggy` (só testes) | 1.7.0 | 27.082 | `7dd7b0d8832ba3cb632c306926ded123429211b83641b35dc5c41ad2d34f9bec` | MIT |
| `iniconfig` (só testes) | 2.3.1 | 7.552 | `9121e2c1fdb355232495be3194c8dfe87ccc2d5dee45947b78e68f499790d7a7` | MIT |
| `packaging` (só testes) | 26.4 | 140.049 | `81383611a09c1bc0b08b76e0fd5829d7c6824c65b27a6aee339da133f4233ea2` | Apache-2.0 ou BSD-2-Clause |
| `pygments` (só testes) | 2.21.0 | 1.250.147 | `2363c69b61c4a97c838da3b130dcd6468f4848992b21a82f2a63ec34377137d9` | BSD-2-Clause |
| `colorama` (só testes) | 0.4.6 | 25.335 | `4f1d9991f5acc0ca119f9d443620b77f9d6b33703e51011c16baf57afb285fc6` | BSD |

- **`pyannote.metrics` 4.3.0: MIT**, conferida no arquivo de licença do repositório oficial, no tag da versão (commit `1c2e370c8309a89a9c5133c967b911851c1ec0f0`). `pyannote.core` 6.1.0: texto MIT, conferido do mesmo jeito (commit `f8f0465a6d9f08843b8b498e2296601d1cc2fe28`). O PyPI não declara a licença desses dois.
- **Binários novos no PC:** só os de `pandas` e `scipy`. O `numpy` é o mesmo wheel do app.
- Medição, vozes e ASR usam o `uv.lock` da raiz sem mudança: `sherpa-onnx` 2.0.4, `onnxruntime` 1.32.0, `numpy` 2.5.5.

## 8. Riscos

| Risco | O que fazer |
| --- | --- |
| **O passo mais arriscado: a E5.** É longa, no PC compartilhado, e um teste em paralelo estraga o tempo medido | janela liberada, checagem de CPU ociosa e tomada, ordem intercalada, mediana de 3 |
| O Windows (Controle Inteligente de Aplicativos, ADR-0002) bloqueia `pandas` ou `scipy` | descoberto no primeiro passo da `S4`; parar e avisar. **Nunca desligar defesa do Windows** |
| `clean` apagar o que não deve | marcador, pastas recusadas, sem links, simulação por padrão, testes próprios, Dev-1 |
| Menos de 8 vozes distintas | faixa "5–6" declarada; menos de 6, parar |
| Vozes do Windows ou do Supertonic não repetirem bit a bit | falas em cache com hash viram a referência, declarado |
| Export do C muda ou some da origem | commit e hash fixos; se falhar, C sai como "não recomendado", com o motivo |
| Ajustar parâmetro olhando a medição | `calibracao.json` commitado antes da E5; corpus congelado antes da E3; a régua já está fixada |
| Resultado bom só no áudio sintético | ressalva no topo do relatório; adoção vira outra feature, com spec própria |
| Vozes de calibração só do Supertonic, com 14 ou mais aceitas | vale igual para A, B e C; o relatório declara e separa com e sem Supertonic |

**Alternativas não escolhidas:**

- **Um ambiente só para tudo:** duplicaria os binários do app e mediria algo diferente do que o app roda.
- **Pôr `pyannote.metrics` no ambiente do app:** mudaria `pyproject.toml` e `uv.lock` da raiz.
- **Um processo para várias execuções:** esconderia o tempo de carga e o pico de RAM.
- **Reaproveitar a saída do C nos 11 limiares da calibração:** pouparia minutos, mas criaria um caminho só para o C. Fica igual para os três.
- **Testes do estudo em `tests/`:** entrariam na suíte do app, e o CA-DIAR-04 proíbe.

## 9. Rollback

Nada no app muda, então não há dado, migração nem usuário afetado.

- Uma fatia: `git revert -m 1 <merge-da-fatia>`, da mais nova para a mais antiga.
- O PC: `uv run --locked python -m scripts.diarization_eval clean --apply`, **antes** de reverter a `S1`.
- Medição errada: corrigir, abrir janela nova e refazer a etapa; os resultados antigos ficam no histórico do Git.

## 10. Segurança e privacidade

Sem dado pessoal, conta, token ou gravação real. Rede só na E0 e na segunda baixa de B. Áudio e modelos ficam fora do Git. O que vai para `R/` passa pela trava de `privacy.py`. O relatório traz as atribuições da D9 da spec.

## 11. Decidido no G3

Na aprovação do plano ([PR #173](https://github.com/afcc2000/cras-atas/pull/173)):

1. **Se o Windows bloquear `pandas` ou `scipy`:** `crosscheck.py` pode virar a conta oficial, só com os casos à mão batendo e o desvio declarado no topo do relatório. O QA então confere uma amostra à mão, com pelo menos uma gravação de cada faixa.
2. **Se só a A calibrada melhorar, ou se C passar contra `A055` e não contra `Acal`:** a recomendação da régua não muda, e o caso sai em destaque no topo do relatório, para `@afcc2000` decidir à parte (seção 4.9).

Na aprovação da Emenda 1 ([PR #175](https://github.com/afcc2000/cras-atas/pull/175)):

3. **P6 na faixa 5–6:** `ram-60` também conta na porta, como pede a D3 da spec. Só vale se menos de 8 vozes passarem na checagem.

Na aprovação da Emenda 2 ([PR #178](https://github.com/afcc2000/cras-atas/pull/178)):

4. **JER no empate de mapeamentos:** a spec pede o `JaccardErrorRate`. O plano mantém a fórmula dele e só fixa qual mapeamento usar, porque a biblioteca não documenta essa escolha.
5. **Leitura da D6:** "rótulos distintos na saída bruta" não conta trecho de duração zero, porque nele não há fala; e, no turno, rótulo sem par concorre e é erro. Vale igual para A, B e C.

Na aprovação da Emenda 3 ([PR #179](https://github.com/afcc2000/cras-atas/pull/179)):

6. **"Menos trechos vence"** é uma convenção, igual para A, B e C. Ela não muda a DER; pode mudar a JER e os acertos da gravação em que o empate acontecer.

Na aprovação da Emenda 4 ([PR #187](https://github.com/afcc2000/cras-atas/pull/187)):

7. **Rodada com número de falantes informado:** fica nas `med-*`, com 8 threads, para dar para reconhecê-la sem campo novo, porque a spec não diz em quais gravações. A DER dela não sai em `pontuacao.json`; ficam só os resultados brutos.

**Para o G3 da Emenda 5, três pontos pedem atenção:**

- **Independência:** aceitar a S6 com os casos 11 e 12, a conta à parte do QA e o desvio declarado no relatório (4.8), em vez de reescrever.
- **Contingência do item 1:** continua válida, com três condições a mais: os casos 1 a 12 batendo em `crosscheck.py`; o QA refazendo **todos** os resumos, não só a amostra; e um PR pequeno antes, porque hoje `crosscheck` exige um `pontuacao.json` pronto e a CLI de `report` não tem como dizer que a conta oficial é a dele. Esse PR só se faz se o bloqueio acontecer. A chance é baixa: o ambiente da S4 já roda neste PC.
- **RTF:** a spec tem dois, o geral sem a carga e o da porta com a carga. `rtf` é o da porta; a carga sai ao lado no relatório.
