# Especificação Técnica (G2): Novo visual inspirado em Liquid Glass (`visual-liquid-glass`)

- **Slug:** `visual-liquid-glass` · **Issue viva:** [#115](https://github.com/afcc2000/cras-atas/issues/115)
- **Intent aprovado (G1):** [`intent.md`](intent.md) e [`critica-design.md`](critica-design.md) (PR #117, `sandbox/visual-liquid-glass` @ `f7d8bce8`)
- **ADR nova:** [ADR-0014](../../Docs/adr/0014-vidro-so-na-camada-de-navegacao-com-alternativa-opaca.md), que altera a regra visual da RNF-04 do MVP
- **ADRs relacionadas:** ADR-0001 (PWA sem Node), ADR-0007 (conexão e pareamento), ADR-0008 (entregável primeiro), ADR-0010 (áudio)
- **Planos de que depende:** Onda 4 (`demo-e-acabamento-ui`, `plan.md` @ `f438d598`) e Ata com IA (`ata-ia-assinatura`, `plan.md` @ `f5eb7f62`)
- **Data:** 2026-12-23 · **Autor:** Arquiteto (Gate G2)
- **Emenda G1 da DC-22:** [`intent.md`](intent.md) alterado pelo [PR #229](https://github.com/afcc2000/cras-atas/pull/229) (`bce983e6`) e incorporado a esta spec na emenda G2 da V16 (2026-12-27)

> **Em uma frase:** o conteúdo continua papel opaco; só a navegação, a barra do editor, o player e os diálogos viram vidro, e cada um deles nasce opaco e só fica translúcido quando é seguro.
>
> **O que esta spec não faz:** não altera código, script ou teste. Ela define a regra; a mudança acontece no G4, depois da Onda 4 e de F1/F2.

## Como ler os critérios

| Sigla | Forma de medir | Onde roda |
| --- | --- | --- |
| **E** | Checagem estática em `scripts/verify-frontend-static.ps1` | CI e local |
| **M** | Teste mutante: cópia do `frontend/` com um defeito proposital; a checagem **precisa** falhar | CI (`pytest`) |
| **U** | Teste de contrato em `tests/unit/` | CI |
| **N** | Navegador real sem janela, com o app inteiro e API simulada (`browser_harness.py`, criado na Onda 4) | CI e local |
| **H** | Conferência humana no G4, com registro escrito e sem captura no repositório | Aparelho real |

**Condições de medida.** Quando não houver outra indicação, as medidas em celular usam janela de **375 x 812 px**, fontes carregadas (`document.fonts.ready`), servidor respondendo, sem banner, área segura igual a zero e página no topo. Desktop: **1265 x 800 px**. "Começa em N px" é `getBoundingClientRect().top` do elemento.

**Dados de teste (todos inventados):**

| Nome | Conteúdo |
| --- | --- |
| `curta` | Título de até 34 caracteres ("Reunião de exemplo do Projeto Ipê"), ata pronta, 2 falantes |
| `longa` | Título de até 72 caracteres ("Planejamento do trimestre e revisão das entregas do Projeto Ipê"), ata pronta, 3 falantes |
| `historico-23` | 23 reuniões em três meses, com os cinco estados e uma "nova"; a virada de mês cai dentro da segunda página |
| `falha`, `sem-fala`, `processando` | Um registro de cada estado; `processando` com 45% |

## Requisitos funcionais

Todos vêm da tabela de itens do intent. O rastreio completo, item por item, está em [Rastreio DC-01 a DC-36](#rastreio-dc-01-a-dc-36).

| RF | Requisito | Origem no intent |
| --- | --- | --- |
| **RF-01** | A regra visual libera vidro só na lista fechada da ADR-0014, e a checagem automática prova onde ele está e que a alternativa opaca existe. | DC-01, RF-VLG-02, CA-VLG-02, CA-VLG-03 |
| **RF-02** | `tokens.css` ganha tokens de vidro, sombra, raio, espaço e movimento. Os 12 valores de cor atuais não mudam. | DC-02, RF-VLG-04 |
| **RF-03** | O texto de exemplo dos campos é legível. | DC-03 |
| **RF-04** | Cada superfície de vidro nasce opaca e só fica translúcida com suporte do navegador, sem preferência contrária do sistema e com a opção própria permitindo. | DC-04, RF-VLG-02 |
| **RF-05** | A opção **"Reduzir transparência"**, em Ajustes, vale na hora e continua valendo ao reabrir o app naquele aparelho. | DC-04, DC-32, CA-VLG-07 |
| **RF-06** | A navegação é uma cápsula flutuante no celular e uma barra fixa no desktop, sem cobrir conteúdo nem foco. | DC-06 |
| **RF-07** | Títulos têm três níveis visíveis; o foco programático no título não desenha moldura. | DC-07, DC-15 |
| **RF-08** | O rodapé some no celular e vira uma linha no desktop. | DC-08 |
| **RF-09** | A impressão ignora todo o visual novo. | DC-09, CA-VLG-08 |
| **RF-10** | Existem quatro tipos de botão, um principal por bloco e largura limitada no desktop. | DC-10 |
| **RF-11** | Cards são opacos e acordeões mostram que abrem. | DC-11 |
| **RF-12** | Diálogos são folha inferior no celular e caixa central no desktop. | DC-12 |
| **RF-13** | A confirmação de exclusão definitiva é vermelha, com lixeira, e "Cancelar" recebe o foco. | DC-19 |
| **RF-14** | Os ícones são do próprio app e nunca aparecem sem nome. | DC-13 |
| **RF-15** | Os cinco estados têm etiqueta própria, reconhecível sem cor. | DC-14 |
| **RF-16** | O movimento usa só opacidade e deslocamento e some quando a pessoa pede menos movimento. | DC-16 |
| **RF-17** | Na reunião pronta, a ata aparece na primeira tela do celular. | DC-18 |
| **RF-18** | Cada ação da ata mostra tarefa, responsável e prazo em linhas próprias, sem mudar texto copiado, exportação ou impressão. | DC-29 |
| **RF-19** | O player mantém o controle nativo de posição. Só o relógio passa para baixo quando a linha não comporta o tempo completo e os dois alvos. | DC-30 |
| **RF-20** | Dá para reconhecer e nomear cada falante sem abrir a transcrição. Em janela estreita, a prévia fica abaixo de “Ouvir”. | DC-31 |
| **RF-21** | A barra do editor é baixa e fica acima do teclado do celular. | DC-24 |
| **RF-22** | No Histórico, as reuniões aparecem antes dos controles pesarem, agrupadas por mês, com exclusão longe do toque principal e saída quando a busca não acha nada. | DC-20, DC-28, DC-35 |
| **RF-23** | Em Gravar, o aviso vem antes dos campos opcionais, a importação só pede dados depois do arquivo e a gravação é visível de longe. | DC-23, DC-26, DC-27 |
| **RF-24** | Conexão, pareamento e falta de conexão usam palavras de quem está com o celular na mão. O diálogo de pareamento e as mensagens de recuperação dizem onde está o código sem jargão: no PC, na janela em que você iniciou o Cras Atas; a conexão funciona por código ou por QR. | DC-21, DC-22, DC-25 |
| **RF-25** | Processamento, falha e ausência de fala mostram uma informação principal, uma vez só. | DC-33, DC-34 |
| **RF-26** | Ajustes reúne Aparência, Conexão e Ata com IA na aba que a `F1` já cria. | DC-32 |
| **RF-27** | Privacidade abre com a promessa principal e guarda o detalhe técnico fechado, sem perder informação. | DC-36 |
| **RF-28** | O visual consome, sem refazer, as fontes (DC-05) e a confirmação de substituição (DC-17) entregues pela Onda 4. | DC-05, DC-17 |

## Requisitos não funcionais

| RNF | Regra | Critério | Medida |
| --- | --- | --- | --- |
| **RNF-01 Contraste sobre vidro** | WCAG AA no pior fundo possível, não no fundo típico | Texto ≥ 4,5:1 e anel de foco ou ícone sem texto ≥ 3:1, com branco puro **e** preto puro atrás do vidro. Valores em [Contraste](#contraste-no-pior-fundo) | N: compor a cor computada sobre `#000` e `#FFF`; H: conta-gotas do DevTools com ata clara e bloco escuro atrás |
| **RNF-02 Transparência reduzida** | Preferência do sistema ou opção própria deixam tudo opaco | `background-color` com alfa 1, `backdrop-filter: none`, `box-shadow: none` em todas as superfícies | E, M e N |
| **RNF-03 Contraste alto e cores forçadas** | O vidro sai e as bordas aparecem | Como RNF-02, mais borda ≥ 1 px em barras, diálogos, cards e botões; aba ativa identificável sem cor (sublinhado) | N com `--force-high-contrast`; H no Windows com tema de contraste |
| **RNF-04 Navegador sem suporte** | Sem `backdrop-filter`, a tela é completa e opaca | Com a regra `@supports` removida, nenhuma cor com alfa abaixo de 1 nas superfícies | N |
| **RNF-05 Movimento reduzido** | Tudo imediato | Duração computada de `transition` e `animation` ≤ 0,01 ms em todos os elementos; nada muda de função | E e N |
| **RNF-06 Zoom de 200%** | Nada some, nada rola para o lado, foco sempre visível | `640 x 400` e `195 x 422` (equivalem a 1280 x 800 e 390 x 844 a 200%): `scrollWidth ≤ clientWidth`, controles alcançáveis, nenhum foco coberto e texto visível conforme CA-DC30.1 e CA-DC31.1, mesmo dentro de caixas com corte | N; H com o zoom real do navegador |
| **RNF-07 Alvos** | 44 px no mínimo e 56 px no principal | Todo controle visível ≥ 44 x 44 px; `.btn-primary` ≥ 56 px, salvo os principais dentro de barra ou campo, listados em [Botões](#botões) | N, em todas as rotas, a 320, 375 e 1265 px |
| **RNF-08 Desempenho em celular** | O vidro não pode piorar a rolagem de forma perceptível | Ver [Desempenho](#desempenho) | E (limites de projeto) e H (medida no aparelho) |
| **RNF-09 Segurança** | Nenhuma origem externa, nenhum HTML montado por texto | CSP atual sem mudança; `verify-frontend-static.ps1 -Stage all` passa; nenhuma requisição fora da própria origem | E e N |
| **RNF-10 Privacidade e LGPD** | Nada novo é coletado, enviado ou retido | Único dado novo: `localStorage["cras_reduce_transparency"] = "1"`, no aparelho, sem ligação com pessoa ou reunião. Consentimento de gravação e aviso de envio à IA mantêm texto e exigência | U e N |
| **RNF-11 Observabilidade** | Sem telemetria | Nenhum evento, log ou rota nova. O diagnóstico visual sai da própria tela: `data-glass` no elemento raiz mostra se o vidro está permitido | U |
| **RNF-12 Sem regressão** | Critérios das ondas anteriores, Onda 4 e F1/F2 continuam valendo | Suíte completa verde depois do sync e em cada PR | E, U e N |

### Contraste no pior fundo

Calculado por script para esta spec, varrendo 216 cores de fundo e aplicando `saturate(140%)`. O pior caso foi sempre branco ou preto puro. São **valores calculados**, não medidos na tela; a medida real é do G4.

| Texto | Vidro claro 0,80 | Vidro escuro 0,80 | Folha 0,92 sobre o fundo a 0,48 | Uso |
| --- | --- | --- | --- | --- |
| `#0F1113` | 10,80 | não se usa | 14,50 | Livre no claro |
| `#43494F` | 5,20 | não se usa | 6,99 | Só direto no vidro, nunca em cima do botão secundário translúcido (**4,46, reprova**) |
| `#F2F5F7` | não se usa | 10,49 | não se usa | Livre no escuro |
| `#BFC6CC` | não se usa | 6,65 | não se usa | Livre no escuro |
| `#9E2F1B` | **4,17, reprova** | não se usa | 5,60 | Nunca como texto em barra |
| `#E86A54` | não se usa | **3,62, reprova** | não se usa | Nunca sobre vidro |

Os números ficam um pouco abaixo dos da crítica porque aqui o fundo chega a preto e branco puros, e não às cores da paleta. Nenhuma conclusão da crítica muda. O alfa mínimo que ainda aprova `#43494F` é 0,75; por isso a checagem trava em **0,80** nas barras e **0,92** na folha.

Fora do vidro: `#9E2F1B` dá 6,67:1 sobre `#F2F5F7` e 5,92:1 sobre `#E4E8EB`. Como a DC-34 pede 6,67:1, avisos com texto vermelho ficam sobre `#F2F5F7`.

### Desempenho

**Limites de projeto (E, U e N):**

- desfoque de até 20 px no desktop e 14 px até 768 px de largura;
- no máximo **duas** superfícies de vidro visíveis fora de diálogo;
- nenhuma `transition`, `animation` ou `will-change` sobre `backdrop-filter`;
- nenhum vidro em item de lista, card ou elemento repetido;
- CSS, módulos e ícones novos somam até 40 KB sem compressão, sem contar as fontes da Onda 4.

**Medida no aparelho (H):** celular Android intermediário, ligado por USB ao DevTools, app na reunião `longa` com a transcrição aberta e o player no topo. Rolar por 10 s, 3 vezes com o vidro ligado e 3 com "Reduzir transparência". O intervalo entre quadros vem do painel Performance ou de um contador `requestAnimationFrame` colado no console, nunca de código do app.

| Critério | Aprova |
| --- | --- |
| p95 do intervalo entre quadros, mediana das 3 vezes | No máximo **4 ms** acima do modo opaco no mesmo aparelho |
| Quadros acima de 50 ms com vidro | Até **1%** |
| Toque na aba até a tela mudar | Sem diferença perceptível entre os dois modos |

Comparar com o modo opaco no mesmo aparelho evita reprovar o vidro por lentidão que já existia. Os limites são proposta desta spec, ainda sem medida que os confirme.

**Se reprovar:** 1) desfoque do celular cai de 14 para 8 px; 2) se ainda reprovar, o celular fica opaco por padrão e o desktop mantém o vidro. Nos dois casos o alfa e o layout não mudam, então nada precisa ser redesenhado.

## Design

### Visão geral

```mermaid
flowchart TD
  A[Superfície nasce opaca] --> B{Navegador tem backdrop-filter?}
  B -- não --> O[Fica opaca]
  B -- sim --> C{"Raiz tem data-glass=on?"}
  C -- não: opção própria ligada<br/>ou script não carregou --> O
  C -- sim --> D{Sistema pede menos transparência,<br/>mais contraste ou cores forçadas?}
  D -- sim --> O
  D -- não --> V[Vidro]
```

| Componente | Situação | Papel |
| --- | --- | --- |
| `frontend/css/glass.css` | novo | **Único** arquivo que pode conter `backdrop-filter` |
| `frontend/css/tokens.css` | alterado | Tokens novos; os 12 de cor ficam iguais |
| `frontend/css/app.css` | alterado | Recebe também os estilos hoje embutidos no `index.html`; continua sem vidro e sem gradiente |
| `frontend/css/print.css` | alterado | Anula vidro, sombra e raio |
| `frontend/js/preferences.js` | novo | Lê e grava "Reduzir transparência"; liga e desliga `data-glass` |
| `frontend/js/viewport.js` | novo | Diz se o teclado está aberto e quanto ele ocupa |
| `frontend/index.html` | alterado | Símbolos dos ícones, estrutura dos diálogos, ordem do aviso de gravação |
| `frontend/js/{app,views,player}.js` | alterado | Classes, etiquetas, agrupamento por mês, player com `range` |
| `frontend/sw.js` | alterado | Lista de arquivos e número do cache |
| `scripts/verify-frontend-static.ps1` | alterado | Regra da ADR-0014 |

**Sem mudança:** backend, API, banco, autenticação, CSP, exportação do servidor e textos de consentimento.

### Camada de vidro

Três classes, sem variação por tela:

| Classe | Material | Alternativa opaca | Quem usa (lista fechada) |
| --- | --- | --- | --- |
| `.glass-dark` | `rgba(7, 8, 10, .80)` | `--bg-void` | `<nav class="tab-bar">` |
| `.glass` | `rgba(242, 245, 247, .80)` | `--bg-snow` | `.editor-sticky-bar` e `.audio-player` |
| `.glass-sheet` | `rgba(242, 245, 247, .92)` | `--bg-snow` | Elementos `<dialog>` |

Forma obrigatória de `glass.css`:

```css
/* 1. Base opaca: vale para todos, sempre */
.glass       { background: var(--bg-snow); color: var(--ink-dark);    border: var(--border-width) solid var(--border-light); }
.glass-dark  { background: var(--bg-void); color: var(--ink-on-dark); border: var(--border-width) solid var(--border-dark); }
.glass-sheet { background: var(--bg-snow); color: var(--ink-dark);    border: var(--border-width) solid var(--border-light); }

/* 2. Vidro: só com suporte E com permissão */
@supports ((backdrop-filter: blur(1px)) or (-webkit-backdrop-filter: blur(1px))) {
  :root[data-glass="on"] .glass { /* fundo translúcido, desfoque, brilho e sombra, tudo por token */ }
  /* o mesmo para .glass-dark e .glass-sheet */
}

/* 3. Preferências do sistema: voltam ao opaco */
@media (prefers-reduced-transparency: reduce), (prefers-contrast: more), (forced-colors: active) {
  :root[data-glass="on"] .glass { background: var(--bg-snow); -webkit-backdrop-filter: none; backdrop-filter: none; box-shadow: none; }
  /* o mesmo para .glass-dark (--bg-void) e .glass-sheet (--bg-snow) */
}
```

- **`data-glass="on"` é a permissão**, colocada por `preferences.js` quando a opção própria não está ligada. Sem script, ou antes dele, a tela é opaca. Isso evita que quem pediu menos transparência veja um lampejo de vidro ao abrir, sem script embutido, que a CSP proíbe.
- As três preferências são tratadas em CSS puro e mudam sem recarregar.
- **Texto de erro nunca fica direto no vidro.** O erro do player e os erros em diálogo ficam em caixa opaca `#F2F5F7`.
- Botão dentro de vidro é opaco ou tem o fundo do botão secundário com texto `#0F1113`. Nunca outro vidro.
- A barra de ações da ata (Compartilhar, Copiar, Editar, Mais) rola com a página. Ela não é fixa e, portanto, **não** é vidro.
- **Limite de duas superfícies:** celular na leitura = navegação e player; celular na edição = só a barra do editor e, se visível, o player. No desktop em edição seriam três, então o player fica opaco enquanto `data-editing` existir na raiz.

### Regra da checagem

É a resposta à primeira pergunta do intent. Hoje há dois vetos, em `scripts/verify-frontend-static.ps1` (perto da linha 145) e em `tests/unit/test_frontend_wave2_css.py` (perto das linhas 219 a 223). Os dois olham **só** `app.css`: vidro em `tokens.css`, `print.css`, no `<style>` do `index.html` ou em JavaScript já passaria despercebido hoje.

**Os dois vetos atuais ficam.** `app.css` continua proibido de ter vidro e gradiente. O que muda é que a regra passa a cobrir todo o `frontend/` e a permitir vidro em um único arquivo, com forma controlada.

**Escopo da leitura:** todo `.css`; todo `<style>` e atributo `style` em `.html`; todo `.js`; todo `.svg`. Comentários CSS saem antes da análise. A leitura de CSS conta chaves para saber dentro de que bloco cada regra está; expressão regular solta não basta. Cor é procurada só em valor de CSS e em `fill`, `stroke`, `stop-color`, `style` e `content` de `theme-color`: um link como `#i-gravar` não é cor.

| Regra | Passa | Falha |
| --- | --- | --- |
| **G1 Lugar** | `backdrop-filter` ou `-webkit-backdrop-filter` em `glass.css` | Em qualquer outro CSS, `<style>`, atributo `style` ou JS (inclui `backdropFilter`, `webkitBackdropFilter` e o nome da propriedade em texto). Exceção única: valor `none` em `print.css` |
| **G2 Condição** | Valor diferente de `none` só dentro do `@supports` da forma acima | Fora do `@supports`, ou em `@supports` com outra condição |
| **G3 Seletor** | Vidro só em `:root[data-glass="on"]` seguido de `.glass`, `.glass-dark` ou `.glass-sheet` | Outra classe, elemento, descendente, pseudoelemento ou falta da permissão |
| **G4 Base opaca** | As três classes têm, fora de qualquer bloco, `background` com `--bg-snow` ou `--bg-void` conforme a tabela | Base ausente, translúcida, com token trocado ou declarada depois do `@supports` |
| **G5 Preferências** | Um bloco `@media` com as **três** condições, depois do `@supports`, que devolve às três classes fundo opaco e zera desfoque e sombra | Bloco ausente, incompleto, antes do `@supports` ou com classe esquecida |
| **G6 Impressão** | `print.css` anula fundo, desfoque e sombra das três classes | Qualquer uma ausente |
| **G7 Limites** | Tokens com alfa ≥ 0,80 nas barras e ≥ 0,92 na folha; desfoque ≤ 20 px, e ≤ 14 px até 768 px | Fora do limite, ou valor escrito direto em vez do token |
| **G8 Quem usa a classe** | HTML: `glass-dark` só em `nav.tab-bar`; `glass-sheet` em todo `<dialog>` e só nele. JS: `glass` só na mesma string de `editor-sticky-bar` ou `audio-player` | Classe em outro elemento, `<dialog>` sem ela ou `classList.add("glass")` solto |
| **G9 Movimento** | `transition` e `animation` com propriedades nomeadas | `backdrop-filter`, `filter` ou `all` em `transition`; desfoque em `@keyframes` |
| **G10 Gradiente** | Nenhum | `linear-`, `radial-` ou `conic-gradient(`, com ou sem `repeating-` e prefixo, em qualquer arquivo; `<linearGradient>` ou `<radialGradient>` em HTML, SVG ou JS |
| **G11 Paleta** | Cor literal formada pelas cores de `tokens.css`, por `#FFFFFF` ou por preto, com qualquer alfa; `transparent`, `currentColor` e cores de sistema em `forced-colors` | Qualquer outra cor, inclusive quente; `hsl(`, `lab(`, `lch(`, `oklab(`, `oklch(`, `color(` e `color-mix(`, que esconderiam uma cor nova |
| **G12 Vermelho** | Só por token, em gravação, erro, "Falhou" e `.btn-danger` | Valor vermelho literal fora de `tokens.css`, ou vermelho em regra de `glass.css` |
| **G13 Sombra** | `.capture-tile` como hoje; `--shadow-card` em `.card`; `--shadow-float` em `glass.css` | Outro `box-shadow` diferente de `none`. A checagem atual só confirma que `.capture-tile` tem sombra; esta passa a provar a restrição |

**Como se prova a alternativa opaca, em três camadas:**

1. **Texto (E):** G2 a G6 mostram que a alternativa está escrita e na ordem certa.
2. **Defeito proposital (M):** o script ganha o parâmetro opcional `-FrontendRoot`, com o valor atual como padrão. O teste copia `frontend/`, estraga **uma** coisa por vez e exige saída diferente de zero com o código da regra na mensagem. A cópia sem defeito precisa passar. Mutantes obrigatórios:

   | # | Defeito | Regra |
   | --- | --- | --- |
   | 1 | Remover a base opaca de uma classe | G4 |
   | 2 | Tirar o vidro de dentro do `@supports` | G2 |
   | 3, 4, 5 | Remover `prefers-reduced-transparency`, `prefers-contrast` e `forced-colors`, um por vez | G5 |
   | 6 | Mover o bloco de preferências para antes do `@supports` | G5 |
   | 7 | Tirar `:root[data-glass="on"]` de um seletor | G3 |
   | 8 | Vidro em `.card`, dentro de `glass.css` | G3 |
   | 9, 10, 11 | Vidro em `app.css`, no `<style>` do `index.html` e por `style.backdropFilter` em JS | G1 |
   | 12 | Classe `glass` em um card criado por JS | G8 |
   | 13 | Alfa 0,70 na barra | G7 |
   | 14 | Desfoque de 20 px no celular | G7 |
   | 15 | `transition: all` em `.glass` | G9 |
   | 16, 17 | `conic-gradient` em `tokens.css` e `<linearGradient>` em SVG | G10 |
   | 18, 19 | Cor quente `#F3EEE4` em `print.css` e a mesma cor em `rgb()` | G11 |
   | 20 | Texto vermelho em `.glass` | G12 |
   | 21 | Remover a anulação em `print.css` | G6 |
   | 22 | Um `<dialog>` novo sem `glass-sheet` | G8 |
   | 23 | Comentário CSS com `backdrop-filter`: **deve passar** | sem falso positivo |

3. **Resultado (N):** o navegador abre o app e lê a cor computada das superfícies.
   - Preferência ligada: a página de teste troca por `all` o `media.mediaText` do bloco de preferências, e o fundo precisa virar opaco. Assim se prova o resultado da cascata sem depender do sistema da máquina.
   - Sem suporte: a página de teste remove a regra `@supports` com `deleteRule`.
   - Contraste alto e cores forçadas: Edge com `--force-high-contrast`.
   - Opção própria: acionar o controle em Ajustes e recarregar.

> **Conferido em 23/12/2026** em uma página mínima, com Edge 159 sem janela: as três técnicas funcionam. A opção `--force-prefers-reduced-transparency` foi testada e **não** tem efeito, por isso não é usada. O navegador sem janela herda a preferência de movimento do Windows; os testes de movimento precisam forçar os dois estados.

### Preferência "Reduzir transparência"

| Item | Contrato |
| --- | --- |
| Módulo | `preferences.js`: `initPreferences()`, `getReduceTransparency()`, `setReduceTransparency(value)` |
| Guarda | `localStorage["cras_reduce_transparency"]`: `"1"` ligada; chave removida quando desligada |
| Padrão | Desligada. O sistema continua mandando por conta própria |
| Falha do `localStorage` | Vale durante a visita, sem erro na tela, como já acontece com o endereço da API |
| Efeito | Liga: remove `data-glass`. Desliga: `data-glass="on"` |
| Controle | Caixa de seleção nativa em Ajustes, seção Aparência, com a dica "Deixa barras e janelas opacas neste aparelho." |
| Alcance | Só o aparelho. Não vai ao servidor, à exportação nem ao log |

`tests/unit/test_frontend_wave3_progress.py` hoje aceita `localStorage` só em `api.js`, com uma chave. A garantia que ele protege é "nenhum dado de reunião no navegador" e ela **não muda**: o teste passa a exigir a lista fechada de dois pares (`api.js` com `cras_api_base` e `preferences.js` com `cras_reduce_transparency`), a gravar apenas o literal `"1"` na segunda e a manter o veto a `sessionStorage`, `indexedDB` e `document.cookie`. `Docs/PRIVACY.md` passa a listar a chave.

### Navegação

| | Celular, até 768 px | Desktop, a partir de 769 px |
| --- | --- | --- |
| Forma | Cápsula fixa embaixo, 64 px, 16 px de cada lado, `bottom: max(12px, env(safe-area-inset-bottom))` | Barra fixa no topo, 64 px, largura total |
| Item | Ícone 24 px sobre texto 12 px | Texto 15 px em cápsula |
| Ativa | Cápsula `#F2F5F7` com texto `#0F1113` e `aria-current="page"` | Igual |
| Cabeçalho | Marca e status opacos, até 56 px, rolam com a página | Marca e status ficam sobre a barra, sem fundo próprio |

- **Uma superfície só.** O vidro é sempre do `<nav class="tab-bar">`. No desktop o `<header>` é posto por cima dele, transparente, e deixa os cliques passarem, menos nos próprios controles. O `<nav>` não muda de lugar no HTML.
- **Espaço:** no celular, recuo final de 104 px e `scroll-padding-bottom: 96px`. No desktop, `scroll-padding-top` de 80 px, e o player para logo abaixo da barra.
- **Some** (`display: none`, fora da ordem do Tab) no celular em dois casos: editor aberto ou teclado aberto. No desktop continua visível.
- **Janela muito baixa ou estreita** (altura abaixo de 480 px ou largura abaixo de 320 px): a navegação deixa de ser fixa, volta para o fluxo logo abaixo do cabeçalho, opaca, e quebra em duas linhas se precisar. Cobre zoom de 200% e celular deitado. Quatro abas em 195 px teriam cerca de 40 px cada e não cumpririam o alvo.
- O anel de foco usa `#F2F5F7` na navegação, inclusive na aba ativa: a cor do texto da cápsula seria escura sobre vidro escuro.

### Teclado do celular

`viewport.js` calcula, com `visualViewport`:

```text
ocupado = escala == 1 ? max(0, innerHeight - vv.height - vv.offsetTop) : 0
aberto  = ocupado >= 120 E o foco está em campo de texto
```

Quando aberto, a raiz recebe `data-keyboard="open"` e `--keyboard-inset: <ocupado>px`. A barra do editor usa esse valor como `bottom`; sem ele, no iPhone e no Chrome para Android ela ficaria atrás do teclado, porque ali o teclado não encolhe a área de layout. A escala evita confundir zoom de pinça com teclado. Sem `visualViewport`, nada muda em relação a hoje.

O cálculo é uma função pura, testada com números (U/N). O comportamento com teclado de verdade é H.

### Botões

| Tipo | Classe | Altura | Regra |
| --- | --- | --- | --- |
| Principal | `.btn-primary` | 56 px | Um por bloco visível |
| Secundário | `.btn-secondary` | 48 px | Fundo `rgba(15, 17, 19, .08)`, texto `#0F1113`, sem borda; com contraste alto ganha borda |
| Discreto | `.btn-tertiary`, `.btn-tertiary-danger` | 44 px | Só texto, ou ícone com texto |
| Confirmação de exclusão | `.btn-danger` | 56 px | Só no `confirm-dialog`, só para exclusão definitiva |

- **Exceções aos 56 px**, por item do próprio intent: "Buscar" dentro do campo (44), "Salvar ata" na barra do editor (48), "Tentar de novo" no banner (44) e tocar/pausar do player (44).
- A partir de 769 px: largura pelo texto, entre 160 e 320 px, à direita em formulários.
- Desabilitado: texto `#43494F` sobre o fundo secundário (6,28:1 no pior card), sem reduzir opacidade.
- `confirmWithDialog` recebe `tone: "danger"`; ao fechar, a classe, o ícone e o rótulo voltam ao padrão. Só `handleDelete` usa esse valor. Substituir a ata (`DC-17`, `replaceMinutesPrompt` da `F2`) **não** usa vermelho: a decisão do André cobre a exclusão definitiva.

### Diálogos

São **seis**, não quatro: consentimento, confirmação, pareamento, conexão, exemplo (Onda 4) e aviso da IA (`F1`). Todos recebem `glass-sheet`.

- Ordem no HTML: "Cancelar" e depois o principal. No desktop, a leitura é essa. No celular, `column-reverse` põe o principal em cima. A ordem do Tab continua a do HTML.
- Celular: largura total, colado embaixo, raio de 32 px só no topo, recuo inferior com área segura. Desktop: central, 32 px em todos os cantos.
- `max-height: 90dvh`, com rolagem só no miolo; título e botões ficam visíveis.
- Fundo escurecido a 0,48, **sem** desfoque: `::backdrop` não é superfície de vidro.
- O aviso de envio à IA fica em card opaco dentro da folha. O visual não toca nos textos de `ai-text.js`, que são guardados por hash.

**Aviso de gravação:** aviso, linha da IA quando houver, confirmação obrigatória, "Detalhes (opcional)" fechado e botões. O botão apagado explica: "Marque a confirmação para começar.", ligado por `aria-describedby`. As funções que travam o início não mudam.

### Telas

| Tela | Contrato |
| --- | --- |
| **Reunião pronta** | Celular: linha 1 "Compartilhar"; linha 2 "Copiar", "Editar" e "Mais". "Mais" é um `<details>` com "Baixar arquivo de texto", "Imprimir / PDF" e "Incluir a transcrição". Com a transcrição incluída, etiqueta "Com transcrição" junto do botão que será usado. Sem `navigator.share`, "Copiar texto" ocupa a linha 1, como hoje. Desktop: tudo em uma linha, "Copiar texto" principal |
| **Ações da ata** | Tela em três linhas; impressão mantém a frase atual em elemento só de impressão. O texto copiado vem de `/export`, no servidor, e não passa pela tela |
| **Player** | `[tocar/pausar 44] [range] [tempo]` quando couber. Caso contrário, o tempo inteiro ocupa uma linha própria abaixo dos controles. O `<input type="range">` se chama "Posição do áudio", com `aria-valuetext` em minutos e segundos. Setas continuam em 5 s e Page Up/Down em 30 s. O erro abre após o conjunto, em caixa opaca. Sem erro, o player inteiro mede de 64 a 72 px |
| **Falantes** | Por falante: "Ouvir" no primeiro trecho e a primeira frase em uma linha com corte visual no fim. Abaixo de 320 px de viewport, a frase usa a largura disponível sob o botão, inclusive em “Pausar”. "Ouvir" vira "Pausar" enquanto toca, porque o player pode estar no acordeão fechado e ninguém pode ficar sem controle do som. "Salvar nomes" fica ativo só quando algum nome difere do salvo |
| **Histórico** | Um card com linhas; cada mês é um título (`Dezembro de 2026`, no fuso do aparelho). Ao carregar mais, o mês que continua não se repete. Link e "Excluir" são irmãos, nunca um dentro do outro |
| **Gravar** | Antes do arquivo: formatos e "Escolher arquivo de áudio". Depois: nome do arquivo, título, participantes e "Enviar arquivo". "Importar áudio" continua principal (CA-34.1) |
| **Gravando** | Bloco opaco `#07080A`, `font-variant-numeric: tabular-nums`; "Descartar gravação" separada das demais por pelo menos 24 px |
| **Processando** | Percentual em 40 px só quando existir. A região anunciada fala a etapa, não cada ponto percentual |
| **Falha e sem fala** | Um aviso com ícone, sobre `#F2F5F7`. O título da tela não repete a frase |
| **Ajustes** | Três seções: Aparência, Conexão e Ata com IA. Reaproveita a tela e a rota `configuracoes` da `F1`; não cria outra |
| **Privacidade** | Card "Suas reuniões ficam no seu PC." seguido de quatro cards. Com a IA ligada, o primeiro card inclui a frase de envio já aprovada em F1/F2, para a promessa não ficar falsa. "Detalhes técnicos" recebe espaço livre em GB inteiros (1 GB = 1.024 MB), motor e o nome do guia |

### V16: onde está o código (emenda G1 da DC-22, #115)

- **Onde o código aparece.** `scripts/start-local.ps1:193` imprime o código no bloco `CODIGO DE PAREAMENTO` da janela em que o script foi iniciado no PC (o terminal), quando o app é aberto para o celular (`-ExposeTailscale` ou `-ExposeLan`). Ele não aparece na janela do Cras Atas. Logo, "a janela em que você iniciou o Cras Atas" é a janela do PC em que o app foi iniciado, não a janela do app.
- **Diálogo de pareamento.** Título "Conectar este celular". Texto exato do intent: "No PC, procure o código na janela em que você iniciou o Cras Atas. Digite o código aqui." O botão mostra e esconde o código (`CA-DC22.2`), o erro fica logo abaixo do campo (`CA-DC22.3`) e o restante do fluxo mantém o verbo "conectar".
- **Mensagens de recuperação.** O campo vazio, o código incorreto e o aviso de aparelho ainda não conectado usam a mesma indicação de onde está o código, em palavras do dia a dia. Nenhuma delas aponta "a janela do cras.atas" nem usa jargão de linha de comando ("terminal", "console", "prompt", "token", "script", "variável"). As frases exatas ficam no G3.
- **Os dois caminhos continuam.** A conexão por código manual, sem QR, precisa funcionar sozinha, e a conexão por QR continua disponível. O código é senha: não vai para log, URL, armazenamento local nem evidência.
- **Prova no G4 (`CA-DC22.5`).** Em um segundo aparelho real, seguindo apenas o texto do diálogo e das mensagens de recuperação, localizar e usar o código no PC sem usar o QR e concluir a conexão. Depois, conectar também por QR. Registrar aparelho, versão, resultado e se o texto bastou, sem expor o código.
- **Reflexos no G3.** O plano (§V16 e tabela "Textos que mudam"), os critérios e o `spec-kit.yaml` trocam "na janela do cras.atas" pela indicação do intent, alinham as mensagens de recuperação e a lista fechada de testes que podem mudar; a verificação da V16 passa a cobrir diálogo, recuperação e os dois caminhos no segundo aparelho. O código e os testes só mudam na retomada do G4, depois do G3 mergeado.

### V14 em janela estreita (decisão de André, #115)

- **DC-30.** Compare a largura interna disponível, descontados bordas e recuos, com a soma de dois alvos de 44 px, ambos os espaços entre itens e a largura natural do texto atual completo na fonte original. Na igualdade ou acima, mantenha tudo em uma linha, tempo à direita. Abaixo, mantenha botão e barra juntos e mova apenas o relógio. Reavalie ao redimensionar e ao mudar o tempo. Preserve fontes, foco, ordem de teclado e leitura. Com erro, mantenha o alerta e a ação de tentar novamente acessíveis, sem encobrir a fala focada (#99 e #100).
- **Prova de RNF-06.** Em `longa` com 7.200 s, acione End em “Posição do áudio”. Em 195×422 (180 px úteis), confira que `02:00:00 / 02:00:00` forma uma única linha de texto dentro do player, abaixo dos dois alvos. Meça os retângulos do texto e dos controles, sem corte ou sobreposição. Repita imediatamente dos dois lados da transição, em 320×640, 375×812 e 640×400. Confira também o erro real e o foco. Emulação por viewport não substitui zoom nativo de 200% nem testes em aparelho.
- **DC-31.** Em 195×422, abra Participantes com a transcrição fechada. Nas três prévias de `longa`, confira a primeira palavra inteira abaixo de “Ouvir”, com espaço para as reticências quando houver corte. Meça o texto visível na fonte original. Preserve a frase no DOM e o acesso ao botão. Nas duas provas, exija zero rolagem lateral.

### Ícones

Um conjunto de `<symbol>` embutido no `index.html`, usado por `<use href="#i-nome">` no HTML e no JS (criado com `createElementNS`). É da mesma página, então a CSP não muda e não há pedido de rede. Sempre `aria-hidden="true"` e com texto ao lado, ou `aria-label` no botão. Lista: gravar, histórico, privacidade, ajustes, compartilhar, copiar, editar, mais, lixeira, tocar, pausar, seta, aviso, ok, lupa e limpar.

### Impressão

`print.css` anula vidro, sombra e raio e esconde navegação, barras, player, ícones e botões. O `<style>` de impressão hoje embutido no `index.html` vai junto para `print.css`.

### Cache do aplicativo

`glass.css`, `preferences.js` e `viewport.js` entram na lista de `sw.js`. Toda fatia que muda essa lista muda também o número do cache, sempre para o próximo livre depois do sync. Número já publicado, mesmo revertido, nunca volta.

## Rastreio DC-01 a DC-36

Os 34 itens de dentro têm requisito, critério e medida. DC-05 e DC-17 são da Onda 4. Todos os critérios valem junto com os RNFs.

| DC | RF | Critério de aceite | Medida |
| --- | --- | --- | --- |
| **DC-01** Regra e checagem | RF-01 | `CA-DC01.1` G1 a G13 passam no `frontend/` final. `CA-DC01.2` Os 22 mutantes com defeito falham com o código certo e o mutante 23 passa. `CA-DC01.3` Os vetos atuais sobre `app.css` continuam no script e no teste | E, M |
| **DC-02** Tokens | RF-02 | `CA-DC02.1` Valor computado: botão 28 px, card 24 px, campo 14 px. `CA-DC02.2` Tokens da seção 2.3 da crítica presentes. `CA-DC02.3` Os 12 valores de cor idênticos | E, N |
| **DC-03** Texto de exemplo | RF-03 | `CA-DC03.1` `::placeholder` com `#43494F` e opacidade 1, ≥ 4,5:1 na busca e em Conexão (calculado: 8,32:1) | N |
| **DC-04** Vidro e alternativas | RF-04, RF-05 | `CA-DC04.1` Cada uma das três preferências, a falta de suporte e a opção própria deixam **todas** as superfícies opacas. `CA-DC04.2` Texto sobre vidro ≥ 4,5:1 com branco e preto atrás. `CA-DC04.3` Sem JavaScript, nada é translúcido | E, M, N |
| **DC-05** Fontes | RF-28 | **Dependência da Onda 4** (#36). Aqui só se confere que, depois do sync, `document.fonts.check()` é verdadeiro para as três e a marca usa Cinzel Decorative | N, teste da Onda 4 |
| **DC-06** Navegação | RF-06 | `CA-DC06.1` Em 320, 375 e 1265 px, itens ≥ 44 px, sem texto cortado e sem rolagem lateral. `CA-DC06.2` No fim de cada rota, o último controle fica inteiro acima da barra. `CA-DC06.3` Percorrendo toda a página com Tab, nenhum foco fica atrás da barra. `CA-DC06.4` No celular, com editor ou teclado aberto, ela sai da tela e do Tab. `CA-DC06.5` Abaixo de 480 px de altura ou 320 de largura, fica no fluxo e opaca. `CA-DC06.6` O `<nav>` está no mesmo ponto do HTML | N; H para teclado real |
| **DC-07** Títulos | RF-07 | `CA-DC07.1` Tela 30 px (celular) e 40 px (desktop), interno 24 px, H3 18 px. `CA-DC07.2` Nenhum nível pulado em nenhuma rota. `CA-DC07.3` Seção em acordeão sem título repetido e com `aria-labelledby` para o cabeçalho | N |
| **DC-08** Rodapé | RF-08 | `CA-DC08.1` Altura 0 em 375 px. `CA-DC08.2` 40 px em 1265 px, texto `#43494F` e link para Privacidade. `CA-DC08.3` A informação está em Privacidade | N |
| **DC-09** Impressão | RF-09 | `CA-DC09.1` Com as regras de impressão ativas: fundo branco, sem desfoque nem sombra, raio 0 e texto preto. `CA-DC09.2` Barras, botões e ícones não aparecem. `CA-DC09.3` PDF de `curta` e `longa`, com e sem transcrição | E, N; H no PDF |
| **DC-10** Botões | RF-10 | `CA-DC10.1` Alturas 56/48/44, com as exceções listadas. `CA-DC10.2` No máximo um principal por bloco. `CA-DC10.3` Em 1265 px, nenhum botão acima de 320 px nem abaixo de 160 px, salvo discretos, botões dentro de barra ou campo e textos menores em linha. `CA-DC10.4` Desabilitado ≥ 4,5:1 e `opacity: 1` | N |
| **DC-11** Cards e acordeões | RF-11 | `CA-DC11.1` Seta de 20 px visível aberta e fechada. `CA-DC11.2` Enter e Espaço abrem. `CA-DC11.3` Cabeçalho ≥ 56 px, raio 24 px, recuo 20/24 px. `CA-DC11.4` Giro de 90° em 140 ms, ou imediato com movimento reduzido | N |
| **DC-12** Diálogos | RF-12 | `CA-DC12.1` Os **seis** abrem em 320 e 1265 px, com altura ≤ 90dvh e botões visíveis. `CA-DC12.2` Esc fecha onde já fechava e o foco volta a quem abriu. `CA-DC12.3` No celular o principal fica acima de "Cancelar"; no desktop, "Cancelar" à esquerda. `CA-DC12.4` Fundo a 0,48, sem desfoque | N |
| **DC-13** Ícones | RF-14 | `CA-DC13.1` Nenhum pedido fora da origem. `CA-DC13.2` Todo controle com ícone tem nome acessível. `CA-DC13.3` 24 px, traço 1,75, `currentColor` | E, N |
| **DC-14** Etiquetas | RF-15 | `CA-DC14.1` 28 px, 14 px, raio total. `CA-DC14.2` Cada estado tem par ícone e texto único. `CA-DC14.3` Vermelho só em "Falhou". `CA-DC14.4` Não é botão, não recebe foco e não tem cursor de clique. `CA-DC14.5` Os cinco são distinguíveis em tons de cinza | N; H para 14.5 |
| **DC-15** Moldura no título | RF-07 | `CA-DC15.1` Título com foco programático: `outline-style: none`. `CA-DC15.2` Controles mantêm anel de 2 px com 4 px de recuo. `CA-DC15.3` A regra geral `:focus-visible` continua checada na CI | E, N |
| **DC-16** Movimento | RF-16 | `CA-DC16.1` Diálogo e aba em 240 ms; toque com escala 0,98 em 140 ms. `CA-DC16.2` Só `opacity` e `transform`. `CA-DC16.3` Imediato com movimento reduzido | E, N |
| **DC-17** Confirmar substituição | RF-28 | **Dependência da Onda 4** (#101, RF-11/D8). `CA-DC17.1` a `CA-DC17.6` de lá continuam passando depois do visual | N, teste da Onda 4 |
| **DC-18** Reunião concluída | RF-17 | `CA-DC18.1` "Resumo executivo" começa até 500 px em `curta` e 560 px em `longa`. `CA-DC18.2` Linhas de 56 e 48 px. `CA-DC18.3` "Mais" abre com teclado e contém os três itens. `CA-DC18.4` Etiqueta "Com transcrição" segue a caixa. `CA-DC18.5` Desktop em uma linha | N |
| **DC-19** Exclusão | RF-13 | `CA-DC19.1` Fundo `#9E2F1B`, texto `#F2F5F7`, 6,67:1, lixeira. `CA-DC19.2` Foco em "Cancelar"; Enter logo ao abrir cancela e nenhuma exclusão é enviada. `CA-DC19.3` Depois de fechar, outro uso do diálogo não é vermelho | N |
| **DC-20** Busca | RF-22 | `CA-DC20.1` Primeira reunião até 300 px. `CA-DC20.2` Campo 56 px, "Buscar" 44 px dentro. `CA-DC20.3` Contagem 16 px abaixo. `CA-DC20.4` "Limpar" em `#43494F`, com nome. `CA-DC20.5` Enter e botão buscam | N |
| **DC-21** Conexão | RF-24 | `CA-DC21.1` Nenhum "origem", "tailnet" ou `Docs/` no texto visível. `CA-DC21.2` "Servidor em uso: este computador (padrão)" e a dica da crítica. `CA-DC21.3` Testar e salvar, Fechar e Voltar ao padrão com os três tipos | N, U |
| **DC-22** Pareamento | RF-24 | `CA-DC22.1` Título e texto do intent ("No PC, procure o código na janela em que você iniciou o Cras Atas. Digite o código aqui."); as mensagens de recuperação do código (campo vazio, código incorreto e aparelho ainda não conectado) repetem a mesma indicação, sem jargão e sem apontar a janela do app. `CA-DC22.2` Botão mostra e esconde o código, com `aria-pressed`. `CA-DC22.3` Erro logo abaixo do campo, ligado por `aria-describedby`. `CA-DC22.4` Nenhum "parear" ou "terminal" no texto visível. `CA-DC22.5` Em segundo aparelho real, localizar e usar o código seguindo o texto, sem usar o QR, e conectar também por QR, sem expor o código na evidência | N, U; H para 22.5 |
| **DC-23** Aviso de gravação | RF-23 | `CA-DC23.1` Ordem do design. `CA-DC23.2` ≤ 480 px sem a linha da IA. `CA-DC23.3` Com a linha da IA, confirmação e "Iniciar gravação" visíveis sem rolar em 375 x 667. `CA-DC23.4` Sem a marca não inicia por clique, Enter ou script de teste | N |
| **DC-24** Editor | RF-21 | `CA-DC24.1` Barra ≤ 80 px sem área segura, dois botões de 48 px lado a lado. `CA-DC24.2` Com `--keyboard-inset` simulado, a barra sobe o mesmo valor e o último campo cabe inteiro acima dela. `CA-DC24.3` Igual com teclado real | N; H para 24.3 |
| **DC-25** Sem conexão | RF-24 | `CA-DC25.1` ≤ 150 px, opaco. `CA-DC25.2` Textos do intent, `role="alert"` mantido. `CA-DC25.3` Etiqueta do topo muda junto. `CA-DC25.4` A regra de foco da Onda 3 continua | N |
| **DC-26** Gravando | RF-23 | `CA-DC26.1` Fundo opaco, raio 32 px, tempo 56 px com algarismos fixos. `CA-DC26.2` Ponto e texto "Gravando" sempre juntos. `CA-DC26.3` Sem piscar com movimento reduzido. `CA-DC26.4` Fluxo com áudio fictício | N; H para 26.4 |
| **DC-27** Gravar | RF-23 | `CA-DC27.1` CA-34.1 preservado. `CA-DC27.2` Sem arquivo, nenhum campo visível. `CA-DC27.3` Mesmo número de passos até enviar. `CA-DC27.4` Trocar o arquivo não apaga título e participantes digitados | N |
| **DC-28** Lista | RF-22 | `CA-DC28.1` Linhas ≥ 72 px, um card, grupos por mês corretos ao carregar mais. `CA-DC28.2` "Excluir" 44 px, a ≥ 12 px do link. `CA-DC28.3` Clique em qualquer ponto do link nunca abre a exclusão. `CA-DC28.4` Nome "Excluir definitivamente: título" | N |
| **DC-29** Ações | RF-18 | `CA-DC29.1` Três linhas; tempo ≥ 44 px, sem parênteses e nunca sozinho em outra linha a 375 px. `CA-DC29.2` Texto copiado e exportação iguais byte a byte aos de antes. `CA-DC29.3` Frase impressa igual à atual | N, U |
| **DC-30** Player | RF-19 | `CA-DC30.1` 64 a 72 px sem erro, inclusive com relógio em linha própria. Aplicar a transição e a prova de End da V14. `CA-DC30.2` `range` nomeado, trilho 6 px, ponto 20 px, alvo 44 px. `CA-DC30.3` Arrastar, tocar, setas (5 s) e Page Up/Down (30 s) movem o áudio. `CA-DC30.4` Fala tocada visível abaixo do player. `CA-DC30.5` Critérios de #99 e #100 passam | N; H com leitor de tela |
| **DC-31** Falantes | RF-20 | `CA-DC31.1` Em `longa`, nomear os 3 com a transcrição fechada e conferir as três primeiras palavras (uma por prévia) conforme a prova da V14. `CA-DC31.2` "Ouvir" toca o primeiro trecho e vira "Pausar". `CA-DC31.3` "Salvar nomes" inativo sem mudança e de novo após salvar. `CA-DC31.4` Nome digitado sobrevive à reconexão | N |
| **DC-32** Ajustes | RF-05, RF-26 | `CA-DC32.1` Quatro abas em 320 px sem corte. `CA-DC32.2` As três seções, na mesma rota da `F1`. `CA-DC32.3` A opção persiste ao recarregar e deixa tudo opaco. `CA-DC32.4` Aviso da IA em card opaco ≥ 4,5:1, desmarcado ao abrir. `CA-DC32.5` Origem da ata como texto junto da data. `CA-DC32.6` Testes de F1/F2 passam sem mudança de comportamento | N, U |
| **DC-33** Processando | RF-25 | `CA-DC33.1` "45%" em 40 px, etapa ao lado, barra 12 px arredondada. `CA-DC33.2` "Voltar ao histórico" presente. `CA-DC33.3` Só a mudança de etapa é anunciada | N; H com leitor de tela |
| **DC-34** Falha e sem fala | RF-25 | `CA-DC34.1` Frase do problema aparece uma vez. `CA-DC34.2` Textos do intent. `CA-DC34.3` Vermelho 6,67:1, sobre `#F2F5F7`. `CA-DC34.4` Botões atuais presentes | N, U |
| **DC-35** Busca sem resultado | RF-22 | `CA-DC35.1` Texto do intent e "Limpar busca". `CA-DC35.2` Devolve as 23 reuniões e o foco ao campo | N |
| **DC-36** Privacidade | RF-27 | `CA-DC36.1` Card de abertura inteiro sem rolar em 375 px. `CA-DC36.2` Quatro cards; "Detalhes técnicos" fechado; 374.583 MB aparece como "366 GB livres". `CA-DC36.3` Lista de informações de antes e depois, sem perda. `CA-DC36.4` Com a IA ligada, a promessa vem com a frase de envio | N, U; H para 36.3 |

## Matriz de testes

### Automático, em cada PR

| Bloco | Arquivo | Prova |
| --- | --- | --- |
| Regra do vidro | `scripts/verify-frontend-static.ps1` | G1 a G13, em `shell` e `all` |
| Mutantes | `tests/unit/test_frontend_glass_rule.py` (novo) | 23 casos |
| Preferência e teclado | `tests/unit/test_frontend_preferences.py` (novo) | Contratos de `preferences.js` e `viewport.js` |
| Navegador | `tests/integration/test_frontend_visual_browser.py` (novo), com o `browser_harness.py` da Onda 4 | Medidas, contraste, alternativas, foco e alvos |
| Cache | `tests/unit/test_frontend_shell_cache.py` | Lista e número novos |

O teste de navegador percorre as rotas em `320 x 640`, `375 x 812`, `1265 x 800`, `640 x 400` e `195 x 422`. Em CI, a falta de navegador é falha, não teste pulado, como já decidido na Onda 4.

### Testes existentes que mudam

Nenhum pode perder garantia. O PR de cada fatia mostra, para cada teste alterado, a garantia antes e depois.

| Arquivo | O que muda | O que não pode sumir |
| --- | --- | --- |
| `test_frontend_wave2_css.py` | Seletores de etiqueta, barras, "Mais" e linha do histórico | Veto a vidro e gradiente em `app.css`, foco, movimento, área segura, barra do editor fixa |
| `test_frontend_wave2_layout.py` | Botões em duas linhas, "Mais", editor, `<style>` que sai do HTML | Ordem entregável primeiro, rótulos claros, sincronia da caixa de transcrição, impressão |
| `test_frontend_wave2_safety.py` | Marcação do histórico, aviso de falha, Privacidade | Exclusão confirmada, uma ação por estado, cache |
| `test_frontend_wave3_capture.py` | Ordem do aviso, campos depois do arquivo, textos do banner | Trava de consentimento, CA-34.1, foco preservado, nomes após reconexão |
| `test_frontend_wave3_player.py`, `test_frontend_wave3_transcript.py` | `role="slider"` vira `range` nativo; botão de tempo | Passos de 5 e 30 s, `touch-action`, sem dado guardado, posição sob a barra, impressão do tempo |
| `test_frontend_wave3_progress.py` | Lista fechada de duas chaves | Nenhum dado de reunião no navegador |
| `test_frontend_wave3_integration.py` | Diálogos e botões novos | IDs únicos, controles que dependem do servidor |
| `test_frontend_static_and_contracts.py` | Tokens novos | 12 cores, API, exportação, DOM seguro |

### Manual, no G4

| Aparelho e navegador | O que conferir |
| --- | --- |
| **Android intermediário, Chrome** | Desempenho; teclado no editor; toque; rolagem; TalkBack em navegação, player e processamento; gravação com áudio fictício; app instalado na tela inicial |
| **iPhone, Safari** | Vidro com prefixo; área segura; teclado no editor; opção própria; VoiceOver no player (ajuste por gesto); app instalado |
| **Windows, Edge** | Zoom real de 200%; tema de contraste; teclado em todas as telas e seis diálogos; Narrador ou NVDA; PDF de `curta` e `longa`; dois tons atrás do vidro |
| **Windows, Firefox** | Tela completa, com vidro ou opaca; `range`; impressão |
| **Segundo aparelho** | Seguindo o texto do diálogo e das mensagens de recuperação, localizar e usar o código no PC sem usar o QR e conectar; conectar também por QR; registrar sem expor o código; rede desligada e religada |

O registro diz aparelho, versão, resultado e medida. Sem captura, nome de aparelho pessoal, endereço ou dado real. O que não puder ser testado entra como **não testado**, nunca como aprovado.

## Ordem de entrada e sync

```mermaid
flowchart LR
  O4[Onda 4 completa<br/>W0 a W6, G4 aprovado] --> S1[Sync da Onda 4 em<br/>sandbox/ata-ia-assinatura]
  S1 --> F[F1 e F2 mergeadas]
  F --> S2[Um sync em<br/>sandbox/visual-liquid-glass]
  S2 --> CI[CI ligado nesta sandbox<br/>e bateria completa verde]
  CI --> V[Primeira fatia do visual]
```

1. **Nenhuma fatia começa** antes de Onda 4, F1 e F2 estarem mergeadas nas próprias sandboxes.
2. **Um sync só.** O plano da Ata com IA já traz a Onda 4 para `sandbox/ata-ia-assinatura` antes da `F2`. Depois da `F2`, essa sandbox contém tudo. Trazer a Onda 4 direto repetiria os mesmos conflitos.
3. **Conferir antes:** `git merge-base --is-ancestor <head da Onda 4> origin/sandbox/ata-ia-assinatura` precisa sair com 0. Se não sair, o sync espera.
4. **Fazer:** branch `integ/visual-ata-ia-sync-<data>`, a partir de `sandbox/visual-liquid-glass`, com `git merge --no-ff origin/sandbox/ata-ia-assinatura`. PR próprio, sem código do visual junto.
5. **Conflitos esperados:** só `Docs/STATE.md` e `intent/BACKLOG.md`, porque esta sandbox tem apenas documentos. Conflito em código significa que algo entrou fora de ordem: parar e avisar o Maestro.
6. **Depois:** suíte completa, checagem estática `all`, higiene e os testes de navegador da Onda 4. O head vira a base da primeira fatia.
7. **CI:** `.github/workflows/ci.yml` hoje só cobre `sandbox/mvp-cras-atas` e `sandbox/ata-ia-assinatura`. A **fatia 0** acrescenta esta sandbox. PR de fatia sem CI verde não é revisado.
8. **Se a `F2` ou outra fatia de IA mudar depois do sync:** novo sync entre fatias, nunca com uma fatia que mexe em `app.js` aberta.
9. **Cache:** próximo número livre depois do sync. Hoje `v6` é a base, `v5` é da Onda 4, e `v7` e `v8` estão previstos para F1 e F2; o valor sai do arquivo na hora, não desta lista.

**Ordem sugerida para o plano (G3):** fatia 0; depois DC-01, 02, 03 e 04 juntos, porque a regra sem as superfícies não se prova; DC-13, 10, 14 e 11; DC-07, 15, 16, 08 e 06; DC-12, 19 e 09; e então as telas: DC-18 e 29, DC-30 e 31, DC-24, DC-28, 20 e 35, DC-27, 26 e 23, DC-21, 22 e 25, DC-33 e 34, DC-32 e DC-36. `app.js`, `views.js` e `app.css` formam fila; pouca coisa corre em paralelo.

## Decisões e alternativas descartadas

| # | Decisão | Alternativa descartada e motivo |
| --- | --- | --- |
| **D1** | Vidro só em `glass.css`, três classes, lista fechada ([ADR-0014](../../Docs/adr/0014-vidro-so-na-camada-de-navegacao-com-alternativa-opaca.md)) | Liberar `backdrop-filter` em `app.css` com exceção por seletor: enfraquece o veto atual e deixa a exceção difícil de provar |
| **D2** | A opção própria funciona como permissão (`data-glass="on"`) | Atributo que desliga o vidro: apareceria um lampejo de transparência ao abrir |
| **D3** | Uma implementação da regra, no script, testada por mutantes | Repetir a regra em PowerShell e Python: as duas se separam com o tempo, como já aconteceu com o escopo |
| **D4** | Preferência no aparelho, em `localStorage` | Guardar no servidor: exige API e banco, fora do escopo, e aparelhos diferentes têm necessidades diferentes |
| **D5** | `<input type="range">` nativo no player | Manter o `role="slider"` atual: ele já arrasta e aceita teclado, mas o controle nativo também recebe o gesto de ajuste dos leitores de tela em celular. É o que a DC-30 pede |
| **D6** | Navegação sai da posição fixa em janela muito baixa ou estreita | Cápsula sempre fixa: a 200% de zoom, quatro abas não têm 44 px e cobrem boa parte da tela |
| **D7** | `visualViewport` para o teclado | `interactive-widget` no `viewport`: o Safari do iPhone não atende, e seriam dois comportamentos |
| **D8** | `<symbol>` embutido no `index.html` | Fonte de ícones ou arquivo externo: mais um pedido e pior para leitor de tela |
| **D9** | `<style>` do `index.html` vai para os arquivos CSS | Manter embutido: duas fontes para o mesmo botão e parte da regra fora do lugar natural. A checagem varre o HTML mesmo assim |
| **D10** | Barra de ações da ata não é fixa | Fixar em vidro: seria a terceira superfície junto de navegação e player |
| **D11** | Sem modo escuro e sem nada da seção "Opcional" da crítica | Fora do escopo aprovado |

## Pontos de atenção

1. **O player já arrasta.** A crítica e o intent dizem que ele "só mostra `<progress>`, sem arrastar". O código da Onda 3 já tem controle com `role="slider"`, teclado e arraste. A DC-30 continua valendo pela altura, aparência e controle nativo, mas o trabalho é de **troca sem regressão**, não de função nova.
2. **Três testes de contrato mudam de garantia textual** (vidro, `localStorage`, `role="slider"`). O revisor precisa comparar garantia com garantia, não aceitar "ajustado para passar".
3. **O aviso de gravação é controle de LGPD.** A nova ordem não pode permitir gravar sem a marca. Mesma atenção para aviso da IA, exclusão e pareamento.
4. **"Prazo:" pode rotular algo que não é prazo.** O campo se chama "Prazo ou contexto". O intent aprovou "Prazo: …"; está seguido assim, e a dúvida vai para o Maestro (M4).
5. **Som sem controle.** "Ouvir" toca com o player escondido no acordeão. Por isso o botão vira "Pausar" (CA-DC31.2).
6. **`backdrop-filter` cria novo referencial de posição** para filhos fixos e absolutos. Nada fixo pode morar dentro de barra de vidro; o menu "Mais" está fora por isso também.
7. **Documentos históricos repetem o veto** (specs do MVP, do acesso móvel e da Onda 2, e o `spec-kit.yaml` do MVP). Não são reescritos. A ADR-0014 diz o que vale daqui em diante.
8. **Textos de ajuda ficam desatualizados** com DC-21 e DC-22: `Docs/ACESSO-MOBILE.md` cita "Parear este aparelho" e `Docs/PRIVACY.md` cita "Usar mesma origem (padrão)". A fatia que muda a tela muda o guia. **Emenda G1 da DC-22:** o código é impresso por `scripts/start-local.ps1:193` na janela em que o script foi iniciado no PC, não na janela do app; o texto antigo "na janela do cras.atas" levava ao lugar errado. O diálogo e as mensagens de recuperação passam a usar "na janela em que você iniciou o Cras Atas", como no intent. O G3 alinha as frases e a verificação; o G4 prova o caminho manual sem QR e o QR em segundo aparelho real, sem expor o código.
9. **O visual herda atrasos.** Pela Onda 4, a #100 pode sair da `W5` se faltar tempo. O player do visual não começa sem ela.
10. **Dois erros em `/audio`** vistos no console pela crítica seguem sem causa conhecida. Não são do visual, mas podem confundir o G4 do player.
11. **Nada foi medido no visual novo**, porque ele ainda não existe. Contraste é cálculo, e os limites de desempenho são proposta.

Nenhum conflito com política da casa foi encontrado. A RNF-04 muda por decisão do André, registrada no intent.

## Perguntas abertas do intent

| # | Pergunta | Resposta |
| --- | --- | --- |
| 1 | ADR e checagem | **Respondida:** ADR-0014 e [Regra da checagem](#regra-da-checagem) |
| 2 | Dependências no merge | **Respondida:** Onda 4 inteira, F1 e F2 mergeadas, com conferência de ancestralidade |
| 3 | Nome da aba | **Respondida antes deste G2:** "Ajustes", nascendo na `F1`. A DC-32 não renomeia nada; aplica o visual e acrescenta Aparência e Conexão |
| 4 | Sync e cache | **Respondida:** um sync depois da `F2`, antes da fatia 0; cache no próximo número livre. A data depende das outras frentes e não é estimada aqui |
| 5 | Matriz de G4 | **Respondida** em [Matriz de testes](#matriz-de-testes); os aparelhos disponíveis são **carregados adiante** (A1) |
| 6 | Desempenho | **Respondida** em [Desempenho](#desempenho); a confirmação dos limites é **carregada adiante** para a medida do G4 |
| 7 | Testes e documentos | **Respondida:** tabela de testes que mudam; `Docs/PRIVACY.md` (chave nova e nome do botão), `Docs/ACESSO-MOBILE.md` (nomes da tela) e `README.md` só se citar rótulo alterado |
| 8 | Ordem das fatias | **Respondida** na ordem sugerida; o recorte final é do G3 |

## Decisões abertas

### Do André

Nenhuma trava este G2. As cinco decisões dele já estão no intent e não se reabrem.

| # | Decisão | Quando | Recomendação |
| --- | --- | --- | --- |
| **A1** | Quais aparelhos usar no G4 (um Android intermediário, um iPhone) e quem os opera | Antes do G4 | Usar os dois. Se não houver iPhone, entregar com Safari marcado como **não testado** |
| **A2** | Aceitar o plano B caso o celular reprove no desempenho | Só se reprovar | Aceitar: opaco no celular, vidro no desktop. Não segurar a entrega por efeito visual |

### Do Maestro

| # | Decisão | Recomendação |
| --- | --- | --- |
| **M1** | Risco da frente | **Alto**, pelos motivos da seção seguinte |
| **M2** | Uma entrega ou duas | **Uma.** Promover só a base deixaria telas novas e antigas misturadas |
| **M3** | Quando ligar a CI nesta sandbox | Na fatia 0, depois do sync, para respeitar "código só depois" sem interpretação |
| **M4** | Rótulo do prazo na ação | Manter "Prazo:", como aprovado no intent. Se preferir precisão, "Prazo ou contexto:" custa uma linha e exige ajuste no critério da DC-29 |
| **M5** | Mudança do teste que limita o `localStorage` | Aprovar a lista fechada de duas chaves; a garantia de não guardar dado de reunião continua |
| **M6** | WSJF no `intent/BACKLOG.md` | Pedir ao Produto a troca de esforço `3 (est.)` para `5` e WSJF de `3.67` para `2.20`. O arquivo é do Produto e não foi alterado aqui |

## Risco

**Alto.** A frente não trata dado novo, não muda autenticação, não migra banco e é reversível por `git revert`. Ainda assim, é alto por três motivos:

1. Refaz, de uma vez, as telas que protegem dado pessoal: consentimento de gravação, aviso de envio à IA, pareamento e exclusão definitiva, que não tem volta.
2. Altera uma regra permanente e a checagem automática que a protege.
3. Toca quase todo o frontend, em cima de duas frentes que ainda não terminaram.

| Risco | Chance | Efeito | Como reduz |
| --- | --- | --- | --- |
| Gravar sem confirmação ou excluir por engano | Baixa | Alto | CA-DC23.4, CA-DC19.2 e CA-DC28.3; fatias com Dev sênior e revisão dedicada |
| Checagem nova deixar vidro escapar | Média | Médio | 22 defeitos propositais e veto antigo mantido |
| Leitura ruim sobre vidro | Baixa | Alto | Alfa travado, pior fundo, conteúdo sempre opaco, opção própria |
| Código procurado na janela errada | Média | Médio | Diálogo e recuperação com a indicação do intent e prova manual sem QR em segundo aparelho real (CA-DC22.5) |
| Celular lento | Média | Médio | Limites de projeto, medida comparativa e plano B |
| Teclado cobrir o editor no iPhone | Média | Médio | `--keyboard-inset` e teste em aparelho |
| Teste perder garantia ao ser ajustado | Média | Alto | Tabela de garantias por PR |
| Dependências atrasarem | Alta | Médio | Nada começa antes; um sync só |

**Voltar atrás:** sem mexer em layout, basta `preferences.js` não ligar `data-glass` para o app inteiro ficar opaco. Para desfazer uma fatia, `git revert -m 1 --no-edit <merge>` e número de cache nunca usado.

## Esforço

**5 de 5.** São 34 itens, as telas todas, oito arquivos de teste com garantia a preservar, checagem com leitura de CSS, 23 casos de teste da regra, seis diálogos e conferência em quatro ambientes. A maior parte passa por três arquivos em fila. A prévia de 3 contava o visual, não a prova.

| | Valor | Urgência | Redução de risco | Esforço | WSJF |
| --- | --- | --- | --- | --- | --- |
| Prévia do G1 | 4 | 3 | 4 | 3 (est.) | 3,67 |
| **G2** | 4 | 3 | 4 | **5** | **2,20** |

Valor, urgência e redução de risco são do Produto e não mudaram. Com `2,20`, a frente fica atrás de `ata-ia-assinatura` (`2,75`), o que combina com a dependência.
