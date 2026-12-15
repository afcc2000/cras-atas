# Intent: Motor ASR Alternativo Cohere Transcribe 2 Nano (450M) no Cras Atas
Autor: André (@afcc2000) · Origem: ideia · Status: draft

## Problema
No MVP `v0.1.0-mvp`, o **Cras Atas** transcreve reuniões presenciais em português brasileiro (PT-BR) utilizando um único motor local de reconhecimento automático de fala (ASR), o `faster-whisper`. Embora funcional e validado em CPU local, depender de apenas um modelo impede o usuário de comparar ou escolher um motor open-source mais recente e compacto em áudios presenciais com sotaques, ruído de sala ou vocabulário de negócios variados. O André deseja disponibilizar o modelo open-source **Cohere Transcribe 2** (especificamente a variante leve **Cohere Transcribe 2 Nano — 450M**, licença **Apache 2.0**, com suporte nativo a Português e timestamps por palavra) como **alternativa selecionável** ao `faster-whisper`, sem abrir mão da execução 100% local em Windows 11 sem GPU NVIDIA e sem arriscar a estabilidade do pipeline atual.

## Resultado esperado
Permitir que o usuário do **Cras Atas** selecione o **Cohere Transcribe 2 Nano (450M)** como motor de transcrição (ASR) alternativo ao processar reuniões presenciais em PT-BR, **mantendo o `faster-whisper` como motor padrão seguro** (*default*) e preservando 100% do funcionamento da diarização (`sherpa-onnx`), do alinhamento entre falas e participantes (`alignment.py`), da renomeação global de falantes, do motor de geração e exportação de atas e da interface mobile PWA no padrão visual Cras.

### Escopo dentro desta iniciativa
- Inclusão do **Cohere Transcribe 2 Nano (450M)** (Apache 2.0) como opção local e selecionável de motor ASR para PT-BR, coexistindo com o `faster-whisper` (que permanece como padrão seguro).
- Seleção explícita do motor ASR na experiência do usuário (com identificação clara de qual motor produziu ou produzirá a transcrição de cada reunião).
- Emissão de segmentos transcritos e marcações de tempo (*timestamps* por palavra e/ou segmento) compatíveis com a etapa existente de alinhamento com a diarização (`alignment.py` + `sherpa-onnx`).
- Provisionamento sob demanda e reutilização dos pesos do modelo exclusivamente no cache local compartilhado `%LOCALAPPDATA%\cras-atas\models`, com feedback claro de preparo/disponibilidade.
- Isolamento de falhas: indisponibilidade de download inicial ou erro específico do motor alternativo nunca impede o processamento pelo motor padrão `faster-whisper` nem descarta o áudio da reunião.

## Usuários e sistemas afetados
- **Usuário operador em reunião presencial (celular / PWA e desktop local):** ganha a opção de escolher entre o motor padrão (`faster-whisper`) e o motor alternativo (**Cohere Transcribe 2 Nano — 450M**) antes de transcrever ou ao reprocessar um áudio em PT-BR, visualizando qual motor gerou o resultado.
- **Sistemas e componentes afetados no `afcc2000/cras-atas` (sobre a base `sandbox/cohere-transcribe-asr`):**
  - Camada de transcrição ASR local e gestão de cache de modelos em `%LOCALAPPDATA%\cras-atas\models`;
  - Contrato de configuração/requisição de processamento de reunião e exibição/seleção de motor ASR na PWA mobile-first;
  - Integração preservada (sem quebra de contrato) com decodificação de áudio (`imageio-ffmpeg`), diarização (`sherpa-onnx`), alinhamento (`alignment.py`), geração de atas, SQLite local e exclusão definitiva LGPD.
- **Host local de execução:** computador Windows 11 do usuário (Intel Core Ultra 9 288V, 32 GB RAM, Intel Arc 140V integrada, **sem GPU NVIDIA/CUDA**) com **Windows Smart App Control ativo**.

## Requisitos funcionais (RF)
- **RF-01 — Seleção de motor ASR com `faster-whisper` como padrão seguro:** Disponibilizar o **Cohere Transcribe 2 Nano (450M)** como opção selecionável de motor ASR para transcrição em PT-BR, mantendo obrigatoriamente o `faster-whisper` como seleção padrão (*default*) quando o usuário não especificar outro motor.
- **RF-02 — Transcrição local em PT-BR com timestamps alinháveis:** Produzir transcrição em português brasileiro a partir dos formatos de áudio já aceitos pelo Cras Atas, fornecendo segmentos e marcações temporais (*timestamps*) aptos a alimentar o alinhamento por falante existente (`alignment.py`) sem perda de atribuição de turnos.
- **RF-03 — Continuidade integral do pipeline pós-ASR:** Garantir que reuniões transcritas com o motor Cohere sigam normalmente pela diarização (`sherpa-onnx`), renomeação global de falantes, geração de ata estruturada anti-alucinação, edição, exportação/compartilhamento e exclusão definitiva LGPD.
- **RF-04 — Visibilidade do motor utilizado e do estado do modelo:** Indicar na interface e nos metadados da reunião qual motor ASR está selecionado/foi utilizado, informando de maneira compreensível quando o modelo alternativo estiver sendo baixado/preparado no primeiro uso ou caso esteja indisponível.
- **RF-05 — Cache local compartilhado sob demanda:** Baixar e armazenar os artefatos do modelo Cohere Transcribe 2 Nano exclusivamente no diretório local de modelos (`%LOCALAPPDATA%\cras-atas\models` ou configuração local equivalente já existente), apenas quando o motor for requisitado/provisionado, sem exigir download prévio de quem utiliza apenas o `faster-whisper`.
- **RF-06 — Resiliência e recuperação sem perda de áudio:** Caso o processamento com o motor alternativo falhe (ex.: ausência de internet no primeiro download dos pesos ou erro de inferência), preservar o áudio capturado/enviado e permitir nova tentativa ou processamento imediato com o `faster-whisper`.

## Requisitos não-funcionais (RNF)
- **RNF-01 — Execução 100% local sem GPU NVIDIA/CUDA:** Operar localmente em Windows 11 x64 sobre hardware sem placa NVIDIA (referência: Intel Core Ultra 9 288V, 32 GB RAM, Intel Arc 140V), mantendo tempo de transcrição e uso de memória compatíveis com reuniões presenciais.
- **RNF-02 — Compatibilidade estrita com Windows 11 Smart App Control:** Nenhum pacote, runtime ou binário introduzido para suportar o Cohere Transcribe 2 Nano pode ser bloqueado pelo **Windows Smart App Control ativo** (proibida a reintrodução de `PyAV`/`av` ou DLLs nativas não assinadas rejeitadas pela política do sistema; priorizar runtimes já homologados no projeto, como `onnxruntime`, `sherpa-onnx` e `imageio-ffmpeg`, ou dependências comprovadamente aceitas pelo Smart App Control na validação do G2).
- **RNF-03 — Licença open-source permissiva e operação offline pós-cache:** Utilizar exclusivamente pesos e componentes sob licença open-source compatível (Apache 2.0 do Cohere Transcribe 2 Nano), operando 100% offline após o cache local estar populado, sem enviar áudio de reunião para serviços externos.
- **RNF-04 — Fidelidade ao Design System Cras e acessibilidade na PWA:** Qualquer seletor, rótulo ou aviso acrescentado à PWA deve seguir integralmente *"O Amanhecer do Corvo"* (paleta monocromática Preto Corvo + Branco Gelo frio, `Roboto Flex` em controles/UI, `Cormorant Garamond` restrita a H1/H2, `Cinzel Decorative` restrita à logo, superfícies planas, zero `innerHTML`, contraste WCAG 2.2 AA `>= 4.5:1` e suporte a `prefers-reduced-motion`).
- **RNF-05 — Privacidade, LGPD e higiene em repositório público:** Manter zero segredos, zero exigência de token privado hardcoded, zero dados pessoais e zero binários de modelo (`.onnx`, `.safetensors`, `.bin`, etc.) rastreados pelo Git em `afcc2000/cras-atas`, com aprovação integral em `scripts/verify-hygiene.ps1`.
- **RNF-06 — Zero regressão sobre o MVP `v0.1.0-mvp`:** Todos os fluxos, contratos e verificações automatizadas já aprovados para `faster-whisper` + `sherpa-onnx` + atas + PWA devem permanecer 100% íntegros.

## Restrições
- **Isolamento absoluto de branch:** Todo o trabalho de G1 a G4 desta feature deve partir de `sandbox/cohere-transcribe-asr` (`85cbcdaa1829a4d3c9daad32f7c39f7406eea70f`) e apontar exclusivamente para `sandbox/cohere-transcribe-asr`. A branch `main`, a `sandbox/mvp-cras-atas` e o PR #16 permanecem intocados; qualquer promoção à `main` depende do Gate humano **G5** por `@afcc2000`.
- **Windows Smart App Control e hardware Intel sem CUDA:** Restrição inegociável do ambiente local do usuário; soluções que exijam desativar o Smart App Control, instalar compiladores/drivers CUDA ou usar `PyAV` são inválidas.
- **LGPD e repositório público:** Nenhum áudio real, transcrição real, endereço privado de rede, e-mail pessoal ou credencial pode entrar no repositório.
- **Autenticação e contrato:** Mantém-se o mecanismo de pareamento/autenticação local já consolidado no MVP, sem acoplamento comercial ou serviço pago externo.

## Fora de escopo
- Substituir o `faster-whisper` como motor ASR padrão (*default*) ou remover suporte a ele.
- Alterar o motor de diarização (`sherpa-onnx`), substituir a lógica central de `alignment.py` ou redesenhar o motor de geração/exportação de atas.
- Integrar a API comercial em nuvem da Cohere (o escopo cobre exclusivamente inferência local do modelo open-source Apache 2.0).
- Treinamento, *fine-tuning* de modelos ou suporte obrigatório a variantes pesadas multi-bilhão de parâmetros que inviabilizem execução fluida em CPU/32 GB RAM.
- Publicação na Google Play Store ou merge na branch `main` durante este ciclo em sandbox.

## Critérios de sucesso (mensuráveis)
- **CA-01 (Padrão seguro preservado e não-regressão):** Sem alterar a seleção padrão, `100%` das reuniões continuam sendo processadas com `faster-whisper`, mantendo toda a suíte unitária, E2E full-stack, auditoria estática frontend e smoke ML existentes com `0` regressões.
- **CA-02 (Transcrição PT-BR ponta a ponta com Cohere Transcribe 2 Nano):** Ao selecionar o motor **Cohere Transcribe 2 Nano (450M)**, uma gravação ou upload em PT-BR com >= 2 falantes conclui transcrição + diarização (`sherpa-onnx`) + alinhamento (`alignment.py`) + geração de ata estruturada com `0` erros em Windows 11 sem GPU NVIDIA.
- **CA-03 (Qualidade estrutural de timestamps e falantes):** `100%` dos segmentos emitidos pelo motor Cohere apresentam texto não vazio em PT-BR e timestamps monotônicos válidos (`início < fim`), permitindo renomeação global persistente dos falantes na transcrição e na ata.
- **CA-04 (Compatibilidade com Windows Smart App Control e cache local):** O carregamento e a execução do modelo ocorrem com `0` bloqueios sob Windows 11 Smart App Control ativo (sem `av`/`PyAV`), gravando artefatos apenas em `%LOCALAPPDATA%\cras-atas\models` e mantendo `0` binários de modelo na árvore Git.
- **CA-05 (Isolamento de falha):** Em teste controlado de falha/ausência do modelo alternativo, o sistema informa erro claro ao usuário, preserva `100%` do áudio da reunião e permite concluir o processamento com `faster-whisper`.
- **CA-06 (UX Cras, acessibilidade e higiene):** Seletor/indicador de motor ASR na PWA aprovado nas auditorias estáticas do Design System Cras e WCAG 2.2 AA (`>= 4.5:1`, zero `innerHTML`, `prefers-reduced-motion`), com `scripts/verify-hygiene.ps1` retornando `exit 0` e `git diff --check` limpo.

## Riscos e perguntas abertas para validação arquitetural (G2)
1. **Risco R1 — Disponibilidade e formato de checkpoint CPU/ONNX para `CohereLabs/cohere-transcribe-2.0-nano`:** O Arquiteto deve verificar no G2 se já existe exportação ONNX/`int8` oficial ou comunitária auditável (com verificação SHA-256 e download público sem exigir token privado) compatível com `onnxruntime`/`sherpa-onnx`, ou qual runtime Python puro/assinado viabiliza o checkpoint oficial `CohereLabs/cohere-transcribe-2.0-nano` em CPU Intel sem CUDA. Caso o formato disponível imponha restrição técnica impeditiva sob Smart App Control, o G2 deve documentar a evidência em ADR antes do Build.
2. **Risco R2 — Windows Smart App Control em novas dependências Python:** Qualquer dependência adicional cogitada no G2 (ex.: tokenizadores, processadores de áudio ou runtimes de inferência) precisa ter wheels/DLLs assinadas ou Python puro validados contra o Smart App Control ativo no Windows 11, evitando repetição do bloqueio observado anteriormente com `PyAV`.
3. **Risco R3 — Alinhamento de timestamps por palavra/segmento com `alignment.py`:** Validar no G2 como os timestamps nativos do Cohere Transcribe 2 Nano em PT-BR serão normalizados para o formato de segmentos esperado por `alignment.py` e `sherpa-onnx`, inclusive em pausas longas ou sobreposição curta de vozes.
4. **Premissa não bloqueante (escopo da seleção na UI):** Assume-se seleção simples por reunião (com `faster-whisper` pré-selecionado por padrão) e registro do motor utilizado no detalhe da reunião, cabendo ao Arquiteto detalhar o contrato exato de API/configuração no G2 sem quebrar clientes existentes.
