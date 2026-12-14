# Intent: Cras Atas — MVP de Reuniões Presenciais com Diarização em PT-BR e Geração de Atas
Autor: André (@afcc2000) · Origem: ideia · Status: draft

## Problema
Em reuniões presenciais de negócios — diagnósticos, alinhamentos executivos e sessões de trabalho com clientes ou parceiros — decisões, responsáveis e próximos passos frequentemente se perdem ou exigem horas de consolidação manual após o encontro. As soluções de mercado são voltadas majoritariamente a videoconferências online (bots de chamada) ou dependem do envio de áudios confidenciais para nuvens de terceiros com cobrança recorrente por minuto. Quem conduz reuniões presenciais precisa usar apenas o próprio celular sobre a mesa para registrar a conversa com consentimento, obter uma transcrição fiel em **português brasileiro (PT-BR)** que separe **quem disse o quê** (diarização) usando modelos **open-source**, e gerar imediatamente uma **ata de reunião estruturada**, mantendo o processamento e os dados sensíveis sob controle no seu próprio computador local.

## Resultado esperado
Disponibilizar o MVP do **Cras Atas**, uma aplicação mobile-first (acessível pelo celular como aplicativo web instalável / PWA e estruturada para evolução e publicação na **Google Play Store**) conectada ao backend executando no **computador local do usuário** (Windows 11, sem dependência de VPS nem de GPU NVIDIA). Ao final de uma reunião presencial (gravada diretamente pelo celular ou enviada via arquivo de áudio gravado no aparelho), o usuário recebe:
1. **Transcrição diarizada em PT-BR** com turnos de fala separados por participante e marcação de tempo (*timestamps*), permitindo renomear cada falante (`Falante 1` → nome real) com atualização global;
2. **Ata executiva estruturada em PT-BR** contendo título/data, participantes, resumo objetivo, decisões tomadas e ações/próximos passos, editável antes do envio e pronta para exportação ou compartilhamento;
3. Experiência visual fiel ao **padrão Cras** (*"O Amanhecer do Corvo"*) e controles explícitos de **privacidade e LGPD** adequados a áudios presenciais sensíveis em um projeto de código aberto/repositório público.

## Usuários e sistemas afetados
- **Persona primária (anfitrião / operador em reunião presencial):** consultor, fundador ou gestor de negócios (inicialmente o próprio André em reuniões presenciais) que apoia o celular na mesa da sala, confirma o aviso de gravação aos presentes, acompanha a captação sem atrito técnico e revisa/compartilha a ata logo após a conversa.
- **Participantes presentes na reunião:** clientes, parceiros ou membros de equipe cujas vozes são captadas presencialmente; precisam ser informados antes do início da gravação e ter seus dados protegidos localmente.
- **Destinatários da ata:** participantes da reunião que recebem o documento final exportado/compartilhado (sem necessidade de criar conta no sistema na v1).
- **Sistemas e ambiente afetados:**
  - **Cliente mobile (celular):** navegador mobile / PWA instalável no smartphone do usuário, preparado para futuro empacotamento na Google Play Store.
  - **Host local do backend (v1):** computador pessoal do usuário rodando Windows 11 (hardware de referência: Intel Core Ultra 9 288V, 32 GB RAM, Intel Arc 140V integrada, **sem GPU NVIDIA**), responsável pela recepção do áudio, transcrição + diarização open-source, geração da ata e armazenamento local.
  - **Repositório público:** `afcc2000/cras-atas`, operando em modo isolado sobre a branch `sandbox/mvp-cras-atas`.

## Requisitos funcionais (RF)
- **RF-01 — Aviso prévio de gravação (consentimento presencial):** Antes de ativar o microfone para nova gravação, exibir confirmação clara para que o anfitrião declare ter avisado os participantes presentes sobre a gravação da reunião.
- **RF-02 — Gravação presencial pelo celular:** Permitir iniciar, pausar/retomar e encerrar a gravação de áudio diretamente no celular, exibindo cronômetro, estado ativo inequívoco de captação e proteção contra descarte acidental da gravação em andamento.
- **RF-03 — Importação/envio de arquivo de áudio:** Permitir selecionar e enviar um arquivo de áudio já gravado no celular (formatos comuns de gravadores mobile, como `.m4a`, `.mp3`, `.wav`, `.webm` ou `.ogg`) para passar pelo mesmo fluxo de transcrição diarizada e geração de ata.
- **RF-04 — Acompanhamento de etapas e resiliência:** Informar de modo legível no celular o progresso do processamento no backend local (recebido, transcrevendo, identificando falantes, gerando ata, concluído ou falha) e permitir reprocessar sem perda do áudio caso ocorra falha transitória.
- **RF-05 — Transcrição em PT-BR com diarização open-source:** Transcrever o áudio em **português do Brasil (PT-BR)** com **modelo(s) open-source de transcrição e diarização**, apresentando os segmentos em ordem cronológica com *timestamp* inicial/final e rótulo consistente de falante (`Falante 1`, `Falante 2`, ...).
- **RF-06 — Renomeação e mapeamento de participantes:** Permitir renomear qualquer identificador de falante para o nome real do participante (ex.: `Falante 1` → `André`), propagando imediatamente a alteração para todos os trechos da transcrição e para a ata.
- **RF-07 — Geração de ata de reunião estruturada:** Produzir automaticamente em PT-BR, a partir da transcrição diarizada, uma ata contendo:
  1. Cabeçalho (título da reunião, data/hora e duração);
  2. Participantes identificados/renomeados;
  3. Resumo executivo da conversa;
  4. Principais tópicos discutidos e decisões tomadas;
  5. Lista de ações / próximos passos (descrição da ação, responsável citado ou `"A definir"`, e prazo/contexto quando mencionado).
  Quando uma categoria não aparecer na conversa (ex.: nenhuma decisão formal), a ata deve declarar explicitamente `"Nenhuma registrada na transcrição"`, sem inventar fatos.
- **RF-08 — Revisão e edição da ata:** Permitir editar título, participantes e conteúdo textual da ata gerada antes de exportar ou compartilhar.
- **RF-09 — Exportação e compartilhamento:** Permitir copiar o conteúdo formatado e exportar/compartilhar a ata (com opção de incluir ou não a transcrição diarizada completa) em formato limpo para envio imediato pelo celular (texto/Markdown estruturado e visualização/documento pronto para impressão ou PDF).
- **RF-10 — Histórico local e exclusão definitiva:** Listar as reuniões armazenadas localmente com busca/identificação por título e data, permitindo abrir reuniões anteriores e **excluir definitivamente** qualquer reunião (apagando áudio bruto, transcrição e ata do disco local).

## Requisitos não-funcionais (RNF)
- **RNF-01 — Execução em computador local sem GPU NVIDIA (v1):** Todo o backend e o pipeline open-source de transcrição + diarização devem executar localmente no computador Windows 11 do usuário (referência: **Intel Core Ultra 9 288V, 32 GB de RAM, GPU integrada Intel Arc 140V, sem GPU NVIDIA**). É vedado exigir VPS externa na v1 ou depender exclusivamente de placas NVIDIA/CUDA.
- **RNF-02 — Conectividade celular ↔ PC local:** O celular deve conectar-se ao backend local na rede/ambiente do usuário atendendo às exigências dos navegadores mobile modernos para captura de microfone e envio de arquivos grandes, exibindo diagnóstico claro de conexão quando o backend local estiver offline.
- **RNF-03 — Experiência mobile PWA e prontidão para Google Play Store:** Interface desenhada primeiro para telas verticais de smartphone (`360px` a `430px`, alvos de toque confortáveis para uso em mesa de reunião), instalável como **PWA** (manifesto web válido, ícones, tela cheia/standalone e prevenção de suspensão acidental de tela durante gravação quando suportado pelo navegador) e estruturada sem impedimentos de produto/compliance para empacotamento e publicação futura na **Google Play Store** (fluxo transparente de permissão de microfone, aviso de privacidade acessível no app e controle de exclusão de dados pelo usuário).
- **RNF-04 — Padrão visual Cras (*"O Amanhecer do Corvo"*):** Cumprir rigorosamente a identidade visual da marca Cras:
  - **Paleta quase monocromática e neutros frios:** Preto Corvo (`#07080A` / neutro escuro puro) e Branco Gelo frio (`#F2F5F7` / `#E4E8EB`), com cinzas intermediários frios. Proibidos tons quentes (creme, bege, areia, papel), gradientes roxo/azul típicos de SaaS genérico de IA e ícones clichês de robô;
  - **Cor apenas por função de estado:** acento cromático restrito a estados funcionais indispensáveis (ex.: indicador ativo de gravação de microfone, alerta de erro/desconexão ou foco), nunca decorativo;
  - **Hierarquia tipográfica Cras:** `Cinzel Decorative` (peso 400) exclusiva na marca/logo; `Cormorant Garamond` (peso 500, com itálico real) exclusiva em títulos display principais (H1/H2, curta e >= 20px); `Roboto Flex` (pesos 300 a 500) obrigatória em todo corpo de texto, transcrições longas, atas, botões, rótulos e estados de UI;
  - **Superfícies planas por padrão:** ausência de sombras decorativas em repouso (exceto na superfície primária de ação/captura), sem *eyebrows* em caixa alta como andaime visual e sem glassmorphism.
- **RNF-05 — Acessibilidade (WCAG 2.2 AA):** Contraste mínimo `>= 4.5:1` para todo texto corrido e controles nas superfícies escuras e claras, navegação por teclado e leitores de tela com estados `aria` claros nos botões de gravação/pausa/parada, e respeito integral a `prefers-reduced-motion`.
- **RNF-06 — Privacidade, LGPD e higiene de repositório público:** Dado que `afcc2000/cras-atas` é **público** e gravações presenciais envolvem voz (dado pessoal/biométrico sob a LGPD) e segredos de negócio:
  - Áudios, transcrições, atas, bancos locais e logs de execução devem residir exclusivamente em armazenamento local ignorado pelo Git (`.gitignore` estrito desde o primeiro commit de código);
  - Proibida a inclusão de chaves de API, senhas, tokens, IPs/hosts privados fixos ou qualquer conteúdo privado no código, commits ou fixtures (amostras de teste devem ser sintéticas e rotuladas);
  - Transparência ao usuário no próprio app indicando onde os dados ficam salvos localmente e garantindo exclusão completa (`RF-10`).
- **RNF-07 — Fidelidade factual (anti-alucinação):** A ata gerada deve ater-se estritamente ao que consta na transcrição; nomes, valores, prazos ou decisões não pronunciados não podem ser inventados.

## Restrições
- **Isolamento de branch e governança SDLC:** Todo o trabalho de G1 a G4 ocorre exclusivamente sobre a branch-base isolada **`sandbox/mvp-cras-atas`** em modo autônomo supervisionado pelo Maestro. Nenhum agente altera `main` nem executa merge sem validação; a promoção à `main` (G5) tem trava humana absoluta de `@afcc2000`.
- **Sem VPS na v1:** O backend deve operar na máquina local Windows 11 do usuário (Intel Core Ultra 9 288V, 32 GB RAM, Intel Arc 140V, sem GPU NVIDIA).
- **Modelos open-source para transcrição e diarização:** Obrigatório o uso de modelos open-source com suporte a PT-BR e separação de falantes, sem trancar o núcleo de transcrição/diarização em API proprietária paga por minuto.
- **LGPD e repositório público:** Nenhum áudio real de reunião, dado pessoal de terceiros, segredo ou ativo privado do repositório `KrasAI` pode ser copiado ou versionado em `afcc2000/cras-atas`.
- **Contrato e prazo:** Sem contrato externo acoplado; escopo dimensionado para entrega enxuta de MVP funcional em `sandbox/mvp-cras-atas`.

## Fora de escopo
- Hospedagem do backend em VPS, containers de nuvem pública ou infraestrutura multi-inquilino (multi-tenant) nesta v1.
- Submissão e publicação efetiva na conta do Google Play Console durante o ciclo em sandbox (a v1 entrega o PWA mobile funcional e os pré-requisitos de produto/UX prontos para empacotamento Play Store).
- Bots que entram automaticamente em chamadas online (Zoom, Google Meet, Microsoft Teams).
- Reconhecimento biométrico persistente de voz entre reuniões distintas (cadastro prévio de *voiceprint*; na v1 os falantes são separados por sessão e renomeados pelo usuário).
- Planos pagos, gateway de pagamento, gestão de equipes multiusuário em nuvem ou integrações externas com CRM/ERP/e-mail.

## Critérios de sucesso (mensuráveis)
- **CA-01 (Fluxo presencial ponta a ponta no celular):** Em viewport mobile (`360px–430px`), o usuário confirma o aviso de gravação, grava um diálogo em PT-BR (ou envia arquivo de áudio mobile com >= 2 falantes) conectado ao backend local e obtém transcrição diarizada + ata estruturada com `0` erros fatais.
- **CA-02 (Diarização PT-BR open-source sem GPU NVIDIA):** O processamento de transcrição em PT-BR + separação de falantes executa 100% com modelos open-source em Windows 11 sem placa NVIDIA/CUDA (compatível com CPU/GPU integrada/NPU da família Intel Core Ultra / 32 GB RAM), distinguindo ao menos 2 falantes em áudio de teste claro com timestamps por segmento.
- **CA-03 (Renomeação global persistente):** Renomear `Falante 1` e `Falante 2` atualiza `100%` das menções na transcrição e na ata e mantém os nomes salvos após recarregar a aplicação.
- **CA-04 (Completude e fidelidade da ata + exportação):** `100%` das atas geradas exibem as 5 partes obrigatórias (cabeçalho, participantes, resumo, decisões, ações/próximos passos), permitem edição antes de exportar, exportam/copiam sem perda de formatação e apresentam `0` decisões/ações inventadas fora do áudio de teste.
- **CA-05 (Padrão visual Cras, PWA e acessibilidade):** Manifesto PWA instalável válido, `0` rolagem horizontal indevida em mobile, `100%` de aderência às regras tipográficas e cromáticas Cras (monocromático Preto Corvo + Branco Gelo frio, `Cinzel Decorative` só na logo, `Cormorant Garamond` só em H1/H2, `Roboto Flex` em corpo/UI), contraste WCAG 2.2 AA `>= 4.5:1` e suporte a `prefers-reduced-motion`.
- **CA-06 (Exclusão LGPD e higiene de repo público):** Excluir uma reunião remove `100%` dos seus artefatos locais (áudio, transcrição e ata) do armazenamento do backend, e a árvore Git do repositório público contém `0` segredos, `0` dados privados e `0` arquivos de reuniões reais.

## Perguntas abertas
1. **Premissa registrada para G2 (motor de geração da ata a partir da transcrição):** Como o requisito central exige transcrição + diarização open-source rodando no PC local (32 GB RAM) e privacidade para reuniões presenciais, assume-se como padrão que a geração da ata estruturada também priorize execução local/open-source (podendo o Arquiteto avaliar no G2 suporte opcional a provedor configurável via variável local não versionada, sem tornar nuvem obrigatória). Confirmar com @afcc2000 até o G5 se deseja modo estritamente 100% offline ou híbrido opcional.
2. **Premissa registrada para G2 (acesso celular ↔ PC local):** Assume-se na v1 uso na mesma rede local (Wi-Fi/hotspot do celular) ou túnel seguro local definido pelo Arquiteto no G2 para satisfazer a exigência de contexto seguro do microfone em navegadores mobile, com pareamento simples sem cadastro complexo de usuários.
3. **Evolução pós-MVP para Google Play Store (não bloqueante para v1):** Na etapa futura de publicação na Play Store, definir se o app distribuído na loja permitirá ao usuário configurar o endereço do seu próprio servidor Cras Atas ou se haverá uma oferta opcional de backend hospedado pela Cras.
