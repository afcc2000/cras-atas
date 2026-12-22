# Privacidade e proteção de dados

**Produto:** Cras Atas

**Escopo desta declaração:** versão local do MVP descrita neste repositório. O aplicativo ainda não é uma publicação da Google Play Store.

**Última revisão:** 22 de dezembro de 2026

## Em resumo

Cras Atas foi projetado para processar reuniões no computador do usuário. No modo padrão, o aplicativo não envia áudio, transcrições ou atas para servidores da Cras, não usa telemetria e não integra serviços de terceiros para análise, publicidade ou rastreamento. O usuário controla a máquina, a rede, os dados locais e qualquer configuração opcional de provedor externo.

Esta documentação descreve o comportamento pretendido e implementado no repositório. A pessoa que opera uma instalação deve verificar sua configuração antes de inserir dados reais; alterações locais, integrações futuras ou a escolha de um provedor externo podem mudar o fluxo de dados.

## Quais dados são tratados

Quando o usuário grava ou importa uma reunião, o aplicativo pode tratar:

- áudio de voz e conteúdo falado pelos participantes;
- transcrição, identificação técnica de falantes e rótulos editáveis;
- título, data, duração, estado de processamento, ata e alterações feitas pelo usuário;
- horário de confirmação do aviso de gravação;
- token local de pareamento, quando o acesso fora do computador está habilitado.

Áudio e conteúdo de reuniões podem conter dados pessoais, informações confidenciais ou, conforme o contexto e a finalidade, dados pessoais sensíveis. Quem organiza a reunião deve avaliar a base legal aplicável, informar os participantes e cumprir as obrigações de transparência e retenção pertinentes.

## Onde os dados ficam e para onde vão

### Configuração padrão: processamento local

O backend roda no computador do usuário. Banco SQLite, gravações, logs e outros arquivos da aplicação ficam na pasta de dados local `.\data\`, excluída do Git. Modelos de reconhecimento de fala podem ser baixados de fontes públicas para o cache local `%LOCALAPPDATA%\cras-atas\models`; esses downloads não incluem o áudio da reunião.

### Modelo Cohere Transcribe 2 Nano opcional

O Cohere Transcribe 2 Nano é uma opção local de reconhecimento de fala, não uma chamada à API Cohere. O bundle ONNX Apache 2.0 (aproximadamente 340 MB para baixar e cerca de 546 MB restaurado) é obtido sob demanda do repositório comunitário `whisperian/cohere-transcribe-2.0-nano-onnx`, fixado no commit imutável `0f160e8363f4febc59b4d8524a12239995f25b5f`. O provisionador valida SHA-256 dos ativos baixados e dos arquivos restaurados e grava o modelo no cache compartilhado fora do repositório. A licença e os avisos de atribuição acompanham os arquivos locais do modelo.

O download inicial requer conexão HTTPS para obter pesos e arquivos públicos do modelo; essa requisição não inclui áudio, transcrição, ata, token privado ou `HF_TOKEN`. Como em qualquer acesso HTTPS, o serviço de hospedagem pode observar metadados comuns da conexão, como o endereço de rede de origem. Depois que o cache estiver completo, o motor executa em CPU e não precisa fazer requisições de rede. A telemetria do ONNX Runtime é desativada explicitamente (`ort.disable_telemetry_events()`).

Usar somente `faster-whisper` não baixa o bundle Cohere. O operador pode deixar o download automático desabilitado e preparar os pesos manualmente. A inferência dos dois motores é local; nenhum áudio ou texto de reunião é enviado à Cohere ou ao Hugging Face pelo fluxo ASR.

O servidor escuta em `127.0.0.1` por padrão. Para acesso pelo celular, o caminho recomendado é Tailscale Serve: HTTPS e acesso limitado aos aparelhos conectados à tailnet, com pareamento. A alternativa `-ExposeLan` usa HTTP na rede local, sem criptografia de transporte, e não deve ser usada para enviar conteúdo confidencial em redes não confiáveis. Em HTTP, o navegador móvel não libera o microfone; a alternativa é gravar no celular e importar o arquivo.

### Pareamento, CORS e dados guardados no navegador

- **Token e pareamento:** sempre que `CRAS_ACCESS_TOKEN` está configurado, o middleware protege as rotas privadas sob `/api/`; `/api/v1/health`, `/api/v1/auth/pair` e `/api/v1/auth/logout` são públicas. `/api/v1/auth/pair-ticket` não é pública, mas aceita uma chamada direta em loopback do próprio PC sem sessão; a rota também valida esse acesso. O conteúdo estático do app não é protegido pelo token. O ticket incluído no QR é efêmero, assinado com HMAC-SHA256, expira em cinco minutos e só pode ser usado uma vez. O QR é gerado localmente; o ticket vai no fragmento da URL e é removido da barra de endereço pelo app. O ticket não é o código permanente. Proteja o código exibido no terminal como uma senha.
- **Cookie de sessão:** `cras_session` guarda um HMAC derivado do token, não o token bruto. É `HttpOnly` e tem validade de 180 dias. Por padrão usa `SameSite=Strict`; em conexão entre origens autorizada por HTTPS, usa `SameSite=None; Secure`.
- **Origens diferentes (CORS):** `CRAS_CORS_ORIGINS` vem vazio, o que mantém CORS desligado. Se necessário, o operador pode autorizar origens HTTP ou HTTPS exatas, sem curinga. Isso permite que o navegador faça chamadas entre origens autorizadas, mas não autentica usuários nem cifra HTTP. Prefira a mesma origem HTTPS do Tailscale. No Safari do iPhone, cookies podem ser bloqueados em uma configuração cross-origin; o app pode voltar a pedir o código. Essa configuração não foi validada em aparelho físico.
- **Endereço da API:** quando configurado pelo usuário, `localStorage["cras_api_base"]` guarda somente a URL-base escolhida para a API. Não guarda o código de pareamento, o ticket, áudio, transcrição, ata ou dados de participantes. A opção **Usar mesma origem (padrão)** remove a URL customizada.

No modo local padrão, a equipe mantenedora não recebe os dados tratados. O aplicativo não foi projetado para enviar dados a serviços de publicidade, analytics ou telemetria. O Service Worker deve guardar somente arquivos estáticos do app, não respostas de API, gravações ou atas.

### Provedor de LLM opcional

O gerador padrão de atas é local. Se o operador configurar um serviço LLM externo, deve habilitar explicitamente `CRAS_ALLOW_EXTERNAL_LLM=true` e configurar o provedor. Nesse modo, texto da transcrição e contexto necessário à geração da ata podem ser enviados ao serviço escolhido. A política de privacidade, retenção, localização e segurança desse provedor é separada e deve ser avaliada pelo operador antes de habilitar a integração. Não habilite o modo externo para dados confidenciais sem autorização e avaliação adequadas.

`CRAS_LLM_API_KEY` e `CRAS_ACCESS_TOKEN` são segredos de configuração local. Não os inclua em código, issues, commits, capturas de tela ou mensagens.

## Consentimento, retenção e exclusão

- **Gravação e transcrição (`RF-01`):** antes de iniciar uma gravação, o operador deve avisar os participantes e confirmar o aviso explicitamente na interface. O horário de confirmação é registrado localmente; o processamento da gravação ocorre após essa confirmação. A importação de um arquivo é iniciada pelo usuário, que deve confirmar que tem autorização para tratar aquele conteúdo.
- **Retenção:** os dados permanecem na máquina até que o usuário os exclua ou remova a pasta de dados. O usuário é responsável por proteger o computador, suas contas, backups e arquivos exportados.
- **Exclusão (`RF-10`):** a exclusão de uma reunião remove o áudio mantido pela aplicação, os registros relacionados do banco e cancela o job ativo quando aplicável. SQLite usa `secure_delete=ON` e o banco em modo WAL.
- **Limite da exclusão:** isso remove os artefatos controlados pela aplicação, mas não garante sobrescrita forense de todos os meios de armazenamento. SSDs, snapshots, sincronização em nuvem, backups do sistema, arquivos exportados e cópias criadas fora do aplicativo podem conservar dados e devem ser tratados separadamente.

## Segurança e direitos

O projeto aplica controles como armazenamento local, acesso em loopback por padrão, token de pareamento quando configurado, cookie de sessão `cras_session` `HttpOnly` com `SameSite=Strict` por padrão (ou `SameSite=None; Secure` em conexão entre origens autorizada por HTTPS), HTTPS no modo Tailscale, logs sem conteúdo de reunião e exclusão de registros relacionados. Nenhum controle elimina todos os riscos: mantenha o computador atualizado, limite o acesso a ele e não compartilhe tokens ou exportações indevidamente.

Solicitações de acesso, correção, informação ou exclusão devem ser encaminhadas à pessoa ou organização que controla a instalação e decide a finalidade do tratamento. Como o modo padrão não envia os dados à equipe mantenedora, ela não tem cópia central da qual possa recuperar ou excluir uma reunião local.

## Resumo de avaliação para Google Play Data Safety

Este quadro é uma **base de avaliação**, não uma declaração submetida ao Google. O projeto ainda não está publicado como app Android na Google Play Store. Antes de qualquer publicação, o responsável pelo app deve verificar o comportamento do pacote final, SDKs, configuração de rede, política atual do Google Play Console e responder pelo tratamento efetivamente realizado.

| Pergunta de avaliação | Comportamento pretendido no modo local padrão |
| --- | --- |
| O app coleta ou compartilha dados com o desenvolvedor ou um servidor operado pelo projeto? | Não, por desenho do modo local. Áudio e reuniões são processados no computador do usuário. |
| O app transmite dados para analytics, publicidade ou rastreamento? | Não há telemetria nem integração de analytics ou publicidade prevista por padrão. |
| O download opcional do modelo Cohere envia dados da reunião? | Não. Ele baixa apenas pesos e arquivos públicos fixados e verificados por SHA-256; o servidor de hospedagem pode receber metadados normais da conexão HTTPS. A inferência usa os arquivos em cache e não envia áudio ou texto ao Cohere ou Hugging Face. |
| O microfone é usado? | Sim, quando o usuário inicia uma gravação após o aviso e confirmação explícitos de `RF-01`; a transcrição é processada depois da confirmação. O áudio é enviado ao computador que hospeda a instalação local para processamento. A importação de arquivo é uma alternativa iniciada pelo usuário. |
| Que tipos de dados podem ser tratados localmente? | Áudio e voz, conteúdo de reunião, transcrição, rótulos de falantes, título, data/duração, ata e metadados de processamento. |
| Os dados são criptografados em trânsito? | No acesso remoto recomendado, Tailscale Serve fornece HTTPS entre celular e computador. O modo HTTP em LAN não cifra o transporte. O acesso local por loopback permanece no próprio computador. |
| Os dados são criptografados em repouso? | Esta implementação não declara criptografia de disco ou do banco fornecida pelo aplicativo. Proteções do dispositivo e do sistema operacional devem ser avaliadas separadamente. |
| Há exclusão de dados pelo usuário? | Sim. `RF-10` exclui uma reunião no aplicativo, seus arquivos de áudio gerenciados e registros relacionados do SQLite, configurado com `secure_delete=ON`. Cópias externas e backups precisam ser removidos separadamente. |
| Um terceiro pode receber dados? | Não no modo padrão. Se o usuário habilitar explicitamente `CRAS_ALLOW_EXTERNAL_LLM=true`, conteúdo textual necessário à geração da ata pode ser enviado ao provedor LLM configurado. Esse caso exige nova avaliação e divulgação ao usuário. |

### Antes de preencher ou publicar no Play Console

1. Teste a versão empacotada e confirme quais dados deixam o dispositivo em todas as configurações suportadas.
2. Revise SDKs, permissões, endpoints, logs, TWA/Bubblewrap e qualquer integração adicionada depois desta revisão.
3. Desative ou explique claramente a configuração de LLM externo; avalie o provedor, seus termos, retenção e subprocessadores.
4. Confirme se as respostas do formulário Data Safety e a política de privacidade correspondem ao app distribuído, não apenas ao código-fonte deste MVP.
5. Publique uma política acessível ao usuário e atualize-a quando o comportamento ou os fornecedores mudarem.

Esta documentação não constitui aconselhamento jurídico nem substitui a avaliação de privacidade e segurança do controlador do tratamento.
