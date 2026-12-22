# ADR-0008: Arquitetura de UI Mobile Entregável-Primeiro, Ergonomia de Toque e Padrão Seguro de Reprocessamento

- **Status:** Proposto (Gate G2 — `acesso-mobile`)
- **Data:** 2026-12-21
- **Contexto:** `intent/acesso-mobile/spec.md` · Issue [#51](https://github.com/afcc2000/cras-atas/issues/51) (Refs `#38, #39, #40, #41, #42, #44, #45, #47`)

## Contexto

A avaliação visual real do Cras Atas em viewport mobile (`390×844`) revelou atritos críticos que comprometem o uso em reuniões presenciais no celular:

1. Na tela de reunião concluída, `#view-reuniao` (Participantes, Reprocessar e Transcrição inteira) aparece no DOM antes de `#entrega` (a Ata), enterrando o entregável após ~3,7 telas de rolagem e repetindo metadados (`#38`).
2. `"Copiar texto"` ocupa o destaque primário no lugar de `"Compartilhar"` (fluxo natural para WhatsApp no celular) e o botão de download usa o jargão `"Baixar .md"` (`#45`).
3. Durante a gravação, não há retorno visual do nível de áudio captado e `"Descartar"` compete com o mesmo peso visual de `"Encerrar e enviar"` (`#39`); no Histórico e no Processamento, `"Excluir"` também tem peso visual excessivo (`#44`).
4. O foco de teclado usa `outline: 2px solid currentColor` que vira preto sobre fundo preto nos botões invertidos da área escura, e o checkbox tem área de 24×24 px (`#40`).
5. O campo de importação expõe o controle nativo `"Choose File / No file chosen"` em inglês com alvo pequeno (`#41`).
6. No editor de ata, `"Salvar ata"` fica apenas ao final do formulário longo (`#47`).
7. No bloco de reprocessamento, o seletor pré-seleciona o motor alternativo (Cohere), disparando download de `~340 MB` no celular se o usuário apenas confirmar (`#42`).

## Decisão

1. **Entregável da ata primeiro na ordem real do DOM (`#38`, `#45`, WCAG 2.4.3):**
   - Em reuniões concluídas (`status === "completed"` com `minutes`), o entregável (selo `"Ata pronta"`, título, linha compacta de metadados, barra de ações rápidas sticky, Resumo executivo, Tópicos e decisões e Ações) é renderizado **antes** dos painéis de apoio na árvore DOM — garantindo que ordem visual e ordem de tabulação coincidam (sem depender de truques CSS `order: -1` que quebram acessibilidade).
   - A seção duplicada `"Cabeçalho"` é omitida na leitura em tela (os metadados já estão no topo), mas permanece preservada na exportação Markdown/JSON e na impressão `@media print`.
   - **Hierarquia de compartilhamento (`#45`):** quando `navigator.share` está disponível (ou em viewport mobile `<= 640px`), `"Compartilhar"` recebe `.btn-primary` e `"Copiar texto"` fica como secundário; `"Baixar .md"` passa a se chamar `"Baixar arquivo de texto"` (zero extensão técnica nos botões e mensagens de status).
   - **Apoio colapsável:** Participantes (renomear falantes), Transcrição e Opções da reunião (Reprocessar, Gerar ata novamente, Excluir) ficam abaixo da ata em seções colapsáveis/abas acessíveis.

2. **Incorporação de `#42` (padrão seguro no reprocessamento) na frente `acesso-mobile`:**
   - Como `#38` já refatora `frontend/js/views.js` na área de reunião, incorporar `#42` agora evita um conflito posterior no mesmo arquivo e elimina o risco de download acidental de `~340 MB` em rede móvel.
   - O seletor de reprocessamento pré-seleciona sempre um motor já pronto no PC (`ready === true`, priorizando o motor atual se pronto ou `faster_whisper`). Escolher manualmente um motor não baixado exibe aviso explícito de `~340 MB` e altera o texto do botão para `"Baixar ~340 MB e reprocessar"`.

3. **Medidor de nível de áudio via Web Audio API com degradação graciosa (`#39`):**
   - `MeetingRecorder` conecta o `MediaStream` a um `AnalyserNode` (`fftSize = 256`), calcula RMS a cada ~120 ms e emite evento `level` com detecção de silêncio contínuo (`rms < 0.015` por `>= 4 s`).
   - O medidor respeita o Design System Cras (monocromático frio sobre `#07080A`, sem cores decorativas) e `prefers-reduced-motion: reduce`. Falha ou ausência de `AudioContext` nunca impede a gravação; `AudioContext.close()` é sempre executado no encerramento/descarte.

4. **Rebaixamento consistente de ações destrutivas (`#39`, `#44`):**
   - Introdução de classe visual terciária discreta (`.btn-subtle-danger` / `.btn-tertiary-danger`, alvo `>= 44×44 px`, sem fundo preenchido e sem borda pesada), visualmente separada das ações principais nas 3 telas (Gravação, Histórico e Processamento), mantendo todos os diálogos de confirmação existentes.
   - Na tela de Processamento, adicionar ação de navegação útil (`"Voltar ao histórico"`) para que `"Excluir definitivamente"` deixe de ser a única ação visível.

5. **Foco contrastante por superfície, alvos `>= 44 px`, upload PT-BR e barra sticky de edição (`#40`, `#41`, `#47`):**
   - Preservar a regra global `:focus-visible { outline: 2px solid currentColor; outline-offset: 4px; }` em `app.css` (compatível com `scripts/verify-frontend-static.ps1`) e sobrescrever explicitamente por superfície: `var(--ink-on-dark)` (`#F2F5F7`) em regiões escuras (`#07080A`, inclusive `.btn-primary` invertido) e `var(--ink-dark)` (`#0F1113`) em superfícies claras (`#E4E8EB`/`#F2F5F7`/`dialog`).
   - `.check-row` garante área tocável contínua `>= 44×44 px` integrando checkbox e rótulo.
   - `<input type="file">` é ocultado visualmente (`.visually-hidden`) e operado por botão estilizado Cras `"Escolher arquivo de áudio"` (`min-height: 56px`), exibindo nome/tamanho e ações `"Trocar arquivo"` / `"Remover"` em PT-BR.
   - O editor de ata recebe barra sticky inferior (`position: sticky; bottom: 0` com `env(safe-area-inset-bottom)`) contendo `"Cancelar"` e `"Salvar ata"`, com `scroll-margin-bottom` nos campos.

## Alternativas descartadas

1. **Mover `#entrega` para o topo usando apenas CSS (`order: -1` no flexbox):**
   - *Motivo da rejeição:* viola WCAG 2.4.3 (Focus Order), fazendo o leitor de tela e o teclado percorrerem Participantes e Transcrição fora da ordem visual antes de chegar à ata.
2. **Adiar `#42` para onda separada:**
   - *Motivo da rejeição:* geraria conflito direto no mesmo bloco de `frontend/js/views.js` refatorado por `#38` e manteria o risco de download involuntário de `~340 MB` em uso mobile.
3. **Introduzir biblioteca de componentes UI ou ícones externos:**
   - *Motivo da rejeição:* quebraria ADR-0001 (PWA Vanilla sem Node/bundler) e aumentaria superfície de manutenção e dependência externa.

## Consequências

- **Positivas:** entregável principal (ata + `"Compartilhar"`) acessível na primeira dobra do celular (`360px`–`430px`) sem rolagem; prevenção ativa contra gravação muda e toques destrutivos acidentais; 100% PT-BR sem controles nativos em inglês; conformidade WCAG 2.2 AA em foco, ordem de leitura e alvos de toque; zero novas dependências.
- **Negativas / Trade-offs:** exige atualização coordenada dos seletores/fluxos em `frontend/index.html`, `frontend/css/app.css`, `frontend/js/views.js`, `frontend/js/app.js` e `frontend/js/recorder.js` (e verificação de convergência futura com o aviso de `#30` da frente `ata-confiavel` em `views.js`).
