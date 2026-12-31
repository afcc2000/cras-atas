# Como rodar e acessar do celular

Este guia explica como abrir o Cras Atas no celular usando o computador Windows 11 como servidor. Para gravação pelo microfone do navegador, use o caminho recomendado com HTTPS via Tailscale.

## Antes de começar

- Tenha o Windows 11 e o repositório do Cras Atas no computador.
- Prepare o projeto uma vez com `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/bootstrap.ps1`.
- Para o caminho recomendado, instale e conecte o Tailscale no computador e no celular, usando a mesma tailnet.
- Não use gravações reais até revisar o aviso de consentimento e a política de privacidade.

## 1. Inicie no computador

Abra o PowerShell na pasta do repositório. Para usar somente no próprio computador:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start-local.ps1
```

Deixe a janela aberta enquanto usar o aplicativo. Para acesso local, abra no próprio computador `http://127.0.0.1:8420/`. Esse comando padrão só escuta em loopback e, por si só, não aceita conexões de outros aparelhos. Se você já ativou o Tailscale Serve com `-ExposeTailscale`, essa publicação continua configurada após `Ctrl+C` e após reiniciar o PC. Sempre que o servidor estiver em execução na porta encaminhada, ele também poderá ser acessado pela tailnet, mesmo se iniciado pelo comando padrão; o pareamento continua exigido. Para deixar de permitir esse acesso, use o comando `off` abaixo.

## 2. Recomendado: HTTPS pelo Tailscale

O HTTPS do Tailscale permite que o navegador do celular use o microfone. O computador e o celular precisam estar conectados à mesma tailnet. A tailnet também precisa ter MagicDNS e certificados HTTPS habilitados.

No computador, execute:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start-local.ps1 -ExposeTailscale
```

O script mantém o servidor local no computador e configura o Tailscale Serve. Siga a URL HTTPS e o QR code exibidos no terminal. Aponte a câmera do celular para o QR code. O ticket do QR expira em cinco minutos e só pode ser usado uma vez.

Se não puder ler o QR, abra a URL HTTPS exibida e digite o código permanente mostrado no bloco **CODIGO DE PAREAMENTO** do terminal quando aparecer a tela **Conectar este celular**. Informe-o em **Código** e toque em **Conectar**. Trate o código como senha: não o fotografe, publique ou envie a outras pessoas.

Se o QR inicial expirou, no computador abra a aba **Privacidade** e use **Mostrar QR code para conectar celular**. Se a tela **Conectar este celular** aparecer antes da aba, digite o código do bloco **CODIGO DE PAREAMENTO** no terminal e toque em **Conectar**; depois, abra **Privacidade**. No campo **Endereço que o celular vai abrir**, use a URL HTTPS do Tailscale. Não deixe o endereço local do computador nesse campo quando o celular precisar acessar pela tailnet.

Para encerrar, volte ao PowerShell e pressione `Ctrl+C`. Se não quiser mais permitir acesso pela tailnet, execute também este comando `off`; `Ctrl+C` sozinho não remove a publicação do Tailscale Serve:

```powershell
tailscale serve --https=443 --set-path=/ off
```

Esse comando remove apenas o caminho `/` da porta HTTPS 443, usado pelo Cras Atas. Outros caminhos dessa porta e as configurações de outras portas permanecem ativos.

### Controle da ata com IA pelo celular

Verificar, ligar e testar a ata com IA pelo celular exigem o endereço **HTTPS** do PC (o mesmo do Tailscale Serve acima). Pedidos que chegam pelo Tailscale Funnel (cabeçalho `Tailscale-Funnel-Request`) são **recusados**: nesse caso o celular só vê o estado, gera atas e desliga. O HTTP da rede local (`-ExposeLan`) também não permite ligar; nesse endereço a aba "Ajustes" mostra o motivo e mantém "Desligar". Outros túneis ou proxies montados pelo dono do PC não são detectados pelo app. O controle vem ligado; para desligar, o dono usa `CRAS_AI_REMOTE_CONTROL=false` no `.env` do PC e reinicia o app; veja o [guia da ata com IA](ATA-COM-IA.md#controle-pelo-celular-pareado).

## 3. Alternativa: mesma rede Wi-Fi (LAN)

Use esta opção somente quando o computador e o celular estiverem na mesma rede Wi-Fi confiável e não puder usar Tailscale:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start-local.ps1 -ExposeLan
```

O script mostra os endereços de rede encontrados e um QR code para cada endereço. Abra no celular o endereço correspondente à rede Wi-Fi atual do computador. Não tente abrir `0.0.0.0`: esse é o endereço de escuta do servidor, não um endereço para navegar.

**Atenção:** LAN usa HTTP, que não cifra o tráfego e não é um contexto seguro para o navegador. Chrome e Safari bloqueiam o acesso direto ao microfone nesse modo. Para gravar, use o gravador do celular e depois importe o arquivo pelo Cras Atas com **Escolher arquivo de áudio**. Prefira Tailscale HTTPS para gravar diretamente no navegador.

### Firewall do Windows 11

O script não altera o Firewall. Se o celular não encontrar o computador, confirme que a rede do Windows está marcada como **Privada** e permita conexões TCP na porta usada pelo servidor somente no perfil Privado. A porta padrão é `8420`.

Se preferir criar uma regra manualmente, abra o PowerShell **como administrador** e execute:

```powershell
New-NetFirewallRule -DisplayName "Cras Atas LAN TCP 8420" -Direction Inbound -Protocol TCP -LocalPort 8420 -Action Allow -Profile Private -RemoteAddress LocalSubnet
```

Essa regra abre a porta apenas no perfil Privado e para aparelhos da sub-rede local. Não crie a regra no perfil Público nem encaminhe a porta no roteador para a internet. Para remover a regra criada pelo comando acima:

```powershell
Remove-NetFirewallRule -DisplayName "Cras Atas LAN TCP 8420"
```

## 4. Pareie o celular

O QR code é o jeito mais simples: leia-o com a câmera do celular e abra o endereço. O ticket é temporário e de uso único. Se não usar o QR, abra o endereço exibido no terminal e informe manualmente o código na tela **Conectar este celular**.

No Cras Atas, a aba **Privacidade** também tem a seção **Acesso pelo celular**. No computador, **Mostrar QR code para conectar celular** gera outro QR. Use o endereço HTTPS do Tailscale para a conexão recomendada ou o endereço do computador na Wi-Fi para a alternativa LAN.

### Limitação do Safari no iPhone em conexão entre origens

No iPhone, abra o Cras Atas diretamente pelo endereço HTTPS do Tailscale. Assim, a página e o computador usam o mesmo endereço e o cookie de sessão funciona no fluxo previsto.

Se a página do aplicativo estiver aberta em um endereço e o computador/API em outro (*cross-origin*), o Safari pode bloquear o cookie de sessão. O pareamento pode parecer concluído e, depois, o aplicativo pode voltar a pedir o código. O comportamento cross-origin no Safari iOS não foi validado em aparelho físico. Para evitar esse cenário, abra a URL HTTPS do Tailscale diretamente e deixe **Endereço do PC** sem configuração separada. Se necessário, use **Voltar ao padrão** na tela **Conexão com o PC**.

## 5. Adicione à tela inicial

Adicionar o atalho não instala um aplicativo da loja. No iPhone, o modo de exibição do Cras Atas abre o ícone em uma janela própria, sem a barra do Safari, com cookies e armazenamento separados do Safari. A Apple e o WebKit documentam esse comportamento e a cópia dos cookies existentes ao criar um app web no iOS/iPadOS 17.2 ou mais recente; isso não foi testado em aparelho físico.

- **Android (Chrome):** abra o Cras Atas pelo endereço HTTPS do Tailscale. No menu do Chrome, escolha **Adicionar à tela inicial** e confirme.
- **iPhone (Safari):** abra o Cras Atas pelo endereço HTTPS do Tailscale e conclua o pareamento antes de adicionar o ícone. Toque em **Compartilhar**, escolha **Adicionar à Tela de Início** e confirme. O QR lido pela câmera abre o Safari, não o ícone instalado. Se o ícone pedir pareamento, digite nele o código permanente do bloco **CODIGO DE PAREAMENTO** do terminal e toque em **Conectar**.

Os nomes e a posição dos comandos do navegador podem variar entre versões. Para gravação pelo microfone, mantenha o acesso HTTPS. Fontes: [Apple, WWDC23 — What's new in web apps](https://developer.apple.com/videos/play/wwdc2023/10120/) e [WebKit — WebKit Features in Safari 17.2](https://webkit.org/blog/14787/webkit-features-in-safari-17-2/).

### Aviso quando a ata ficar pronta

Na tela de uma reunião em processamento, **Avisar quando terminar** pede ao navegador permissão para um aviso local. O aviso mostra só a data e a hora da reunião, nunca o título, e é gerado pelo próprio app aberto no aparelho; não há push do servidor. Ele tem limites:

- **App fechado:** não há aviso. Ao reabrir, a reunião aparece com o selo **nova** no Histórico.
- **iPhone e iPad:** só com o Cras Atas instalado na Tela de Início (iOS/iPadOS 16.4 ou mais novo), só depois do toque em **Avisar quando terminar** e só enquanto o app está aberto ou recém-suspenso. No Safari comum, não há aviso. Se o app ficou suspenso por muito tempo, o aviso chega quando você volta a ele.
- **HTTP na rede local (`-ExposeLan`):** sem HTTPS, o navegador não permite o aviso; o selo **nova** no Histórico continua funcionando.
- **Computador:** funciona com a aba aberta, mesmo em segundo plano; o navegador pode espaçar as consultas da aba.
- **Só reuniões vistas nesta página:** o app acompanha uma reunião que viu em processamento desde que a página foi aberta e consulta a lista a cada 10 segundos enquanto houver uma assim. Recarregar a página ou desconectar faz o app esquecer essas reuniões.

## 6. Se o celular não conectar

1. **Confira o computador:** a janela do PowerShell ainda deve estar aberta, com o servidor em execução.
2. **Confira a rede:** no Tailscale, os dois aparelhos devem estar conectados à mesma tailnet. Na LAN, ambos devem estar na mesma rede Wi-Fi.
3. **Confira o endereço:** no Wi-Fi, use o endereço da interface de rede ativa mostrado pelo script; no Tailscale, use a URL HTTPS exibida. Não use `0.0.0.0`.
4. **Confira o Firewall:** para LAN, use o perfil **Privado** e libere TCP na porta `8420` apenas nesse perfil.
5. **Confira o pareamento:** o ticket do QR expira em cinco minutos e só funciona uma vez. Gere outro QR no computador ou digite novamente o código de pareamento.
6. **Tente novamente:** na faixa de conexão indisponível, toque em **Tentar de novo**. O aplicativo testa o servidor sem recarregar a página. Para corrigir ou restaurar o endereço, toque em **Ajustar conexão**; a tela **Conexão com o PC** tem **Testar e salvar** e **Voltar ao padrão**.

Para desconectar a sessão deste celular, abra **Privacidade** e toque em **Desconectar este aparelho**.
