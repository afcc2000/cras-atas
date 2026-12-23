# Crítica de design: Cras Atas, rumo ao visual inspirado em Liquid Glass

> Cópia sanitizada do relatório do Design Critic para o repositório público: sem caminhos locais, sem a lista de capturas e sem dados pessoais.

**Fonte:** app local, com dados fictícios, em 23/12/2026. Medido com 375 px úteis (janela de 390) e 1265 px úteis (janela de 1280). Código lido no repositório, sem editar nada.
**Tarefa do usuário:** gravar ou importar uma reunião, conferir a ata e compartilhar.
**Escalas:** impacto de 1 a 3 (3 trava a tarefa, reprova em contraste ou é condição para o visual pedido). Esforço de 1 a 3 (1 é texto ou poucos valores, 3 muda a estrutura).

## 1. Diagnóstico

1. **O projeto hoje proíbe vidro.** O padrão visual veta glassmorphism e gradiente, e a verificação automática reprova qualquer `backdrop-filter` em `app.css`. Isso precisa mudar primeiro (DC-01).
2. A base é boa: nenhuma rolagem horizontal em 375 e 320 px nas 8 telas, foco de teclado visível e textos principais entre 7,39:1 e 18,30:1.
3. O visual é plano e reto: cantos de 5,6 e 8 px, fios de 1 px e abas em caixas.
4. As fontes da marca não chegam à tela: não há arquivo de fonte no app, e aparecem Georgia e a fonte do sistema.
5. Só há um nível de título: o título da tela e os títulos internos têm o mesmo tamanho (22 px no celular, 32 px no desktop).
6. No celular, a ata pronta começa a cerca de 675 px do topo. Antes dela vêm cinco botões e uma caixa de seleção.
7. O botão preto largo serve para tudo: buscar, salvar, compartilhar e excluir para sempre.
8. Reprocessar uma ata sem edições a substitui sem pedir confirmação (lido no código).
9. O texto de exemplo dos campos reprova em contraste: 4,21:1, e o mínimo é 4,5:1.
10. Conexão, pareamento e Privacidade usam termos técnicos e citam um guia que a pessoa não consegue abrir.

## 2. Direção visual

**Ideia central:** o conteúdo é papel opaco. Só o que flutua sobre ele é vidro.

### 2.1 O que a Apple recomenda e como isso se aplica aqui

| Orientação da Apple | Aplicação no Cras Atas |
| --- | --- |
| Liquid Glass é uma camada própria para controles e navegação, acima do conteúdo. Não usar na camada de conteúdo. ([Materials](https://developer.apple.com/design/human-interface-guidelines/materials)) | Vidro só em navegação, barra de ações fixa, player, barra de edição e diálogos |
| Usar com moderação em controles próprios. ([Materials](https://developer.apple.com/design/human-interface-guidelines/materials)) | No máximo duas superfícies de vidro visíveis ao mesmo tempo, fora diálogos |
| Não empilhar elementos de vidro uns sobre os outros. ([Adopting Liquid Glass](https://developer.apple.com/documentation/technologyoverviews/adopting-liquid-glass)) | Botão dentro de barra de vidro é opaco ou transparente, nunca outro vidro |
| A variante "regular" desfoca e ajusta a luz para manter a leitura; é a indicada quando há bastante texto. ([Materials](https://developer.apple.com/design/human-interface-guidelines/materials)) | Só imitar a "regular". A "clear" fica fora |
| Cor com parcimônia; a ação principal pode ter fundo colorido. ([Color](https://developer.apple.com/design/human-interface-guidelines/color)) | Preto e gelo no vidro. Vermelho só para estado |
| Listas e formulários com mais respiro, seções com cantos maiores. ([Adopting Liquid Glass](https://developer.apple.com/documentation/technologyoverviews/adopting-liquid-glass)) | Cards de 24 px e linhas de 72 px |
| O material se adapta quando a pessoa reduz transparência ou movimento. ([Adopting Liquid Glass](https://developer.apple.com/documentation/technologyoverviews/adopting-liquid-glass)) | Fallbacks da seção 2.5 |

Visão geral: [Liquid Glass](https://developer.apple.com/documentation/technologyoverviews/liquid-glass). No navegador isto é uma **imitação** com transparência, desfoque, brilho na borda e sombra. Não é o material nativo da Apple e não reproduz a distorção de lente.

### 2.2 Onde o vidro não pode entrar

- Corpo da ata, resumo, decisões, ações e transcrição.
- Cards, linhas do Histórico, campos e o texto de Privacidade.
- Avisos de erro, banner sem conexão e indicador "Gravando".
- Botões soltos no conteúdo.
- Impressão e PDF.

### 2.3 Tokens

A paleta de `css/tokens.css` continua igual. A verificação automática exige os 12 valores de cor atuais.

| Grupo | Token | Valor |
| --- | --- | --- |
| Vidro | `--glass-light` | `rgba(242, 245, 247, 0.80)` |
| Vidro | `--glass-dark` | `rgba(7, 8, 10, 0.80)` |
| Vidro | `--glass-sheet` (diálogos) | `rgba(242, 245, 247, 0.92)` |
| Vidro | `--glass-blur` | `blur(20px) saturate(140%)` no desktop, `blur(14px) saturate(140%)` até 768 px |
| Vidro | `--glass-edge-light` / `--glass-edge-dark` | `rgba(15, 17, 19, 0.16)` / `rgba(242, 245, 247, 0.24)`, fio de 1 px |
| Vidro | `--glass-shine` | `inset 0 1px 0 rgba(255, 255, 255, 0.55)` no claro e `0.16` no escuro. Sem gradiente |
| Sombra | `--shadow-float` (só vidro) | `0 8px 28px rgba(7, 8, 10, 0.18)` |
| Sombra | `--shadow-card` | `0 1px 2px rgba(7, 8, 10, 0.05)` |
| Raio | `--radius-control` | `28px`: cápsula em botões de 44 e 56 px, e ainda correto se o texto quebrar |
| Raio | `--radius-field` | `14px` |
| Raio | `--radius-surface` | `24px` (cards) |
| Raio | `--radius-sheet` | `32px` (diálogos e folha inferior) |
| Raio | `--radius-pill` | `999px` (status e navegação) |
| Espaço | escala atual, mais `--space-5` e `--space-12` | `1.25rem` e `3rem` |
| Alvo | `--target-min` / `--target-primary` | `44px` / `56px`, sem mudança |
| Movimento | `--motion-fast` / `--motion-base` | `140ms ease-out` / `240ms cubic-bezier(.2, .8, .2, 1)`. Só `opacity` e `transform`; nunca animar o desfoque |

**Por que 0,80:** calculei a pior situação, vidro claro sobre `#07080A` e vidro escuro sobre `#F2F5F7`.

| Texto sobre o vidro, no pior fundo | Alfa 0,62 | Alfa 0,72 | Alfa 0,80 | Mínimo |
| --- | --- | --- | --- | --- |
| `#0F1113` no vidro claro | 6,78 | 8,95 | **10,98** | 4,5 |
| `#43494F` no vidro claro | 3,26 (reprova) | 4,31 (reprova) | **5,29** | 4,5 |
| `#F2F5F7` no vidro escuro | 5,58 | 8,07 | **10,83** | 4,5 |
| `#BFC6CC` no vidro escuro | 3,54 (reprova) | 5,12 | **6,87** | 4,5 |
| `#9E2F1B` no vidro claro | 2,61 (reprova) | 3,45 (reprova) | 4,24 (reprova) | 4,5 |
| `#E86A54` no vidro escuro | 1,93 (reprova) | 2,79 (reprova) | 3,74 (reprova) | 4,5 |

Conclusão: texto vermelho não vai sobre vidro de barra. São valores **calculados**; o vidro ainda não existe para medir.

### 2.4 Tipografia

As regras de uso atuais ficam: Cinzel só na marca, Cormorant itálica só em títulos H1/H2, Roboto Flex no resto, com pesos de 300 a 500.

| Uso | Hoje na tela | Proposta |
| --- | --- | --- |
| Marca "cras.atas" | Georgia, 20 px | Cinzel Decorative 400, 20 px |
| Título da tela | Georgia itálica, 22 px (celular) e 32 px (desktop) | Cormorant Garamond itálica 500, 30 px e 40 px, linha 1,12. A Cormorant parece menor que a Georgia no mesmo tamanho; confira no aparelho |
| Título dentro de card ou diálogo | Igual ao da tela (24 px nos diálogos) | Cormorant itálica 500, 24 px |
| Subtítulo (H3) | Fonte do sistema 500, 17 px | Roboto Flex 500, 18 px |
| Corpo e ata | Fonte do sistema, 16 px, linha 1,55 | Roboto Flex 400, 17 px na ata e 16 px no resto, linha 1,55 |
| Rótulos da navegação | Fonte do sistema, 16 px | Roboto Flex 500, 12 px sob o ícone no celular e 15 px no desktop |
| Datas e status | 14 a 15 px | Roboto Flex 400, 15 px |

### 2.5 Fallback obrigatório

A regra é: **começar opaco e ligar o vidro só quando for seguro.**

```css
.glass { background: var(--bg-snow); border: 1px solid var(--glass-edge-light); }
.glass-dark { background: var(--bg-void); border: 1px solid var(--glass-edge-dark); }

@supports ((backdrop-filter: blur(1px)) or (-webkit-backdrop-filter: blur(1px))) {
  .glass, .glass-dark {
    -webkit-backdrop-filter: blur(20px) saturate(140%);
    backdrop-filter: blur(20px) saturate(140%);
  }
  .glass { background: var(--glass-light); }
  .glass-dark { background: var(--glass-dark); }
}

@media (prefers-reduced-transparency: reduce), (prefers-contrast: more), (forced-colors: active) {
  .glass, .glass-dark { -webkit-backdrop-filter: none; backdrop-filter: none; box-shadow: none; }
  .glass { background: var(--bg-snow); border-color: var(--ink-dark); }
  .glass-dark { background: var(--bg-void); border-color: var(--ink-on-dark); }
}
```

- **Limite do iPhone:** o Safari ainda não informa ao site que a pessoa reduziu a transparência ([dados de compatibilidade da MDN](https://github.com/mdn/browser-compat-data/blob/main/css/at-rules/media.json)). Por isso o app precisa de uma opção própria, "Reduzir transparência", com o mesmo efeito do bloco acima (DC-32).
- **Safari antes do 18** só aceita a forma com `-webkit-` ([MDN](https://github.com/mdn/browser-compat-data/blob/main/css/properties/backdrop-filter.json)).
- **Movimento reduzido:** a regra já existe em `app.css`. Manter e incluir os componentes novos.
- **Celular intermediário:** desfoque de até 14 px, até duas superfícies, sem vidro em itens de lista.

### 2.6 Componentes base

| Componente | Material | Regra |
| --- | --- | --- |
| Navegação no celular | Vidro escuro | Cápsula flutuante embaixo, 64 px de altura, 16 px das laterais, ícone de 24 px e texto. Aba ativa: cápsula `#F2F5F7` com texto `#0F1113` (17,28:1) |
| Navegação no desktop | Vidro escuro | Uma barra fixa de 64 px no topo: marca, abas em cápsula e status |
| Botão principal | Opaco | `#0F1113` com texto `#F2F5F7`, 56 px. Um por bloco |
| Botão secundário | Opaco | Fundo `rgba(15, 17, 19, 0.08)`, sem borda, texto `#0F1113` (13,04:1 sobre gelo), 48 px |
| Botão discreto | Transparente | Só texto ou ícone com texto, 44 px. É o "Excluir" das listas |
| Confirmação de exclusão | Opaco | `#9E2F1B` com texto `#F2F5F7` (6,67:1). Só dentro do diálogo |
| Card | Opaco | `#F2F5F7` sobre `#E4E8EB`, 24 px de raio, 20 px de recuo no celular e 24 px no desktop |
| Campo | Opaco | 56 px, borda `#43494F`, 14 px de raio |
| Diálogo | Vidro 0,92 | Folha inferior no celular; centralizado no desktop. Fundo escurecido a 0,48, sem desfoque |
| Player | Vidro claro | Uma linha de 64 px, fixa no topo da transcrição |
| Aviso | Opaco | Ícone, título curto, uma frase e uma ação. 20 px de raio |
| Lista | Opaco | Um card único com linhas de 72 px e divisores com recuo |

## 3. Melhorias

Cada bloco está em ordem de impacto e, no empate, de menor esforço.

### 3.1 Base compartilhada

| ID | Componente | Problema hoje | Por que atrapalha | Mudança exata | Imp. | Esf. | Depende de | Como verificar |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| DC-01 | Regra visual e verificação automática | `intent/mvp-cras-atas/intent.md` (RNF-04) e `spec.md` vetam vidro. `scripts/verify-frontend-static.ps1:145` reprova `backdrop-filter` e gradiente, e roda na CI | Qualquer vidro reprova antes de chegar ao usuário | Com o sim do André, registrar a decisão em um ADR. Trocar o veto por: "vidro só na camada de navegação e controles, com fallback opaco". No script, permitir `backdrop-filter` só se houver `@supports`, `prefers-reduced-transparency` e `prefers-contrast`. Permitir também sombra leve em vidro e cards. Manter o veto a gradiente e cor quente. Não contornar pondo o CSS em outro arquivo | 3 | 1 | Decisão do André | O script passa com o vidro completo e falha se um dos três blocos de fallback for removido |
| DC-02 | Tokens | Raios de 5,6 e 8 px; nenhum token de vidro, sombra ou movimento | Cada tela inventaria seus valores | Acrescentar os tokens da seção 2.3 e trocar `--radius-control` e `--radius-surface` | 3 | 1 | DC-01 | `getComputedStyle`: botão 28 px, card 24 px, campo 14 px |
| DC-03 | Texto de exemplo dos campos | Cinza padrão do navegador, `rgb(117,117,117)` sobre `#F2F5F7`: **4,21:1** medido | Reprova no mínimo de 4,5:1 | `::placeholder { color: var(--ink-muted-light); opacity: 1; }`, que dá 8,32:1 | 3 | 1 | Nenhum | Medir a cor de `::placeholder` na busca e em Conexão |
| DC-04 | Camada de vidro e fallbacks | Não existem `@supports`, `prefers-contrast` nem `prefers-reduced-transparency` | Sem isso, o vidro piora a leitura para quem mais precisa | Criar `.glass` e `.glass-dark` como na seção 2.5, com alfa 0,80 | 3 | 2 | DC-01, DC-02 | No DevTools, simular cada preferência: o fundo fica opaco. Medir o texto com conteúdo claro e escuro atrás: 4,5:1 ou mais |
| DC-05 | Fontes da marca | Cinzel, Cormorant e Roboto Flex estão citadas no CSS, mas não há arquivo nem `@font-face` | Os detalhes de fonte que o André quer manter não aparecem | Guardar `.woff2` reduzidos ao alfabeto latino em `frontend/fonts/`, com a licença ao lado. Usar `font-display: swap`. Incluir em `APP_SHELL` do `sw.js` e subir a versão do cache. Meta de até 250 KB no total. A política de segurança já aceita fontes do próprio app | 3 | 2 | Nenhum | `document.fonts.check()` verdadeiro para as três; tudo aparece sem internet; acentos de "Reunião" e "Transcrição" corretos |
| DC-06 | Navegação | Celular: 113 px de cabeçalho e abas, em três caixas. Desktop: 137 px, e tudo some ao rolar | Parece formulário antigo, fica longe do polegar e não volta sem subir a página | Aplicar a seção 2.6. No celular, `bottom: max(12px, env(safe-area-inset-bottom))`, recuo final do conteúdo de 104 px e `scroll-padding-bottom: 96px`. Esconder a barra ao editar a ata e com o teclado aberto. Manter o `<nav>` no mesmo lugar do HTML | 3 | 3 | DC-04, DC-13 | Em 320, 375 e 1265 px: alvos de 44 px ou mais, nada coberto no fim da página, foco nunca escondido, contraste de 4,5:1 sobre conteúdo claro e escuro |
| DC-07 | Hierarquia de títulos | "Participantes", "Transcrição", "Processando a reunião" e "Importar arquivo de áudio" têm o tamanho do título da tela | Não dá para ver o que é tela e o que é seção | Título da tela 30/40 px; título interno 24 px; H3 18 px. Dentro de acordeão, tirar o título que repete o cabeçalho e ligar a seção ao cabeçalho com `aria-labelledby` | 2 | 1 | DC-05 | Medir os três níveis; a ordem de títulos segue sem pular nível |
| DC-08 | Rodapé | 80 px em todas as telas com a mesma frase | Disputa espaço com a barra inferior e repete Privacidade. A frase "Processamento local" também deixará de valer sempre, quando houver Ata com IA | Tirar o rodapé no celular. No desktop, uma linha de 40 px em `#43494F` com link para Privacidade | 2 | 1 | DC-06 | Em 375 px o rodapé não ocupa altura; a informação segue em Privacidade |
| DC-09 | Impressão | `print.css` já força fundo branco e texto preto, mas não anula desfoque nem sombra de classes novas | Vidro no PDF pode virar mancha cinza | Em `@media print`: `.glass, .glass-dark { background: #FFF !important; backdrop-filter: none !important; -webkit-backdrop-filter: none !important; box-shadow: none !important; }` e `border-radius: 0` nos cards | 2 | 1 | DC-04 | PDF de uma ata curta e da longa, com e sem transcrição: branco, sem barras e sem botões |
| DC-10 | Botões | Principal e secundário são retângulos largos. No desktop, "Buscar" tem 768 px e "Salvar nomes" tem 734 px | Tudo grita igual, e no desktop o botão parece uma faixa | Aplicar os quatro tipos da seção 2.6. A partir de 769 px, largura pelo texto, mínimo de 160 px, alinhado à direita em formulários. Desabilitado com texto legível, não só opacidade 0,65 | 2 | 2 | DC-02 | Um principal por bloco; nenhum botão acima de 320 px no desktop |
| DC-11 | Cards e acordeões | "Participantes", "Transcrição" e "Opções avançadas da reunião" são caixas sem seta, enquanto as opções dentro dos diálogos têm seta | Não parecem abrir | Card opaco de 24 px, cabeçalho de 56 px, seta de 20 px à direita que gira 90 graus em 140 ms | 2 | 2 | DC-02, DC-13 | Seta visível fechada e aberta; Enter e Espaço abrem; sem giro com movimento reduzido |
| DC-12 | Diálogos | Caixa reta de 8 px, fundo quase preto (0,78) e, no celular, botões empilhados com "Cancelar" acima do principal | Pesado, e a ação mais usada fica por último | Celular: folha inferior de largura total, 32 px no topo, principal em cima e "Cancelar" embaixo. Desktop: central, 32 px, "Cancelar" à esquerda. Fundo 0,48. Altura máxima de `90dvh` com rolagem interna | 2 | 2 | DC-04, DC-10 | Abrir os quatro diálogos em 320 e 1265 px; Esc fecha; na exclusão, o foco inicial continua em "Cancelar" |
| DC-13 | Ícones | Navegação, status, avisos e ações usam só texto | Falta o reconhecimento rápido de um app de celular | Conjunto próprio de 24 px, traço de 1,75 px, em SVG dentro do app: gravar, histórico, privacidade, ajustes, compartilhar, copiar, editar, mais, lixeira, tocar, pausar, seta, aviso, ok. Cor `currentColor`, sempre com texto ou nome acessível | 2 | 2 | Nenhum | Nenhum pedido externo na rede; nenhum ícone sem nome quando estiver sozinho |
| DC-14 | Etiquetas de status | "Ata pronta" na reunião é uma caixa de 44 px que parece botão. Na lista, o status é o último texto da linha | A pessoa toca no que não é botão e não acha a falha na lista | Etiqueta de 28 px, 999 px de raio, 14 px, ícone e texto, sem cara de botão. Usar para pronta, processando, falhou, sem fala e "nova". Vermelho só em "Falhou" | 2 | 2 | DC-02, DC-13 | Identificar os cinco estados com a tela em tons de cinza |
| DC-15 | Moldura no título | Ao abrir algumas telas, o título aparece com um retângulo de 2 px. Não aparece sempre | Parece erro ou campo de texto | Só em títulos com `tabindex="-1"`: trocar o contorno por nenhum, mantendo o foco. Não tocar na regra geral `:focus-visible`, que é boa e é verificada na CI | 1 | 1 | Nenhum | Abrir por toque e por teclado: sem moldura no título, com anel nos controles |
| DC-16 | Movimento | Só o medidor de som e o sinal de gravação têm movimento | A troca de aba e os diálogos parecem secos | Diálogo: 240 ms, sobe 16 px e aparece. Aba ativa: 240 ms. Toque em botão: escala 0,98 por 140 ms | 1 | 1 | DC-02 | Com movimento reduzido, tudo é imediato |

### 3.2 Por tela

| ID | Tela | Problema hoje | Por que atrapalha | Mudança exata | Imp. | Esf. | Depende de | Como verificar |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| DC-17 | Reunião, opções avançadas | "Reprocessar reunião" e "Gerar ata novamente" só pedem confirmação quando a ata foi editada (`app.js:1652` e `app.js:1777`) | Um toque substitui uma ata pronta | Sempre confirmar quando já existe ata: "Substituir a ata atual?" / "A ata e a transcrição serão refeitas a partir do áudio. A versão atual não poderá ser recuperada." / "Substituir ata". Em "Gerar ata novamente", dizer que só a ata muda. Em telas de falha, sem ata, segue direto | 3 | 1 | Nenhum | Com reunião descartável: abrir, cancelar e conferir que nada mudou |
| DC-18 | Reunião concluída | No celular, título, etiqueta, dados, cinco botões e a caixa de transcrição empurram a ata para 675 px (725 na longa). No desktop, "Imprimir / PDF" sobra sozinho em uma linha de 718 px | Quem abre quer ler a ata, e vê botões | Celular: linha 1, "Compartilhar" (56 px); linha 2, "Copiar", "Editar" e "Mais" (48 px). "Mais" abre "Baixar arquivo de texto", "Imprimir / PDF" e "Incluir a transcrição". Com a transcrição ligada, mostrar a etiqueta "Com transcrição" junto ao botão. Desktop: uma linha, com "Copiar texto" principal como hoje. Etiqueta e data na mesma linha | 3 | 2 | DC-10, DC-14 | Em 375 px, "Resumo executivo" começa até 500 px na concluída e até 560 px na longa |
| DC-19 | Diálogo de exclusão | "Excluir definitivamente" usa o mesmo botão preto de "Compartilhar" e "Buscar" | A ação sem volta parece rotina | Fundo `#9E2F1B`, texto `#F2F5F7`, ícone de lixeira. Manter texto e foco em "Cancelar". Se o André não quiser vermelho aqui: "Cancelar" preenchido e excluir só com borda | 2 | 1 | DC-12, decisão do André | Contraste de 6,67:1; Enter logo ao abrir cancela |
| DC-20 | Histórico, busca | Campo e botão "Buscar" ocupam 128 px; "23 reuniões." fica colado no botão; a primeira reunião só aparece em 392 px. O "x" de limpar é azul | A busca pesa mais que as reuniões | Campo cápsula de 56 px com lupa à esquerda e botão "Buscar" de 44 px dentro, à direita. Contagem 16 px abaixo. "x" próprio em `#43494F` | 2 | 1 | DC-10, DC-13 | Primeira reunião até 300 px em 375 px; Enter e botão funcionam |
| DC-21 | Diálogo Conexão com o PC | "Mesma origem (padrão)", exemplo com "tailnet" e guia `Docs/ACESSO-MOBILE.md`. Três botões largos empilhados | A pessoa abre isso quando algo falhou, e não entende o que fazer | "Servidor em uso: este computador (padrão)". Dica: "Só preencha se o app foi aberto por outro endereço. Copie o endereço mostrado no PC." Botões: "Testar e salvar" principal, "Fechar" secundário e "Voltar ao padrão" discreto. Tirar o caminho do guia | 2 | 1 | DC-12 | Nenhum "origem", "tailnet" ou caminho de arquivo na tela |
| DC-22 | Diálogo Parear aparelho | "Este servidor exige o código de pareamento exibido no terminal do PC" | "Terminal" não diz nada a quem está com o celular na mão | Título "Conectar este celular". Texto: "Digite o código que aparece no PC, na janela do cras.atas." Botão para mostrar o código e erro logo abaixo do campo. Usar o verbo "conectar" em todo o fluxo | 2 | 1 | DC-12 | Fluxo real com um segundo aparelho (não testado aqui) |
| DC-23 | Diálogo Aviso de gravação | No celular ocupa 705 de 844 px. Os campos opcionais vêm antes da confirmação obrigatória, e "Iniciar gravação" fica apagado sem dizer por quê | Atrasa o começo da reunião | Ordem: aviso, confirmação, "Iniciar gravação" e "Cancelar". Título, participantes e modo de transcrição em "Detalhes (opcional)", fechado. Sob o botão apagado: "Marque a confirmação para começar." | 2 | 1 | DC-12 | Altura até 480 px em 375 px; não inicia sem a marca |
| DC-24 | Editar ata | No celular, a barra com "Cancelar edição" e "Salvar ata" tem 169 px, 20% da tela | Sobra pouco espaço para o texto, menos ainda com o teclado aberto | Dois botões lado a lado de 48 px, rótulos "Cancelar" e "Salvar ata", barra de vidro claro de cerca de 72 px mais a área segura. Recuo de rolagem dos campos ajustado à nova altura | 2 | 1 | DC-04, DC-06 | Barra até 80 px sem a área segura; o último campo aparece inteiro com o teclado aberto |
| DC-25 | Banner sem conexão | 216 px no celular, dois botões largos e os termos "servidor" e "Tailscale" | Ocupa um quarto da tela sem dizer o primeiro passo | Aviso opaco com ícone: "Sem conexão com o PC". "Veja se o PC está ligado e com o cras.atas aberto." Botão "Tentar de novo" e link "Ajustar conexão". A etiqueta de status do topo muda junto | 2 | 1 | DC-10, DC-13 | Altura até 150 px; `role="alert"` mantido |
| DC-26 | Gravando e pausado (previsto, não visto) | O bloco escuro traz tempo, medidor e ações. O vermelho `#E86A54` não passa sobre vidro (3,74:1) | A pessoa precisa saber, de longe, que está gravando | Manter o bloco opaco `#07080A`, raio de 32 px, tempo de 56 px com algarismos de largura fixa. "Encerrar e enviar" principal, "Pausar" secundário, "Descartar gravação" discreto e separado. Ponto e texto "Gravando" sempre juntos | 2 | 1 | DC-02, DC-10 | Teste com áudio fictício autorizado; sem piscar com movimento reduzido |
| DC-27 | Gravar | "Importar áudio" no bloco escuro e "Escolher arquivo de áudio" no card abaixo abrem a mesma escolha. O card mostra campos antes de haver arquivo | Duas portas para a mesma tarefa | Manter "Importar áudio" como principal (requisito CA-34.1) e "Nova gravação" como secundária. Antes do arquivo, o card mostra só formatos e "Escolher arquivo de áudio". Depois, mostra nome, título, participantes e "Enviar arquivo" | 2 | 2 | DC-10, DC-11 | Mesmo número de passos de hoje; em 375 px a tela sem arquivo cabe com pouca rolagem |
| DC-28 | Histórico, lista | Links sublinhados com linhas finas; "Excluir" repetido 23 vezes, no meio da altura da linha | Parece página de links, e a exclusão compete com a leitura | Card único com linhas de 72 px ou mais: título sem sublinhado em 500, data e duração, etiqueta de status e seta. Agrupar por mês. "Excluir" segue discreto, como manda o ADR-0008, em alvo de 44 px no canto inferior direito, a 12 px ou mais do link | 2 | 2 | DC-13, DC-14 | Alvo de 44 px; tocar no título nunca abre a exclusão; nome acessível "Excluir definitivamente: título" mantido |
| DC-29 | Ata, decisões e ações | "Responsável" e "Prazo/contexto" vêm na mesma frase, com travessões. O tempo quebra para outra linha, como "(em 01:11 )" | Quem faz o quê e até quando é a parte mais procurada da ata | Cada ação em três linhas: tarefa em 500; "Responsável: Lia"; "Prazo: até sexta-feira". Tempo como botão pequeno "▶ 01:11" de 44 px de alvo, sem parênteses. Só na tela: exportação e impressão iguais | 2 | 2 | DC-13 | Em 375 px nenhum tempo fica sozinho numa linha; texto copiado idêntico ao atual |
| DC-30 | Player | Já fica fixo na transcrição, mas ocupa 126 px. A barra só mostra o avanço (`<progress>` em `player.js:80`): não dá para arrastar | Cobre a fala que se quer ler, e parece um controle que não responde | Uma linha de 64 px em vidro claro: tocar (44 px), barra e tempo à direita. Trocar `<progress>` por `<input type="range">` com nome "Posição do áudio": trilho de 6 px, ponto de 20 px, alvo de 44 px. Ajustar o recuo de rolagem das falas | 2 | 2 | DC-04, DC-13 | Altura até 72 px em 375 px; arrastar e usar as setas do teclado movem o áudio; a fala tocada não fica atrás da barra |
| DC-31 | Renomear falantes | Mostra "Falante 1 · 32 falas · 00:40", sem pista de quem é | A pessoa precisa sair, ouvir a transcrição e voltar | Em cada falante: botão "Ouvir" no primeiro trecho e a primeira frase em uma linha. "Salvar nomes" só fica ativo quando algo mudou | 2 | 2 | DC-10, DC-30 | Na reunião longa, dar nome aos 3 falantes sem abrir a transcrição |
| DC-32 | Configurações e Ata com IA (previsto no `spec.md`) | Ainda não existe. Seria a quarta aba; em 320 px cada uma teria cerca de 72 px | "Configurações" pode não caber em 12 px | Rótulo "Ajustes". Dentro: Aparência ("Reduzir transparência"), Conexão, Ata com IA. O aviso de envio para fora do PC fica em card opaco, nunca em vidro. "Gerada no PC / por Claude / por ChatGPT" como texto junto da data | 2 | 2 | DC-04, DC-06, DC-14 | Quatro abas em 320 px sem corte; aviso com 4,5:1 e confirmação desmarcada ao abrir |
| DC-33 | Processando | "Transcrevendo a fala · 45%" em texto comum e barra de 12 px reta | O avanço, que é a única informação, não se destaca | "45%" em 40 px, etapa ao lado, barra de 12 px com pontas redondas. Manter "Voltar ao histórico" | 1 | 1 | DC-02 | Número legível a um braço de distância; leitor de tela anuncia a etapa |
| DC-34 | Falha e sem fala | O título e a caixa logo abaixo dizem quase o mesmo. Nenhum ícone | Repete o problema antes de dar a saída | Um só aviso com ícone. Falha: "Não foi possível transcrever o áudio." Sem fala: "Não encontramos fala neste áudio." Depois: "O áudio continua guardado no PC." e os botões atuais | 1 | 1 | DC-13 | Problema aparece uma vez; contraste do vermelho de 6,67:1 |
| DC-35 | Busca sem resultado | Só "Nenhuma reunião encontrada para "zzzz"." e tela vazia | Falta o próximo passo | Acrescentar "Tente outra palavra ou uma data, como 15/12/2026." e "Limpar busca" | 1 | 1 | DC-10 | "Limpar busca" devolve as 23 reuniões e o foco ao campo |
| DC-36 | Privacidade | Texto longo sem blocos, "374.583 MB", "Local extrativo (sem internet)", "Modo:" repetido e o caminho do guia | A promessa principal se perde nos detalhes técnicos | Abrir com um card: "Suas reuniões ficam no seu PC." Quatro cards curtos. "Situação deste servidor" vira "Detalhes técnicos", fechado, com "366 GB livres". Rever o texto quando a Ata com IA entrar | 1 | 2 | DC-11 | Promessa visível sem rolar em 375 px; nenhuma informação removida |

### 3.3 Decisões do projeto que mantive de propósito

- "Importar áudio" é a ação principal em Gravar (CA-34.1).
- "Compartilhar" é principal no celular e "Copiar texto" no desktop.
- "Excluir" nas listas é discreto, e o botão se chama "Baixar arquivo de texto" (ADR-0008).
- A ata vem antes dos painéis de apoio no HTML.

### 3.4 Testes que vão acusar as mudanças

`tests/unit/test_frontend_wave2_css.py` confere trechos exatos do CSS. Os itens DC-11, DC-14, DC-18, DC-24 e DC-28 mexem em classes citadas ali: acordeões, "Ata pronta", barra de ações, barra de edição e botão de excluir. A verificação também exige `box-shadow` em `.capture-tile`, o contorno de foco atual e os alvos de 44 e 56 px: manter. Atualizar os testes junto, preservando as garantias de foco, alvo e impressão.

### 3.5 Ordem sugerida

1. DC-01, DC-02 e DC-03, mais DC-17, que não depende do visual.
2. DC-04, DC-05, DC-13 e DC-10.
3. DC-06, DC-12 e DC-09.
4. DC-18, DC-28, DC-27 e as demais telas.

### 3.6 Decisões que só o André pode tomar

1. **Liberar o vidro** no padrão visual do projeto. Sem isso, nada do estilo novo passa na verificação.
2. **Usar vermelho na confirmação de exclusão.** Hoje ele é reservado a gravação e erro. Recomendo a exceção.
3. **Chamar a quarta aba de "Ajustes"** em vez de "Configurações". Recomendo, por espaço.

## 4. Não testado

- **Confirmação de reprocessamento:** não abri, porque em reunião sem edições o botão executa na hora. Avaliada pelo código.
- **Gravando, pausado, medidor de som e falha de envio:** exigem gravar áudio.
- **Banner sem conexão e Parear aparelho:** a aparência foi vista com exibição forçada na página. O comportamento real não foi testado.
- **Painel do código QR de pareamento:** não visto.
- **Editor no celular com teclado aberto:** não simulado.
- **Configurações e Ata com IA:** ainda não construídas.
- **Tudo o que envolve vidro:** contraste calculado, não medido. Fluidez em celular intermediário só dá para medir depois de pronto.
- **iPhone, Safari e Firefox:** só usei o navegador interno, baseado em Chrome.
- **Zoom de 200%:** usei 320 px de largura como aproximação. Sem rolagem horizontal, mas não conferi o zoom em si.
- **Teclado:** conferi o Tab e o anel de foco no Histórico. As outras telas não.
- **Leitor de tela e impressão real em PDF:** não testados.
- **Áudio:** o player tocou, mas o console mostrou dois erros de carregamento em `/audio`. Não investiguei a causa.

## 5. Opcional

- **Miniplayer** acima da navegação enquanto o áudio toca fora da transcrição.
- **Duas colunas na reunião a partir de 1200 px:** ata à esquerda, participantes e transcrição à direita.
- **Status do topo mais curto no celular:** "PC conectado".
- **Modo escuro completo,** com os tons da paleta atual.

## 6. Medições de contraste na página

| Elemento | Cores | Contraste |
| --- | --- | --- |
| Texto comum | `#2A2F34` sobre `#E4E8EB` | 10,96:1 |
| Título na lista | `#0F1113` sobre `#E4E8EB` | 15,35:1 |
| "Excluir" na lista | `#43494F` sobre `#E4E8EB` | 7,39:1 |
| Aba inativa | `#BFC6CC` sobre `#07080A` | 11,61:1 |
| Aba ativa | `#F2F5F7` sobre `#07080A` | 18,30:1 |
| Texto de erro | `#9E2F1B` sobre `#F2F5F7` | 6,67:1 |
| Texto de exemplo nos campos | `rgb(117,117,117)` sobre `#F2F5F7` | **4,21:1, reprova** |
