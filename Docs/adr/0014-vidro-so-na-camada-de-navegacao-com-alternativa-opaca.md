# ADR-0014: Vidro só na camada de navegação, sempre com alternativa opaca

- **Status:** Proposto (Gate G2 — `visual-liquid-glass`)
- **Data:** 2026-12-23
- **Contexto:** `intent/visual-liquid-glass/spec.md` · Issue [#115](https://github.com/afcc2000/cras-atas/issues/115) · **Altera a regra visual da RNF-04 do MVP** (`intent/mvp-cras-atas/intent.md` e `spec.md`)

## Contexto

A RNF-04 do MVP pede superfícies planas, sem sombra decorativa, sem gradiente, sem cor quente e **sem glassmorphism**. A proibição foi repetida em specs posteriores e virou checagem automática em dois lugares: `scripts/verify-frontend-static.ps1` e `tests/unit/test_frontend_wave2_css.py`.

Em 23/12/2026, `@afcc2000` decidiu liberar o vidro na navegação, nas barras, no player e nos diálogos, sempre com alternativa opaca. Gradiente e cor quente continuam proibidos.

Dois fatos pesam na forma de liberar:

- as duas checagens atuais leem só `app.css`, então vidro escrito em outro arquivo, no HTML ou por JavaScript não seria visto;
- o vidro piora a leitura justamente para quem pede mais contraste ou menos transparência, e o Safari do iPhone, segundo a crítica de design, ainda não informa essa preferência ao site.

## Decisão

1. **A RNF-04 passa a valer assim:** superfícies de conteúdo continuam planas e opacas. Vidro é permitido **somente** em navegação principal, barra do editor, player e diálogos.
2. **Continuam proibidos:** gradiente, cor quente, vidro em ata, transcrição, card, lista, campo, aviso, banner, indicador de gravação, Privacidade, botão e impressão; vidro sobre vidro; animação de desfoque.
3. **Um arquivo, três classes.** `backdrop-filter` só existe em `frontend/css/glass.css`, nas classes `.glass`, `.glass-dark` e `.glass-sheet`. `app.css` segue com o veto atual.
4. **Opaco é o estado de origem.** O vidro exige, ao mesmo tempo, suporte do navegador (`@supports`), permissão na raiz (`data-glass="on"`) e nenhuma das preferências `prefers-reduced-transparency`, `prefers-contrast: more` e `forced-colors`. Se qualquer parte faltar, a tela é opaca.
5. **Opção própria "Reduzir transparência"**, guardada só no aparelho, controla a permissão.
6. **Limites:** alfa mínimo de 0,80 nas barras e 0,92 nos diálogos; desfoque máximo de 20 px, ou 14 px até 768 px de largura; no máximo duas superfícies visíveis fora de diálogo; nenhum texto vermelho sobre vidro.
7. **Sombra** deixa de ser exclusiva da captura: `--shadow-card` em cards e `--shadow-float` nas superfícies de vidro. Qualquer outra é reprovada.
8. **A checagem precisa provar a regra.** Ela lê todo o `frontend/`, usa lista fechada e é testada com defeitos propositais. Remover qualquer alternativa opaca faz a CI falhar. A definição completa (G1 a G13) está na spec.
9. **Vermelho:** `#9E2F1B` passa a ser permitido no botão "Excluir definitivamente" dentro do diálogo, além de gravação e erro.

Os documentos anteriores que citam a proibição são registros da época e não são reescritos. Em caso de conflito, vale esta ADR.

## Alternativas descartadas

1. **Manter a proibição total:** contraria a decisão de `@afcc2000`.
2. **Tirar `backdrop-filter` do veto e confiar na revisão:** uma tela futura poderia usar vidro no conteúdo, ou esquecer a alternativa opaca, sem que nada acusasse.
3. **Liberar por seletor dentro de `app.css`:** a exceção cresceria no arquivo mais editado do projeto.
4. **Usar só as preferências do sistema:** deixaria sem saída quem usa aparelho que não as informa.
5. **Só transparência, sem desfoque:** o texto de trás disputaria leitura com o da barra.
6. **Repetir a regra em PowerShell e em Python:** duas versões da mesma regra se separam com o tempo.

## Consequências

**Positivas**

- O veto fica mais forte do que era: cobre todos os arquivos e prova a alternativa opaca.
- Sem suporte, sem script ou com preferência contrária, a tela continua completa.
- O vidro pode ser desligado no app inteiro sem mexer em layout.

**Negativas**

- A checagem deixa de ser uma expressão regular e passa a precisar entender blocos de CSS.
- Uma superfície nova de vidro exige mudar esta ADR e a lista fechada. É proposital.
- O navegador imita o efeito; não é o material da Apple.
- O contraste foi calculado. Falta medir na tela pronta e no aparelho, no G4.

**Volta de versão:** deixar de ligar `data-glass` torna tudo opaco. Reverter a ADR restaura o texto original da RNF-04 e exige remover `glass.css` e suas classes, porque o veto em `app.css` nunca saiu.
