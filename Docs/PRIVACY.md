# Privacidade e proteção de dados

**Produto:** Cras Atas

**Escopo desta declaração:** versão local do MVP descrita neste repositório. O aplicativo ainda não é uma publicação da Google Play Store.

**Última revisão:** 23 de dezembro de 2026

## Em resumo

Cras Atas foi projetado para processar reuniões no computador do usuário. No modo padrão, o aplicativo não envia áudio, transcrições ou atas para servidores da Cras, não tem telemetria própria e não integra serviços de terceiros para análise, publicidade ou rastreamento. A biblioteca ONNX Runtime, da Microsoft, tem telemetria própria, que o aplicativo desativa só em parte: veja [o que é garantido e o que não é](#telemetria-do-onnx-runtime). O usuário controla a máquina, a rede, os dados locais e qualquer configuração opcional de provedor externo.

Há dois envios opcionais e separados, os dois desligados por padrão: a [ata com IA](#ata-com-ia-opcional-claude-ou-chatgpt), escrita pelo Claude ou pelo ChatGPT com a conta do próprio dono do PC, e o [provedor de LLM externo](#provedor-de-llm-opcional), configurado no `.env`. Com um deles ligado, o texto da reunião sai do computador. O áudio nunca sai do PC.

Esta documentação descreve o comportamento pretendido e implementado no repositório. A pessoa que opera uma instalação deve verificar sua configuração antes de inserir dados reais; alterações locais, integrações futuras ou a escolha de um provedor externo podem mudar o fluxo de dados.

## Quais dados são tratados

Quando o usuário grava ou importa uma reunião, o aplicativo pode tratar:

- áudio de voz e conteúdo falado pelos participantes;
- transcrição, identificação técnica de falantes e rótulos editáveis;
- título, data, duração, estado de processamento, ata e alterações feitas pelo usuário;
- tempo de processamento de cada reunião, gravado quando o processamento conclui ou falha (só o das concluídas entra na estimativa de tempo restante), e a marca de resultado ainda não visto;
- horário de confirmação do aviso de gravação;
- token local de pareamento, quando o acesso fora do computador está habilitado.

Áudio e conteúdo de reuniões podem conter dados pessoais, informações confidenciais ou, conforme o contexto e a finalidade, dados pessoais sensíveis. Quem organiza a reunião deve avaliar a base legal aplicável, informar os participantes e cumprir as obrigações de transparência e retenção pertinentes.

## Onde os dados ficam e para onde vão

### Configuração padrão: processamento local

O backend roda no computador do usuário. Banco SQLite, gravações, logs e outros arquivos da aplicação ficam na pasta de dados local `.\data\`, excluída do Git. Modelos de reconhecimento de fala podem ser baixados de fontes públicas para o cache local `%LOCALAPPDATA%\cras-atas\models`; esses downloads não incluem o áudio da reunião.

### Modelo Cohere Transcribe 2 Nano opcional

O Cohere Transcribe 2 Nano é uma opção local de reconhecimento de fala, não uma chamada à API Cohere. O bundle ONNX Apache 2.0 (aproximadamente 340 MB para baixar e cerca de 546 MB restaurado) é obtido sob demanda do repositório comunitário `whisperian/cohere-transcribe-2.0-nano-onnx`, fixado no commit imutável `0f160e8363f4febc59b4d8524a12239995f25b5f`. O provisionador valida SHA-256 dos ativos baixados e dos arquivos restaurados e grava o modelo no cache compartilhado fora do repositório. A licença e os avisos de atribuição acompanham os arquivos locais do modelo.

O download inicial requer conexão HTTPS para obter pesos e arquivos públicos do modelo; essa requisição não inclui áudio, transcrição, ata, token privado ou `HF_TOKEN`. Como em qualquer acesso HTTPS, o serviço de hospedagem pode observar metadados comuns da conexão, como o endereço de rede de origem. Depois que o cache estiver completo, o motor executa em CPU e não precisa fazer requisições de rede.

Usar somente `faster-whisper` não baixa o bundle Cohere. O operador pode deixar o download automático desabilitado e preparar os pesos manualmente. A inferência dos dois motores é local; nenhum áudio ou texto de reunião é enviado à Cohere ou ao Hugging Face pelo fluxo ASR.

O servidor escuta em `127.0.0.1` por padrão. Para acesso pelo celular, o caminho recomendado é Tailscale Serve: HTTPS e acesso limitado aos aparelhos conectados à tailnet, com pareamento. A alternativa `-ExposeLan` usa HTTP na rede local, sem criptografia de transporte, e não deve ser usada para enviar conteúdo confidencial em redes não confiáveis. Em HTTP, o navegador móvel não libera o microfone; a alternativa é gravar no celular e importar o arquivo.

### Telemetria do ONNX Runtime

O ONNX Runtime é a biblioteca da Microsoft que executa parte dos modelos de fala: o filtro de silêncio do motor padrão (`faster-whisper`), o motor Cohere e a separação de vozes. As versões oficiais vêm com a telemetria [ligada por padrão](https://github.com/microsoft/onnxruntime/blob/v1.32.0/docs/Privacy.md).

Apesar de o documento dizer que as releases oficiais para Windows usam o SDK 1DS, o pacote Python instalado não traz o coletor 1DS.

**O que o aplicativo faz**, nos dois motores de fala:

- define `ORT_DISABLE_TELEMETRY=1` antes de carregar a biblioteca;
- chama `disable_telemetry_events()` antes da primeira sessão, o que suprime os eventos não essenciais do pacote `onnxruntime` (1.32.0).

**O que o aplicativo não garante:**

- **Windows:** o pacote instalado usa o registro de eventos do próprio Windows (ETW). Nele a variável não tem efeito; só a chamada age. Se o Windows envia esses eventos à Microsoft depende das opções de diagnóstico do Windows.
- **Carga da biblioteca:** um evento de inicialização pode ser registrado antes que a chamada seja possível.
- **Coleta ativa no Windows:** uma ferramenta de rastreamento ETW ligada no PC pode religar os eventos.
- **Separação de vozes:** o `sherpa-onnx` (2.0.4) traz uma cópia própria do ONNX Runtime (1.28.2). A chamada não a alcança e a variável não aparece nela; a telemetria dessa cópia fica como veio de fábrica.

Essas conclusões vêm da documentação, do código-fonte e de busca por texto nos binários. Não há captura de rede que prove ausência de envio.

### Pareamento, CORS e dados guardados no navegador

- **Token e pareamento:** sempre que `CRAS_ACCESS_TOKEN` está configurado, o middleware protege as rotas privadas sob `/api/`; `/api/v1/health`, `/api/v1/auth/pair` e `/api/v1/auth/logout` são públicas. `/api/v1/auth/pair-ticket` não é pública, mas aceita uma chamada direta em loopback do próprio PC sem sessão; a rota também valida esse acesso. O conteúdo estático do app não é protegido pelo token. O ticket incluído no QR é efêmero, assinado com HMAC-SHA256, expira em cinco minutos e só pode ser usado uma vez. O QR é gerado localmente; o ticket vai no fragmento da URL e é removido da barra de endereço pelo app. O ticket não é o código permanente. Proteja o código exibido no terminal como uma senha.
- **Cookie de sessão:** `cras_session` guarda um HMAC derivado do token, não o token bruto. É `HttpOnly` e tem validade de 180 dias. Por padrão usa `SameSite=Strict`; em conexão entre origens autorizada por HTTPS, usa `SameSite=None; Secure`.
- **Origens diferentes (CORS):** `CRAS_CORS_ORIGINS` vem vazio, o que mantém CORS desligado. Se necessário, o operador pode autorizar origens HTTP ou HTTPS exatas, sem curinga. Isso permite que o navegador faça chamadas entre origens autorizadas, mas não autentica usuários nem cifra HTTP. Prefira a mesma origem HTTPS do Tailscale. No Safari do iPhone, cookies podem ser bloqueados em uma configuração cross-origin; o app pode voltar a pedir o código. Essa configuração não foi validada em aparelho físico.
- **Endereço da API:** quando configurado pelo usuário, `localStorage["cras_api_base"]` guarda somente a URL-base escolhida para a API. Não guarda o código de pareamento, o ticket, áudio, transcrição, ata ou dados de participantes. A opção **Voltar ao padrão** remove a URL customizada.
- **Reduzir transparência:** quando a opção de Ajustes está ligada, `localStorage["cras_reduce_transparency"]` guarda somente o valor `1`, neste aparelho. Não vai ao servidor, à exportação nem ao log e não contém dado de reunião ou de pessoa. Desligar a opção remove a chave.

No modo local padrão, a equipe mantenedora não recebe os dados tratados. Com a ata com IA ligada também não: o texto vai do PC para o provedor escolhido, pela conta de quem ligou. O aplicativo não foi projetado para enviar dados a serviços de publicidade, analytics ou telemetria própria. A biblioteca ONNX Runtime tem telemetria da Microsoft, [desativada só em parte](#telemetria-do-onnx-runtime). O Service Worker deve guardar somente arquivos estáticos do app, não respostas de API, gravações ou atas.

### Ata com IA (opcional): Claude ou ChatGPT

O envio é **opcional** e vem desligado. Ligar funciona na aba "Ajustes", no PC ou no celular pareado nas condições abaixo, depois de ler o aviso e conferir a opção de treino da conta. O app usa o programa oficial do provedor, já conectado à conta da pessoa. No ChatGPT, o app inicia o login por código; o link e o código ficam só na memória e nas respostas para quem pode controlar o aparelho, e o app não vê nem guarda token, que fica com o programa oficial. No Claude, o login pelo app vem desligado por padrão (`CRAS_AI_CLAUDE_LOGIN=false`); se o dono do PC ativá-lo, o app abre o login oficial do CLI e repassa o código de uso único, sem guardar; não vê nem guarda token (o login real do Claude pelo app ainda não foi testado). Em 23 de dezembro de 2026, Claude e ChatGPT ainda não foram avaliados e não podem ser ligados. O [guia de uso](ATA-COM-IA.md) traz o passo a passo.

**O que é enviado**, para a empresa do provedor ligado:

- O texto da transcrição, o título e os nomes ou rótulos dos participantes saem deste PC e vão para a Anthropic.
- O texto da transcrição, o título e os nomes ou rótulos dos participantes saem deste PC e vão para a OpenAI.

O áudio nunca sai do PC. O app também não manda caminhos de arquivos, identificadores internos, histórico nem outras reuniões.

**O programa do provedor, que o app executa, anexa dados por conta própria:** o pedido leva um caminho do PC que inclui o nome do usuário do Windows (Claude e ChatGPT) e, no ChatGPT, o seu arquivo global de instruções do Codex (`AGENTS.md`), se existir.

**Risco a mais no ChatGPT.** Na versão `0.180.0`, o programa da OpenAI ainda entrega ferramentas ao modelo, mesmo com o que o app desliga. O app encerra a chamada no primeiro uso e não grava ata, mas isso não é uma trava: o corte pode chegar tarde. Uma fala da reunião pode tentar induzir o modelo a usá-las; se o corte atrasar, ele pode descobrir, por tentativa, partes de arquivos que o seu usuário do Windows consegue ler, e isso vai para a OpenAI. O dono do projeto decidiu manter o ChatGPT assim mesmo, só nesta versão de teste ([ADR-0024](adr/0024-chatgpt-mantido-com-ferramentas-e-aborto.md)). Se esse risco não serve para você, não ligue o ChatGPT.

Os campos de data, os horários e os tempos das falas não são enviados à parte. Se a reunião ficar sem título, o app usa `Reunião de <data e hora>` como título, e o título é enviado. Em arquivo importado, a data e a hora do título são as do envio, não as da reunião. Quem não quiser enviar a data escreve um título próprio antes de gravar ou importar.

Com a IA ligada, o texto de um áudio importado também é enviado, e a linha de envio aparece também no formulário de importar, antes de enviar o arquivo.

**Condições:**

- Uso pessoal, só neste PC e com a sua própria conta. O provedor pode limitar ou recusar este uso.
- Celulares pareados também usam a sua conta. Pareie só aparelhos seus.
- A sua conta é pessoal. Se a opção de treino estiver ligada, o texto da reunião pode treinar modelos. Confira antes de ligar.
- A guarda e o uso do texto enviado seguem a política do provedor e as opções da conta, não as deste app.
- Quem participa da reunião não escolheu o provedor: quem organiza deve avisar antes.

| Provedor | Política de privacidade | Onde conferir a opção de treino |
| --- | --- | --- |
| Claude | [Política de privacidade da Anthropic](https://www.anthropic.com/legal/privacy) | [Configurações do Claude](https://claude.ai/settings/data-privacy-controls) |
| ChatGPT | [Política de privacidade da OpenAI](https://openai.com/policies/privacy-policy/) | [Ajuda da OpenAI](https://help.openai.com/en/articles/5722486-how-your-data-is-used-to-improve-model-performance), no caminho "Settings > Data controls > Improve the model for everyone" |

**Modelo da ata:** a escolha de modelo na aba "Ajustes" não envia nada novo para fora do PC: o programa oficial recebe o mesmo texto, agora com o nome do modelo pedido. O nome do modelo fica guardado no banco local do PC, na escolha e em cada ata gerada, e não entra no log. Além do próprio PC, o celular pareado com permissão de controle pode trocar o modelo.

**Como desligar:** toque em "Desligar" na aba "Ajustes", no PC ou em um celular pareado. Uma geração em andamento é encerrada e o app deixa de escrever atas novas: sem IA ligada, fica só a transcrição. Desligar não recolhe o que já foi enviado. Para apagar o login do PC, rode no terminal `claude auth logout` ou `codex logout`.

**Controle pelo celular pareado:** vem ligado (o mesmo que `CRAS_AI_REMOTE_CONTROL=true`). O celular pareado verifica, liga e testa pelo endereço HTTPS do PC e na mesma origem. Com um provedor liberado, quem estiver com um aparelho pareado pode ligar a IA e aceitar o aviso sem nenhum passo no PC; para impedir, use `CRAS_AI_REMOTE_CONTROL=false` no `.env` do PC e reinicie o app. Pedidos com o cabeçalho `Tailscale-Funnel-Request` (Tailscale Funnel) são recusados. Outros túneis ou proxies montados pelo dono do PC não são detectados pelo app. O aceite pode ser dado no celular pareado, depois de ler o mesmo aviso e marcar a conferência da opção de treino. O banco local do PC guarda a data do aceite em `consent_at` e a origem (`pc`/`paired`); quando o aceite foi dado pelo celular, a aba "Ajustes" mostra `Ligada pelo celular em dd/mm às hh:mm` em qualquer aparelho. Desligar continua valendo pelo celular mesmo com o controle desativado. O guia de uso e os motivos exibidos estão em [Ata com IA](ATA-COM-IA.md#controle-pelo-celular-pareado).

**Teste experimental:** o dono do PC pode liberar um provedor só para teste, com `CRAS_AI_EXPERIMENTAL=true` no `.env` e o app reiniciado. A opção vem desligada e não liga nenhum provedor sozinha.

- A tela mostra "Em teste — qualidade não avaliada" e o aviso ao ligar ganha um item sobre isso. O aceite é próprio do teste: não vale para o uso oficial, nem o contrário.
- O que sai do PC é o mesmo descrito acima, para a mesma empresa. Use só reuniões fictícias.
- Só funcionam as versões exatas Claude Code `2.1.332` e Codex CLI `0.180.0`. Outra versão fica bloqueada.
- Para desligar, toque em "Desligar" ou volte para `CRAS_AI_EXPERIMENTAL=false` e reinicie o app. As próximas reuniões ficam só com a transcrição, sem ata; as atas feitas em teste continuam no PC, com o rótulo.
- `ready` continua exigindo a avaliação completa (D9). O teste não aprova nenhum provedor.

### Provedor de LLM opcional

Sem IA conectada, o app gera apenas a transcrição, sem ata (e uma falha da IA não gera ata de reserva; atas antigas ficam salvas). Se o operador configurar um serviço LLM externo, deve habilitar explicitamente `CRAS_ALLOW_EXTERNAL_LLM=true` e configurar o provedor. Nesse modo, texto da transcrição e contexto necessário à geração da ata podem ser enviados ao serviço escolhido. A política de privacidade, retenção, localização e segurança desse provedor é separada e deve ser avaliada pelo operador antes de habilitar a integração. Não habilite o modo externo para dados confidenciais sem autorização e avaliação adequadas. Este modo é separado da ata com IA: com `CRAS_MINUTES_PROVIDER=openai_compatible` no `.env`, é ele que vale, e a aba "Ajustes" não liga o Claude nem o ChatGPT.

`CRAS_LLM_API_KEY` e `CRAS_ACCESS_TOKEN` são segredos de configuração local. Não os inclua em código, issues, commits, capturas de tela ou mensagens.

### Ouvir o áudio de uma reunião (`RF-09`)

O áudio é lido direto do computador que hospeda a instalação, pela rota `GET /api/v1/meetings/{id}/audio`, e só com sessão válida (cookie de pareamento `cras_session` ou `X-Cras-Token`). A URL não leva token, código nem caminho do arquivo; pedido sem sessão recebe `401` sem nenhum byte do áudio.

- **Sem cópia nem cache:** a resposta usa `Cache-Control: no-store` e o Service Worker não intercepta `/api/`, então o áudio não fica guardado no navegador nem no celular. O servidor não cria cópia, conversão ou arquivo temporário para tocar.
- **Sem download nomeado:** a resposta é `Content-Disposition: inline`, sem nome de arquivo, com `X-Content-Type-Options: nosniff` e `Cross-Origin-Resource-Policy: same-origin` (outro site não incorpora o áudio).
- **Em blocos:** o áudio é entregue em blocos (`Range`), só quando pedido; o arquivo é aberto e fechado a cada bloco.
- **Fora dos logs:** os logs registram só que o áudio foi aberto (`meeting_audio_opened`, com id da reunião e código HTTP) ou não estava disponível; nunca o caminho, o intervalo pedido, o conteúdo ou o token.
- **Exclusão durante uma leitura:** excluir a reunião (`RF-10`) apaga a pasta do áudio mesmo com uma leitura em andamento; a leitura é interrompida e os pedidos seguintes recebem `404`.

### Estimativa de tempo e reunião "não vista" (`RF-06`, `RF-07`)

A estimativa de tempo restante é calculada só com o histórico local do próprio computador: a duração das reuniões já processadas e o tempo que cada uma levou, sem conteúdo da reunião. Nada disso sai do computador.

Quando uma reunião termina ou falha, ela fica marcada como "não vista" no banco local do computador, não no celular. A rota `POST /api/v1/meetings/{id}/seen` (só com sessão válida) desliga a marca.

### Na tela: player, estimativa, destaque e aviso (`RF-06`, `RF-07`, `RF-10`)

- **Botão para tocar o áudio na ata:** nada é baixado antes de a pessoa tocar (o player só define a fonte no primeiro toque). A URL do áudio não leva token: a sessão vai no cookie. O app para a leitura e solta o áudio antes de excluir ou reprocessar a reunião, ao sair da tela dela, ao trocar o endereço da API e ao desconectar. Na impressão e no PDF da ata, o player não aparece; os tempos das falas e das evidências viram texto.
- **Estimativa de tempo restante na tela:** aparece junto da barra de progresso, calculada como descrito acima, sem conteúdo da reunião.
- **Destaque de reunião "não vista" no Histórico:** o Histórico mostra um selo com texto ("Ata pronta · nova" ou "Falhou · nova") até a reunião ser aberta; ao abrir, com a tela visível, o app chama a rota `seen`.
- **Aviso do navegador ao terminar:**
  - **Só se a pessoa pedir:** o aviso existe apenas depois de um clique em "Avisar quando terminar" e da permissão concedida pelo navegador; a permissão não é pedida ao abrir o app.
  - **Sem título:** o aviso mostra só a data e a hora da reunião (por exemplo, "Ata pronta: reunião de 22/12 às 10:00"), nunca o título, para não expor o assunto na tela de bloqueio.
  - **Local:** o aviso é gerado pelo próprio app aberto no aparelho; não há push de servidor nem serviço externo de notificação.
  - **Só para reunião já conhecida nesta sessão da página:** o app só avisa sobre uma reunião que viu em processamento desde que a página foi aberta (ao enviar, abrir a reunião ou listar o Histórico). Enquanto houver uma assim, fora da tela dela, o app consulta a lista de reuniões a cada 10 segundos. Os ids ficam só na memória da página, não são gravados no aparelho e se perdem ao recarregar a página ou desconectar; uma reunião iniciada em outro aparelho e nunca vista nesta página não gera aviso.
  - **App fechado:** não há aviso; o destaque no Histórico aparece ao reabrir.
  - **Computador:** funciona com a aba aberta, mesmo em segundo plano (o navegador pode espaçar as consultas).
  - **iPhone e iPad:** só com o Cras Atas instalado na Tela de Início (iOS/iPadOS 16.4 ou mais novo) e enquanto o app está aberto ou recém-suspenso; no Safari comum, não há aviso.
  - **HTTP na rede local:** sem conexão segura (HTTPS), não há aviso; o destaque no Histórico continua funcionando.

## Consentimento, retenção e exclusão

- **Gravação e transcrição (`RF-01`):** antes de iniciar uma gravação, o operador deve avisar os participantes e confirmar o aviso explicitamente na interface. O horário de confirmação é registrado localmente; o processamento da gravação ocorre após essa confirmação. A importação de um arquivo é iniciada pelo usuário, que deve confirmar que tem autorização para tratar aquele conteúdo.
- **Ata com IA:** com a IA ligada, o app avisa que o texto da reunião será enviado à empresa do provedor ao gravar, ao importar um áudio (no formulário de importar, antes de enviar o arquivo), ao gerar a ata de novo e ao reprocessar.
- **Retenção:** os dados permanecem na máquina até que o usuário os exclua ou remova a pasta de dados. O usuário é responsável por proteger o computador, suas contas, backups e arquivos exportados.
- **Exclusão (`RF-10`):** a exclusão de uma reunião remove o áudio mantido pela aplicação, os registros relacionados do banco e cancela o job ativo quando aplicável. SQLite usa `secure_delete=ON` e o banco em modo WAL.
- **Limite da exclusão:** isso remove os artefatos controlados pela aplicação, mas não garante sobrescrita forense de todos os meios de armazenamento. SSDs, snapshots, sincronização em nuvem, backups do sistema, arquivos exportados e cópias criadas fora do aplicativo podem conservar dados e devem ser tratados separadamente. Excluir a reunião também não apaga o texto que já foi enviado à IA.

## Segurança e direitos

O projeto aplica controles como armazenamento local, acesso em loopback por padrão, token de pareamento quando configurado, cookie de sessão `cras_session` `HttpOnly` com `SameSite=Strict` por padrão (ou `SameSite=None; Secure` em conexão entre origens autorizada por HTTPS), HTTPS no modo Tailscale, logs sem conteúdo de reunião e exclusão de registros relacionados. Nenhum controle elimina todos os riscos: mantenha o computador atualizado, limite o acesso a ele e não compartilhe tokens ou exportações indevidamente.

Solicitações de acesso, correção, informação ou exclusão devem ser encaminhadas à pessoa ou organização que controla a instalação e decide a finalidade do tratamento. Como o modo padrão não envia os dados à equipe mantenedora, ela não tem cópia central da qual possa recuperar ou excluir uma reunião local. O texto enviado pela ata com IA fica sob a política do provedor, na conta de quem ligou: pedidos sobre essa cópia são feitos ao provedor por essa pessoa.

## Resumo de avaliação para Google Play Data Safety

Este quadro é uma **base de avaliação**, não uma declaração submetida ao Google. O projeto ainda não está publicado como app Android na Google Play Store. Antes de qualquer publicação, o responsável pelo app deve verificar o comportamento do pacote final, SDKs, configuração de rede, política atual do Google Play Console e responder pelo tratamento efetivamente realizado.

| Pergunta de avaliação | Comportamento pretendido no modo local padrão |
| --- | --- |
| O app coleta ou compartilha dados com o desenvolvedor ou um servidor operado pelo projeto? | Não, por desenho do modo local. Áudio e reuniões são processados no computador do usuário. A ata com IA, opcional, envia texto da reunião à Anthropic ou à OpenAI, não ao projeto. |
| O app transmite dados para analytics, publicidade ou rastreamento? | Não há analytics, publicidade nem telemetria própria por padrão. A biblioteca ONNX Runtime tem telemetria da Microsoft, [desativada só em parte](#telemetria-do-onnx-runtime). |
| O download opcional do modelo Cohere envia dados da reunião? | Não. Ele baixa apenas pesos e arquivos públicos fixados e verificados por SHA-256; o servidor de hospedagem pode receber metadados normais da conexão HTTPS. A inferência usa os arquivos em cache e não envia áudio ou texto ao Cohere ou Hugging Face. |
| O microfone é usado? | Sim, quando o usuário inicia uma gravação após o aviso e confirmação explícitos de `RF-01`; a transcrição é processada depois da confirmação. O áudio é enviado ao computador que hospeda a instalação local para processamento. A importação de arquivo é uma alternativa iniciada pelo usuário. |
| Que tipos de dados podem ser tratados localmente? | Áudio e voz, conteúdo de reunião, transcrição, rótulos de falantes, título, data/duração, ata e metadados de processamento. |
| Os dados são criptografados em trânsito? | No acesso remoto recomendado, Tailscale Serve fornece HTTPS entre celular e computador. O modo HTTP em LAN não cifra o transporte. O acesso local por loopback permanece no próprio computador. Na ata com IA, o texto vai à Anthropic ou à OpenAI pelo programa oficial do provedor, e a proteção desse trecho é desse programa, não deste app. A [documentação do Claude Code](https://code.claude.com/docs/en/data-usage) informa criptografia em trânsito (TLS 1.2 ou mais novo). A [página de segurança da OpenAI](https://openai.com/security-and-privacy/) informa, de forma geral, que o conteúdo é criptografado em trânsito entre a pessoa e a OpenAI, sem citar o Codex. |
| Os dados são criptografados em repouso? | Esta implementação não declara criptografia de disco ou do banco fornecida pelo aplicativo. Proteções do dispositivo e do sistema operacional devem ser avaliadas separadamente. |
| Há exclusão de dados pelo usuário? | Sim. `RF-10` exclui uma reunião no aplicativo, seus arquivos de áudio gerenciados e registros relacionados do SQLite, configurado com `secure_delete=ON`. Cópias externas e backups precisam ser removidos separadamente. |
| Um terceiro pode receber dados? | Não no modo padrão. Há dois envios opcionais e separados: a ata com IA (título, nomes ou rótulos e texto da transcrição, para a Anthropic ou a OpenAI, pela conta do dono do PC, mais o que o programa do provedor [anexa por conta própria](#ata-com-ia-opcional-claude-ou-chatgpt)) e, se o usuário habilitar explicitamente `CRAS_ALLOW_EXTERNAL_LLM=true`, o envio de conteúdo textual ao provedor LLM configurado. Os dois exigem avaliação e divulgação ao usuário. |

### Antes de preencher ou publicar no Play Console

1. Teste a versão empacotada e confirme quais dados deixam o dispositivo em todas as configurações suportadas.
2. Revise SDKs, permissões, endpoints, logs, TWA/Bubblewrap e qualquer integração adicionada depois desta revisão.
3. Desative ou explique claramente a ata com IA e a configuração de LLM externo; avalie cada provedor, seus termos, retenção e subprocessadores. Antes de divulgar o app, reavalie se as regras do Claude e do ChatGPT permitem o uso com a conta da própria pessoa.
4. Confirme se as respostas do formulário Data Safety e a política de privacidade correspondem ao app distribuído, não apenas ao código-fonte deste MVP.
5. Publique uma política acessível ao usuário e atualize-a quando o comportamento ou os fornecedores mudarem.

Esta documentação não constitui aconselhamento jurídico nem substitui a avaliação de privacidade e segurança do controlador do tratamento.
