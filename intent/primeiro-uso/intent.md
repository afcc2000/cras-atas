# Intent: Onda 5 — Instalador e primeiro uso para não técnicos (`primeiro-uso`)

Autor: André (@afcc2000) · Origem: ticket (#27) · Status: draft

Refs #27, #105, #101. Base: `911e2f0251102475e4c67fccdf7118c39939621e` (sync da Onda 4 com a ata com IA).

## Problema

O Cras Atas já entrega a ata em primeiro lugar, e a interface foi simplificada nas Ondas 1–4. Mas **o dono de PME não técnico, público-alvo do produto, ainda não consegue instalar nem gerar a primeira ata sozinho**: o caminho atual é o de desenvolvedor, feito de terminal, comandos e dependências de sistema. A avaliação de uso real da #27 registrou fricção **4/10** até a primeira ata e nota geral **6,5/10**.

O que existe hoje na árvore `911e2f02` e de onde vem cada afirmação:

| O que acontece hoje | Fonte |
| --- | --- |
| Para obter o código é preciso **Git**, e o requisito declarado é Windows 11 de 64 bits com Windows PowerShell 5.1. | `README.md:9-10` |
| A instalação é **um comando digitado no PowerShell**, com `ExecutionPolicy Bypass` e `-File scripts/bootstrap.ps1`. Não há instalador gráfico nem atalho de duplo clique no repositório. | `README.md:17-23`; `scripts/bootstrap.ps1:1-16`; não há `.exe`, `.msi`, `.iss`, `.wxs` nem `.nsi` versionado na árvore `911e2f02` |
| O bootstrap procura `uv`, tenta `winget`, baixa um ZIP portátil se falhar, instala Python 3.12, sincroniza as dependências e por fim baixa os modelos. Se o `winget` demorar mais de 5 minutos, o processo é encerrado e cai no ZIP portátil. | `scripts/bootstrap.ps1:6-12`, `:60-66`, `:69-91`, `:125-140` |
| O download de modelos mostra apenas linhas de texto (`Write-Step`/`Write-Host`), não há barra de progresso na interface: o progresso do PowerShell é desligado com `$ProgressPreference = 'SilentlyContinue'`. | `scripts/bootstrap.ps1:28`; `scripts/download-models.ps1:36`, `:65-67`; `scripts/start-local.ps1` usa apenas `Write-Host`/`Write-Step` |
| Os scripts do projeto **não implementam retomada**: cada tentativa baixa o arquivo inteiro de novo com `Invoke-WebRequest` para um `.part` novo por processo (`$PID`), e o downloader do backend grava em `.part` com nome único (`uuid`) a partir do zero. O comportamento interno da biblioteca do `faster-whisper` não foi confirmado. | `scripts/download-models.ps1:65-71`, `:119-121`; `backend/cras_atas/services/models.py:210-223`, `:225-237` |
| Quando falta um modelo de diarização, a mensagem de erro manda o usuário **rodar um script no terminal**: `"Modelo de diarizacao ausente: ... Rode scripts/download-models.ps1."`. Sem `uv`, outra mensagem diz `"uv nao encontrado. Rode scripts/bootstrap.ps1 primeiro."` | `backend/cras_atas/services/diarization.py:86-92`; `scripts/download-models.ps1:141-142` |
| Quando o servidor está de pé mas falta recurso, a tela só diz **"Conectado, com recursos limitados"**; não explica qual modelo falta, quanto falta baixar nem o que fazer. | `backend/cras_atas/routes/health.py:89-91`; `frontend/js/views.js:248-258` |
| Para abrir o app, o usuário precisa **manter uma janela do PowerShell aberta** e digitar `http://127.0.0.1:8420/` no navegador; o script sobe o Uvicorn e imprime a URL, mas não abre o navegador. | `README.md:95-101`; `scripts/start-local.ps1:233-241` |
| O padrão baixa o modelo de transcrição `small` e os modelos de diarização (`README.md:25`, `backend/cras_atas/config.py:168`). O Cohere é opcional (~340 MB) e não deveria entrar no primeiro uso. | `README.md:25`, `:59-62`; `backend/cras_atas/config.py:36`, `:167-168`; `frontend/js/views.js:22-23`, `:165` |
| Para usar o celular, o guia atual exige Tailscale no PC e no celular, HTTPS, QR/código de pareamento e, se necessário, regra de firewall. | `README.md:15`, `:103-113`, `:125-135`; `Docs/ACESSO-MOBILE.md`, seções 1–4 e 6 |

**Baseline registrado na #27:** só os modelos `tiny` + diarização somavam **115 MB**, e o download levou cerca de **14 min** em um teste em que o Hugging Face estourou o tempo. Esse número **não** é uma medição da instalação completa padrão (`small` + diarização + dependências) e será refeito como critério de aceite desta onda.

**Tensão central:** a instalação de hoje foi feita para quem desenvolve e aceita terminal, e não para quem só quer a ata. O resultado esperado é que a primeira ata saia de um caminho guiado no próprio Windows, sem terminal, com o download de modelos visível, retomável e explicado em PT-BR.

## Usuários e sistemas afetados

- **Dono de PME ou gestor não técnico (persona primária, público-alvo):** instala em um PC Windows 11, abre o app e gera a primeira ata sem digitar comandos, sem abrir PowerShell e sem entender termos de engenharia.
- **Pessoa que usa leitor de tela, teclado ou tem baixa visão:** o instalador e o primeiro uso são operáveis sem depender de rato, de cor ou de texto em janela de terminal.
- **Usuário que já tem instalação de desenvolvedor:** mantém os scripts atuais (`bootstrap.ps1`, `download-models.ps1`, `start-local.ps1`) funcionando para testes e desenvolvimento.
- **Superfícies e sistemas afetados:** instalador/distribuição para Windows; provisionamento de `uv`/Python 3.12/dependências e cache de modelos (`%LOCALAPPDATA%\cras-atas\models`, `README.md:39`); dados em `.\data\` (`README.md:39`, `Docs/PRIVACY.md:34`); backend de saúde e mensagens de modelo ausente (`backend/cras_atas/routes/health.py`, `services/diarization.py`, `services/models.py`); primeira tela/PWA (`frontend/index.html`, `frontend/js/app.js`, `frontend/js/views.js`); documentação de instalação (`README.md`, `Docs/ACESSO-MOBILE.md`).
- **Fora do público desta onda:** macOS, Linux, celulares como alvo de instalação e usuários corporativos com política restritiva de administrador (ver riscos e perguntas ao Arquiteto).

## Resultado esperado

1. **Instalar e gerar a primeira ata sem terminal (#27, critério 1):** uma pessoa não técnica baixa o instalador, conclui a instalação e chega a uma ata gerada a partir de um áudio **fictício** sem abrir terminal, sem digitar comando, sem executar `ExecutionPolicy Bypass`, sem instalar Git/Python/Node/Docker/FFmpeg manualmente e sem editar `.env`.
2. **Primeiro uso guiado:** ao abrir pela primeira vez, o app mostra o que está fazendo (preparando o ambiente, baixando os modelos necessários, pronto para usar), com progresso visível, linguagem PT-BR e um próximo passo claro: gravar ou importar um áudio.
3. **Download de modelo retomável e explicado em PT-BR (#27, critério 2):** se a conexão cair ou o download for interrompido, a pessoa entende o motivo, vê o que já foi baixado e pode continuar sem recomeçar do zero; a verificação de integridade SHA-256 continua valendo; nenhum áudio sai do PC.
4. **Tempo total de instalação medido e registrado (#27, critério 3):** o tempo do início da instalação até a primeira ata pronta é medido em máquina de referência, com fases separadas e condições registradas, usando só dados fictícios.
5. **Privacidade e segurança preservadas:** o instalador não envia áudio, transcrição, ata nem credenciais para lugar nenhum; não desliga defesas do Windows; não apaga dados ou modelos existentes sem consentimento; o app continua funcionando localmente, com a ata com IA opcional fora do fluxo obrigatório.

## Escopo

### Dentro da Onda 5

- **Instalador para Windows 11 x64** que dispensa terminal, Git e instalação manual de Python/Node/Docker/FFmpeg; pode ser aberto por duplo clique e conclui a preparação do ambiente e dos modelos padrão.
- **Primeiro uso guiado no app:** tela/estado de preparação e boas-vindas em PT-BR, com progresso dos downloads e orientação para a primeira ata (gravar ou importar um áudio fictício e ver a ata).
- **Download de modelos padrão** (`faster-whisper small` + diarização) com progresso, retomada após interrupção, verificação SHA-256 e mensagens compreensíveis; o Cohere (~340 MB) continua **opcional e fora do primeiro uso**.
- **Mensagens de erro de primeiro uso em PT-BR claro**, sem mandar o usuário rodar script no terminal nem citar `uv`, `winget`, `ASR`, `diarização`, `SHA-256` ou `faster-whisper` na interface do usuário; a explicação pode usar termos como “modelos de transcrição” e “separação de vozes” com uma frase de contexto.
- **Abertura do app sem janela de terminal:** depois de instalado, o usuário abre o Cras Atas por um atalho/ícone e o app sobe o servidor local sem exigir PowerShell aberto; como isso é feito é decisão técnica do Arquiteto.
- **Medição do tempo total de instalação** em pelo menos uma máquina de referência limpa e uma condição de rede declarada, com registro no repositório (máquina, data, rede, tamanho baixado, fases, total) e repetição com interrupção de rede para provar a retomada.
- **Preservação dos scripts atuais de desenvolvimento** e dos caminhos de teste existentes; o fluxo novo não pode quebrar `scripts/bootstrap.ps1`, `scripts/download-models.ps1` ou `scripts/start-local.ps1` para quem desenvolve.
- **Atualização da documentação de instalação** (`README.md`, `Docs/ACESSO-MOBILE.md` se o caminho de abertura mudar) para refletir o fluxo do usuário final e manter o fluxo de desenvolvedor documentado.

### Fora de escopo

- **Pareamento do celular sem passos manuais de rede/certificado:** fica **fora** desta onda. Motivo: depende de decisão de conectividade e distribuição (Tailscale/HTTPS/QR/ticket/firewall, hoje descritos em `README.md:15`, `:103-113`, `:125-135` e `Docs/ACESSO-MOBILE.md`), mexe em segurança de acesso e aumentaria muito o escopo e o risco do critério principal, que é instalar e gerar a primeira ata no PC. O pareamento guiado atual continua disponível; a pergunta 2 abaixo confirma se o André mantém isso fora.
- **Itens #133, #147 e #148:** são três correções pequenas de telas e textos já existentes, sem relação com instalação/primeiro uso. Ficam para um **intent próprio e curto** (recomendação do Produto), com o código só depois da `F2` da #105, porque tocam `frontend/js/app.js` e `frontend/index.html`. A frase proposta para a #148 está na resposta ao Orquestrador.
- **#48** (spike de diarização, ainda não iniciado), **#35** (decisão do nome do produto com o Hodius) e demais itens do backlog de outras ondas.
- **Ata com IA (Claude/ChatGPT):** não faz parte do primeiro uso obrigatório; o instalador não faz login, não pede conta, não lê token nem configura credencial. Quem quiser a IA continua seguindo o fluxo opcional da feature `ata-ia-assinatura`.
- **Cohere Transcribe (~340 MB):** continua opcional nas opções avançadas de transcrição, sem download automático no primeiro uso.
- **Loja de aplicativos (Play Store e similares), auto-atualização, versão macOS/Linux, uso multiusuário, hospedagem em nuvem e telemetria.**
- **Página pública de distribuição, campanha de lançamento e materiais de marketing.**
- **Mudar qualidade de transcrição, geração de ata, consentimento, privacidade ou contratos da API** além do necessário para expor o estado de preparação do primeiro uso.
- **Suporte a Windows anterior ao 11**, a máquinas sem os requisitos já declarados (`README.md:7-15`) ou a perfis sem permissão de instalação (ver pergunta ao Arquiteto).

## Critérios de sucesso (mensuráveis)

### CA-27.1 — Instalar e gerar a primeira ata sem terminal

- **CA-27.1.1 (zero terminal):** em um Windows 11 x64 limpo, partindo de um arquivo de instalador obtido sem linha de comando, a pessoa conclui instalação, primeira abertura e geração de uma ata a partir de um áudio fictício **sem abrir PowerShell, Prompt de Comando, terminal ou editor de texto**, sem digitar comando e sem alterar variável de ambiente ou arquivo `.env`.
- **CA-27.1.2 (sem ferramentas de desenvolvedor):** o fluxo não exige Git, Python, Node.js, Docker, FFmpeg ou CUDA instalados previamente; se algum componente for baixado, isso acontece dentro do instalador/primeiro uso, sem intervenção manual.
- **CA-27.1.3 (primeiro uso guiado):** na primeira abertura, a interface mostra em PT-BR a etapa atual, o progresso dos downloads (quando houver) e, ao final, uma ação clara para gravar ou importar um áudio; a pessoa chega à ata gerada em poucos passos, sem jargão de engenharia.
- **CA-27.1.4 (abertura sem janela aberta):** depois de instalado, o app abre pelo ícone/atalho do Windows e o backend local sobe sem exigir uma janela de PowerShell visível; fechar e abrir de novo mantém a ata e os dados.
- **CA-27.1.5 (papéis preservados):** o mesmo caminho não apaga dados de uma instalação anterior em `.\data\` nem o cache de modelos existente sem confirmação explícita; os scripts atuais de desenvolvedor continuam executando como antes.

### CA-27.2 — Download de modelo retomável e explicado em PT-BR

- **CA-27.2.1 (retomada real):** com o download de um modelo interrompido por queda de rede (por exemplo, perto da metade), após reconectar e pedir para continuar, a transferência retoma a partir dos bytes já baixados daquele arquivo e não recomeça do zero; o progresso exibido reflete o avanço. Critério verificável: bytes transferidos na segunda tentativa são menores que o tamanho total do arquivo, ou o arquivo final é concluído sem novo download integral; o mecanismo exato é decisão do Arquiteto.
- **CA-27.2.2 (explicação em PT-BR):** durante o download a interface diz, em PT-BR claro, **o que** está sendo baixado, **por que** (necessário para transcrever e separar vozes), **quanto** pesa (tamanho aproximado exibido), que é **uma vez só** e que depois o processamento fica local. Nenhuma mensagem visível ao usuário final cita `uv`, `winget`, `Python`, `venv`, `ExecutionPolicy`, `SHA-256`, `ASR`, `diarização`, `faster-whisper` ou `Cohere`.
- **CA-27.2.3 (erro acionável):** em falha de rede, disco cheio, download corrompido ou modelo ausente, a interface mostra em PT-BR o que aconteceu e o que a pessoa pode fazer (por exemplo, “Tentar de novo”, “Verificar a conexão” ou “Liberar espaço”), com uma ação por botão; não manda rodar script nem abrir terminal.
- **CA-27.2.4 (integridade e privacidade):** cada arquivo baixado continua sendo verificado por SHA-256 antes de ser usado; arquivo inválido é descartado e baixado de novo; nenhum áudio da reunião é enviado durante o download; a telemetria do ONNX Runtime continua desligada como já está documentado em `Docs/PRIVACY.md:40`.
- **CA-27.2.5 (cache preservado):** modelos já presentes e válidos no cache não são baixados de novo; uma instalação nova aproveita o cache existente.

### CA-27.3 — Tempo total de instalação medido e registrado

- **CA-27.3.1 (medição completa):** existe um registro versionado no repositório com pelo menos uma execução completa em Windows 11 x64 limpo, usando áudio fictício e rede declarada, contendo: data, especificação da máquina, tipo/velocidade da conexão, tamanho aproximado baixado, tempo de cada fase (instalação do ambiente, download dos modelos, primeira abertura, primeira transcrição e ata) e **tempo total** do início do instalador até a primeira ata pronta.
- **CA-27.3.2 (critério de sucesso comparável):** o mesmo registro contém a repetição com interrupção de rede durante o download de modelo, com o tempo adicional e a confirmação da retomada (CA-27.2.1).
- **CA-27.3.3 (sem dados pessoais):** as medições usam somente dados fictícios e não coletam nem enviam telemetria, e-mail, nome de usuário ou caminho pessoal; o número medido é comparado com o baseline da #27 (115 MB e ~14 min para `tiny` + diarização) com a diferença de escopo explicitada.

### CA-27.4 — Privacidade, segurança e não regressão

- **CA-27.4.1 (sem vazamento):** o instalador e o primeiro uso não enviam áudio, transcrição, ata, token ou credencial para a nuvem; a única saída de rede é o download dos componentes e modelos públicos já previstos, com HTTPS e integridade verificada.
- **CA-27.4.2 (sem afrouxar segurança):** nenhuma etapa pede para desativar antivírus, Smart App Control, firewall ou UAC, nem grava segredo em local versionado; se a instalação precisar de elevação, a tela explica em PT-BR por quê.
- **CA-27.4.3 (testes e documentação):** há testes automatizados para o fluxo de download/retomada e para as mensagens de primeiro uso; `scripts/verify-hygiene.ps1` e `git diff --check` passam; a documentação final de instalação permite a uma pessoa não técnica repetir o caminho e mantém o caminho de desenvolvedor.

## Riscos

| Risco | Probabilidade | Impacto | Mitigação de produto |
| --- | --- | --- | --- |
| Escopo grande demais (instalador + ambiente + modelos + primeira tela + abertura sem terminal) e a onda não fechar | Alta | Alto | Deixar pareamento sem passos manuais para depois; fatiar no G2/plan; Cohere e ata com IA ficam fora do primeiro uso |
| Windows Smart App Control, SmartScreen ou antivírus bloquearem um instalador novo | Média a alta | Alto | Tratar como risco explícito no G2; testar em máquina limpa com Smart App Control ativo; não pedir para desligar defesa; decisão sobre assinatura de código na pergunta 3; documentar o aviso ao usuário se for o caso |
| Download padrão (`small` + diarização) demorar ou falhar em rede comum, repetindo o baseline de ~14 min | Alta | Alto | Progresso visível, retomada, tempo por fase medido, mensagens acionáveis; informar tamanho antes/durante; não incluir Cohere por padrão |
| Falta de `winget` ou dependência de privilégios de administrador em PCs reais | Média | Médio | O Arquiteto define no G2 um caminho que não dependa de `winget` estar presente ou que trate a ausência com mensagem clara; validar em máquina limpa; elevação só se indispensável e explicada |
| O instalador vira superfície de ataque ou quebra o modelo de privacidade local | Baixa a média | Alto | Sem telemetria, sem credenciais, HTTPS e SHA-256 preservados, revisão de segurança do G2, testes de higiene; nenhum dado real nos testes |
| Regressão no fluxo de desenvolvimento ou nos dados já existentes | Média | Médio | Manter scripts atuais; testes de regressão; não apagar cache/dados sem confirmação; sync com as frentes visual-liquid-glass e ata com IA antes do código |
| Textos técnicos vazarem para a interface do primeiro uso (herança de `diarization.py` e `bootstrap.ps1`) | Média | Médio | Critério CA-27.2.2 com lista de termos proibidos e revisão de textos; testes estáticos de UI |

## Premissas reversíveis

> Propostas do Produto, não decisões do André nem do Arquiteto. O G2 pode revertê-las ou refiná-las sem mudar o problema.

- **Canal e formato:** um instalador gráfico para Windows 11 x64, obtido por download direto; a tecnologia (empacotador, linguagem, serviço em segundo plano) é decisão do Arquiteto no G2. Não exige terminal, Git ou ferramentas de desenvolvedor.
- **Modelos no primeiro uso:** baixar somente o necessário para a ata padrão (`faster-whisper small` + diarização); Cohere (~340 MB) só por escolha nas opções avançadas; a ata com IA não entra no primeiro uso.
- **Pareamento do celular:** permanece como está (guia atual) e fica fora da Onda 5; a pergunta 2 confirma com o André.
- **Medição local:** o tempo é medido e registrado no repositório pelo processo de QA/desenvolvimento, sem telemetria e sem conta; os números valem para a máquina/rede declaradas e não prometem o tempo de todo usuário.
- **Mensagens ao usuário final:** PT-BR claro, sem termos de engenharia; termos como “modelo de transcrição” e “separação de vozes” podem aparecer explicados em uma frase.
- **Compatibilidade:** o fluxo novo convive com os scripts de desenvolvimento atuais e não muda consentimento, privacidade, autenticação ou contratos da API além do estado de preparação do primeiro uso.
- **Ordem com outras frentes:** o código desta onda só começa depois que a base for mergeada (o Orquestrador avisa) e depois da `F2` da #105; antes da primeira fatia, a sandbox é sincronizada com `visual-liquid-glass`. Intent, spec e plan podem andar em paralelo.
- **Itens #133, #147 e #148:** ficam fora da Onda 5, em intent próprio curto, com código depois da `F2` da #105.

## O que não foi confirmado

- **Tempo e tamanho reais da instalação padrão** (`small` + diarização + dependências) em uma máquina de usuário comum e em rede doméstica: a #27 mediu só `tiny` + diarização (115 MB, ~14 min) e o `bootstrap.ps1` não registra tempo por fase. O total padrão será medido como parte desta onda (CA-27.3).
- **Disponibilidade de `winget`** em PCs de donos de PME e se o caminho atual depende dele em todos os casos; o script tenta `winget` e cai no ZIP portátil (`scripts/bootstrap.ps1:60-91`), mas não há dados de quantos computadores reais têm ou não `winget`.
- **Comportamento de SmartScreen/Smart App Control/antivírus** para um instalador novo: não há binário instalador versionado hoje; o README documenta cuidado com FFmpeg e Smart App Control (`README.md:81-89`), mas o comportamento para o instalador desta onda só será observado no teste em máquina limpa.
- **Se o usuário não técnico terá privilégio de administrador** no PC de trabalho; o bootstrap atual diz “sem Administrador” (`scripts/bootstrap.ps1:3`), mas não foi medido o que acontece em PCs gerenciados por empresa.
- **Se a biblioteca do `faster-whisper` já retoma download interrompido internamente:** os scripts do projeto não retomam (`scripts/download-models.ps1:65-71`, `backend/cras_atas/services/models.py:210-223`), mas o comportamento interno da dependência não foi confirmado.
- **Qual o tempo/velocidade de conexão típica do público-alvo** e qual limite de tempo seria aceitável para uma primeira execução; não há meta numérica na #27 além de “medido e registrado”.
- **Se o pareamento do celular sem passos manuais é requisito de lançamento** para o André ou pode ficar em onda posterior (pergunta 2).

## Perguntas para @afcc2000 (apenas as decisões que só ele toma)

1. **A Onda 5 mira instalador self-service de um clique para qualquer pessoa baixar e usar, ou primeiro um piloto assistido com 3–5 empresas?**
   - **Recomendação:** entregar o instalador self-service nesta onda (é o que resolve o critério “sem terminal”) e usar um piloto com 3–5 empresas como validação antes de anunciar publicamente, não como substituto do instalador.
2. **O pareamento do celular sem passos manuais entra na Onda 5 ou fica para uma onda posterior?**
   - **Recomendação:** deixar para uma onda posterior. O pareamento atual já funciona com guia (`Docs/ACESSO-MOBILE.md`) e envolve Tailscale/HTTPS, QR, ticket e firewall; puxar isso agora aumenta o risco de não entregar a primeira ata no PC sem terminal.
3. **O instalador Windows desta onda precisa de assinatura digital de código desde já?**
   - **Recomendação:** não bloquear a Onda 5 por isso; entregar para uso inicial/validado, documentar o aviso do Windows e decidir a compra/uso de certificado antes da distribuição pública. A assinatura custa dinheiro/conta e é decisão do André.

## Perguntas técnicas para o Arquiteto (não decididas aqui)

- Formato e tecnologia do instalador para Windows 11 x64, por usuário ou por máquina, e se haverá elevação de administrador.
- Como preparar `uv`, Python 3.12, dependências e modelos sem terminal, preservando `uv.lock`, o reparo reproduzível e a compatibilidade com Smart App Control/Wi-Fi sem internet.
- Como o app sobe o servidor local sem janela de terminal aberta (serviço, app de bandeja, processo em segundo plano) e qual o modelo de segurança, atualização e encerramento.
- Como implementar progresso, retomada (Range ou equivalente) e verificação SHA-256 de forma compatível com o cache compartilhado e com o downloader do backend.
- Como o primeiro uso se integra à PWA atual e à futura troca de visual (`visual-liquid-glass`), sem conflitar com a `F2` da #105.
- Onde o estado “faltam modelos/baixando” aparece na UI e como não expor caminhos, versões ou termos técnicos; quais mensagens de backend mudam.
- Como medir o tempo de instalação sem telemetria e como guardar o registro sem dados pessoais.
- Como tratar instalações de desenvolvedor existentes, cache parcial, atualização e remoção limpa.

## Enquadramento WSJF (prévio, não gravado no BACKLOG neste passo)

| Item | Valor 1–5 | Urgência 1–5 | Redução de risco 1–5 | Esforço 1–5 | WSJF |
| --- | --- | --- | --- | --- | --- |
| `primeiro-uso` (Onda 5 — #27) | 5 | 4 | 3 | 3 (est.) | 4.00 |

O esforço é `3 (est.)` até o Arquiteto estimar no G2; o valor é alto porque o público-alvo não consegue usar o app sem este caminho. O `intent/BACKLOG.md` e o `Docs/STATE.md` não foram alterados neste PR por instrução do Orquestrador.
