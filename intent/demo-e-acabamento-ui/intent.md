# Intent: Onda 4 — Demo de Ata e Acabamento da UI (Exemplo, Participantes, Fontes, Player e Clareza)

Autor: André (@afcc2000) · Origem: ticket + review · Status: draft

Refs #29 (parte restante), #37, #36, #99, #100, #51 (2 Nits herdados), PR #97, PR #74, PR #81 (Issue de acompanhamento da onda: #101)

> **Escopo aprovado pelo Maestro (Onda 4, 23/12/2026):** esta é a **Onda 4 (`demo-e-acabamento-ui`)**, fechando o backlog de interface/PWA depois das Ondas 1 (`ata-confiavel`), 2 (`hierarquia-ata-ui`) e 3 (`confianca-e-ergonomia-ui`). **Fora desta onda, como próximos:** #27 (Onda 5, instalador/primeiro uso), #48 (spike de diarização em paralelo, ainda NÃO iniciado) e #35 (decisão do nome do produto pelo André com o Hodius). A **demo interativa em 1 clique da #29** entra apenas na forma de **exemplo de ata estático, fictício, somente leitura e claramente rotulado como exemplo**.

## Problema
Depois das Ondas 1–3, o Cras Atas já entrega a ata primeiro, evita exclusões e downloads acidentais, mede a captação, estima o processamento, funciona offline com aviso e toca o áudio com tempos clicáveis. O uso real ainda esbarra em **fricção na primeira tela e em acabamentos de confiança, identidade e acessibilidade** que ficaram fora das ondas anteriores:

1. **A primeira tela ainda não mostra o ganho (#29 — parte restante):** com a Onda 2, o jargão do motor saiu do fluxo principal e as opções avançadas foram recolhidas, mas o dono de PME não-técnico ainda não vê nenhum exemplo de **ata pronta** antes de gravar ou importar. A avaliação de 17/12/2026 (nota 6,5/10) pedia mostrar o resultado em 1 clique, sem gravar áudio.
2. **Número de participantes ainda é campo numérico para digitar (#37 — `P2`):** tanto na importação (`#import-speakers`, `frontend/index.html:302-304`) quanto no diálogo de consentimento da gravação (`#consent-speakers`, `:401-402`), o usuário precisa digitar um número. A maioria das reuniões presenciais cai em 2, 3 ou 4+ pessoas; digitar é fricção num passo que deveria ser um toque.
3. **Fontes da marca não são carregadas e o título da aba não comunica benefício (#36 — `P2`):** `frontend/css/tokens.css:18-20` declara `--f-logo: "Cinzel Decorative"`, `--f-display: "Cormorant Garamond"` e `--f-body: "Roboto Flex"`, mas não há `@font-face` nem arquivo de fonte em `frontend/`; a interface cai para Georgia/system-ui e perde a identidade visual Cras. O `<title>` é só `cras.atas` (`frontend/index.html:10`).
4. **Erro de mídia atrasado pode aparecer sobre áudio já tocando (#99 — Nit do PR #97):** `handlePlayerMediaError` (`frontend/js/app.js:1406-1434`) confere reunião e `playerState.epoch`, mas só `stopPlayer()` incrementa o `epoch` (`:1385`). Na mesma reunião, um novo "Tocar" bem-sucedido depois de uma falha passageira não muda o `epoch`; se o `/status` anterior demorar, `showError` mostra o erro por cima do áudio que já está tocando, com o botão dizendo "Tocar".
5. **Zoom de 200% deixa o erro de áudio empurrar a fala para o rodapé (#100 — Nit do PR #97):** com o erro aberto e a evidência da fala 1 focada, tocar limpa o erro, rola até a fala e foca; quando o erro da fonte falha reaparece, ele empurra a fala para o fim da tela (medido pelo Dev: 396 de 400).
6. **Mensagens de erro do backend ainda expõem nomes de motor:** quando o modelo alternativo está indisponível ou a transcrição falha, `frontend/js/views.js:429` e `:438` exibem o `error_message` vindo de `asr_cohere.py:60-64` (`"Modelo Cohere Transcribe indisponivel… ou use o faster-whisper"`, `"Falha ao transcrever o audio com o Cohere Transcribe"`) ou de `worker.py:84-90` (`"…-IncludeCohere… motor padrao"`, `"…escolha outro motor de transcricao"`). É o mesmo jargão que a Onda 2 tirou do caminho principal, ainda aparecendo no pior momento: quando algo deu errado.
7. **Dois Nits herdados da #51 (`acesso-mobile`):**
   - **401 no ramo `quiet` de `ensurePaired` (`frontend/js/app.js:868-890`, review do PR #74):** em `quiet`, um 401 é tratado só por `noteBackendResult(error)`; `state.paired` não é zerado. Chamado por `pairWithTicket` (`:789-799`), se a aba já estava pareada e a sessão caducou, um ticket inválido/expirado chega e `state.paired` continua `true`, fazendo `pairWithTicket` apagar o aviso do ticket e anunciar que o aparelho está pareado. A sugestão do review é `if (error.status === 401) state.paired = false;`.
   - **Comentário "sem token" em `scripts/start-local.ps1:6` (review do PR #81):** o cabeçalho diz "Padrão: loopback puro (http://127.0.0.1:8420), sem token (uso local no proprio PC)", mas o backend lê `.env` (`backend/cras_atas/config.py:147-152`); quando já existe `CRAS_ACCESS_TOKEN` no `.env` (por exemplo, de um uso anterior com `-ExposeTailscale`), o modo padrão em loopback também exige pareamento.

## Resultado esperado
Fechar o backlog de interface/PWA com um acabamento coeso, sem tocar no núcleo de captação, transcrição ou contrato da API:
- Na primeira tela, um botão leva em **1 clique** a um **exemplo de ata fictício, somente leitura e rotulado como exemplo**, sem gravar, sem enviar ao backend e sem poluir o Histórico (#29);
- O número de participantes vira **seleção rápida de um toque** (`2`, `3`, `4+`, `"não sei"`), nos dois formulários, com estado selecionado visível e acessível, mantendo o contrato `expected_speakers` (#37);
- As **três fontes da marca** passam a ser servidas localmente, sem requisição externa, com **licença de redistribuição registrada**, e o **título da aba** usa "Cras Atas" com um benefício verdadeiro em todos os modos do app (#36);
- O player não mostra **erro atrasado sobre áudio já tocando** (#99) e, com **zoom de 200%**, a evidência da fala continua visível e focada acima do erro quando ele reaparece (#100);
- Mensagens de erro de transcrição do backend deixam de citar **nomes técnicos de motor** e dizem em PT-BR claro o que aconteceu e o que tentar (#29 em espírito, item pequeno registrado desde a Onda 2);
- Um 401 em `ensurePaired({ quiet: true })` deixa de manter `state.paired = true` e o aviso do ticket inválido não é apagado; o comentário de `start-local.ps1` descreve corretamente o token no modo padrão (Nits da #51).

### Priorização WSJF da Onda 4 (prévia com esforço `3 (est.)`)
Fórmula: `WSJF = (valor + urgência + redução de risco) / esforço`. Sem estimativa formal do Arquiteto (reservada ao Gate G2), adota-se esforço `3 (est.)` para todos os itens, conforme governança de Produto.

| Escopo / Item | Título resumido | Valor (1–5) | Urgência (1–5) | Redução de risco (1–5) | Esforço (1–5) | WSJF | Ordem interna |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Onda 4 (`demo-e-acabamento-ui`)** | **Consolidado Onda 4 (#29 demo, #37, #36, #99, #100, \`error_message\`, 2 Nits da #51)** | **3** | **3** | **3** | **3 (est.)** | **3.00** | **—** |
| Issue **#29** (parte restante) | Exemplo de ata estático, fictício, somente leitura e rotulado, em 1 clique na primeira tela | 4 | 3 | 2 | 3 (est.) | **3.00** | 1º |
| Issue **#37** | Participantes como seleção rápida (`2`, `3`, `4+`, `"não sei"`) | 3 | 3 | 2 | 3 (est.) | **2.67** | 2º |
| Issue **#99** | Erro de mídia atrasado da mesma reunião não aparece sobre áudio já tocando | 2 | 2 | 3 | 3 (est.) | **2.33** | 3º |
| Mensagens de \`error_message\` (item pequeno) | Remover nomes técnicos de motor das mensagens de erro de transcrição | 3 | 2 | 2 | 3 (est.) | **2.33** | 4º |
| Nit #51 (401 em `quiet`) | 401 em `ensurePaired({ quiet: true })` zera `state.paired` | 2 | 2 | 3 | 3 (est.) | **2.33** | 5º |
| Issue **#36** | Fontes da marca locais (com licença de redistribuição) e título da aba com benefício | 2 | 2 | 2 | 3 (est.) | **2.00** | 6º |
| Issue **#100** | Zoom de 200%: refocar a evidência da fala após o erro de áudio reaparecer | 2 | 1 | 2 | 3 (est.) | **1.67** | 7º |
| Nit #51 (comentário `start-local.ps1`) | Comentário "sem token" descreve corretamente o uso do token do `.env` no modo padrão | 1 | 1 | 2 | 3 (est.) | **1.33** | 8º |

> Os empates em `2.33` foram desempatados por impacto direto na confiança: primeiro o erro visualmente contraditório no player (#99), depois o texto de erro que confunde o usuário na falha de transcrição, depois o estado de pareamento numa borda de QR/ticket. O esforço relativo real pode subir no G2 (por exemplo, #36 por causa de licença/assets e #29 pelo conteúdo do exemplo); o Arquiteto recalcula o WSJF na spec.

## Usuários e sistemas afetados
- **Anfitrião / dono ou gestor de PME não-técnico (persona primária):** decide usar o app olhando um exemplo de ata pronta, informa participantes com um toque e entende uma falha de processamento sem termos de engenharia.
- **Pessoas que navegam por teclado, usam leitor de tela ou têm baixa visão:** seleção de participantes operável por teclado/leitor de tela, exemplo de ata navegável e foco preservado em zoom de 200%.
- **Operador/instalador local:** lê o cabeçalho de `scripts/start-local.ps1` para entender quando há token no modo padrão.
- **Superfícies de produto afetadas em `afcc2000/cras-atas` (base `6deca3ce`, linhagem Onda 3):**
  - Primeira tela / tela de captação e importação (`frontend/index.html`, `frontend/js/app.js`, `frontend/js/views.js`, `frontend/css/app.css`);
  - Formulário de importação e diálogo de consentimento (`#import-speakers`, `#consent-speakers`, `readSpeakers` em `frontend/js/app.js:1906-1909`, envios em `:1942` e `:2302`, `frontend/js/api.js:327`);
  - Tipografia e título (`frontend/css/tokens.css`, `frontend/index.html`, `frontend/sw.js` `APP_SHELL`/`CACHE_NAME` `cras-atas-shell-v4`);
  - Player da reunião (`frontend/js/app.js`, `frontend/js/player.js`, `frontend/css/app.css`);
  - Mensagens de erro de ASR no backend (`backend/cras_atas/services/asr_cohere.py:60-64`, `backend/cras_atas/services/worker.py:84-90`) exibidas em `frontend/js/views.js:429,438`;
  - Pareamento/ticket (`ensurePaired` em `frontend/js/app.js:868-890`, `pairWithTicket` em `:789-799`);
  - Cabeçalho de `scripts/start-local.ps1:5-6`.

## Estado atual na base (`6deca3ce`) — o que já existe e o que falta
| Issue / Item | O que já existe na base | O que falta (escopo desta onda) |
| --- | --- | --- |
| **#29** (parte restante) | Onda 2 já ocultou o jargão do motor no fluxo principal e recolheu opções avançadas; primeira tela em `frontend/index.html:238-330` com captação e importação; histórico de atas renderizado por `frontend/js/views.js`. | Exemplo de ata estático e fictício acessível em 1 clique na primeira tela, somente leitura, claramente rotulado como exemplo, sem gravar áudio, sem backend e sem criar reunião no Histórico. |
| **#37** | Campos numéricos `#import-speakers` (`index.html:302-304`) e `#consent-speakers` (`:401-402`), ambos com `min=1 max=20`; `readSpeakers` (`app.js:1906-1909`) converte vazio/inválido em `null`; `api.js:327` envia `expected_speakers`. | Seleção rápida `2`, `3`, `4+` + `"não sei"`/nenhuma seleção nos dois formulários, sem digitar; mapeamento de `4+` para o valor enviado definido pelo Arquiteto no G2. |
| **#36** | Variáveis `--f-logo`, `--f-display`, `--f-body` em `tokens.css:18-20` com fallbacks Georgia/system-ui; `<title>cras.atas</title>` em `index.html:10`; nenhum `@font-face` e nenhum arquivo de fonte em `frontend/`. | Embarcar as 3 famílias localmente com licença de redistribuição registrada, sem requisição externa, cobertas pelo cache do Service Worker; trocar o título por "Cras Atas" + benefício verdadeiro em todos os modos. |
| **#99** | `handlePlayerMediaError` (`app.js:1406-1434`) e `stillShowing` conferem reunião, sessão e `epoch`; `stopPlayer()` (`:1385`) é o único que incrementa `epoch`. | Impedir que um erro de mídia atrasado da mesma reunião apareça depois de um novo "Tocar" bem-sucedido; cobrir com teste de regressão. |
| **#100** | `scroll-margin-top` cobre player e erro no pior caso; evidência da fala 1 recebe foco ao tocar (`bindMeetingPlayer`, `app.js:1439` em diante); `showError` reabre o erro. | Com zoom de 200%, manter a fala 1 visível e focada acima do erro depois que o erro reaparece, sem perder o anúncio do leitor de tela. |
| **Mensagens de erro** | `asr_cohere.py:60-64` e `worker.py:84-90` definem mensagens com "Cohere", "faster-whisper" e "-IncludeCohere"; exibidas em `views.js:429,438`. `worker.py:79-83` (diarização/processamento) já não citam motor. | Reescrever as mensagens de ASR indisponível/falhou em PT-BR claro sem nome técnico de motor, preservando códigos de erro e comportamento de falha/fallback. |
| **Nits #51 — 401 em `quiet`** | `ensurePaired({ quiet: true })` (`app.js:868-890`) chama `api.listMeetings({limit:1})`; em erro só chama `noteBackendResult(error)`, sem zerar `state.paired` em 401. | Em 401 no ramo `quiet`, zerar `state.paired` (sugestão do review do PR #74); manter `noteBackendResult` e o restante do fluxo de ticket. |
| **Nits #51 — comentário `start-local.ps1`** | `scripts/start-local.ps1:6` diz que o padrão é "sem token"; o backend lê `.env` (`config.py:147-152`) e, se `CRAS_ACCESS_TOKEN` já existir no `.env`, o loopback também exige pareamento. | Corrigir o texto do cabeçalho para dizer que o modo padrão em loopback usa o token do `.env` quando configurado; nenhuma mudança de comportamento do script. |

## Requisitos funcionais e não funcionais desta onda

### 1. Primeira tela e clareza para não-técnicos
- **RF-O4-01 (#29 — exemplo de ata):** oferecer na primeira tela uma ação de 1 clique para abrir um **exemplo de ata** com dados **fictícios**, **somente leitura**, claramente identificado como exemplo (rótulo visível "Exemplo" e aviso de que os dados são fictícios), sem gravar áudio, sem iniciar captação, sem chamar o backend e sem criar/alterar reunião no Histórico. O exemplo deve ser fechável e devolver o foco ao ponto de origem.
- **RF-O4-02 (mensagens de erro de transcrição):** as mensagens `error_message` emitidas para ASR indisponível e falha de transcrição devem ficar em PT-BR claro, sem nomes de motor ("Cohere", "faster-whisper", "Cohere Transcribe") nem nomes de parâmetros técnicos ("-IncludeCohere", "motor padrao"), dizendo o que aconteceu e o que o usuário pode tentar (ex.: tentar de novo ou usar o modo padrão já pronto). Códigos de erro (`ASR_MODEL_UNAVAILABLE`, `ASR_FAILED`) e o comportamento de isolar a falha e permitir reprocessar/fallback não mudam.

### 2. Participantes com um toque (#37)
- **RF-O4-03:** substituir os campos numéricos de participantes por uma seleção rápida com as opções **2**, **3**, **4+** e **Não sei** (ou nenhuma seleção equivalente), nos dois formulários: importar arquivo (`#import-speakers`) e aviso de gravação (`#consent-speakers`). Nenhuma opção exige digitar.
- **RF-O4-04:** o valor escolhido continua sendo enviado como `expected_speakers` no mesmo campo do contrato atual (`api.js:327`). O mapeamento de **4+** para o inteiro enviado (dentro de `1..20`) e a representação de **"não sei"** (`null`/omissão, como o campo vazio de hoje) são definidos pelo Arquiteto na spec; nenhum outro campo do payload ou do backend muda.

### 3. Identidade visual e título da aba (#36)
- **RF-O4-05 (fontes locais):** carregar/embarcar as três famílias (`Cinzel Decorative`, `Cormorant Garamond`, `Roboto Flex`) a partir de arquivos servidos pela própria origem, com `@font-face` e fallbacks preservados; zero requisição a CDN ou origem externa; os arquivos devem entrar no `APP_SHELL` do Service Worker com `CACHE_NAME` atualizado, para funcionar offline e após atualização da PWA.
- **RF-O4-06 (licença de redistribuição — requisito):** antes de versionar qualquer arquivo de fonte no repositório público, registrar no G2, para cada família, a **licença de redistribuição** (texto e origem oficial conferidos na fonte oficial do projeto da fonte, não em cópia de terceiros) e incluir o texto de licença/atribuição exigido no repositório. Se alguma família não permitir redistribuição, ela não é embarcada e o G2 decide o substituto antes da implementação.
- **RF-O4-07 (título da aba):** trocar `<title>cras.atas</title>` por um título que comece com **"Cras Atas"** (nome mantido enquanto a #35 estiver aberta) e comunique um benefício. **Não usar promessa de privacidade absoluta** (como "sem enviar para a nuvem"), porque o app tem modo opcional de provedor LLM externo (`CRAS_ALLOW_EXTERNAL_LLM=true` + `openai_compatible`, ver `Docs/PRIVACY.md` e `backend/cras_atas/config.py:175`), em que o texto da transcrição pode ser enviado ao serviço configurado pelo operador; a frase precisa ser verdadeira em **todos** os modos. Fica como premissa reversível a copy de benefício **"Cras Atas — transforme a gravação da reunião em ata"** (sem afirmação de privacidade).

### 4. Player sem erros contraditórios (#99 e #100)
- **RF-O4-08 (#99):** um erro de mídia atrasado da **mesma** reunião não pode exibir a mensagem de erro nem mudar o botão para "Tocar" quando já houve um novo "Tocar" bem-sucedido (fonte nova sem erro) depois da falha. Erros da fonte atual continuam mostrando a mensagem e "Tentar de novo"; os tratamentos de 401, falha de rede (banner offline) e troca de reunião/saída permanecem como estão.
- **RF-O4-09 (#100):** com zoom de 200%, áudio já falhando, erro aberto e a evidência da fala 1 focada, depois de acionar a fala e o erro reaparecer, a fala 1 deve permanecer visível acima do erro na viewport (não empurrada para o rodapé) e continuar focada; o anúncio da mensagem de erro para leitor de tela não pode ser perdido.

### 5. Dois Nits herdados da #51
- **RF-O4-10 (401 em `quiet`):** em `ensurePaired({ quiet: true })`, um erro `401` deve zerar `state.paired` (como o fluxo não-`quiet` já faz em `callApi`), mantendo `noteBackendResult` para os demais erros. Como efeito observável, com cookie inválido/expirado e ticket de QR inválido/expirado, o aviso do ticket não pode ser apagado como se o aparelho estivesse pareado.
- **RF-O4-11 (comentário `start-local.ps1`):** o cabeçalho `.DESCRIPTION` de `scripts/start-local.ps1` (linha 6) deve afirmar que o modo padrão em loopback usa o `CRAS_ACCESS_TOKEN` do `.env` quando ele já existe, e só roda sem token quando não há token configurado. Nenhuma linha de execução do script muda.

### Requisitos não funcionais
- **RNF-O4-01 — Design System Cras e acessibilidade:** manter *"O Amanhecer do Corvo"* (Preto Corvo + Branco Gelo, carmim só para gravação ativa e falhas reais, sem cores quentes/gradientes), zero `innerHTML`/`eval`, contraste WCAG 2.2 AA (`>= 4.5:1` em texto), foco visível nos dois fundos, alvos `>= 44 px`, ordem de foco igual à visual, `prefers-reduced-motion` respeitado e nenhum dado real, segredo ou IP privado no repositório público.
- **RNF-O4-02 — Compatibilidade local e testes:** sem novas dependências nativas incompatíveis com Windows 11 Smart App Control; `scripts/verify-hygiene.ps1` com `exit 0` (o script já ignora extensões binárias de fonte na auditoria de texto); `scripts/verify-frontend-static.ps1 -Stage all` sem regressão; cobertura unitária/estática/full-stack proporcional a cada item; nenhum dado real (exemplo de ata e testes só com dados fictícios).

## Critérios de sucesso (mensuráveis)

### Issue #29 (parte restante) — Exemplo de ata em 1 clique
- **CA-29.1 (1 clique, sem gravar):** na primeira tela, em `390x844` e desktop, um único clique/ativação por teclado abre o exemplo de ata; nenhum microfone é solicitado, nenhuma gravação é criada e nenhuma chamada ao backend é feita para abrir o exemplo.
- **CA-29.2 (fictício e claramente rotulado):** o exemplo exibe rótulo visível de exemplo e aviso de que os dados são fictícios; nenhum nome, e-mail, telefone ou conteúdo de reunião real aparece.
- **CA-29.3 (somente leitura, sem efeitos colaterais):** não há edição, envio, reprocessamento nem exclusão no exemplo; abrir/fechar o exemplo não cria item no Histórico nem altera reuniões existentes; ao fechar, o foco volta ao controle de origem.
- **CA-29.4 (acessível e coerente):** o exemplo é navegável por teclado e leitor de tela, funciona offline (arquivo estático no shell/PWA), não exibe jargão de motor ("ASR", "faster-whisper", "Cohere", "Nano", "450M") e renderiza sem rolagem horizontal em `360x800`–`430x932`.

### Issue #37 — Participantes como seleção rápida (`2`, `3`, `4+`)
- **CA-37.1 (um toque, sem digitar):** em importar e em gravar, o usuário escolhe participantes com um toque/clique ou tecla entre `2`, `3`, `4+` e `"não sei"`; nenhum campo numérico exige digitação. Caso o G2 decida manter uma opção para 1 participante ou para um número exato acima de 4, essa opção também fica disponível e é coberta por este critério.
- **CA-37.2 (mapeamento chega ao backend):** a escolha `2` envia `expected_speakers=2`; `3` envia `3`; `4+` envia o valor definido pelo Arquiteto na spec (documentado e dentro de `1..20`); `"não sei"`/nenhuma seleção envia `null`/omite, como o campo vazio atual — verificado no fluxo de importar e no fluxo de gravar.
- **CA-37.3 (acessível e visível):** o controle é operável por teclado e leitor de tela (nome do grupo, opção selecionada anunciada), o estado selecionado é visível sem depender só de cor, cada alvo tem `>= 44 px` e o padrão inicial não surpreende (nenhuma seleção ou `"não sei"`, a definir no G2 sem pré-selecionar um número que o usuário não informou).

### Issue #36 — Fontes locais e título da aba com benefício
- **CA-36.1 (zero requisição externa):** em desktop e mobile, nenhuma requisição de fonte sai para origem externa; as três famílias são servidas pela própria origem e aparecem em `@font-face`, com fallbacks preservados.
- **CA-36.2 (tipografia renderiza):** logo, títulos e corpo usam Cinzel Decorative, Cormorant Garamond e Roboto Flex em desktop e mobile; com a rede desligada após a instalação/cache, a PWA continua renderizando as fontes do `APP_SHELL`.
- **CA-36.3 (licença registrada):** para cada família embarcada há registro no G2 da licença de redistribuição com fonte oficial conferida e o texto de licença/atribuição aplicável no repositório; nenhuma fonte sem licença de redistribuição é versionada.
- **CA-36.4 (título verdadeiro em todos os modos):** o `<title>` contém "Cras Atas" e comunica um benefício sem promessa de privacidade inválida em modo externo (sem "sem enviar para a nuvem" ou equivalente absoluto); teste estático verifica o título e a ausência de referência externa de fontes.

### Issue #99 — Erro de mídia atrasado da mesma reunião
- **CA-99.1 (corrida coberta):** com falha de mídia, `/status` atrasado e novo "Tocar" bem-sucedido na mesma reunião, o erro atrasado não aparece sobre o áudio em reprodução e o botão continua coerente com o estado real (Tocar/Pausar).
- **CA-99.2 (erro real preservado):** sem toque posterior bem-sucedido, um erro da fonte atual continua exibindo a mensagem e "Tentar de novo"; 401, falha de rede/banner offline e troca de reunião/saída seguem o comportamento atual.
- **CA-99.3 (regressão automatizada):** existe teste que reproduz a corrida (erro atrasado + toque novo na mesma reunião) e falha sem a correção.

### Issue #100 — Zoom de 200% com erro de áudio aberto
- **CA-100.1 (fala visível acima do erro):** com zoom de 200%, áudio já falhando, erro aberto e foco na evidência da fala 1, após acionar e o erro reaparecer, a fala 1 permanece visível acima do erro na viewport (mensurável no navegador; referência atual: fala em 396 de 400) e continua focada.
- **CA-100.2 (anúncio preservado):** o anúncio para leitor de tela da mensagem de erro não é perdido com o novo foco.
- **CA-100.3 (regressão):** o comportamento é verificado com zoom de 200% e no fluxo normal sem zoom; o `scroll-margin-top` e o player fixo entregues em `917bedc` não são redesenhados.

### Mensagens de erro de transcrição sem nome técnico de motor (item pequeno)
- **CA-ERR.1 (sem jargão):** nenhum `error_message` exibido ao usuário para modelo de transcrição indisponível ou falha de transcrição contém "Cohere", "faster-whisper", "Cohere Transcribe", "-IncludeCohere", "motor padrao" ou "ASR"; vale para `asr_cohere.py:60-64` e `worker.py:84-90` e para o que aparece em `views.js:429,438`.
- **CA-ERR.2 (ação clara):** cada mensagem diz em PT-BR claro o que aconteceu e o que o usuário pode tentar (ex.: tentar reprocessar ou usar o modo padrão já pronto); o texto não manda o usuário colar parâmetro técnico no terminal.
- **CA-ERR.3 (contrato e comportamento preservados):** os códigos de erro (`ASR_MODEL_UNAVAILABLE`, `ASR_FAILED`), os campos do payload e o comportamento de falha isolada com áudio preservado e possibilidade de reprocessar/fallback não mudam; testes que dependem das mensagens antigas são atualizados para o novo texto/regra de jargão.

### Nits herdados da #51
- **CA-N51.1 (401 em `quiet` zera `state.paired`):** com `state.paired === true`, sessão inválida/expirada e ticket de QR inválido/expirado, `ensurePaired({ quiet: true })` recebe 401 e deixa `state.paired === false`; o aviso do ticket (`source=pair-ticket`) não é apagado e a UI não anuncia pareamento válido. Erros de rede continuam apenas alimentando `noteBackendResult`; ticket válido e `ensurePaired()` normal seguem funcionando; há teste de regressão.
- **CA-N51.2 (comentário de `start-local.ps1`):** o cabeçalho de `scripts/start-local.ps1` deixa de afirmar que o modo padrão é sempre "sem token" e explica que, em loopback, o backend usa o `CRAS_ACCESS_TOKEN` do `.env` quando ele existe; o parser PowerShell/AST continua passando e nenhuma linha de execução do script é alterada.

## Premissas reversíveis (propostas do Produto, não decisões do André)
> Estas escolhas são recomendações de escopo para dar um alvo testável ao G1; ficam sujeitas ao G2 e podem ser revertidas ou refinadas pelo Arquiteto/o Orquestrador sem mudar o problema ou os critérios de sucesso.

1. **#29 — formato do exemplo:** exemplo de ata **estático, fictício, somente leitura e claramente rotulado como exemplo**, aberto em 1 clique na primeira tela, sem gravação, sem backend e sem item no Histórico. Onde ele vive na interface (diálogo, seção expansível ou tela própria) e a extensão do conteúdo (resumo, decisões, ações, participantes) são decisão de desenho no G2; o conteúdo fictício é redigido/validado com dados 100% fictícios.
2. **#37 — mapeamento de `4+` e `"não sei"`:** `2 → 2`, `3 → 3`, `"não sei"`/nenhuma seleção → `null`/omitido; o valor de `4+` (um inteiro em `1..20`, por exemplo `4`) fica a cargo do Arquiteto na spec, considerando o efeito na diarização e os dois riscos registrados na pergunta 2 ao G2 (forçar 4 vozes em reuniões com 5+ pessoas; perda da opção de informar 1 participante ou número exato acima de 4); o mesmo componente de seleção é usado em importar e gravar.
3. **#36 — título da aba:** manter **"Cras Atas"** (a #35 segue aberta com o Hodius) e usar copy de benefício sem afirmação de privacidade absoluta, como **"Cras Atas — transforme a gravação da reunião em ata"**; a frase final pode ser ajustada na spec/G4, desde que continue verdadeira em todos os modos (inclusive com provedor LLM externo opcional habilitado).
4. **#36 — fontes:** embarcar as três famílias já declaradas em `tokens.css` (Cinzel Decorative, Cormorant Garamond e Roboto Flex), condicionado à confirmação da licença de redistribuição e à origem oficial na spec; se alguma não puder ser redistribuída, o G2 decide o substituto antes de codar.
5. **#99 e #100 — mesma fatia:** tratar os dois Nits do player na mesma fatia (mesma área de `handlePlayerMediaError`/`showError`), com a estratégia técnica (contador de fonte no player ou checagem de estado; refoco após `showError`) definida pelo Arquiteto no G2.
6. **Mensagens de erro:** texto de benefício/ação em linguagem de usuário (sem citar script/parâmetro); a redação exata fica para o G2, mantendo códigos e comportamento.
7. **401 em `quiet`:** adotar a sugestão do review do PR #74 (`if (error.status === 401) state.paired = false;` no ramo `quiet`), validando no G2 que o aviso do ticket e o fluxo de pareamento normal não regridem.
8. **`start-local.ps1`:** corrigir só o comentário do cabeçalho (linha 6) para refletir que o loopback usa o token do `.env` quando existente; sem alterar código do script.

## Fora de escopo
- **Próximos itens do backlog, fora desta onda:**
  - **#27** (instalador 1-clique / primeiro uso para não-técnicos) → **Onda 5 dedicada**, por decisão do Orquestrador; depende de decisão de produto sobre piloto assistido vs self-service;
  - **#48** (avaliar NVIDIA Nemotron 3 ONNX e TitaNet-Large) → **spike separado em paralelo, ainda NÃO iniciado**, depende de áudio real em PT-BR consentido e do tempo do Arquiteto;
  - **#35** (decidir nome do produto com o Hodius antes de divulgar) → **decisão do André com o Hodius**, fora de onda de engenharia; se houver troca de nome, gera item futuro de renomeação.
- **Fora da #29 nesta onda:** demo interativa em 1 clique que simula gravação/reunião real, geração de ata de exemplo pelo backend, gravação de áudio de exemplo ou qualquer fluxo que crie reunião no Histórico; o critério original de "tempo estimado antes de enviar" não faz parte deste recorte (a Onda 3 entregou a estimativa durante o processamento).
- **Sem mudança de contrato ou de núcleo:** nenhuma alteração em rotas/schemas/payload além do mapeamento já existente de `expected_speakers`; sem mudança em transcrição, diarização, geração de ata, player fixo (`917bedc`) ou `scroll-margin-top`; sem notificação com app fechado; sem push.
- **Sem novas integrações ou serviços:** nenhuma chamada de rede a terceiros para fontes, telemetria ou analytics; nenhum dado real de reunião no repositório público ou nos testes.
- **Sem alteração dos documentos de estado da Onda 3 além do registro da Onda 4:** `Docs/STATE.md`, `intent/BACKLOG.md` e `CHANGELOG.md` entram por merge commit de `release/confianca-e-ergonomia-ui` @ `bddcead5` (pacote final da Onda 3); este PR acrescenta apenas a linha/entrada da Onda 4 em `Docs/STATE.md` e ajusta `intent/BACKLOG.md` para refletir o G1 e o spike #48 ainda NÃO iniciado, sem mudar a escolha A/B/C nem os textos de G5 da Onda 3.

## Dependências e perguntas abertas (para o Arquiteto no G2 — sem solução escolhida)
1. **#29 — desenho do exemplo:** qual contêiner (diálogo, seção, tela estática), de onde o exemplo é servido no shell/PWA e qual o conteúdo mínimo que demonstra o ganho sem confundir com uma reunião real?
2. **#37 — valor de `4+`:** qual inteiro em `1..20` enviar para `4+` sem piorar a diarização, e confirmar `"não sei" → null`/omitido e o estado inicial do controle. **Dois riscos a ponderar na decisão:** (a) enviar `4` para `"4+"` pode forçar 4 vozes em reuniões com 5 ou mais pessoas, criando um teto menor do que a reunião real; (b) trocar o campo numérico por `2`/`3`/`4+` tira a opção de informar **1 participante** ou um **número exato acima de 4** (ex.: 6 pessoas). O Arquiteto deve definir no G2 se algum desses casos pede opção extra, campo avançado ou outro mapeamento; o critério de sucesso (`CA-37.1`/`CA-37.2`) deve refletir essa decisão.
3. **#36 — licença e assets:** qual a fonte oficial de cada família, o texto de licença/atribuição exigido, quais formatos/subconjuntos (`woff2`, subsets Latin/PT-BR) embarcar, o impacto no tamanho do `APP_SHELL` e a nova `CACHE_NAME`; confirmar a copy final do título.
4. **#99/#100 — estratégia de correção:** contador de fonte no player vs checagem de estado em `showError`; onde e como refocar a fala após `showError` sem perder o anúncio `aria-live`; confirmar a fatia conjunta e o teste de corrida.
5. **Mensagens de erro:** redação das novas mensagens de `ASR_MODEL_UNAVAILABLE` e `ASR_FAILED` (sem jargão, com ação), se `asr_cohere` e `worker` passam a compartilhar o mesmo texto e quais testes serão atualizados.
6. **401 em `quiet`:** confirmar a correção sugerida no review do PR #74 e se há impacto no teste/UX de `pairWithTicket`; confirmar que `noteBackendResult` continua sendo chamado para erro de rede.
7. **`start-local.ps1`:** confirmar que a correção é apenas documental no cabeçalho e que o verificador de PowerShell/AST cobre o arquivo.

## Riscos
- **Licença das fontes (#36):** redistribuir fontes no repositório público exige licença compatível e atribuição; se uma família não permitir, o escopo precisa de substituto decidido no G2 antes de codar. Peso dos arquivos e cache PWA também precisam ser medidos.
- **Copy do título (#36):** afirmar privacidade absoluta seria falso quando o provedor LLM externo opcional está habilitado; o título deve vender benefício, não promessa que o produto não cumpre em todos os modos.
- **Exemplo confundir com reunião real (#29):** se não for claramente rotulado e somente leitura, o usuário pode achar que é uma reunião do Histórico; mitigado por rótulo visível, aviso de dados fictícios, ausência de backend e retorno de foco.
- **Mapeamento de `4+` na diarização (#37):** um valor inadequado pode piorar a separação de falantes; o Arquiteto deve escolher o valor no G2 e validar com o contrato atual.
- **Corrida e acessibilidade no player (#99/#100):** a corrida só aparece com `/status` lento; o teste precisa simular atraso de forma determinística; o refoco em zoom 200% não pode suprimir o anúncio do erro para leitor de tela.
- **Testes acoplados às mensagens antigas:** há testes que comparam `error_message` com as constantes antigas (`tests/unit/test_meetings_api.py`, `tests/integration/test_fullstack_e2e.py`); a mudança de texto exige atualização coerente sem mascarar regressão de comportamento.
- **Coordenação com a Onda 3:** o pacote final da Onda 3 (`release/confianca-e-ergonomia-ui` @ `bddcead5`, PR #103: `CHANGELOG.md`, `Docs/STATE.md`, `intent/BACKLOG.md`) foi trazido para `intent/demo-e-acabamento-ui` por merge commit, sem conflito e sem alterar a escolha de promoção A/B/C nem os textos de G5. Sobre essa base, este PR registra a Onda 4 em `Docs/STATE.md` e `intent/BACKLOG.md`, mantendo `intent/demo-e-acabamento-ui/intent.md` como seu artefato próprio; não há mais G1 em espera do Release da Onda 3 — com o pacote sincronizado, o PR está pronto para o merge do G1 pelo Maestro e o próximo passo é o Arquiteto no G2.
