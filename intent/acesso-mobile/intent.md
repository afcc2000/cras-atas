# Intent: Prontidão para Uso Mobile — UI Responsiva, Conexões Celular ↔ PC e Guia de Acesso pelo Celular
Autor: André (@afcc2000) · Origem: ideia · Status: draft

Refs #51 · Issues relacionadas de UI/UX e operação mobile: #38, #39, #40, #41, #43, #44, #45, #47 (coordenação complementar com #34 e #42)

## Problema
Embora o **Cras Atas** tenha nascido com proposta mobile-first para reuniões presenciais, colocar o aplicativo para rodar de ponta a ponta em um celular real conectado ao backend no computador Windows 11 do usuário ainda esbarra em três barreiras práticas — sintetizadas no pedido direto do André (*"quero que o app esteja pronto para rodar mobile, ajustar a UI para isso e as conexões, e explicar como rodar do celular"*):

1. **Atritos de conexão e pareamento entre celular e PC local:** Hoje o backend escuta por padrão apenas em loopback (`127.0.0.1:8420`), não possui política explícita de CORS configurável caso a interface e a API operem em origens distintas, `CRAS_API_BASE` só existe como variável global interna de script sem ajuste/diagnóstico amigável na interface, o modo de rede local exibe `0.0.0.0` no terminal (que não é um endereço digitável no celular) sem orientar sobre bloqueio de Firewall do Windows, o pareamento exige lidar com um token hexadecimal longo no teclado do celular e, quando o PC fica inacessível, os botões primários continuam parecendo ativos até falharem na tentativa de envio (#43).
2. **Fricções de ergonomia e UI mobile identificadas em uso real (`390px`):** Na avaliação visual em tela mobile, a ata pronta fica soterrada após ~3,7 telas de rolagem abaixo de participantes, reprocessamento e transcrição (#38); falta confirmação visual de nível de áudio durante a gravação e botões destrutivos (`"Descartar"`, `"Excluir"`) competem com a ação principal sob risco de toque acidental (#39, #44); `"Copiar texto"` toma o lugar de `"Compartilhar"` (fluxo natural para WhatsApp no celular) e há rótulos técnicos como `"Baixar .md"` e `"Choose File"` nativo em inglês com alvo pequeno (#45, #41); existem alvos menores que `44 px` e foco invisível no fundo escuro (#40); e salvar a edição de uma ata longa obriga a rolar o formulário inteiro (#47).
3. **Ausência de um guia direto de uso pelo celular:** As instruções atuais estão diluídas em notas técnicas no `README.md`, faltando um roteiro único, claro e testado de **"Como rodar e acessar do celular"** (mesma rede Wi-Fi e túnel HTTPS, pareamento, instalação na tela inicial e resolução de bloqueios comuns como HTTPS de microfone e Firewall).

## Resultado esperado
Deixar o **Cras Atas** pronto para uso real pelo celular de ponta a ponta, entregando em conjunto:
1. **UI mobile responsiva, segura ao toque e centrada na ata (`360px`–`430px`)** em todas as etapas (conexão/pareamento, gravação ou importação, processamento, leitura/compartilhamento e edição da ata);
2. **Camada de conexão celular ↔ backend local ajustada e resiliente** (configuração clara de base URL da API quando necessário, CORS/credenciais seguros para origens autorizadas, URLs reais prontas para abrir no celular tanto em rede local quanto via túnel HTTPS, pareamento prático no smartphone e bloqueio preventivo com `"Tentar de novo"` quando o backend estiver offline);
3. **Guia prático `"Como rodar e acessar do celular"`** validado como parte obrigatória do entregável final da feature.

## Usuários e sistemas afetados
- **Usuário primário no celular (André e donos/gestores de PME em reunião presencial):** inicia o servidor no seu PC Windows 11, abre e pareia o app no celular em poucos segundos (na mesma rede ou via túnel HTTPS), grava ou importa o áudio da reunião com segurança contra toques acidentais e compartilha a ata pronta direto pelo celular.
- **Sistemas e camadas afetados em `afcc2000/cras-atas` (sobre `sandbox/acesso-mobile`):**
  - **Conexões backend/scripts locais:** exposição controlada em rede local (LAN) e via túnel HTTPS (Tailscale Serve ou equivalente), política de CORS/origens permitidas, autenticação/pareamento mobile e exibição clara do endereço real de acesso no terminal;
  - **Cliente web / PWA mobile:** resolução/configuração de `API_BASE`, estados de conectividade com o backend, layout responsivo `360px`–`430px`, hierarquia de telas e alvos de toque;
  - **Documentação operacional:** guia dedicado e objetivo de execução e acesso a partir do celular.

## Requisitos funcionais e não-funcionais do escopo mobile

### 1. Conexões e acesso do celular ao backend local
- **RF-M01 — Acesso confiável via rede local (LAN) e via túnel HTTPS:** Garantir que o smartphone consiga acessar o backend rodando no PC Windows 11 tanto via túnel HTTPS privado (habilitando gravação direta pelo microfone no navegador mobile) quanto na mesma rede Wi-Fi/LAN (com aviso claro na interface quando a conexão estiver em HTTP sem contexto seguro de microfone, direcionando para importação de áudio ou modo HTTPS).
- **RF-M02 — Base URL da API e CORS configuráveis com segurança:** Permitir configurar de forma explícita e documentada a **base URL da API** no cliente mobile (mantendo mesma origem como padrão automático quando servido pelo próprio backend) e suportar **CORS** restrito a origens explicitamente autorizadas pelo operador local (nunca curinga aberto indiscriminado com credenciais), garantindo funcionamento consistente de cookies/cabeçalhos de pareamento.
- **RF-M03 — Descoberta de endereço e pareamento prático no celular:** Ao iniciar o backend em modo acessível ao celular, informar no PC o(s) endereço(s) reais utilizáveis pelo smartphone (nunca apenas `0.0.0.0`) e oferecer fluxo ergonômico para abrir e parear no celular (ex.: QR code/link local de pareamento seguro ou entrada simplificada sem vazar o token em logs ou histórico público, conforme desenho do Arquiteto no G2).
- **RF-M04 — Estado offline/inacessível acionável no celular (Refs #43):** Quando o backend local estiver inacessível, desabilitar as ações que exigem servidor (gravar/enviar, importar, reprocessar), exibir explicação clara junto à ação e oferecer botão `"Tentar de novo"` que revalida a conexão e reabilita a tela sem exigir recarregar a página.

### 2. UI responsiva e ergonomia mobile de ponta a ponta
- **RF-M05 — Entregável da ata no topo e compartilhamento mobile prioritário (Refs #38, #45):** Na tela de reunião concluída no celular, exibir primeiro a confirmação de ata pronta com resumo, decisões e ações no topo e barra de ações rápidas acessível sem rolagem longa, destacando `"Compartilhar"` (Web Share nativo) como ação primária no mobile e substituindo jargões como `"Baixar .md"` por PT-BR claro (ex.: `"Baixar arquivo de texto"`).
- **RF-M06 — Captação com retorno visual e proteção contra toques destrutivos (Refs #39, #44):** Exibir indicador/medidor ao vivo de nível de áudio durante a gravação (sinalizando silêncio/ausência de captação) e reduzir o peso visual/afastar ações destrutivas (`"Descartar"` na gravação e `"Excluir"` no Histórico e no processamento) para evitar perda acidental por toque no celular.
- **RF-M07 — Controles nativos traduzidos, alvos de toque >= 44 px e edição sem rolagem exaustiva (Refs #40, #41, #47):** Garantir botão próprio em PT-BR `"Escolher arquivo de áudio"` com nome do arquivo e opção de troca (#41), área tocável mínima de `44×44 px` em todos os controles interativos (incluindo checkboxes com rótulo) e contorno de foco visível nos temas escuro e claro (#40), além de barra/ações de salvar e cancelar acessíveis sem rolar todo o formulário ao editar a ata (#47).
- **RNF-M01 — Responsividade, Design System Cras e acessibilidade:** Layout fluido sem rolagem horizontal indevida entre `360px` e `430px` de largura (respeitando *safe areas* e abertura do teclado virtual mobile), 100% aderente ao padrão visual Cras (*"O Amanhecer do Corvo"*: monocromático Preto Corvo + Branco Gelo frio, `Cinzel Decorative` só na logo, `Cormorant Garamond` só em H1/H2, `Roboto Flex` em corpo/UI, zero `innerHTML`, contraste WCAG 2.2 AA `>= 4.5:1` e `prefers-reduced-motion`).

### 3. Guia `"Como rodar e acessar do celular"`
- **RF-M08 — Guia passo a passo para uso no celular:** Entregar documentação clara em PT-BR (no `README.md` e/ou guia dedicado referenciado a partir dele e da própria interface quando desconectada) explicando:
  1. Pré-requisitos rápidos e comando para iniciar no PC Windows 11;
  2. Opção recomendada com microfone habilitado (**HTTPS via túnel privado / Tailscale Serve**) passo a passo no PC e no celular;
  3. Opção na mesma rede Wi-Fi (**LAN**) para importar gravações do celular, explicando de forma simples por que navegadores móveis exigem HTTPS para abrir o microfone ao vivo;
  4. Como parear o celular no primeiro acesso e adicionar o app à tela inicial (PWA);
  5. Checklist de diagnóstico rápido caso o celular não conecte (mesmo Wi-Fi, perfil de rede Privada e liberação de porta no Firewall do Windows 11, status do túnel e botão `"Tentar de novo"`).

## Restrições
- **Modo autônomo em `sandbox/*` e trava absoluta na `main`:** Todo o trabalho de G1 a G4 ocorre sobre `sandbox/acesso-mobile` (derivada de `a3c1fb6120aefdc8997104e76b19ce79b3877891`), sem alterar `main` (trava humana G5 de `@afcc2000`).
- **Backend local no PC do usuário (sem VPS):** As conexões mobile devem conversar com o computador local Windows 11 do usuário, sem depender de hospedagem em nuvem pública nem expor a porta local diretamente à internet aberta.
- **Segurança, LGPD e repositório público:** CORS nunca pode abrir acesso irrestrito a dados de reuniões sem autenticação quando o servidor estiver exposto fora de loopback; tokens de pareamento, IPs privados reais do ambiente do desenvolvedor, hostnames privados de tailnet e dados pessoais jamais podem ser commitados (`scripts/verify-hygiene.ps1` obrigatório).

## Fora de escopo
- Correções do conteúdo interno da ata extrativa e bugs silenciosos da **Onda 1 (`ata-confiavel`, #50)**: extração de decisões/ações (#28), aviso de áudio sem fala (#30), formatação de data/escapes internos do arquivo Markdown (#32) e preservação de `expected_speakers` no backend (#33) — tratados em paralelo na Onda 1 para evitar sobreposição.
- Publicação de pacote binário na conta do Google Play Console neste ciclo (o foco aqui é o uso imediato pelo navegador mobile / PWA conectado ao PC local).
- Hospedagem do backend em VPS externa ou criação de contas multiusuário em nuvem.
- Itens adiados por decisão prévia do André: instalador 1-clique desktop (#27), decisão de naming com Hodius (#35), pacote completo de fontes locais (#36) e seletor rápido `2, 3, 4+` (#37).

## Critérios de sucesso (mensuráveis)
- **CA-M01 (Conexão celular ↔ PC local ponta a ponta):** A partir de um contexto mobile (celular real ou simulação cross-origin / rede local auditável no G4), o cliente conecta ao backend local com pareamento ativo, respeitando configuração explícita de `API_BASE` e CORS autorizado, e executa listagem, envio/gravação e leitura de ata com `0` erros de CORS ou bloqueio silencioso.
- **CA-M02 (Diagnóstico de desconexão e reconexão sem reload — #43):** Com o backend parado/inacessível, `100%` das ações primárias dependentes do servidor ficam desabilitadas com explicação clara; ao restabelecer o backend e tocar em `"Tentar de novo"`, o app reconecta sem recarregar a página.
- **CA-M03 (Descoberta de URL e aviso HTTP vs. HTTPS):** O script de inicialização para acesso mobile exibe URL(s) reais utilizáveis (nunca apenas `0.0.0.0`), e a UI mobile em contexto não seguro (`HTTP` fora de loopback) informa preventivamente a restrição de microfone do navegador móvel oferecendo importação de arquivo em 1 toque.
- **CA-M04 (Ergonomia e UI mobile `360px`–`430px` — #38, #39, #40, #41, #44, #45, #47):** Em viewport `390×844` e `360×800`: `0` rolagem horizontal; resumo/decisões/ações e botão primário `"Compartilhar"` visíveis na primeira dobra da reunião concluída (#38, #45); medidor de nível de áudio ativo na gravação e ações destrutivas rebaixadas (#39, #44); botão `"Escolher arquivo de áudio"` 100% em PT-BR (#41); todos os alvos interativos `>= 44 px` e foco visível nos dois fundos (#40); e salvar/cancelar acessíveis sem rolar até o fim na edição da ata (#47).
- **CA-M05 (Guia `"Como rodar e acessar do celular"`):** Guia passo a passo publicado e verificado contra os comandos/parâmetros reais do projeto, cobrindo túnel HTTPS, rede Wi-Fi local, pareamento, instalação PWA e Firewall do Windows 11, passando em `scripts/verify-hygiene.ps1` (`exit 0`, sem IPs privados reais ou hostnames de tailnet hardcoded).

## Perguntas abertas
1. **Mecanismo exato de pareamento rápido no celular (decisão técnica para o Arquiteto no G2):** Definir na spec (G2) a forma mais segura e simples de transmitir o endereço + pareamento do terminal do PC para o celular (ex.: QR code renderizado localmente no terminal/tela local com troca imediata por sessão/cookie `HttpOnly` sem persistir o segredo na URL do histórico), respeitando as regras de segurança de `Docs/PRIVACY.md`.
2. **Coordenação com issues adjacentes de UX (#34, #42, #29, #31, #46):** O Arquiteto deve explicitar no G2/G3 se o ajuste de padrão seguro no diálogo de reprocessar (#42, evitando download acidental de ~340 MB no celular) entra junto na fatia de UI mobile ou permanece separado nas ondas seguintes, evitando conflito de arquivos em `frontend/js/views.js`.
