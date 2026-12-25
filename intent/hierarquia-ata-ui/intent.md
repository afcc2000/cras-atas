# Intent: Onda 2 — Hierarquia da Ata na UI, Padrões Seguros e Linguagem sem Jargão Técnico
Autor: André (@afcc2000) · Origem: ticket · Status: draft

Refs #38, #45, #47, #42, #44, #29 (Issue de acompanhamento da onda: #69)

> **Nota explícita de corte de escopo (#29):** Por decisão aprovada por André (`@afcc2000`) para esta Onda 2, da issue **#29** (*"Primeira tela: mostrar o ganho (demo/exemplo de ata) e esconder jargão do motor ASR"*) entra **exclusivamente** a ocultação do jargão técnico do motor ASR no fluxo principal da interface (recolhendo a seleção de motor em opções avançadas fechadas por padrão, com o motor padrão já pronto pré-selecionado e rótulos em linguagem de benefício para não-técnicos). A **"demo interativa em 1 clique / reunião de exemplo com ata pronta na primeira tela"** fica **fora de escopo desta onda**, assim como a estimativa de tempo de processamento (tratada separadamente na issue #31 da Onda 3).

## Problema
Após consolidar na **Onda 1 (`ata-confiavel`)** a qualidade extrativa da ata e a eliminação de falhas silenciosas, a avaliação visual e funcional do **Cras Atas** em mobile (`390px`) e desktop evidenciou seis atritos diretos de hierarquia, ergonomia, segurança de padrões e linguagem para o público-alvo (dono ou gestor de PME não-técnico):

1. **Entregável principal enterrado no fim da tela da reunião (#38 — `P0`):** Ao abrir uma reunião concluída, o usuário encontra primeiro o formulário de Participantes, depois o bloco de Reprocessar, depois toda a transcrição — e somente ao final a ata pronta. Em um áudio curto de `38 s`, a página já atinge `3.091 px` no celular (`~3,7` telas); em uma reunião real de `1 h`, a ata fica dezenas de rolagens abaixo. Falta confirmação imediata de `"ata pronta"` no topo, as ações principais exigem rolar até o fim e a ata repete metadados já exibidos no cabeçalho.
2. **Hierarquia invertida de compartilhamento no mobile e jargão `"Baixar .md"` (#45 — `P1`):** Na ata concluída, `"Copiar texto"` aparece como ação primária e `"Compartilhar"` como secundária, contrariando o comportamento natural no celular (enviar direto para WhatsApp ou e-mail pela folha de compartilhamento nativa). Além disso, o rótulo `"Baixar .md"` expõe extensão técnica de arquivo desconhecida por usuários não-técnicos (o conteúdo limpo da exportação já foi resolvido em #32 na Onda 1; falta corrigir hierarquia e nomenclatura).
3. **Salvar edição da ata exige rolar o formulário inteiro (#47 — `P2`):** O modo de edição estruturada por campos é adequado para leigos, porém os botões de salvar e cancelar ficam apenas no rodapé do formulário longo. Corrigir um único campo no topo ou meio de uma reunião real obriga o usuário a percorrer todo o documento para confirmar ou desistir.
4. **Diálogo de reprocessamento pré-seleciona motor que dispara download de `~340 MB` (#42 — `P1`):** Ao abrir a opção de reprocessar, o motor alternativo Cohere (`~340 MB` no primeiro uso) vem pré-selecionado junto a um botão primário em largura total. Um clique rápido de confirmação inicia um download pesado sem intenção explícita do usuário.
5. **Ações destrutivas competem visualmente com o fluxo principal (#44 — `P1`):** Em dois pontos críticos, botões permanentes de exclusão disputam atenção com o toque cotidiano: no **Histórico**, `"Excluir"` tem porte visual equivalente ao título clicável da reunião ao seu lado; durante o **processamento**, `"Excluir definitivamente"` aparece em destaque como única ação visível enquanto o usuário apenas aguarda a ata terminar.
6. **Primeira tela expõe jargão de engenharia de motores ASR (#29 — `P0`, *escopo cortado*):** Logo na tela inicial de nova reunião, o fluxo principal exibe nomes técnicos de motores de reconhecimento de fala (`"faster-whisper"` vs. `"Cohere Transcribe 2 Nano (450M)"` / termo `"ASR"`), forçando uma decisão de engenharia irrelevante para quem só quer gravar ou enviar a reunião e receber a ata.

## Resultado esperado
Consolidar na **Onda 2 (`hierarquia-ata-ui`)** uma experiência direta, segura e em português claro de ponta a ponta:
- Ao abrir uma reunião concluída (com fala detectada), o usuário vê imediatamente confirmação de ata pronta, o entregável no topo (**Resumo**, **Decisões** e **Ações**) sem duplicação de metadados e barra de ações acessível sem rolagem, deixando Participantes, Transcrição e Reprocessar abaixo ou organizados como apoio (#38);
- No mobile, **Compartilhar** torna-se a ação primária de maior destaque na ata pronta (`Copiar` fica secundário) e nenhum botão expõe extensão técnica como `.md`, adotando rótulo claro em português como `"Baixar arquivo de texto"` (#45);
- Durante a edição da ata, **Salvar** e **Cancelar** permanecem sempre alcançáveis (barra fixa/sticky ou controle equivalente) sem exigir rolagem até o fim do formulário (#47);
- O diálogo de **Reprocessar** abre sempre com motor seguro já pronto/atual pré-selecionado, exigindo escolha explícita do usuário — com aviso prévio do volume de download — antes de selecionar motor ainda não baixado (#42);
- As ações destrutivas (**Excluir** no Histórico e **Excluir definitivamente** durante o processamento) têm peso visual secundário/discreto, afastadas do toque primário e mantendo confirmação explícita antes da remoção (#44);
- Na primeira tela (**Nova reunião**), a escolha de motor de transcrição sai do caminho principal e fica recolhida em **Opções avançadas** (fechada por padrão), com o motor padrão já disponível pré-selecionado e rótulos descritos pelo benefício prático em vez de nomes técnicos como decisão principal (#29 — *escopo cortado*).

### Priorização WSJF da Onda 2 (consolidado e por item)
Fórmula: `WSJF = (valor + urgência + redução de risco) / esforço`. Sem estimativa formal do Arquiteto (reservada ao Gate G2), adota-se esforço `3 (est.)` conforme governança de Produto.

| Escopo / Item | Título resumido | Valor (1–5) | Urgência (1–5) | Redução de risco (1–5) | Esforço (1–5) | WSJF | Ordem interna |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Onda 2 (`hierarquia-ata-ui`)** | **Consolidado Onda 2 (#38, #42, #45, #44, #29 parcial, #47)** | **5** | **4** | **4** | **3 (est.)** | **4.33** | **—** |
| Issue **#38** (`P0`) | Ata primeiro na tela da reunião (entregável no topo e ações sem rolagem) | 5 | 5 | 4 | 3 (est.) | **4.67** | 1º |
| Issue **#42** (`P1`) | Reprocessar com padrão seguro (não pré-selecionar motor com download de `~340 MB`) | 4 | 4 | 5 | 3 (est.) | **4.33** | 2º |
| Issue **#45** (`P1`) | `"Compartilhar"` como ação primária no mobile e download sem jargão `.md` | 5 | 4 | 3 | 3 (est.) | **4.00** | 3º |
| Issue **#44** (`P1`) | Ações destrutivas com peso visual menor no Histórico e no processamento | 3 | 4 | 5 | 3 (est.) | **4.00** | 4º |
| Issue **#29** (`P0`, *corte*) | Ocultar jargão técnico do motor ASR na primeira tela (em opções avançadas; sem demo 1-clique) | 4 | 4 | 4 | 3 (est.) | **4.00** | 5º |
| Issue **#47** (`P2`) | Editar ata com Salvar e Cancelar acessíveis sem rolar o formulário inteiro | 4 | 3 | 3 | 3 (est.) | **3.33** | 6º |

## Usuários e sistemas afetados
- **Anfitrião / dono ou gestor de PME não-técnico (persona primária):** encontra a ata pronta e o botão de compartilhar logo na primeira tela do celular, edita campos longos sem caçar o botão de salvar, não dispara downloads de centenas de megabytes por acidente, não esbarra em botões grandes de exclusão e não precisa interpretar nomes técnicos de motores de IA na tela inicial.
- **Participantes que recebem a ata:** recebem o resumo, decisões e ações mais rapidamente após o término da reunião pelo fluxo direto de compartilhamento mobile.
- **Superfícies de produto afetadas em `afcc2000/cras-atas`:**
  - Tela de detalhes da reunião concluída e hierarquia entre Ata, barra de ações, Participantes, Transcrição e Reprocessar (#38, #45);
  - Modo de edição estruturada da ata (#47);
  - Diálogo/configuração de reprocessamento de reunião (#42);
  - Lista de Histórico de reuniões e tela de acompanhamento de processamento (#44);
  - Formulário inicial de criação/envio de reunião quanto à exposição de opções do motor de transcrição (#29 — *escopo cortado*).

## Restrições
- **Governança de branches e isolamento em sandbox:** A branch `main` permanece intacta no commit inicial (`e43f12bd`) sob trava absoluta do Gate **G5**. Esta Onda 2 utiliza a branch isolada `sandbox/hierarquia-ata-ui`, ramificada de `sandbox/ata-confiavel` (`9489eb51909dd13809a7ea2bdc05e63c7c9ad34f`, baseline `v0.2.1` com 100% da Onda 1 concluída), preservando as melhorias já entregues em #28, #30, #32 e #33 e evitando conflitos posteriores na camada de interface.
- **Preservação dos comportamentos conquistados na Onda 1 e no suporte Cohere:**
  - Reuniões concluídas com `0` segmentos de fala devem continuar exibindo com clareza o estado orientativo de `"Nenhuma fala detectada"` (#30), sem mascará-lo sob uma ata vazia;
  - O reprocessamento deve continuar preservando `expected_speakers` (#33) e o motor alternativo Cohere deve continuar 100% funcional quando escolhido explicitamente pelo usuário (#17).
- **Design System Cras, segurança de frontend e acessibilidade:** Manter fidelidade estrita à identidade *"O Amanhecer do Corvo"* (monocromático escuro Preto Corvo + Branco Gelo frio, sem estética SaaS colorida nem tons creme/bege), zero uso de `innerHTML`, contraste mínimo WCAG 2.2 AA (`>= 4.5:1`), navegação por teclado preservada, respeito a `prefers-reduced-motion` e alvos de toque confortáveis no mobile.
- **Operação local, Smart App Control e higiene (LGPD):** Nenhuma nova dependência nativa incompatível com Windows 11 Smart App Control (`av=None`, `torch=None`), zero segredos, IPs privados ou dados reais no repositório público (`scripts/verify-hygiene.ps1` com `exit 0`).

## Fora de escopo
- **Corte explícito da Issue #29 aprovado por `@afcc2000`:**
  - **Demo interativa em 1 clique / reunião de exemplo com ata pronta na primeira tela** (adiada/fora de escopo desta onda);
  - **Estimativa de tempo restante (ETA) e aviso de conclusão de processamento**, que pertencem à issue específica **#31** (Onda 3).
- **Itens explicitamente excluídos desta rodada por limite aprovado por `@afcc2000`:**
  - **#27** — Instalador / inicializador em 1 clique para não-técnicos;
  - **#35** — Decisão de marca/nome do produto junto com Hodius;
  - **#36** — Embutimento/carregamento local completo das fontes da marca (além de qualquer ajuste pontual de título já tratado fora desta onda);
  - **#37** — Seleção rápida `2, 3, 4+` para número de participantes;
  - **#48** — Avaliação de novos modelos de diarização (`Nemotron 3` / `TitaNet-Large`);
  - **#51** — Iniciativa paralela `acesso-mobile` (conexões LAN/pareamento mobile e guia de acesso pelo celular, conduzida em `sandbox/acesso-mobile`).
- **Itens reservados à Onda 3 do backlog:** ETA e notificação de conclusão (#31), promoção de importar arquivo de áudio na entrada (#34) e demais refinamentos pontuais de UI/UX não listados nesta onda (#39, #40, #41, #43, #46).
- Alteração das regras de extração ou do conteúdo Markdown exportado já consolidadas na Onda 1 (#28 e #32).

## Critérios de sucesso (mensuráveis)

### Issue #38 — Ata primeiro na tela da reunião: entregável no topo e ações sem rolagem (`P0`)
- **CA-38.1 (Entregável na primeira dobra):** Ao abrir uma reunião concluída com fala reconhecida em viewport mobile de referência (`390x844`) e desktop, o usuário visualiza na primeira dobra — sem rolar a página — confirmação visual clara de que a ata está pronta, o cabeçalho essencial da reunião, o início do entregável da ata (**Resumo** / **Decisões** / **Ações**) e a barra de ações da ata.
- **CA-38.2 (Ações principais acessíveis sem rolar):** As ações de **Compartilhar**, **Editar** e **Baixar** (ou equivalentes da ata pronta) estão visíveis e acionáveis logo no topo/barra acessível sem precisar rolar até o final da transcrição.
- **CA-38.3 (Rebaixamento de blocos de apoio):** Os blocos de **Participantes** (renomear falantes), **Transcrição completa** e **Reprocessar** ficam posicionados abaixo da ata ou organizados em seções/abas secundárias, deixando `0` formulários auxiliares acima do entregável principal quando a ata está pronta.
- **CA-38.4 (Eliminação de metadados duplicados):** Metadados já exibidos no cabeçalho da tela da reunião (como data/duração/status) não são repetidos redundantemente em cabeçalho interno duplicado logo abaixo na visualização da ata.
- **CA-38.5 (Compatibilidade com estado sem fala #30):** Quando a reunião terminar no estado de `"Nenhuma fala detectada"` (#30), o aviso orientativo correspondente permanece em destaque no topo sem exibir seções vazias enganosas de `"ata pronta"`.

### Issue #45 — `"Compartilhar"` como ação primária no mobile e download em PT-BR claro (`P1`)
- **CA-45.1 (Hierarquia mobile pró-compartilhamento):** Em viewports mobile (`<= 768px`), **Compartilhar** é renderizado como o botão primário de maior destaque visual da ata concluída, acionando o compartilhamento nativo (`Web Share API` quando suportada, com fallback funcional documentado/previsível quando indisponível), enquanto **Copiar texto** permanece disponível com estilo secundário.
- **CA-45.2 (Zero jargão de extensão `.md` na UI):** O botão de download da ata utiliza rótulo claro em português para não-técnicos (ex.: `"Baixar arquivo de texto"` ou `"Baixar ata em texto"`), com `0` ocorrências de `".md"`, `"Markdown"` ou `"JSON"` nos rótulos primários/secundários voltados à leitura e envio rápido da ata.
- **CA-45.3 (Integridade da exportação preservada):** O conteúdo compartilhado, copiado e baixado continua idêntico ao formato limpo em `pt-BR` validado na Onda 1 (#32), sem regressão funcional.

### Issue #47 — Editar ata: salvar e cancelar acessíveis sem rolar o documento inteiro (`P2`)
- **CA-47.1 (Acesso permanente durante edição):** Ao entrar no modo de edição da ata e focar/alterar qualquer campo (no início, meio ou fim de uma ata longa que ultrapasse `1` altura de tela), os controles de **Salvar** e **Cancelar** permanecem visíveis e clicáveis na viewport (via barra fixa/sticky ou controle equivalente) com `0` necessidade de rolar até o rodapé do formulário.
- **CA-47.2 (Não obstrução dos campos editáveis):** A barra ou controle fixo de salvar/cancelar não encobre permanentemente o último campo do formulário nem impede a leitura/digitação no mobile e no desktop.
- **CA-47.3 (Fluxo completo preservado):** Tanto **Salvar** quanto **Cancelar** acionados pela barra acessível persistem ou descartam alterações exatamente como esperado, retornando à visualização atualizada da ata.

### Issue #42 — Reprocessar com padrão seguro sem download involuntário (`P1`)
- **CA-42.1 (Padrão seguro pré-selecionado):** Ao abrir o diálogo/fluxo de **Reprocessar**, a opção pré-selecionada por padrão é sempre um motor já pronto localmente (o motor atual da reunião quando já provisionado em disco, ou o motor padrão local já disponível), nunca pré-selecionando automaticamente um motor ainda não baixado.
- **CA-42.2 (Zero download ao confirmar sem alterar opções):** Abrir **Reprocessar** e confirmar imediatamente sem trocar a seleção padrão dispara `0` downloads de novos modelos (`~340 MB`).
- **CA-42.3 (Escolha explícita e custo visível para motor não baixado):** Um motor que exija download inicial só pode ser acionado por seleção explícita do usuário, exibindo antes da confirmação o aviso claro do tamanho aproximado do download (`~340 MB`) e o impacto no tempo do primeiro uso.

### Issue #44 — Ações destrutivas com peso visual menor no Histórico e no processamento (`P1`)
- **CA-44.1 (Histórico sem competição visual):** Na lista de **Histórico**, a ação de excluir cada reunião possui hierarquia visual claramente secundária/discreta e espaçamento seguro em relação ao título/área clicável de abrir a reunião, sem aparência de botão de mesmo porte ao lado do toque principal.
- **CA-44.2 (Processamento sem destaque exclusivo no destrutivo):** Na tela exibida enquanto uma reunião está em processamento, `"Excluir definitivamente"` deixa de ser o único elemento de destaque primário da tela, passando a ação discreta/secundária acompanhada de navegação segura (ex.: voltar ao histórico / aguardar sem risco de toque acidental).
- **CA-44.3 (Gesto deliberado e confirmação mantidos):** Nas duas telas, a exclusão definitiva continua exigindo gesto deliberado e etapa explícita de confirmação antes de remover áudio e registros locais (preservando o requisito LGPD `RF-10`).

### Issue #29 (*escopo cortado*) — Ocultar jargão técnico do motor ASR na primeira tela (`P0`)
- **CA-29.1 (Fluxo principal livre de seletor ASR):** Ao abrir a primeira tela (**Nova reunião**), a escolha de motor de transcrição está oculta do fluxo principal por padrão, recolhida sob um controle discreto de **Opções avançadas** (ou equivalente fechado inicialmente), com o motor padrão já pronto selecionado automaticamente.
- **CA-29.2 (Linguagem de benefício para não-técnicos):** Mesmo ao expandir **Opções avançadas** (e nos rótulos equivalentes da UI), a decisão principal é descrita em português claro orientado a benefício e custo prático (ex.: opção padrão rápida e já pronta no computador vs. opção alternativa que baixa um modelo maior de `~340 MB` no primeiro uso), sem exigir que o usuário entenda siglas como `"ASR"` ou nomes internos como `"faster-whisper"` para decidir.
- **CA-29.3 (Respeito estrito ao corte de escopo):** A entrega desta onda **não** adiciona demo interativa em 1 clique nem reunião fictícia pré-carregada na primeira tela, limitando-se estritamente à limpeza do jargão e recolhimento da opção avançada de motor.

## Perguntas abertas
1. **Organização exata dos blocos de apoio abaixo da ata (#38 — decisão de Design/UX para o Arquiteto no G2):** Definir em `spec.md` se **Participantes**, **Transcrição** e **Reprocessar** ficarão em seções recolhíveis (`<details>`/acordeão) ou em abas/blocos sequenciais abaixo da ata, garantindo acesso simples para renomear falantes sem poluir a primeira dobra.
2. **Comportamento de `"Compartilhar"` em navegadores desktop sem `navigator.share` (#45 — decisão técnica para o G2):** Definir na spec se, em desktop onde `Web Share API` não estiver disponível, a hierarquia exibe `"Copiar texto"` com feedback imediato ou fallback equivalente, mantendo obrigatoriamente `"Compartilhar"` como ação primária no mobile.
3. **Coordenação futura de merge com `sandbox/acesso-mobile` (#51):** Como `sandbox/hierarquia-ata-ui` parte linearmente de `sandbox/ata-confiavel` (`9489eb51`) enquanto `sandbox/acesso-mobile` evolui em paralelo a partir de `a3c1fb61`, a integração final antes ou durante o pacote G5 deverá conciliar eventuais ajustes compartilhados em `frontend/styles/app.css` e `frontend/js/views.js`.
