# plan.md: `visual-liquid-glass` (gate G3)

> **13ª emenda, G3 para formalizar a V18 (#115).** Após o merge da V17 (#234, `7a354e56`) e a validação ao vivo do Design Critic (31/36 resolvidos ao vivo, 0 bloqueantes, 2 desvios pontuais de esforço 1), esta emenda formaliza a fatia `V18` (`feat/visual-v18`, cache `v27`, risco baixo, Dev-3) dentro do escopo já aprovado de G1 e G2: isentar `.time-link` do `min-width: min(160px, 100%)` no desktop (`DC-10 × DC-29`, `CA-DC10.3`) e omitir o `<h2>` duplicado dentro de `#processamento` nos estados `failed` (`DC-34 / RF-25`). G1, G2 e os demais testes existentes permanecem intactos; §4.2 estende apenas `CACHE::test_shell_has_fonts_and_expected_cache` para `cras-atas-shell-v27`. V18 aguarda aprovação e merge desta emenda.

> **12ª emenda, mergeada (#233).** A DC-36 entrou pelo #232 e a V17 pelo #234 (`7a354e56`). G1, G2, V7 e a lista fechada permaneceram intactos.

> **Nona emenda de 27/12/2026, mergeada (#226).** Após G3 #225 e V14 #223, a lista de 4.2 passou a permitir apenas o preparo do teste de teclado da V6 descrito na V15. Aprovada e mergeada em `e3c92e12`.

> **Oitava emenda de 27/12/2026, mergeada (#225).** A V13 entrou pelo #222. O G2 do [#224](https://github.com/afcc2000/cras-atas/pull/224) corrige RF-19/DC-30, RF-20/DC-31 e RNF-06 após o [QA do #223](https://github.com/afcc2000/cras-atas/pull/223#issuecomment-8120818741) em `2dae9ef9658e9e883d1e1e7f10be1766dda4429e`.

> **Sétima emenda de 26/12/2026, mergeada (#217).** Decisão de André para #115 após o achado do #216 em `1ac06d98`. A V8 antecipa só o recolhimento de “Detalhes técnicos” da V17. Ordem, dados e critérios mantidos. Base `sandbox/visual-liquid-glass` @ `dcd20dd6f810570d0f47018b4975c75b76dee372`. A V8 entrou pelo #216.

> **Sexta emenda de 26/12/2026, mergeada (#215).** G3 reaberto só para a V8, com reflexo num valor da V14. Sem o piso de 320 px, o player com erro não cabe em 195x422 e esconde a fala. Abaixo de 320 px, com o erro aberto, os controles rolam para fora e o erro fica preso no topo. Contrato, medidas e conta de `W4B` na seção 4.2. Nenhum requisito, arquivo, asserção ou teste entra ou sai da lista. Lida em `sandbox/visual-liquid-glass` @ `b6e9a555e5ef5d7bdf700bc0ea764c6aab9eb293` (#214). O contrato da janela estreita continua valendo.
>
> **Quinta emenda de 26/12/2026, já mergeada (#214).** G3 reaberto só para a V8. A lista fechada da seção 4.2 ganha `VB::test_capture_tabs_preserve_wrapping_and_example_outline`, criado na V5, que proíbe os ícones e a linha única que a DC-06 pede. Nenhum requisito, arquivo ou outra fatia muda. Lida em `sandbox/visual-liquid-glass` @ `b54d25dcab638b37790236c5b4024d85ee71526f` (V7, #213).
>
> **Quarta emenda de 25/12/2026, já mergeada (#208).** G3 reaberto só para V5/V9. André decidiu criar e testar o estilo na V5 e ativá-lo na V9. Base `sandbox/visual-liquid-glass` @ `d2ecbca2c61e78671b7fe49bcc0a3bc809e161ec` (#206). Ordem e escopo das demais fatias mantidos.
>
> **Emenda de 25/12/2026, para novo G3:** a lista fechada da seção 4.2 ganha as linhas de `GR` (`tests/unit/test_frontend_glass_rule.py`) na V3, na V4 e, se preciso, na V13. Nenhuma outra decisão muda. Lida em `sandbox/visual-liquid-glass` @ `a56d7cccbbc000c45a3519af900642bb1b28c6df`.
>
> **Segunda emenda de 25/12/2026, para novo G3:** a mesma lista ganha `W3T::test_print_keeps_times_as_text` na V4, porque ele fixa a string de classe do player que a V4 muda. Nenhuma outra decisão muda. Lida em `sandbox/visual-liquid-glass` @ `b432baff6980c0f608ccdc864362e3cc0a442dc9`.
>
> **Terceira emenda de 25/12/2026, para novo G3:** varredura da V5 à V17 contra todos os arquivos de `tests/`. A mesma lista ganha sete linhas (cinco testes novos) e detalha duas (V5, V6, V13 e V14), e a seção 4.2 ganha a tabela dos textos que ficam como estão. `E2E` passa a mudar em uma frase, na V13. Nenhum requisito muda. Lida no mesmo SHA da segunda.
>
> `V0a`, `V1` e `V2` já estão mergeadas, pelo G3 parcial de 24/12/2026 (PR #160). A `F2` (#105) e os ajustes de avisos (#133, #147, #148) também. V0, V3, V4, V5, V6 e V7 entraram depois, pelos PRs #201, #202, #206, #209, #211 e #213.

| Campo | Valor |
| --- | --- |
| Slug | `visual-liquid-glass` |
| Issue | #115 |
| Base da emenda V18 (G3) | `sandbox/visual-liquid-glass` @ `7a354e56f4e0696f199859b5f958d63c26894c9b` |
| Base da emenda V17 (G3) | `sandbox/visual-liquid-glass` @ `42d1b9e208fcd21a7e1cc29f7218e89b988b2c8b` |
| Base da emenda V15 | `sandbox/visual-liquid-glass` @ `a87d3e66a608ba0ef53c61540a5825474b43945e` |
| Base da emenda V14 (G2 #224) | `sandbox/visual-liquid-glass` @ `3044eb106c480bfd288e6210a32ce5ef5db7be2b` |
| Base original (G2) | `sandbox/visual-liquid-glass` @ `f71acddf1fb7e2e59132b365e6fe509ba334c9fd` (spec: PR #123; WSJF: PR #124) |
| Código lido (origem do V0) | `sandbox/ajustes-avisos-ui` @ `3005e6b752a9bceaf8882a6581de3bcfb128e1af`: Onda 4, `F1`, `F2`, `Q2`, `A0` e `A1`. Referência das linhas originais, salvo SHA indicado na emenda |
| Destino do V0 | `sandbox/visual-liquid-glass` @ `20f9ba03d6832e0878e2768149216496979496a1`, com `V0a`, `V1` e `V2` |
| Documentos que valem | `intent.md`, `critica-design.md`, `spec.md` e `Docs/adr/0014-vidro-so-na-camada-de-navegacao-com-alternativa-opaca.md` |
| Risco, esforço, WSJF | alto, 5, 2,20 |
| Data e autoria | 24/12/2026, Arquiteto (IA), para aprovação no novo G3 |

> **Uso deste plano:** quem implementa precisa só deste arquivo, da `spec.md`, do `spec-kit.yaml` e da própria fatia. Texto de tela: copiar da spec ou da crítica, sem mudar palavra. Se algo não bater com o código, **pare e devolva ao Maestro**.

**Em uma frase:** primeiro a regra que prende o vidro no lugar certo, depois o vidro com todas as saídas opacas, depois os componentes e só então as telas.

### Números

| Item | Total |
| --- | --- |
| Escopo original do G3 #200 | 16: V0 e V3 a V17 |
| Já mergeadas até o #234 | 19: V0a e V0 a V17. V18 aguarda G3 |
| Fatias no total | 20 (V0a e V0 a V18), mais a etapa final `VF` |
| Itens da crítica | 36: 34 feitos aqui, DC-05 e DC-17 já feitos na Onda 4 |
| Critérios de aceite | 126 dos 34 itens, 6 da DC-17 e a conferência da DC-05 |
| Testes novos | 63, em 3 arquivos: 11 de V1 e V2, 51 de V3 a V17 e 1 da V18 |
| Testes atuais que mudam | 56, em lista fechada (seção 4.2). Um teste que muda em mais de uma fatia conta uma vez |
| Em paralelo | nenhuma: V0 e V3 a V18 entram uma por vez (matriz na seção 3) |
| Banco, API e dependências | nada muda |

### Palavras usadas

- **V0a e V0:** os dois syncs. O V0a foi o antecipado, sem a `F2`. O V0 é o final, com a `F2` e os ajustes.
- **Origem:** `sandbox/ajustes-avisos-ui` @ `3005e6b7`, de onde o V0 traz o código.
- **N0:** número do cache que vem do V0. É o **`v10`**, lido em `frontend/sw.js:3` da origem. O cache é o que faz o celular pegar a versão nova do app.
- **Fila:** fatias que mexem nos mesmos arquivos e por isso entram uma por vez.
- **Harness:** o navegador sem janela, com servidor simulado, que os testes já usam.
- **Mutante:** cópia do app com um defeito proposital. O teste precisa reprovar essa cópia.

### Spec × código da origem

**Aprovar o G3 aprova estas leituras.** Nenhuma muda requisito nem decisão do André.

| # | Na spec | No código ou no pedido | Como o plano resolve |
| --- | --- | --- | --- |
| 1 | A fatia 0 liga o CI em `ci.yml` | O André autorizou em 24/12 e o PR #170 já ligou, em `2d24b1c3` | Nenhuma fatia edita `ci.yml`. O V0 traz o limite de 30 min que a origem já tem (seção 2.2) |
| 2 | "Nenhuma fatia começa antes" e "um sync só" | O Maestro concedeu exceção em 24/12, só para V0a, V1 e V2 | Dois syncs: o V0a já entrou; o V0 vem depois da `F2` **e** dos ajustes. Para V3 em diante, a regra da spec foi cumprida inteira (seção 2.1) |
| 3 | DC-01, 02, 03 e 04 juntos | O pedido da issue põe DC-01/02/03/17 primeiro | DC-17 já está feito; V1 traz a DC-01; V4 traz 02, 03 e 04. Nada visual entra antes |
| 4 | G13 aceita sombra em três lugares | `.speaker-option` usa sombra interna (`app.css:797`) | Vira `outline`, na V4, com a mesma garantia no teste |
| 5 | Só `opacity` e `transform` se movem | O medidor de som anima largura (`app.css:592`) | `transform: scaleX`, na V4 |
| 6 | Sem gradiente | O `range` nativo costuma pintar o avanço com gradiente | O `<progress>` atual fica atrás, como preenchimento (V14) |
| 7 | "Devolve as 23 reuniões" | O histórico carrega 20 por página | A contagem volta a 23 e "Carregar mais" traz o resto (V12) |
| 8 | Botões com ícone | Quatro lugares trocam o texto com `textContent`, o que apaga o ícone | `setButtonLabel()` (V5) |
| 9 | Cache: "próximo número livre" | `v10` na origem. O rollback da `A1` reserva o `v11` | A fila vai de `v12` a `v26`; o `v11` nunca é do visual (seção 2.3) |
| 10 | "Na janela do cras.atas" | `scripts/start-local.ps1:193` imprime o código no bloco `CODIGO DE PAREAMENTO` da janela em que o script foi iniciado no PC (o console), não na janela do Cras Atas | Emenda G1 da DC-22 (#229) e G2 (#230): diálogo e mensagens de recuperação dizem "na janela em que você iniciou o Cras Atas"; prova manual sem QR e por QR em segundo aparelho real (CA-DC22.5, seção 5.5) |
| 11 | 320 px sem rolagem lateral | `html` e `body` têm `min-width: 320px` (`app.css:10` e `:20`). Com a barra de rolagem clássica do desktop sobram 305 px, e a página rola de lado. Já era assim antes da `A1` | A V8 tira os dois (DC-06.1 e RNF-06) |
| 12 | Nenhum "parear", "terminal", "origem" ou "tailnet" visível, e `ai-text.js` sem mudança | A crítica dá só parte das frases novas. Duas frases de `ai-text.js` dizem "pareados" e "Pareie" (linhas 47 e 107) | Tabela com todas as trocas na V16. As duas de `ai-text.js` ficam, pela regra da própria spec |
| 13 | Origem da ata junto da data | A `F2` pôs a origem no começo do artigo da ata, e `AIM::test_engine_labels` fixa o lugar | A V17 move só essa linha para o cabeçalho, com o mesmo texto e a mesma classe |

## 1. Arquivos que mudam

**Fora desta lista, não mexe.** A responsabilidade de cada arquivo em cada fatia está na seção 4.

| Caminho | Ação | Fatias |
| --- | --- | --- |
| `frontend/css/app.css` | alterado | V3 a V18 |
| `frontend/css/glass.css` | novo | V1, V4, V8, V14 |
| `frontend/css/print.css` | alterado | V3 a V6, V9, V10 |
| `frontend/css/tokens.css` | alterado | V1, V4 |
| `frontend/index.html` | alterado | V3 a V9, V12, V15 a V17 |
| `frontend/js/ai-settings.js` | alterado | V17 |
| `frontend/js/app.js` | alterado | V4, V5, V7 a V10, V12 a V17 |
| `frontend/js/player.js` | alterado | V4, V5, V14 |
| `frontend/js/preferences.js` | novo | V1, V4 |
| `frontend/js/viewport.js` | novo | V1, V4, V8 |
| `frontend/js/views.js` | alterado | V4 a V7, V9 a V14, V17, V18 |
| `frontend/sw.js` | alterado | V3 a V18 |
| `Docs/ACESSO-MOBILE.md` | alterado | V16 |
| `Docs/PRIVACY.md` | alterado | V4, V16 |
| `Docs/STATE.md` | alterado | V0a, este PR, V0 |
| `intent/BACKLOG.md` | alterado | V0a, este PR, V0 |
| `scripts/verify-frontend-static.ps1` | alterado | V1, V4 |
| `tests/integration/browser_harness.py` | alterado | V2 |
| `tests/integration/test_frontend_alerts_browser.py` | alterado | V16 |
| `tests/integration/test_frontend_visual_browser.py` | novo | V2, V4 a V18 |
| `tests/integration/test_frontend_wave4_browser.py` | alterado | V8 |
| `tests/integration/test_fullstack_e2e.py` | alterado | V13, uma frase |
| `tests/integration/visual_data.py` | novo | V2 |
| `tests/unit/test_frontend_ai_minutes.py` | alterado | V17 |
| `tests/unit/test_frontend_ai_settings.py` | alterado | V4, V8, V17 |
| `tests/unit/test_frontend_glass_rule.py` | novo | V1, V3, V4; V13 só se 4.2 pedir |
| `tests/unit/test_frontend_preferences.py` | novo | V1 |
| `tests/unit/test_frontend_shell_cache.py` | alterado | V3 a V18 |
| `tests/unit/test_frontend_static_and_contracts.py` | alterado | V1 |
| `tests/unit/test_frontend_wave2_css.py` | alterado | V5, V6, V9 a V12 |
| `tests/unit/test_frontend_wave2_layout.py` | alterado | V3, V4, V10, V11, V14 |
| `tests/unit/test_frontend_wave2_safety.py` | alterado | V6, V12, V13, V15, V17 |
| `tests/unit/test_frontend_wave3_capture.py` | alterado | V3, V5, V14 a V16 |
| `tests/unit/test_frontend_wave3_integration.py` | alterado | V11 |
| `tests/unit/test_frontend_wave3_player.py` | alterado | V4, V5, V14 |
| `tests/unit/test_frontend_wave3_progress.py` | alterado | V1, V6, V12, V13 |
| `tests/unit/test_frontend_wave3_transcript.py` | alterado | V4, V8, V10, V14 |
| `tests/unit/test_frontend_wave4_example_speakers.py` | alterado | V3, V4 |
| `tests/unit/test_frontend_wave4_finish.py` | alterado | V13 |

**Não mudam:** `backend/`, `pyproject.toml`, `uv.lock`, `frontend/js/api.js`, `frontend/js/ai-text.js`, `frontend/fonts/`, `scripts/start-local.ps1` e `.github/workflows/ci.yml`. `ci.yml` não é editado: a versão com 30 min chega pelo merge do V0, igual à da origem. O G3 original e o V0 incluem `Docs/STATE.md` e `intent/BACKLOG.md`. Esta emenda só altera `plan.md`, `spec-kit.yaml` e `Docs/STATE.md`. Na sincronização posterior do #223, o Dev-1 reconcilia o STATE da V14 (§4.1). O que o V0 traz de outras frentes (`F2`, `Q2`, `A0`, `A1`) não conta como arquivo desta lista.

## 2. Ordem do trabalho

```mermaid
flowchart LR
  V0a[V0a sync antecipado] --> V1[V1 regra do vidro]
  V0a --> V2[V2 harness visual]
  F2[F2 da #105] --> AJ[Ajustes de avisos]
  V1 --> G3N[G3 original]
  V2 --> G3N
  AJ --> G3N
  G3N --> V0[V0 sync final]
  V0 --> V3[V3 estilos fora do HTML]
  V3 --> V4[V4 vidro ligado]
  V4 --> C[V5 a V9 componentes]
  C --> T1[V10 a V13 telas simples]
  T1 --> G2V["G2 #224"] --> G3V["G3 #225"] --> SYNC["V14 #223"] --> G3N9["G3 #226"] --> V15M["V15 #227"] --> G1V["G1 #229"] --> G2V16["G2 #230"] --> G3V16["G3 #231"] --> V16M["V16 #228"] --> G3V17["G3 #232"] --> G3A["G3 DC-08 e RNF-07"] --> T2[V17]
  T2 --> VF[VF aparelhos reais e Design Critic]
  VF --> R[Release e G5 do André]
  classDef livre fill:#e6f4ea,stroke:#1e7e34,color:#0f1113
  classDef feito fill:#eceff1,stroke:#43494f,color:#0f1113
  class G3V17,T2 livre
  class V0a,V1,V2,F2,AJ,G3N,V0,V3,V4,C,T1,G2V,G3V,SYNC,G3N9,V15M,G1V,G2V16,G3V16,V16M feito
```

Em cinza, etapas integradas. Em verde, a emenda G3 e a V17, que depende do merge da emenda.

**A ordem DC-01/02/03/17 primeiro está respeitada:** DC-17 já está no código; DC-01 é a V1; DC-02 e DC-03 são a V4, junto com a DC-04. Só entram antes delas V2 (teste) e V3 (mudança sem efeito na tela).

| Leva | Fatias | Condição para mergear | Estado em 24/12/2026 |
| --- | --- | --- | --- |
| 0 | V0a | conflito só nos dois documentos; CI verde | **mergeada** (PR #174) |
| 1 | V1 e V2 | V0a mergeado | **mergeadas** (PRs #182 e #177) |
| 2 | V0 | este G3 aprovado; origem no SHA cravado | liberada por este G3 |
| 3 | V3 | V0 mergeado, com CI verde | liberada, na ordem |
| 4 | V4 | V3 mergeada; V1 e V2 reconferidas depois do V0 | liberada, na ordem |
| 5 a 17 | V5 a V17, uma por leva, nesta ordem | a anterior mergeada | V5 a V16 integradas, V17 aguarda G3 |
| final | VF | V17 mergeada e G4 de cada fatia aprovado | depois da V17 |

- **Checagens de cada PR, nesta ordem: CI verde, QA e só depois o Revisor.** Se o Revisor pedir mudança, o QA confere de novo o commit novo. O merge é do André.
- Branches: as dos syncs são `integ/visual-ata-ia-sync-<data>`; as outras, `feat/visual-v<n>`. Alvo sempre `sandbox/visual-liquid-glass`.
- Merge sempre com `gh pr merge --merge`. Squash e rebase quebram o rollback com `git revert -m 1`.
- Cada fatia da fila sai do head **depois** do merge da anterior. Nunca duas abertas na fila.
- Se a linha da Ata com IA mudar depois do V0 final, outro sync entra **entre** fatias, nunca com uma fatia aberta em `app.js`.

### 2.1 O que travava a V3 em diante, e como foi cumprido

A spec diz "nenhuma fatia começa antes" da `F2` e "um sync só". Em 24/12/2026 o Maestro concedeu uma exceção só para V0a, V1 e V2, aprovada no G3 parcial (PR #160, merge `eb76bcd3`). Ela já foi usada e está encerrada. Para o resto, a regra valeu inteira:

| Requisito | Situação |
| --- | --- |
| `F2` (#105) mergeada | PR #159, merge `b5ccefdd03ae2a9ade742f312d5923e7cf6e78ed` |
| Ajustes de avisos (#133, #147, #148) mergeados | `A0` PR #184, merge `f395c579f81a5216d880984e8b0fa26a0994cd13`; `A1` PR #189, merge `3005e6b752a9bceaf8882a6581de3bcfb128e1af` |
| Plano final relido sobre o código que tem os dois | este documento (seção 9) |
| Novo G3 aprovado pelo André | **este PR** |
| Para V3 em diante, V0 mergeado com CI verde | depois deste G3 |
| Para V4 em diante, V1 e V2 reconferidas em cima do V0 | lista abaixo |

**V0a, V1 e V2 entraram assim:** V0a no PR #174 (`bec26063`), V2 no PR #177 (`f0d2919c`) e V1 no PR #182 (`20f9ba03`).

Até o merge deste PR, ninguém abre branch de V0 nem de V3 a V17, nem "para adiantar".

**Depois do V0, reconferir V1 e V2** (Dev-1, no próprio PR do V0; se algo quebrar, PR curto antes da V3):

- suíte completa e testes de navegador da `F2` e dos ajustes verdes;
- `GR` verde sobre o `index.html` novo, inclusive com diálogo que tenha nascido nos ajustes;
- `W3G::test_no_meeting_data_in_local_storage` ainda com só duas chaves;
- `VB::test_every_route_opens_in_all_windows` verde com as telas novas;
- tempo total do CI anotado.

**Ensaio já feito, para não descobrir isso só no V0.** Em 24/12/2026, a árvore unida que o `git merge-tree` da seção 2.3 gerou foi testada numa cópia descartável, sem branch e sem commit:

| O que rodou | Resultado |
| --- | --- |
| Coleta de testes | 1.506 selecionados, 3 `ml_e2e` fora |
| `verify-frontend-static.ps1 -Stage all` | passou |
| Todos os `tests/unit/test_frontend*.py` (inclui `GR`, `PF`, `W3G`, `CACHE`, `AVI`, `AIM`) | 217 passaram |
| `VB`, `AL` e `W4B`, no navegador | 25 passaram |
| `AIB`, no navegador | 19 passaram |

É um ensaio local e parcial: faltam os testes de `backend/` (parte do código onde o merge não conflita) e o CI. **Não substitui** o CI nem a reconferência do V0.

### 2.2 Tempo do CI

**Em uma frase:** cabe no limite de 30 min até a V7; a partir da V8 a folga acaba em runner lento, e por isso o job precisa ser dividido **antes** de a V8 abrir.

O CI já roda nas sandboxes da esteira (PR #170) e o limite subiu para 30 min na linha da Ata com IA (PR #183). Esta sandbox ainda tem 15 min e passa a ter 30 com o V0.

Medido em 24/12/2026, no job `verify`:

| Ponta | Testes | Job inteiro | Só o pytest |
| --- | --- | --- | --- |
| Base do V0a `2d24b1c3` | 1.389 | 8m47s | 8m20s |
| Visual com V2 `f0d2919c` | 1.393 | 8m55s | 8m26s |
| Visual com V1 e V2, no PR (`147112af`) | 1.447 | 10m22s | 9m44s |
| Visual com V1 e V2, depois do merge (`20f9ba03`) | 1.447 | 7m57s | 7m35s |
| Ata com IA, com `F2` e `Q2` (`09b08df5`) | 1.432 | 16m19s | 15m54s |
| Origem do V0, head da `A1` (`d51193c6`) | 1.448 | 20m09s | 19m36s |

O mesmo código variou de 7m57s a 10m22s: o runner oscila perto de 20%. O peso está em poucos arquivos de navegador: `AIB` leva cerca de 8m20s, `W4B` de 3 a 4 min e `AL` 2m24s. `GR` leva de 1 a 1m40s, e `VB` hoje só 11 s.

**Estimativa.** Depois do V0 são 1.506 testes (1.448 mais os 58 de V1 e V2), entre **21,5 e 22 min**, e até 25 em runner lento. As fatias somam 51 funções novas: 50 em `VB` e 1 em `GR`. A conta abaixo usa 10 s por roteiro de navegador; hoje `VB` gasta 2,7 s por teste, mas os roteiros que vêm fazem mais coisa.

| Depois de | Roteiros novos somados | Runner normal | Runner 15% mais lento |
| --- | --- | --- | --- |
| V0 | 0 | 22 min | 25 min |
| V4 | 8 | 23 min | 27 min |
| V7 | 17 | 25 min | 29 min |
| **V8** | 22 | 26 min | **30 min** |
| V10 | 29 | 27 min | 31 min |
| V14 | 40 | 29 min | 33 min |
| V17 | 50 | **30 min** | 35 min |

- **Onde aperta:** runner lento bate no limite na V8; runner normal, entre a V14 e a V17. Se os roteiros custarem 2,7 s, como hoje, a V17 fecha em 24 min; se custarem 15 s, em 34 min.
- **Proposta, antes de abrir a V8:** o Release divide o job em dois que correm ao mesmo tempo, em PR próprio e com o OK do André: um com testes de unidade, estático e higiene, outro com os testes de navegador. O maior ficaria perto de 23 min na V17, 27 em runner lento. Cuidado: o job `verify` aparece no PR como "Lint, tests, frontend static checks, and repository hygiene". Um job com esse id e esse nome precisa continuar existindo e só ficar verde quando os dois passarem. Hoje o GitHub não exige esse check em nenhuma branch (nem na `main`): quem segura o merge com CI vermelho é a regra da squad.
- **Segunda opção:** subir o limite de novo. É mais simples, mas cada rodada de QA espera mais.
- **Gatilho:** cada PR anota o tempo do job. Passou de **25 min** em qualquer fatia, avisar o Maestro na hora, mesmo antes da V8.
- **Nenhum teste é cortado, pulado ou encurtado para caber.** Fatia não edita `ci.yml`.
- PR de fatia sem CI verde não vai ao QA. Ninguém troca o CI por "passou na minha máquina".

### 2.3 Conflitos do V0 e versão do cache

**Conflitos do V0:** só `Docs/STATE.md` e `intent/BACKLOG.md`. Conferido em 24/12/2026 com `git merge-tree` entre as duas pontas:

```text
$ git merge-tree --write-tree --name-only --messages 20f9ba03d6832e0878e2768149216496979496a1 3005e6b752a9bceaf8882a6581de3bcfb128e1af
3727aff097f44cd74bfff0744cbae7cdb65e39f7
Docs/STATE.md
intent/BACKLOG.md

Auto-merging Docs/STATE.md
CONFLICT (content): Merge conflict in Docs/STATE.md
Auto-merging intent/BACKLOG.md
CONFLICT (content): Merge conflict in intent/BACKLOG.md
```

- Ponto comum das duas linhas: `2d24b1c37868993ef5bbd07107d977fdfab52e49`. Desde ele, a origem mudou 26 arquivos e esta sandbox 20. **Nenhum arquivo de código é comum.**
- A árvore unida difere da origem, no código, em exatamente 12 arquivos: os 9 da V1 e os 3 da V2.
- Este PR já traz para `Docs/STATE.md` e `intent/BACKLOG.md` tudo o que a origem tem de novo nos dois. Por isso o V0 resolve os dois com a versão **desta** sandbox, sem escrever texto novo.
- A saída repetida com o head deste PR está na descrição do PR.

**Cache (`CACHE_NAME` em `frontend/sw.js`):** N0 é `cras-atas-shell-v10`, lido na origem. O V0 herda esse número. O app abre pelo cache: fatia que muda arquivo da tela **sem** subir o número deixa o celular na versão velha. Número usado nunca volta, nem depois de rollback.

| Fatia | Cache | Fatia | Cache | Fatia | Cache |
| --- | --- | --- | --- | --- | --- |
| V0 | `v10` (N0), herdado | V7 | `v16` | V13 | `v22` |
| *rollback da `A1`* | *`v11`, reservado* | V8 | `v17` | V14 | `v23` |
| V3 | `v12` | V9 | `v18` | V15 | `v24` |
| V4 | `v13` | V10 | `v19` | V16 | `v25` |
| V5 | `v14` | V11 | `v20` | V17 | `v26` |
| V6 | `v15` | V12 | `v21` | V18 | `v27` |

**Por que o `v11` fica de fora.** O plano dos ajustes desfaz a `A1` com um número novo, o `v11`, e nunca com o `v9`. Se a V3 também usasse `v11`, dois apps diferentes teriam o mesmo nome de cache, e o celular poderia ficar com o errado. Regras:

1. O visual começa em `v12` e **nunca usa `v11`**. A V3 escreve essa reserva em `CACHE` e faz o teste reprovar o `v11`.
2. `A1` desfeita **antes** de a V3 entrar nesta sandbox: usa `v11`, e a tabela do visual não muda.
3. `A1` desfeita aqui **depois** da V3: usa o próximo número maior que o último já usado, porque voltar para `v11` seria andar para trás.
4. Rollback de fatia gasta um número. As fatias que ainda faltam passam a contar a partir dele, e o Maestro é avisado.

V1 mudou `tokens.css`, que está no cache, mas ninguém usa os tokens novos até a V4. Por isso não subiu número.

## 3. Fatias

Arquivos por nome curto; o caminho completo está nas seções 1 e 4. Da V3 em diante, `sw.js` e o teste de cache seguem a tabela 2.3. **Fila original do G3 #200, uma fatia por vez. A V14 aguarda a oitava emenda e a sincronização do #223.**

| Fatia | Entrega | Arquivos do app | Depende de | Estado | Risco | Dev |
| --- | --- | --- | --- | --- | --- | --- |
| **V0a** | Sync antecipado, sem a `F2` | `Docs/STATE.md`, `intent/BACKLOG.md` | G3 parcial | mergeada, PR #174 | baixo | Dev-2 (padrão) |
| **V0** | Sync final, com a `F2` e os ajustes | `Docs/STATE.md`, `intent/BACKLOG.md` | V0a, V1, V2, `F2`, ajustes, este G3 | liberada | alto | Dev-1 (sênior) |
| **V1** | Regra e camada de vidro, ainda desligadas (DC-01) | `verify-frontend-static.ps1`, `glass.css`, `tokens.css`, `preferences.js`, `viewport.js` | V0a | mergeada, PR #182 | alto | Dev-1 (sênior) |
| **V2** | Harness visual e dados fictícios (confere DC-05) | só testes | V0a | mergeada, PR #177 | baixo | Dev-2 (padrão) |
| **V3** | Estilos saem do HTML | `index.html`, `app.css`, `print.css` | V0 | liberada, na ordem | médio | Dev-3 (padrão) |
| **V4** | Vidro ligado, com todas as alternativas opacas (DC-02, DC-03, DC-04) | `index.html`, `tokens.css`, `glass.css`, `app.css`, `print.css`, `app.js`, `views.js`, `player.js`, `preferences.js`, `viewport.js`, `verify-frontend-static.ps1`, `Docs/PRIVACY.md` | V1, V2, V3 | liberada, na ordem | alto | Dev-1 (sênior) |
| **V5** | Ícones e quatro tipos de botão (DC-13, DC-10) | `index.html`, `app.css`, `views.js`, `app.js`, `player.js`, `print.css` | V4 | liberada, na ordem | médio | Dev-1 (sênior) |
| **V6** | Etiquetas de status, cards e acordeões (DC-14, DC-11) | `app.css`, `views.js`, `index.html`, `print.css` | V5 | liberada, na ordem | médio | Dev-1 (sênior) |
| **V7** | Títulos, foco, movimento e rodapé (DC-07, DC-15, DC-16, DC-08) | `app.css`, `index.html`, `views.js`, `app.js` | V6 | liberada, na ordem | médio | Dev-1 (sênior) |
| **V8** | Navegação, teclado e recolhimento em Privacidade (DC-06 e parte de DC-36.2) | `index.html`, `app.css`, `glass.css`, `app.js`, `viewport.js` | V7 | mergeada (#216) | alto | Dev-1 (sênior) |
| **V9** | Diálogos, exclusão e impressão (DC-12, DC-19, DC-09) | `index.html`, `app.css`, `print.css`, `views.js`, `app.js` | V8 | liberada, na ordem | alto | Dev-1 (sênior) |
| **V10** | Reunião pronta e lista de ações (DC-18, DC-29) | `views.js`, `app.css`, `print.css`, `app.js` | V9 | liberada, na ordem | médio | Dev-3 (padrão) |
| **V11** | Editor de ata (DC-24) | `views.js`, `app.css` | V10 | liberada, na ordem | médio | Dev-3 (padrão) |
| **V12** | Histórico e busca (DC-28, DC-20, DC-35) | `index.html`, `views.js`, `app.js`, `app.css` | V11 | liberada, na ordem | médio | Dev-3 (padrão) |
| **V13** | Processando, falha e sem fala (DC-33, DC-34) | `views.js`, `app.css`, `app.js` | V12 | mergeada (#222) | médio | Dev-3 (padrão) |
| **V14** | Player e nomes dos falantes (DC-30, DC-31) | `player.js`, `views.js`, `app.js`, `app.css`, `glass.css` | V13 | G4 pausado até merge G3 e sync do #223 | alto | Dev-1 (sênior) |
| **V15** | Gravar, gravando e aviso de gravação (DC-27, DC-26, DC-23) | `index.html`, `app.js`, `app.css` | V14 | pausada até aprovação e merge da nona emenda G3 | alto | Dev-1 (sênior) |
| **V16** | Conexão, pareamento e aviso sem conexão (DC-21, DC-22, DC-25) | `index.html`, `app.js`, `app.css`, `Docs/ACESSO-MOBILE.md`, `Docs/PRIVACY.md` | V15 | mergeada (#228) | alto | Dev-1 (sênior) |
| **V17** | Ajustes, Privacidade e varredura final (DC-32, DC-36) | `index.html`, `views.js`, `app.js`, `ai-settings.js`, `app.css` | V16 | mergeada (#234) | alto | Dev-1 (sênior) |
| **V18** | Correções pontuais do Design Critic (DC-10 × DC-29 e DC-34 / RF-25) | `app.css`, `views.js` | V17 | pausada até aprovação e merge da 13ª emenda G3 | baixo | Dev-3 (padrão) |
| **VF** | Aparelhos reais, Design Critic e correções | nenhum; correção vira fatia nova | V18 | revalidação depois da V18 | alto | Maestro, Design Critic e André |

### O que pode correr em paralelo

**Entre as fatias que faltam, nada.** Todas de V3 a V18 mexem em `app.css`, `sw.js` e `CACHE`, e da V4 em diante também em `VB`. Marcado = a fatia altera o arquivo.

| Fatia | Depende de | `app.css` | `index.html` | `app.js` | `views.js` | `player.js` | `glass.css` | `print.css` | `sw.js` e `CACHE` | `VB` | Junto com outra fatia? |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V3 | V0 | ✓ | ✓ | — | — | — | — | ✓ | ✓ | — | não |
| V4 | V1, V2, V3 | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | não |
| V5 | V4 | ✓ | ✓ | ✓ | ✓ | ✓ | — | ✓ | ✓ | ✓ | não |
| V6 | V5 | ✓ | ✓ | — | ✓ | — | — | ✓ | ✓ | ✓ | não |
| V7 | V6 | ✓ | ✓ | ✓ | ✓ | — | — | — | ✓ | ✓ | não |
| V8 | V7 | ✓ | ✓ | ✓ | — | — | ✓ | — | ✓ | ✓ | não |
| V9 | V8 | ✓ | ✓ | ✓ | ✓ | — | — | ✓ | ✓ | ✓ | não |
| V10 | V9 | ✓ | — | ✓ | ✓ | — | — | ✓ | ✓ | ✓ | não |
| V11 | V10 | ✓ | — | — | ✓ | — | — | — | ✓ | ✓ | não |
| V12 | V11 | ✓ | ✓ | ✓ | ✓ | — | — | — | ✓ | ✓ | não |
| V13 | V12 | ✓ | — | ✓ | ✓ | — | — | — | ✓ | ✓ | não |
| V14 | V13 | ✓ | — | ✓ | ✓ | ✓ | ✓ | — | ✓ | ✓ | não |
| V15 | V14 | ✓ | ✓ | ✓ | — | — | — | — | ✓ | ✓ | não |
| V16 | V15 | ✓ | ✓ | ✓ | — | — | — | — | ✓ | ✓ | não |
| V17 | V16 | ✓ | ✓ | ✓ | ✓ | — | — | — | ✓ | ✓ | não |
| V18 | V17 | ✓ | — | — | ✓ | — | — | — | ✓ | ✓ | não |

- **V0 e V3** também não: o V0 traz da origem `app.css`, `index.html` e `sw.js`, e a V3 parte deles.
- Arquivos de uma ou duas fatias, fora da matriz: `tokens.css`, `preferences.js` e `verify-frontend-static.ps1` (V4), `viewport.js` (V4 e V8), `ai-settings.js` (V17), `Docs/PRIVACY.md` (V4 e V16) e `Docs/ACESSO-MOBILE.md` (V16).
- **O que pode andar ao lado da fila, sem arquivo em comum:** o PR do Release que divide o job do CI (seção 2.2) e o `M1` da #105, que é roteiro do André. Outra iniciativa só pode andar ao lado se não tocar em `frontend/`, em `browser_harness.py` nem nos testes da seção 4.2.
- Dentro de uma fatia dá para adiantar **leitura**: o próximo Dev lê o contrato e prepara os roteiros de teste no papel. Branch, só depois do merge da anterior.

**Sobre o Dev da fila:** o pedido traz duas regras que se chocam. Fatias que dividem arquivo ficam com o mesmo Dev, e fatias simples vão para Dev-2 ou Dev-3. Leitura adotada: **mesmo Dev dentro de cada trecho seguido, com troca só quando a fila está vazia.** Trechos: V3 (Dev-3); V4 a V9 (Dev-1); V10 a V13 (Dev-3); V14 a V17 (Dev-1); V18 (Dev-3). Como só uma fica aberta por vez, não há conflito de merge. Se o Maestro preferir a regra ao pé da letra, V3, V10 a V13 e V18 também vão para o Dev-1, sem mudar mais nada.

**Caminho mais longo:** este G3, V0, V3, V4, V5 … V18, VF. São 17 merges em sequência antes da revalidação final.

## 4. Contratos travados

Iguais no `spec-kit.yaml`. Precisou mudar? Volta ao Maestro.

### 4.1 Por fatia

#### V0a: Sync antecipado, sem a `F2`

**Mergeada** no PR #174 (`bec26063`). O texto abaixo fica como histórico. Dev-2 (padrão), risco baixo, cache: `v8`, herdado. Branch `integ/visual-ata-ia-sync-<data>`.

| Arquivo | Ação | O que muda |
| --- | --- | --- |
| `Docs/STATE.md` | alterado | União das duas versões e a linha do visual atualizada |
| `intent/BACKLOG.md` | alterado | União das duas versões |

- Antes: `git fetch origin`; `git merge-base --is-ancestor 4696773e18d03eea5d68e58fa7dd5f71d83e4df8 2d24b1c37868993ef5bbd07107d977fdfab52e49` (head da Onda 4) sai com 0.
- Fazer: branch a partir de `origin/sandbox/visual-liquid-glass`; `git merge --no-ff 2d24b1c37868993ef5bbd07107d977fdfab52e49`. **Usar o SHA, não o nome da branch:** a `F2` pode entrar nela a qualquer momento e não pode vir junto. PR próprio, sem código do visual.
- **Parada obrigatória:** conflito em qualquer arquivo que não seja `Docs/STATE.md` ou `intent/BACKLOG.md`. Não resolver: `git merge --abort` e devolver ao Maestro com a lista de arquivos.
- União, linha a linha: linha nova de um lado fica; linha que só um lado mudou fica na versão mudada; linha que os dois mudaram fica na versão desta sandbox **mais** o que a outra trouxe. Bloco que a linha da Ata com IA já tinha condensado não é restaurado.
- Prova de que nada se perdeu no código: `git diff 2d24b1c37868993ef5bbd07107d977fdfab52e49 HEAD -- . ':!Docs/STATE.md' ':!intent/BACKLOG.md' ':!intent/visual-liquid-glass' ':!Docs/adr/0014-vidro-so-na-camada-de-navegacao-com-alternativa-opaca.md'` sai vazio.
- Prova dos documentos: `git diff 2d24b1c37868993ef5bbd07107d977fdfab52e49 HEAD -- Docs/STATE.md intent/BACKLOG.md` só acrescenta linhas que esta sandbox já tinha. A única linha trocada é a justificativa da `ata-ia-assinatura` no BACKLOG, na versão que cita o visual.
- Linha `visual-liquid-glass` em `Docs/STATE.md`, nas colunas que mudam:

| Coluna | Texto |
| --- | --- |
| Estágio / Gate atual | Plan: **G3 parcial** ([PR #160](https://github.com/afcc2000/cras-atas/pull/160)). Liberadas só `V0a`, `V1` e `V2`. `V0` e `V3` a `V17` bloqueadas |
| Branch base | `sandbox/visual-liquid-glass` |
| Branch ativa | `feat/visual-v1` e `feat/visual-v2` |
| Responsável atual | Dev-1 (`V1`) e Dev-2 (`V2`) |
| Próximo passo | G4 de `V1` e `V2`. Depois da `F2` (#105) e dos ajustes de avisos (#133, #147, #148): plano final e novo G3 |

- Anotar no PR: SHA do head (base da V1 e da V2) e `CACHE_NAME`, que precisa ser `cras-atas-shell-v8`. Esse `v8` **não é o N0**.
- Ordem de merge: este G3 parcial primeiro, o V0a depois. A exceção precisa estar aprovada antes de o código entrar.
- **Conferir no navegador:** nada à mão. O código é idêntico ao da origem, e a suíte de navegador roda no CI.

#### V0: Sync final, com a `F2` e os ajustes

Liberada por este G3. Dev-1 (sênior), risco alto, cache: `v10` (N0), herdado. Branch `integ/visual-ata-ia-sync-<data>`.

**Origem, cravada:** `sandbox/ajustes-avisos-ui` @ `3005e6b752a9bceaf8882a6581de3bcfb128e1af`. Ela contém toda a `sandbox/ata-ia-assinatura` (`09b08df5111bf1a6c29f8c4a5cdc126ed9b715a7`, zero commits atrás), com a `F2` e a `A1`.

| Arquivo | Ação | O que muda |
| --- | --- | --- |
| `Docs/STATE.md` | alterado | Conflito: fica a versão desta sandbox, que já tem as linhas da origem |
| `intent/BACKLOG.md` | alterado | Conflito: fica a versão desta sandbox, que já tem as linhas da origem |

- Antes: `git fetch origin`. Depois, `git merge-base --is-ancestor <sha> 3005e6b752a9bceaf8882a6581de3bcfb128e1af` sai com 0 para três SHAs: `2d24b1c37868993ef5bbd07107d977fdfab52e49` (base do V0a), `b5ccefdd03ae2a9ade742f312d5923e7cf6e78ed` (`F2`) e `09b08df5111bf1a6c29f8c4a5cdc126ed9b715a7` (`Q2` e limite do CI).
- Fazer: branch a partir de `origin/sandbox/visual-liquid-glass`; `git merge --no-ff 3005e6b752a9bceaf8882a6581de3bcfb128e1af`. **Usar o SHA, não o nome da branch.** Se a branch da origem já tiver commit novo, não puxar: avisar o Maestro e seguir com o SHA cravado. PR próprio, sem código do visual.
- **Conflito em qualquer arquivo que não seja os dois acima: `git merge --abort` e devolver ao Maestro** com a lista de arquivos.
- Resolver os dois com `git checkout --ours Docs/STATE.md intent/BACKLOG.md`. Depois, só trocar em `Docs/STATE.md` as colunas da linha `visual-liquid-glass` que mudam com o próprio V0.
- Prova dos documentos: toda entrada do "Histórico recente" e toda linha de tabela que existe na origem existe também no resultado, com o mesmo texto ou com texto mais novo. Nenhum slug aparece duas vezes. O PR traz a conferência.
- Prova de que nada se perdeu no código. Sai vazio:

```bash
git diff 3005e6b752a9bceaf8882a6581de3bcfb128e1af HEAD -- . \
  ':!Docs/STATE.md' ':!intent/BACKLOG.md' ':!intent/visual-liquid-glass' \
  ':!Docs/adr/0014-vidro-so-na-camada-de-navegacao-com-alternativa-opaca.md' \
  ':!scripts/verify-frontend-static.ps1' ':!frontend/css/glass.css' ':!frontend/css/tokens.css' \
  ':!frontend/js/preferences.js' ':!frontend/js/viewport.js' \
  ':!tests/unit/test_frontend_glass_rule.py' ':!tests/unit/test_frontend_preferences.py' \
  ':!tests/unit/test_frontend_wave3_progress.py' ':!tests/unit/test_frontend_static_and_contracts.py' \
  ':!tests/integration/browser_harness.py' ':!tests/integration/visual_data.py' \
  ':!tests/integration/test_frontend_visual_browser.py'
```

- Prova do outro lado: `git diff 20f9ba03d6832e0878e2768149216496979496a1 HEAD --` só com esses 12 arquivos sai vazio.
- Anotar no PR: SHA do head (base da V3), `CACHE_NAME` (precisa ser `cras-atas-shell-v10`), `timeout-minutes: 30` em `ci.yml`, total de testes (esperado: 1.506) e tempo do job.
- Reconferir V1 e V2 pela lista da seção 2.1, no mesmo PR.
- **Conferir no navegador:** Abrir Gravar, Histórico, Reunião, Ajustes e Privacidade na base unida; tela igual à da origem.

#### V1: Regra e camada de vidro, ainda desligadas

**Mergeada** no PR #182 (`20f9ba03`). O texto abaixo fica como histórico. DC-01. Dev-1 (sênior), risco alto, cache: não muda. Branch `feat/visual-v1`.

| Arquivo | Ação | O que muda |
| --- | --- | --- |
| `scripts/verify-frontend-static.ps1` | alterado | Estágio `glass`, parâmetro `-FrontendRoot`, regras G1 a G13 |
| `frontend/css/glass.css` | novo | Única folha que pode ter `backdrop-filter` |
| `frontend/css/tokens.css` | alterado | Só acrescenta os tokens novos; nenhum valor atual muda |
| `frontend/js/preferences.js` | novo | Opção Reduzir transparência |
| `frontend/js/viewport.js` | novo | Teclado do celular |
| `tests/unit/test_frontend_glass_rule.py` | novo | Regra, 23 mutantes, tokens, orçamento de bytes |
| `tests/unit/test_frontend_preferences.py` | novo | Contratos dos dois módulos |
| `tests/unit/test_frontend_wave3_progress.py` | alterado | Lista fechada de duas chaves |
| `tests/unit/test_frontend_static_and_contracts.py` | alterado | Tokens novos na lista |

- **Nada muda na tela.** `glass.css`, `preferences.js` e `viewport.js` nascem sem ninguém carregar. Quem liga é a V4.
- Script: `param([ValidateSet("shell","glass","all")][string]$Stage = "shell", [string]$FrontendRoot = "")`. PowerShell não diferencia maiúsculas: a variável atual `$frontendRoot` **é** o parâmetro. Trocar a atribuição por: se vazio, usar `Join-Path $repoRoot "frontend"`.
- `-Stage glass` roda só G1 a G13. Até a V4, `shell` e `all` **não** as incluem, porque `index.html` e `print.css` ainda não têm as classes. A V4 liga as regras nos dois.
- Mensagem de falha: `G4: css/glass.css: motivo`, pelo `Assert-Check` atual. Saída e código de erro atuais não mudam.
- Leitura do CSS: tirar comentários; separar por `{`, `}` e `;`; guardar a pilha de blocos (`@supports`, `@media`, `@keyframes`); cada declaração sabe a sua pilha, o seletor e a posição. Regex solta no arquivo inteiro não serve.
- `glass.css`, nesta ordem: (1) base opaca de `.glass`, `.glass-dark` e `.glass-sheet`, fora de bloco, com `--bg-snow`, `--bg-void` e `--bg-snow`; (2) um `@supports ((backdrop-filter: blur(1px)) or (-webkit-backdrop-filter: blur(1px)))` com os seletores `:root[data-glass="on"] .glass…`, as duas grafias da propriedade e valores só por token; (3) um `@media (prefers-reduced-transparency: reduce), (prefers-contrast: more), (forced-colors: active)` que devolve fundo opaco e zera desfoque e sombra nas três classes, com a mesma especificidade do bloco 2; (4) borda de 1 px sólida em contraste alto.
- Tokens novos: os da seção 2.3 da crítica, com os mesmos nomes e valores. `--radius-control` e `--radius-surface` **ficam com o valor antigo** até a V4; `--glass-blur` vale 14 px por padrão e 20 px em `@media (min-width: 769px)`. As 12 cores não mudam.
- `preferences.js` exporta `initPreferences()`, `getReduceTransparency()` e `setReduceTransparency(value)`. Chave `cras_reduce_transparency`: `"1"` ligada, removida quando desligada. Ligar tira `data-glass` da raiz; desligar põe `data-glass="on"`. Falha do `localStorage` vale só na visita, sem erro na tela.
- `viewport.js` exporta `readKeyboard({ innerHeight, height, offsetTop, scale, typing })`, função pura que devolve `{ open, inset }`, e `initViewport()`. Ocupado = 0 se `scale` for diferente de 1; senão `max(0, innerHeight - height - offsetTop)`. Aberto = ocupado ≥ 120 **e** foco em campo de texto. A raiz recebe `data-keyboard="open"` e `--keyboard-inset` em px. Sem `visualViewport`: nada acontece.
- Mutantes: copiar `frontend/` para `tmp_path`, estragar uma coisa e exigir saída diferente de 0 com o código certo. Como a base ainda não tem as classes no HTML, um ajudante `_wire()` as coloca **na cópia**; a V4 apaga esse ajudante. `_wire()` acha cada lugar pelo elemento ou pelo `id` (`nav.tab-bar`, cada `<dialog>`), nunca pela linha inteira, porque a `F2` e os ajustes mudam textos de `index.html`. Medir o tempo no PR: se os 23 casos passarem de 60 s, usar uma só chamada do PowerShell que percorre as cópias.
- Garantia do teste de `localStorage`: só dois pares arquivo e chave, `api.js` com `cras_api_base` e `preferences.js` com `cras_reduce_transparency`; a segunda só grava `"1"`. O veto a `sessionStorage` e `indexedDB` fica.
- **Não tocar** em `index.html`, `app.css`, `sw.js`, `app.js`, `views.js` nem nos testes da `F2`. Se parecer necessário, parar e avisar o Maestro.
- **Testes novos:** `GR::test_wired_copy_passes_every_rule`, `GR::test_each_defect_fails_with_its_rule`, `GR::test_comment_is_not_a_false_positive`, `GR::test_wave_vetoes_and_focus_rule_stay`, `GR::test_critique_tokens_and_twelve_colors`, `GR::test_new_files_stay_within_40_kb`, `PF::test_preference_contract`, `PF::test_viewport_contract`.
- **Conferir no navegador:** Tela igual à da base. Rodar `-Stage glass` na cópia e no `frontend/`: no `frontend/` ainda reprova por G6, G8 e G13, e isso fica escrito no PR.

#### V2: Harness visual e dados fictícios

**Mergeada** no PR #177 (`f0d2919c`). O texto abaixo fica como histórico. Dev-2 (padrão), risco baixo, cache: não muda. Branch `feat/visual-v2`.

| Arquivo | Ação | O que muda |
| --- | --- | --- |
| `tests/integration/browser_harness.py` | alterado | Só acrescenta: opções do Edge e rotas simuladas que faltam |
| `tests/integration/visual_data.py` | novo | Reuniões fictícias dos roteiros |
| `tests/integration/test_frontend_visual_browser.py` | novo | Ajudantes de medida e varredura das rotas |

- `browser_harness.py` é da Onda 4 e serve a outros testes: **só acrescentar**. `run(..., extra_flags=())` soma opções ao `BROWSER_FLAGS`, sem mudar o padrão.
- `MockApi` ganha: paginação e busca em `GET /meetings` (`q`, `limit`, `offset`, como em `api.js`), `PATCH /speakers`, `PATCH /minutes`, `/export`, `/auth/pair` e `/ai`. As respostas seguem os contratos de `api.js`; toda chamada fica registrada para o teste provar que **nada** foi enviado.
- **Travado, porque os testes da `F2` e dos ajustes herdam da `MockApi`:** nomes e parâmetros de `reset(config)` e `_route(method, path, body)`, os atributos `lock`, `health` e `meetings`, e as funções `browser_harness`, `default_health`, `find_browser` e `meeting_detail`. Acrescentar parâmetro também quebra: a subclasse chama `_route` com esses três.
- `_route` não recebe a `query`. Para paginar e buscar, `handle` guarda a `query` em `self.query` dentro do mesmo `with self.lock` que chama `_route`. Duas chamadas ao mesmo tempo não podem trocar a `query` uma da outra.
- Resposta que já existe não muda. `GET /meetings` sem `q`, `limit` e `offset` devolve o mesmo de hoje.
- `visual_data.py`: `curta` (2 falantes, 1 decisão, 2 ações), `longa` (3 falantes, 40 min, no mínimo 60 falas), `historico-23` (23 reuniões em 3 meses, com os cinco estados), `falha`, `sem-fala` e `processando` (45%). Só nomes inventados, os mesmos já usados nos testes da Onda 4.
- Ajudantes do VB: tamanho e posição; contraste pelo valor computado sobre branco e preto puros; volta completa de Tab com o elemento focado inteiro e visível; troca de `media.mediaText` por `all`; `deleteRule` do `@supports`; os dois estados de movimento reduzido.
- Janelas: 320x640, 375x812, 1265x800, 640x400 e 195x422. Um navegador por roteiro, com várias medidas dentro dele, para caber no limite do CI. Sem navegador no CI é **falha**, não teste pulado.
- Sem Playwright, Selenium, Node ou outra dependência. Sem captura de tela no repositório.
- **Testes novos:** `VB::test_helpers_measure_contrast_focus_and_media`, `VB::test_fonts_are_local_and_brand_uses_cinzel`, `VB::test_every_route_opens_in_all_windows`.
- **Conferir no navegador:** Rodar a suíte da Onda 4 com o harness novo: mesmos nomes e resultados. Antes do PR, rodar também `tests/integration/test_frontend_ai_minutes_browser.py` numa cópia descartável com o harness novo sobre o head atual da `F2` (PR #159), sem commit dessa mistura; o resultado vai no PR.
- **Tempo:** anotar no PR quanto o CI subiu. Meta da V2: até 60 s.

#### V3: Estilos saem do HTML

Dev-3 (padrão), risco médio, cache: `v12`. Branch `feat/visual-v3`.

| Arquivo | Ação | O que muda |
| --- | --- | --- |
| `frontend/index.html` | alterado | Sai o bloco `<style>` (linhas 16 a 214) |
| `frontend/css/app.css` | alterado | Recebe as regras de tela, na mesma ordem, no fim |
| `frontend/css/print.css` | alterado | Recebe o `@media print`, no fim |
| `frontend/sw.js` | alterado | Número do cache |
| Testes: `W2L`, `W3C`, `W4S`, `CACHE`, `GR` | alterado | Só o que está em 4.2 |

- Mudança mecânica (D9 da spec). Copiar as regras sem reescrever, sem reordenar e sem juntar seletores. Nenhum atributo `style` novo.
- Cascata: hoje o `<style>` vem **depois** de `app.css` e `print.css`. As regras de tela vão para o fim do `app.css`; o `@media print` vai para o fim do `print.css`.
- Risco real: uma regra sem mídia que hoje vence o `print.css` passa a perder dele. Comparar o estilo computado de todos os elementos, antes e depois, em tela e com as regras de impressão ativas, nas rotas e nos seis diálogos. Diferença = ajustar a ordem, não o valor.
- O roteiro dessa comparação é descartável: fica fora do commit, e o PR traz o total de elementos comparados e zero diferença. O `VB` não é tocado aqui.
- `CACHE`: a docstring ganha "v11 reservado ao rollback da A1; visual = v12 a v26", e `test_shell_cache_never_reuses_an_older_or_reserved_number` ganha `assert number != 11`. É a trava que impede colisão com o rollback da `A1`; as fatias seguintes só trocam `EXPECTED_CACHE_NAME`.
- Cuidado: `app.css` não pode ganhar uma regra solta `.btn-row > button {`, e `audio-player-slot` só aparece dentro do primeiro `@media screen {`. Dois testes atuais vigiam isso.
- **Conferir no navegador:** Cinco rotas e seis diálogos em 375 e 1265 px, mais visualização de impressão de `curta`: igual à base.

#### V4: Vidro ligado, com todas as alternativas opacas

DC-02, DC-03, DC-04. Dev-1 (sênior), risco alto, cache: `v13`. Branch `feat/visual-v4`.

| Arquivo | Ação | O que muda |
| --- | --- | --- |
| `frontend/index.html` | alterado | Carrega `glass.css`; classes nas superfícies; opção em Ajustes |
| `frontend/css/tokens.css` | alterado | Raios novos passam a valer |
| `frontend/css/glass.css` | alterado | Regras de cada superfície |
| `frontend/css/app.css` | alterado | Texto de exemplo, sombra de card, medidor, falante escolhido |
| `frontend/css/print.css` | alterado | Anula fundo, desfoque e sombra das três classes |
| `frontend/js/app.js` | alterado | Liga preferência e teclado; `data-editing`; medidor |
| `frontend/js/views.js` | alterado | Classe `glass` na barra do editor |
| `frontend/js/player.js` | alterado | Classe `glass` no player |
| `frontend/js/preferences.js` | alterado | Só se a ligação pedir |
| `frontend/js/viewport.js` | alterado | Só se a ligação pedir |
| `frontend/sw.js` | alterado | Três arquivos novos na lista e número |
| `scripts/verify-frontend-static.ps1` | alterado | G1 a G13 passam a valer em `shell` e `all`; G6 endurecida para seletor composto |
| `Docs/PRIVACY.md` | alterado | Lista a chave `cras_reduce_transparency` |
| `tests/unit/test_frontend_glass_rule.py` | alterado | Sai o `_wire()`; `test_wired_copy_passes_every_rule` vira `test_frontend_passes_every_rule`; mutantes de seletor composto; o resto, só o que está em 4.2 |
| `tests/integration/test_frontend_visual_browser.py` | alterado | Provas da camada |
| `tests/unit/test_frontend_shell_cache.py` | alterado | Lista e número |
| Testes: `W4S`, `W3P`, `W3T`, `W2L`, `AIS` | alterado | Os outros, só o que está em 4.2 |

- **G6 endurecida (Nit da V1, PR #182).** Hoje `Invoke-GlassRule` só enxerga em `print.css` o seletor que termina exatamente em `.glass`, `.glass-dark` ou `.glass-sheet`. Seletor composto, como `.glass.x`, `.audio-player.glass`, `#id.glass`, `.glass[open]` ou `:is(.glass, .x)`, passa sem ser visto e pode devolver vidro ao papel. A V4 fecha isso **antes** de ligar as classes:
  - Olhar o último composto de cada seletor, isto é, o que vem depois do último combinador fora de parênteses. Se ele cita uma das três classes como nome inteiro, em qualquer ordem, com outra classe, id, atributo ou pseudo, inclusive dentro de `:is()` ou `:where()`, a regra vale para ele. Dentro de `:not()` não conta.
  - Separar a lista de seletores por vírgula **fora** de parênteses. Hoje a separação corta `:is(.glass, .x)` ao meio.
  - Seletor composto que mexe em fundo, desfoque ou sombra só pode escrever valor de papel: fundo opaco da lista que a G6 já aceita e `none` em `backdrop-filter`, `-webkit-backdrop-filter` e `box-shadow`.
  - Seletor composto **não conta** como o reset obrigatório. A anulação universal de cada uma das três classes continua exigida.
  - Mensagem: `G6: css/print.css: seletor composto de .glass devolve vidro ou sombra na impressao`.
  - Mutantes novos em `GR::test_each_defect_fails_with_its_rule`, todos reprovados com G6: `.glass.x` com `background: var(--glass-light) !important`; `.audio-player.glass` com `box-shadow` diferente de `none`; `:is(.glass, .x)` com desfoque; reset escrito só em seletor composto. Um caso que **passa**: composto com `#FFFFFF` e `none`, além do reset universal.
- Ordem das folhas: `tokens.css`, `app.css`, `glass.css`, `print.css`. A permissão `data-glass="on"` só é posta por `preferences.js`: sem JavaScript, tudo fica opaco.
- Superfícies, lista fechada: `nav.tab-bar` com `glass-dark`; os **seis** `<dialog>` com `glass-sheet`; `editor-sticky-bar` e `audio-player` com `glass`, na mesma string da classe atual. Nada em card, lista ou aviso.
- Os botões ganham raio de 28 px, os cards 24 px e os campos 14 px por token. Placeholder: `color: var(--fg-muted)` (`#43494F`) e `opacity: 1`.
- `.speaker-option:has(input:checked)` troca a sombra interna por `outline` (G13), mantendo a escolha visível sem depender só de cor. O medidor de som troca largura por `transform: scaleX` (G9 e CA-DC16.2).
- `#audio-player-slot` guarda `sticky` e fundo próprio em `app.css`. Só com o vidro valendo o fundo dele fica transparente, por regra em `glass.css`.
- Uma superfície por vez: a raiz recebe `data-editing` quando `renderCurrentMeeting` desenha o editor e perde em `leaveMeeting`. No desktop, `:root[data-glass="on"][data-editing] .audio-player` volta a ser opaco. Nunca mais de duas superfícies de vidro fora de diálogo.
- Ajustes ganha a seção "Aparência" com caixa de seleção nativa "Reduzir transparência" e a dica "Deixa barras e janelas opacas neste aparelho." A V17 só reorganiza.
- `backdrop-filter` cria novo referencial: nada `fixed` ou `absolute` de tela mora dentro de superfície de vidro.
- **Testes novos:** `GR::test_frontend_passes_every_rule`, `VB::test_glass_falls_back_to_opaque`, `VB::test_own_option_persists_and_turns_everything_opaque`, `VB::test_text_on_glass_keeps_contrast`, `VB::test_without_script_nothing_is_translucent`, `VB::test_tokens_reach_buttons_cards_and_fields`, `VB::test_placeholder_contrast`, `VB::test_forced_high_contrast_is_opaque_and_bordered`, `VB::test_blur_and_surface_limits`.
- **Conferir no navegador:** Vidro visível sobre fundo claro e escuro; opção liga, recarrega e continua ligada; servidor real sem erro de CSP no console.

#### V5: Ícones e quatro tipos de botão

DC-13, DC-10. Dev-1 (sênior), risco médio, cache: `v14`. Branch `feat/visual-v5`.

| Arquivo | Ação | O que muda |
| --- | --- | --- |
| `frontend/index.html` | alterado | Desenhos em `<symbol>`; ícones nos botões |
| `frontend/css/app.css` | alterado | Quatro estilos, incluindo .btn-danger inativo na interface |
| `frontend/js/views.js` | alterado | `icon()`, `el()` e `setButtonLabel()` |
| `frontend/js/app.js` | alterado | Troca de rótulo sem apagar ícone |
| `frontend/js/player.js` | alterado | Tocar e pausar com ícone |
| `frontend/css/print.css` | alterado | Ícone não imprime |
| `frontend/sw.js` | alterado | Número |
| Testes: `VB`, `W3C`, `W2C`, `W3P`, `CACHE` | alterado | `VB` ganha os testes novos; os outros, só o que está em 4.2 |

- Um só `<svg aria-hidden="true" focusable="false">` no início do `<body>` com os `<symbol>`: `i-gravar`, `i-historico`, `i-privacidade`, `i-ajustes`, `i-compartilhar`, `i-copiar`, `i-editar`, `i-mais`, `i-lixeira`, `i-tocar`, `i-pausar`, `i-seta`, `i-aviso`, `i-ok`, `i-lupa`, `i-limpar`. Desenho próprio, 24 px, traço 1,75, `currentColor`, sem gradiente. Uso: `<use href="#i-nome">`.
- `icon(name)` usa `createElementNS`, com `aria-hidden="true"` e `focusable="false"`. `el()` aceita `icon` e `short`; com eles, `text` vai para `<span class="btn-label">`. Assim os literais `text: "…"` que os testes leem continuam iguais.
- `setButtonLabel(button, text, { icon })` troca só `.btn-label` e o `<use>`. Substitui `textContent` em `btnRetryConnection`, `btnPause`, no botão do player e nos botões do `confirmWithDialog`. `textContent` direto apaga o ícone.
- Rótulo curto no celular ("Copiar", "Editar") fica visível, e o resto do nome vai num `<span>` escondido só visualmente. O nome acessível continua completo. O `textContent` do botão também: "Editar" mais " ata" escondido dá "Editar ata". `W4B`, `AL` e `AIB` acham o botão por esse texto, então ícone não leva texto. Vale também na V9 e na V10.
- O quarto estilo é .btn-danger, opaco, 56 px, fundo var(--state-recording-light) (#9E2F1B) e texto var(--ink-on-dark) (#F2F5F7), contraste 6,67:1. Na V5 só o CSS conhece a classe no app. Manter [data-confirm-ok] com .btn-primary no HTML e em uso. Sem tone nem mudança de fluxo.
- Em test_button_heights_widths_and_single_primary, criar só no teste um diálogo isolado com botão [data-confirm-ok] .btn-danger e as folhas reais. Medir altura, cores computadas e contraste com o botão visível e habilitado. Em test_disabled_buttons_keep_contrast, repetir com ele desabilitado. Remover o diálogo ao terminar. Não chamar handleDelete nem alterar o diálogo real. O QA da V5 confere no diff que não há ativação em HTML ou JS.
- Alturas: `.btn-primary` 56 px, secundário 48 px com fundo `rgba(15, 17, 19, .08)` e sem borda, discreto 44 px. A regra base `button, .button-link, .btn-secondary` vira o secundário. Exceções: "Buscar" 44, "Salvar ata" 48, "Tentar de novo" do banner 44, tocar e pausar 44.
- A partir de 769 px: largura pelo texto, de 160 a 320 px, à direita em formulário. Desabilitado: `#43494F` sobre o fundo secundário, `opacity: 1`. Contraste alto: borda de 1 px.
- Dentro do `.capture-tile`, `btn-record` recebe `btn-secondary` e continua contornado sobre o escuro, como hoje. "Importar áudio" continua o principal (CA-34.1).
- **Testes novos:** `VB::test_icons_are_local_named_and_share_one_style`, `VB::test_button_heights_widths_and_single_primary`, `VB::test_disabled_buttons_keep_contrast`.
- **Conferir no navegador:** Todos os botões das cinco rotas e dos seis diálogos em 375 e 1265 px. Pausar, continuar, tocar e tentar de novo mantêm o ícone.

#### V6: Etiquetas de status, cards e acordeões

DC-14, DC-11. Dev-1 (sênior), risco médio, cache: `v15`. Branch `feat/visual-v6`.

| Arquivo | Ação | O que muda |
| --- | --- | --- |
| `frontend/css/app.css` | alterado | `.status-tag`, card e acordeão |
| `frontend/js/views.js` | alterado | `statusTag()` e seta nos `<summary>` |
| `frontend/index.html` | alterado | Seta nos acordeões do HTML |
| `frontend/css/print.css` | alterado | Etiqueta sem fundo no papel |
| `frontend/sw.js` | alterado | Número |
| Testes: `VB`, `W2C`, `W2S`, `W3G`, `CACHE` | alterado | `VB` ganha os testes novos; os outros, só o que está em 4.2 |

- `statusTag(kind, { className, text })` devolve `<span>` com ícone e texto, 28 px de altura, letra de 14 px, raio total. Não é botão, não recebe foco e não tem cursor de clique.
- Cinco estados, par único de ícone e texto: pronta (`i-ok`), processando (ponto), falhou (`i-aviso`), sem fala (`i-gravar`) e "nova" (`i-historico`). **Os textos atuais de `statusLabel` não mudam.** Vermelho só em "Falhou".
- Na reunião, a etiqueta mantém `className: "meeting-ready-badge"` antes do texto, porque o e2e procura esse trecho.
- Card: `--bg-snow`, raio 24 px, recuo de 20 px no celular e 24 px no desktop, `--shadow-card`. Cabeçalho de acordeão com 56 px ou mais e seta de 20 px à direita. As opções internas (`.advanced-options`) continuam com 44 px.
- Seta gira 90° em `--motion-fast`; com movimento reduzido, muda na hora. `<details>` e `<summary>` nativos ficam: Enter e Espaço já abrem.
- **Testes novos:** `VB::test_status_tags_have_unique_icon_and_text`, `VB::test_accordions_open_by_keyboard_with_visible_arrow`.
- **Conferir no navegador:** Histórico com os cinco estados, também em tons de cinza; acordeões por teclado.

#### V7: Títulos, foco, movimento e rodapé

DC-07, DC-15, DC-16, DC-08. Dev-1 (sênior), risco médio, cache: `v16`. Branch `feat/visual-v7`.

| Arquivo | Ação | O que muda |
| --- | --- | --- |
| `frontend/css/app.css` | alterado | Escala de títulos, foco, movimento e rodapé |
| `frontend/index.html` | alterado | Níveis de título e texto do rodapé |
| `frontend/js/views.js` | alterado | Título do acordeão no `<summary>` |
| `frontend/js/app.js` | alterado | Classe de troca de aba |
| `frontend/sw.js` | alterado | Número |
| Testes: `VB`, `CACHE` | alterado | `VB` ganha os testes novos; os outros, só o que está em 4.2 |

- Título da tela: Cormorant itálica 500, 30 px no celular e 40 px no desktop, linha 1,12. Título em card ou diálogo: 24 px. H3: Roboto Flex 500, 18 px. Ata 17 px; resto do corpo 16 px.
- Seção em acordeão: o título fica no `<summary>` e a seção usa `aria-labelledby` para ele. O id `speakers-heading` vai para o cabeçalho de "Participantes"; `minutes-heading` e `settings-heading` ficam onde estão. Nenhum nível pulado, em nenhuma rota.
- Só o título com `tabindex="-1"` recebe `outline: none`. A regra geral `:focus-visible` (2 px, recuo de 4 px) não muda e continua checada no script.
- Diálogo e aba entram em 240 ms; toque reduz a 0,98 em 140 ms. Só `opacity` e `transform`. Com movimento reduzido, a regra atual de `app.css` cobre os componentes novos, com duração de até 0,01 ms.
- Rodapé: some até 768 px; no desktop, uma linha de 40 px, `#43494F`, com link para Privacidade. `#site-footer-text` fica como está, porque `AIM` fixa o parágrafo e o app troca o texto dele com a IA ligada: o link entra como **irmão**, fora do parágrafo. A frase que sai do rodapé precisa estar em Privacidade **no mesmo PR**.
- **Testes novos:** `VB::test_heading_sizes_levels_and_names_on_every_route`, `VB::test_heading_focus_is_silent_and_controls_keep_the_ring`, `VB::test_motion_is_short_and_off_when_reduced`, `VB::test_footer_only_on_desktop`.
- **Conferir no navegador:** Trocar de rota por teclado: título sem moldura, controles com anel. Conferir o tamanho da Cormorant na tela.

#### V8: Navegação e teclado do celular

DC-06 e apenas o recolhimento de CA-DC36.2. Dev-1 (sênior), risco alto, cache: `v17`. Branch `feat/visual-v8`.

| Arquivo | Ação | O que muda |
| --- | --- | --- |
| `frontend/index.html` | alterado | Ícone e rótulo nas abas, cabeçalho e detalhes nativos em Privacidade |
| `frontend/css/app.css` | alterado | Cápsula embaixo, barra no topo, recuos e título dos detalhes no celular. Sai o `min-width: 320px` |
| `frontend/css/glass.css` | alterado | Vidro escuro só na barra |
| `frontend/js/app.js` | alterado | `speechSpace()` desconta a barra |
| `frontend/js/viewport.js` | alterado | Só se a medida real pedir |
| `frontend/sw.js` | alterado | Número |
| Testes: `VB`, `AIS`, `W3T`, `W4B`, `CACHE` | alterado | `VB` ganha os testes novos e muda um, o das abas (4.2); os outros, só o que está em 4.2 |

- **Privacidade.** Aplicar o contrato “Detalhes técnicos na V8” da seção 4.2. A V17 mantém o componente e conclui DC-36.
- Um só `<nav class="tab-bar glass-dark">`, no **mesmo ponto do HTML** de hoje. O CSS muda a posição; a ordem do Tab não muda.
- Até 768 px: cápsula fixa de 64 px, 16 px das laterais, `bottom: max(12px, env(safe-area-inset-bottom))`, ícone de 24 px sobre rótulo de 12 px. Cabeçalho de até 56 px, opaco, que rola com a página. Recuo no fim da página de 104 px e `scroll-padding-bottom: 96px`.
- A partir de 769 px: barra fixa no topo com 64 px e rótulo de 15 px. Marca e status ficam no `<header>`, transparente e por cima, sem bloquear cliques das abas. `scroll-padding-top: 80px`; o player fica logo abaixo da barra.
- Aba ativa: cápsula `#F2F5F7`, texto `#0F1113` e `aria-current`. Anel de foco `#F2F5F7`. Em contraste alto, a ativa também fica sublinhada.
- No celular, com `data-editing` ou `data-keyboard="open"`, a barra some com `visibility: hidden`: sai da tela e do Tab. Abaixo de 480 px de altura ou 320 px de largura, ela fica no fluxo e opaca, por media query.
- **Rolagem lateral em 320 px (achado fora da `A1`, entra aqui).** Tirar `min-width: 320px` de `html` e de `body` (`app.css:10` e `:20`). Com a barra de rolagem clássica do desktop, a janela de 320 px só tem 305 px livres, e o piso de 320 força a página a rolar de lado. Nenhum teste atual fixa esse valor. `VB::test_navigation_fits_and_keeps_its_place` mede em 320 px **com a barra clássica visível**, sem o atalho `scrollbarWidth = "none"` que `AL` usa, e exige `scrollWidth ≤ clientWidth` nas cinco rotas.
- **Abaixo de 320 px (RNF-06, janela 195x422).** Nenhum piso de largura no lugar do antigo. Recuos menores, cabeçalho que quebra linha e, com o erro do player aberto, controles que rolam para fora e erro preso no topo. CSS exato, medidas e provas na seção 4.2, "Janela estreita na V8".
- `speechSpace()` em `app.js` passa a descontar a cápsula no celular e a barra no desktop, e `keepSpeechVisible()` usa o `bottom` dela no lugar de `window.innerHeight`. É o que mantém a fala tocada visível.
- **Testes novos:** `VB::test_navigation_fits_and_keeps_its_place`, `VB::test_last_control_and_focus_stay_clear_of_bars`, `VB::test_navigation_leaves_when_editing_or_typing`, `VB::test_short_or_narrow_window_keeps_navigation_in_flow`, `VB::test_keyboard_inset_math`.
- **Conferir no navegador:** Quatro abas em 320, 375 e 1265 px; Tab em todas as rotas; editor aberto no celular. Em 195x422, erro de áudio com fala tocada: erro, "Tentar de novo" e fala visíveis; Tab até "Tocar" traz o player inteiro.

#### V9: Diálogos, exclusão e impressão

DC-12, DC-19, DC-09. Dev-1 (sênior), risco alto, cache: `v18`. Branch `feat/visual-v9`.

| Arquivo | Ação | O que muda |
| --- | --- | --- |
| `frontend/index.html` | alterado | Cabeçalho, miolo e botões nos seis diálogos |
| `frontend/css/app.css` | alterado | Folha no celular e janela no desktop, sem redefinir .btn-danger |
| `frontend/css/print.css` | alterado | Barras, botões e ícones fora do papel |
| `frontend/js/views.js` | alterado | confirmWithDialog aplica e restaura o estilo da V5 |
| `frontend/js/app.js` | alterado | `handleDelete` usa `tone: "danger"` |
| `frontend/sw.js` | alterado | Número |
| Testes: `VB`, `W2C`, `CACHE` | alterado | `VB` ganha os testes novos; os outros, só o que está em 4.2 |

- Seis diálogos: `consent-dialog`, `confirm-dialog`, `pair-dialog`, `connection-dialog`, `ai-consent-dialog` e `example-dialog`. Altura até `90dvh`, rolagem só no miolo, título e botões sempre visíveis.
- HTML: "Cancelar" e depois o principal. Desktop na mesma ordem. Celular: `column-reverse`, folha colada embaixo, 32 px só nos cantos de cima, recuo com área segura. `::backdrop` a 0,48, **sem** desfoque.
- Em confirmWithDialog, inserir tone = "default" antes de cancelLabel, preservando os demais defaults e a guarda dialog.open (views.js:1330). Só handleDelete passa tone: "danger" para excluir definitivamente. Trocar .btn-primary por .btn-danger da V5 em [data-confirm-ok], com i-lixeira e "Excluir definitivamente". Manter foco inicial em "Cancelar". No finish comum a confirmação, cancelamento, Esc e close, restaurar classe, ícone e rótulo padrão antes de resolver e devolver o foco ao opener ainda conectado.
- `consent-dialog`: nenhum `<button>` antes de `#consent-ai-notice`, nem no cabeçalho. `AIM` exige o aviso da IA depois de `#consent-text` e antes do primeiro botão.
- Em test_delete_confirmation_is_red_safe_and_resets, abrir a exclusão pelo app com dados fictícios. Conferir estilo, lixeira e foco. Enter imediato cancela sem enviar DELETE. Conferir restauração em cada saída e reabrir o mesmo diálogo para "Substituir ata" com .btn-primary, sem vermelho nem lixeira. replaceMinutesPrompt, reprocessamento e demais usos mantêm o tom padrão.
- Papel: fundo branco, texto preto, raio 0, sem sombra e sem desfoque. A reunião `curta` e a `longa` imprimem o mesmo texto de hoje.
- **Testes novos:** `VB::test_six_dialogs_fit_order_and_return_focus`, `VB::test_delete_confirmation_is_red_safe_and_resets`, `VB::test_print_is_plain_white`.
- **Conferir no navegador:** Abrir os seis em 320 e 1265 px; excluir com dado fictício; confirmar substituição de ata sem vermelho; PDF de `curta` e `longa`, com e sem transcrição.

#### V10: Reunião pronta e lista de ações

DC-18, DC-29. Dev-3 (padrão), risco médio, cache: `v19`. Branch `feat/visual-v10`.

| Arquivo | Ação | O que muda |
| --- | --- | --- |
| `frontend/js/views.js` | alterado | `deliveryActionsBar`, `timeLink` e a lista de ações dentro de `minutesArticle` |
| `frontend/css/app.css` | alterado | Linhas de ação e botão de tempo |
| `frontend/css/print.css` | alterado | "Mais" fora do papel |
| `frontend/js/app.js` | alterado | Etiqueta "Com transcrição" |
| `frontend/sw.js` | alterado | Número |
| Testes: `VB`, `W2L`, `W2C`, `W3T`, `CACHE` | alterado | `VB` ganha os testes novos; os outros, só o que está em 4.2 |

- Celular: linha 1 "Compartilhar" (56 px); linha 2 "Copiar", "Editar" e "Mais" (48 px). Sem `navigator.share`, "Copiar texto" ocupa a linha 1, como hoje. Desktop: uma linha, "Copiar texto" principal.
- "Mais" é um `<details>` com id, para `readMeetingUi` guardar o estado. Dentro: "Baixar arquivo de texto", "Imprimir / PDF" e "Incluir a transcrição". Etiqueta "Com transcrição" junto do botão quando a caixa estiver marcada.
- Ação em três linhas: o texto, "Responsável: Lia" e "Prazo: até sexta-feira"; tempo como botão `▶ 01:11` de 44 px, sem parênteses, preso à última palavra para nunca ficar sozinho numa linha.
- `actionRow` (`views.js:1047`) é a linha do **editor** e não muda aqui. A ação lida nasce dentro de `minutesArticle` (`views.js:972`).
- **Só a tela muda.** O texto copiado e o arquivo vêm de `/export`, no servidor. A frase impressa atual, com `(em 01:11)`, fica num elemento `.print-only`.
- Os literais que o e2e procura continuam: `"Compartilhar"`, `"Copiar texto"`, `text: "Editar ata"`, `"Baixar arquivo de texto"`, `"Imprimir / PDF"` e `className: "delivery-actions-bar"`.
- **Testes novos:** `VB::test_ready_meeting_starts_with_the_summary`, `VB::test_more_menu_and_transcript_tag`, `VB::test_actions_show_three_lines_and_times`, `VB::test_copy_export_and_print_text_do_not_change`.
- **Conferir no navegador:** `curta` e `longa` em 375 e 1265 px; copiar, baixar e imprimir com e sem transcrição.

#### V11: Editor de ata

DC-24. Dev-3 (padrão), risco médio, cache: `v20`. Branch `feat/visual-v11`.

| Arquivo | Ação | O que muda |
| --- | --- | --- |
| `frontend/js/views.js` | alterado | Rótulo "Cancelar" na barra |
| `frontend/css/app.css` | alterado | Barra baixa e recuo de rolagem |
| `frontend/sw.js` | alterado | Número |
| Testes: `VB`, `W2L`, `W3I`, `W2C`, `CACHE` | alterado | `VB` ganha os testes novos; os outros, só o que está em 4.2 |

- Dois botões lado a lado, 48 px: "Cancelar" e "Salvar ata". Barra de até 80 px, fora a área segura.
- `bottom: var(--keyboard-inset, 0px)` na barra. Campo com `scroll-margin-bottom` igual à altura da barra mais o teclado: o último campo cabe inteiro acima dela.
- `id="editor-sticky-bar"` e `id="btn-save-minutes"` ficam. Perguntar antes de perder mudança e travar offline continuam iguais.
- **Testes novos:** `VB::test_editor_bar_is_short_and_rises_with_the_keyboard`.
- **Conferir no navegador:** Editar `longa` em 320 e 375 px; simular teclado com `--keyboard-inset`.

#### V12: Histórico e busca

DC-28, DC-20, DC-35. Dev-3 (padrão), risco médio, cache: `v21`. Branch `feat/visual-v12`.

| Arquivo | Ação | O que muda |
| --- | --- | --- |
| `frontend/index.html` | alterado | Campo com lupa, "Limpar" e "Buscar" dentro |
| `frontend/js/views.js` | alterado | Lista por mês e linha do histórico |
| `frontend/js/app.js` | alterado | `loadHistory`, `updateHistoryStatus`, `replaceHistoryItem`, `purgeMeetingState` |
| `frontend/css/app.css` | alterado | Card único e campo cápsula |
| `frontend/sw.js` | alterado | Número |
| Testes: `VB`, `W2S`, `W2C`, `W3G`, `CACHE` | alterado | `VB` ganha os testes novos; os outros, só o que está em 4.2 |

- Um card com linhas de 72 px ou mais e divisor com recuo. Título sem sublinhado, data e duração, etiqueta e seta. Link e "Excluir" são **irmãos**, nunca um dentro do outro.
- "Excluir": discreto, 44 px, canto inferior direito, a 12 px ou mais do link. Nome acessível "Excluir definitivamente: título".
- Mês em título (`Dezembro de 2026`), no fuso do aparelho. Ao carregar mais, o mês que continua não se repete. Ao excluir a última reunião do mês, o título some.
- Busca: cápsula de 56 px, lupa à esquerda, "Limpar" em `#43494F` com nome, "Buscar" de 44 px dentro. O "x" azul do navegador some. Contagem a 16 px. Enter e botão buscam.
- Sem resultado: "Tente outra palavra ou uma data, como 15/12/2026." e "Limpar busca", que devolve a lista inteira e o foco ao campo. A página carrega 20 por vez: a contagem volta a 23 e "Carregar mais" traz as outras.
- **Testes novos:** `VB::test_history_is_one_card_grouped_by_month`, `VB::test_delete_is_separate_from_the_link`, `VB::test_search_field_is_compact_and_clearable`, `VB::test_empty_search_can_be_cleared`.
- **Conferir no navegador:** `historico-23` em 375 px: carregar mais, buscar, limpar, excluir uma e a última do mês.

#### V13: Processando, falha e sem fala

DC-33, DC-34. Dev-3 (padrão), risco médio, cache: `v22`. Branch `feat/visual-v13`.

| Arquivo | Ação | O que muda |
| --- | --- | --- |
| `frontend/js/views.js` | alterado | `renderProcessingCard` e `updateProcessingCard` |
| `frontend/css/app.css` | alterado | Percentual, barra e aviso |
| `frontend/js/app.js` | alterado | Só se o anúncio de etapa pedir |
| `frontend/sw.js` | alterado | Número |
| Testes: `VB`, `W2S`, `W3G`, `W4F`, `E2E`, `CACHE`; `GR` só se 4.2 pedir | alterado | `VB` ganha os testes novos; os outros, só o que está em 4.2 |

- Percentual em 40 px só quando existir; etapa ao lado; barra de 12 px com pontas redondas; "Voltar ao histórico" continua. A região anunciada fala só a troca de etapa.
- Falha: aviso único com ícone sobre `#F2F5F7`, texto `#9E2F1B`. O título da tela não repete a frase. Textos: "Não foi possível transcrever o áudio.", "Não encontramos fala neste áudio." e "O áudio continua guardado no PC."
- `return "Nenhuma fala detectada";` continua em `statusLabel`, porque o e2e e a lista usam. Só o card muda: dentro de `renderProcessingCard` a frase passa a ser a nova, uma vez, e `W2S` e `E2E` acompanham (4.2). **Não mexer em `TRANSCRIPTION_ERROR_TEXTS`.**
- Botões atuais ficam, com os literais `text: "Processar novamente"` e `text: "Gravar ou importar outro áudio"`.
- **Testes novos:** `VB::test_processing_shows_percentage_and_announces_stage_only`, `VB::test_failure_is_said_once_with_its_actions`.
- **Conferir no navegador:** `processando`, `falha` e `sem-fala` em 375 e 1265 px.

#### V14: Player e nomes dos falantes

DC-30, DC-31. Dev-1 (sênior), risco alto, cache: `v23`. Branch `feat/visual-v14`.

**Antes de retomar.** Somente após aprovação e merge desta emenda na sandbox, o Dev-1 sincroniza o próprio #223 com a ponta atual de `sandbox/visual-liquid-glass`. Preservar o histórico de G2/G3 em `Docs/STATE.md` e atualizar a situação da fatia, sem restaurar o STATE antigo. Conferir a ancestralidade do merge G3 no novo head e registrar base e head. Só então retomar a V14 no mesmo PR. Repetir CI e QA sobre o head corrigido. A V15 espera o merge da V14.

| Arquivo | Ação | O que muda |
| --- | --- | --- |
| `frontend/js/player.js` | alterado | `range` nativo e aviso de reprodução |
| `frontend/js/views.js` | alterado | "Ouvir" e primeira frase por falante |
| `frontend/js/app.js` | alterado | "Salvar nomes" e clique em "Ouvir" |
| `frontend/css/app.css` | alterado | Trilho, ponto, relógio adaptável e prévia por falante |
| `frontend/css/glass.css` | alterado | Player abaixo da barra no desktop |
| `frontend/sw.js` | alterado | Número |
| Testes: `VB`, `W3P`, `W3T`, `W3C`, `W2L`, `CACHE` | alterado | `VB` ganha os testes novos; os outros, só o que está em 4.2 |

- É **troca sem regressão**: o player já arrasta hoje. `role="slider"` vira `<input type="range" min="0" step="1" aria-label="Posição do áudio">` com `aria-valuetext` em minutos e segundos.
- **DC-30.** Tocar/pausar (44×44 px) e `range` (alvo ≥ 44×44 px, trilho 6 px, ponto 20 px) ficam juntos, nessa ordem. O player inteiro com bordas mede de 64 a 72 px sem erro. Manter fontes, ordem de leitura, Tab e foco.
- **Transição pelo conteúdo.** `L` é a largura interna de `.audio-player-controls`, sem bordas nem recuos. `M = 44 + 44 + espaço entre botão e barra + espaço entre barra e tempo + largura natural do relógio atual`, em px CSS. Com `L ≥ M`, uma linha, tempo à direita. Com `L < M`, só o tempo passa para uma linha própria abaixo dos dois alvos. Reavaliar ao redimensionar e ao mudar o texto, inclusive ao entrar nas horas. Sem breakpoint fixo para o relógio.
- No CSS, permitir quebra entre itens, barra flexível com mínimo de 44 px, sem espaço vertical extra. Manter `.audio-player-time` indivisível, sem teto de largura, abreviação ou corte. No #223, remover a restrição de `3.1rem` e a quebra interna. Com fonte de `0.875rem` e altura de linha 1,2, 44 + 16,8 px cabem no bloco de 64 px a 16 px de raiz.
- Abaixo de 320 px, aplicar a regra da V8 ao conjunto completo, inclusive ao tempo na segunda linha (§4.2).
- O preenchimento vem do `<progress aria-hidden="true">` que já existe, atrás do `range` de trilho transparente. Não usar gradiente (G10) nem sombra (G13).
- `handleSliderKey` continua: setas 5 s, Page Up e Page Down 30 s, ignora tecla com modificador. Parar, trocar de reunião, travar ou soltar o botão termina o arraste.
- Player desabilitado bloqueia toda entrada. Erro abre abaixo do conjunto, em caixa opaca, com `.audio-player-error` e `.audio-player-error-text`. `.audio-player-toggle`, "Tocar" e "Pausar" ficam.
- **DC-31.** Botão “Ouvir” com `data-play-from` no primeiro trecho. A primeira frase permanece inteira no DOM, em uma linha com corte visual no fim. Abaixo de 320 px de viewport, `.speaker-quote` usa toda a largura da linha seguinte, abaixo de “Ouvir” e também de “Pausar”, com a mesma fonte de `0.9375rem`. Preservar a primeira palavra e espaço para as reticências em `longa`. Enquanto toca, “Ouvir” vira “Pausar” por `onPlaybackChange` em `player.js`. Manter um só ouvinte de clique delegado.
- "Salvar nomes" só fica ativo com nome diferente do salvo. `applyConnectivityLock`, `restoreMeetingUi` e o `catch` de `handleRename` chamam a **mesma** função de sincronização. Nome digitado sobrevive à reconexão.
- **Testes novos:** `VB::test_player_is_one_line_and_a_native_range`, `VB::test_player_moves_by_drag_touch_and_keys`, `VB::test_played_speech_stays_below_the_player`, `VB::test_speakers_can_be_heard_and_named_with_transcript_closed`.
- **Conferir no navegador:** Edge e Firefox, `longa`, tocar, arrastar, teclas, relógio, erro de áudio, foco e nomear os três falantes com a transcrição fechada. Provas do #223 em §4.2 e registro humano separado em §5.5.

#### V15: Gravar, gravando e aviso de gravação

DC-27, DC-26, DC-23. Dev-1 (sênior), risco alto, cache: `v24`. Branch `feat/visual-v15`.

| Arquivo | Ação | O que muda |
| --- | --- | --- |
| `frontend/index.html` | alterado | Ordem do aviso; campos depois do arquivo |
| `frontend/js/app.js` | alterado | `updateFilePicker` e explicação do botão apagado |
| `frontend/css/app.css` | alterado | Bloco de gravação |
| `frontend/sw.js` | alterado | Número |
| Testes: `VB`, `W3C`, `W2S`, `CACHE` | alterado | Três provas novas em `VB`. Nos testes existentes, só a lista de 4.2, inclusive o preparo da V6 |

- **Controle de LGPD: o que trava o início não muda.** `askConsent`, `syncCaptureLock` e o foco inicial em `consent-check` ficam. Sem a marca, não grava por clique, Enter ou script.
- Ordem do aviso: texto, linha da IA quando houver, confirmação obrigatória, "Detalhes (opcional)" fechado, botões. Até 480 px em 375 px de largura sem a linha da IA; com ela, confirmação e "Iniciar gravação" visíveis sem rolar em 375x667.
- "Detalhes (opcional)" envolve título, participantes e o `<details id="consent-advanced-options">` atual. Quando a regra atual abre as opções avançadas sozinha, abre também o de fora. Os ids ficam.
- Botão apagado explica: "Marque a confirmação para começar.", ligado por `aria-describedby` com `toggleDescribedBy`; some quando a marca entra.
- Gravando: bloco opaco `#07080A`, raio 32 px, tempo em 56 px com `tabular-nums`, ponto e "Gravando" sempre juntos. "Encerrar e enviar" principal, "Pausar" secundário, "Descartar gravação" discreta e a 24 px ou mais das outras.
- Importar: sem arquivo, só formatos e "Escolher arquivo de áudio". Com arquivo, nome, título, participantes e "Enviar arquivo". Trocar o arquivo não apaga o que foi digitado. Mesmo número de passos.
- `#import-ai-notice` não é campo: com a IA ligada, continua visível **mesmo sem arquivo**, depois do `</details>` e antes de `#btn-import`. `AIM` fixa o lugar e `AIB` espera o texto.
- **Regressão da V6 (4.2).** Só no preparo da V6 em #/gravar, selecionar áudio fictício no harness para expor #import-advanced-options e abrir “Detalhes (opcional)” no diálogo para expor #consent-advanced-options. Usar File e DataTransfer da janela do harness em #import-file e disparar change, sem upload. Após showModal(), acionar o summary externo. Aguardar visibilidade antes de cada probe. Os dois acordeões internos começam fechados. Não forçar visibilidade, alterar probe, KEYS_EXPECTED, asserts ou o cenário da reunião. Preservar foco, Enter e Espaço reais (trusted) para abrir e fechar, seta, giro e geometria em 360, 375, 390 e 1265 px com movimento normal e reduzido.
- Em cenários independentes, test_import_without_file_shows_no_fields começa sem arquivo e comprova ausência de campos. test_consent_order_height_and_lock verifica o aviso com detalhes externos inicialmente fechados, foco em consent-check e bloqueio sem confirmação por clique, Enter e script.
- **Testes novos:** `VB::test_consent_order_height_and_lock`, `VB::test_recording_block_is_opaque_and_steady`, `VB::test_import_without_file_shows_no_fields`.
- **Conferir no navegador:** Gravar com áudio fictício do harness, pausar, descartar, encerrar; aviso com e sem a linha da IA.

#### V16: Conexão, pareamento e aviso sem conexão

DC-21, DC-22, DC-25. Dev-1 (sênior), risco alto, cache: `v25`. Branch `feat/visual-v16`.

| Arquivo | Ação | O que muda |
| --- | --- | --- |
| `frontend/index.html` | alterado | Textos e botões dos dois diálogos e do banner |
| `frontend/js/app.js` | alterado | Mensagens da tabela abaixo; mostrar e esconder o código |
| `frontend/css/app.css` | alterado | Banner baixo e erro do campo |
| `Docs/ACESSO-MOBILE.md` | alterado | Nomes novos das telas |
| `Docs/PRIVACY.md` | alterado | Nome novo do botão "Voltar ao padrão" |
| `frontend/sw.js` | alterado | Número |
| Testes: `VB`, `W3C`, `AL`, `CACHE` | alterado | `VB` ganha os testes novos; os outros, só o que está em 4.2 |

- **Emenda G1 da DC-22 (G2 #230).** `scripts/start-local.ps1:193` imprime o código no bloco `CODIGO DE PAREAMENTO` da janela em que o script foi iniciado no PC (o console), quando o app é aberto para o celular (`-ExposeTailscale` ou `-ExposeLan`). Ele não aparece na janela do Cras Atas. Diálogo e mensagens de recuperação usam a indicação do intent, sem jargão, e não apontam a janela do app.
- **Só texto e aparência.** Rotas `/auth/*`, cookie, código, limite de tentativas e `localStorage["cras_api_base"]` não mudam.
- Conexão: "Servidor em uso: este computador (padrão)"; dica "Só preencha se o app foi aberto por outro endereço. Copie o endereço mostrado no PC."; botões "Testar e salvar" (principal), "Fechar" (secundário) e "Voltar ao padrão" (discreto).
- Pareamento: "Conectar este celular" e "No PC, procure o código na janela em que você iniciou o Cras Atas. Digite o código aqui."; botão mostra e esconde o código com `aria-pressed`; ao fechar, volta a esconder; erro logo abaixo do campo, por `aria-describedby`.
- **Recuperação com a mesma indicação.** O campo vazio (`app.js:398`), o código incorreto (`app.js:413`) e o aviso de aparelho ainda não conectado (`app.js:1113`) repetem onde está o código, sem jargão e sem apontar a janela do app. As frases exatas estão na tabela abaixo; `CA-DC22.2` a `CA-DC22.4` continuam valendo.
- Banner: "Sem conexão com o PC", "Veja se o PC está ligado e com o cras.atas aberto.", "Tentar de novo" e "Ajustar conexão". Até 150 px, opaco, `role="alert"`. A etiqueta do topo muda junto. A regra de foco da Onda 3 fica.
- **Textos que mudam, um a um.** Linhas da origem `3005e6b7`. O que a crítica não escreveu está aqui, e **aprovar este G3 aprova estas frases**. Copiar sem mudar palavra.

| Onde | Hoje | Passa a ser |
| --- | --- | --- |
| `app.js:338` | Este aparelho precisa ser pareado com o PC para continuar. | Este aparelho precisa ser conectado ao PC para continuar. |
| `app.js:398` | Digite o código de pareamento. | Digite o código que aparece no PC, na janela em que você iniciou o Cras Atas. |
| `app.js:408` e `988` | Aparelho pareado com o PC. | Aparelho conectado ao PC. |
| `app.js:413` | Código incorreto. Confira o código exibido no terminal do PC. | Código incorreto. Confira o código que aparece no PC, na janela em que você iniciou o Cras Atas. |
| `app.js:757` e `index.html:536` | Mesma origem (padrão) | este computador (padrão) |
| `app.js:802` | Informe o endereço do PC ou use “Usar mesma origem (padrão)”. | Informe o endereço do PC ou use “Voltar ao padrão”. |
| `app.js:840` | …e se o celular está no Tailscale ou no mesmo Wi-Fi. | …e se o celular está na mesma rede do PC. |
| `app.js:868` | Usando a mesma origem desta página. | Usando este computador (padrão). |
| `app.js:912` | …Informe o endereço do Tailscale ou do Wi-Fi. | …Informe o endereço que o celular usa para abrir o app. |
| `app.js:927` | QR code de pareamento do celular | QR code para conectar o celular |
| `app.js:942` | …(ou em um aparelho já pareado). | …(ou em um aparelho já conectado). |
| `app.js:992` | Link de pareamento expirado ou já usado. Gere um novo QR code no PC. | Link de conexão expirado ou já usado. Gere um novo QR code no PC. |
| `app.js:999` | Não foi possível parear este aparelho. | Não foi possível conectar este aparelho. |
| `app.js:1017` | Este aparelho já está pareado com o PC. | Este aparelho já está conectado ao PC. |
| `app.js:1113` | Este aparelho ainda não foi pareado. Use o código exibido no terminal do PC. | Este aparelho ainda não foi conectado. Use o código que aparece no PC, na janela em que você iniciou o Cras Atas. |
| `index.html:245` | …pelo endereço HTTPS do Tailscale Serve ou use… | …pelo endereço HTTPS do PC ou use… |
| `index.html:399` | …abra o endereço do PC (Tailscale ou Wi-Fi) e pareie o aparelho. O passo a passo está no guia `Docs/ACESSO-MOBILE.md`. | …abra o endereço do PC e conecte o aparelho com o QR code ou com o código que aparece no PC, na janela em que você iniciou o Cras Atas. |
| `index.html:406` e `539` (texto de exemplo) | `https://<seu-pc>.<sua-tailnet>.ts.net` | `https://endereco-do-pc` |
| `index.html:407` | Use o endereço HTTPS do Tailscale ou o endereço do PC no Wi-Fi. Em branco… | Use o endereço que o celular usa para abrir o app. Em branco… |
| `index.html:409` | Mostrar QR code para parear celular | Mostrar QR code para conectar celular |
| `index.html:519` | Código de pareamento | Código |
| `index.html:524` | Parear | Conectar |
| `index.html:547` | Usar mesma origem (padrão) | Voltar ao padrão |

- `index.html:233`, `517`, `518` e `540` recebem os textos dos três itens acima (Banner, Pareamento e Conexão).
- Nada visível nesses fluxos com "origem", "tailnet", "Tailscale", "parear", "terminal" ou `Docs/`. **Três exceções, que esta fatia não toca:** `ai-text.js:47` ("Celulares pareados também usam a sua conta. Pareie só aparelhos seus."), texto do aviso de consentimento da #105, guardado por hash e por versão; `ai-text.js:107` ("Pareie este aparelho com o PC para ver o estado da ata com IA."), porque a spec proíbe o visual de tocar em `ai-text.js`; e mensagem que vem pronta do servidor, porque `backend/` não muda. A linha "Acesso" de `views.js:349` muda na V17, que já é dona desse trecho.
- O aviso "Sem conexão com o PC local. Confira o servidor e a rede e leia o QR code de novo." é da `A1` e fica como está.
- O código não vai para log, URL, `localStorage` nem captura. **Também não vai para evidência:** o registro da prova manual não mostra o código.
- **Prova manual no G4 (`CA-DC22.5`).** Em segundo aparelho real, seguindo apenas o texto do diálogo e das mensagens de recuperação, localizar e usar o código no PC sem ler nem usar o QR e concluir a conexão. Depois, conectar o aparelho também por QR. Registrar aparelho, versão, resultado, se o texto bastou e os dois caminhos, sem expor o código (seção 5.5). Se o texto confundir, volta ao Maestro.
- **Lista fechada (4.2).** Nenhum teste atual fixa as frases do diálogo ou das mensagens de recuperação; a lista fechada da V16 continua com as três linhas da seção 4.2, sem linha nova.
- **Testes novos:** `VB::test_connection_dialog_uses_plain_words`, `VB::test_pairing_dialog_explains_and_shows_the_code`, `VB::test_offline_banner_is_compact_and_in_sync`. `test_pairing_dialog_explains_and_shows_the_code` confere o título e o texto do intent, o campo vazio, o código incorreto e o aviso de aparelho ainda não conectado, todos com a indicação de onde está o código, sem "parear", "terminal" ou jargão, além de mostrar e esconder com `aria-pressed`, erro ligado por `aria-describedby`, foco e a conexão real no harness; o aviso de aparelho ainda não conectado pode ser um segundo cenário no mesmo teste.
- **Conferir no navegador:** Derrubar e voltar o servidor simulado; campo vazio, código errado, código certo e endereço inválido; aviso de aparelho ainda não conectado. No G4, a prova manual em segundo aparelho real (`CA-DC22.5`) fica com o registro da seção 5.5.

#### V17: Ajustes, Privacidade e varredura final

DC-32, DC-36. Dev-1 (sênior), risco alto, cache: `v26`. Branch `feat/visual-v17`.

| Arquivo | Ação | O que muda |
| --- | --- | --- |
| `frontend/index.html` | alterado | Três seções em Ajustes; cards em Privacidade |
| `frontend/js/views.js` | alterado | `renderPrivacyRuntime`; origem da ata vai de `minutesArticle` para `meetingHeader` |
| `frontend/js/app.js` | alterado | Conexão dentro de Ajustes |
| `frontend/js/ai-settings.js` | alterado | Aviso da IA em card opaco |
| `frontend/css/app.css` | alterado | Cards, seções e alvo do link do rodapé |
| `frontend/sw.js` | alterado | Número |
| `tests/integration/test_frontend_visual_browser.py` | alterado | Provas e varredura final |
| Testes: `W2S`, `AIS`, `AIM`, `CACHE` | alterado | Os outros, só o que está em 4.2 |

- Mesma rota `configuracoes` e mesmo rótulo "Ajustes". Três seções, nesta ordem: Aparência, Conexão e Ata com IA.
- Aviso de envio à IA em card opaco dentro da folha, confirmação **desmarcada** ao abrir. **`ai-text.js` não muda:** os textos são guardados por hash.
- Origem da ata junto da data: mover **só** o parágrafo `className: "minutes-origin screen-only", text: minutesOriginText(minutes)` de `minutesArticle` (`views.js:972`) para `meetingHeader` (`views.js:655`), logo abaixo de `.meeting-meta-compact`. Mesma classe, mesmo texto, uma vez só na tela. O aviso `MINUTES_CHECK_NOTICE`, com o seu `if (isAiWrittenMinutes(minutes))`, **fica** no artigo.
- Linha "Acesso" de `renderPrivacyRuntime` (`views.js:349`): "Protegido por código de pareamento (aparelho pareado)" vira "Protegido por código (aparelho conectado)", e a versão curta vira "Protegido por código".
- Privacidade abre com "Suas reuniões ficam no seu PC.", inteiro sem rolar em 375 px. Com a IA ligada, esse card inclui a frase de envio já aprovada na F1 e na F2. `#privacy-intro` e `#ai-settings-intro` continuam no HTML com o texto atual, porque `AIM` e `AIS` os leem.
- Quatro cards curtos. Manter “Detalhes técnicos” da V8 na mesma posição, fechado por padrão, com as provas da seção 4.2 nos dois estados. Mostrar ali o nome do guia e manter a linha “Gerador da ata” conforme o contrato abaixo. Espaço livre em GB inteiros, 1 GB = 1.024 MB: 374.583 MB aparece como "366 GB livres". O QR de conexão continua em Privacidade.
- **DC-36, RF-27.** A crítica e o intent citam o rótulo no diagnóstico. A spec coloca o motor em “Detalhes técnicos” e exige informação sem perda. A V8 já contém `#privacy-runtime` nesse bloco (`index.html:251–253`). Manter `minutesEngineRuntimeText` e a linha de `renderPrivacyRuntime` (`views.js:334–341,379`). “Gerador da ata” mostra “Local extrativo (sem internet)” só ali no modo local. Trocar por “No PC” perderia o método e a indicação de funcionamento sem internet. Não confundir configuração com origem de uma ata após fallback.
- **Prova de tela.** Em VB::test_privacy_opens_with_a_short_card, simular sem conta nem envio. Fechado: nenhum rótulo técnico nos cards. Aberto: conferir o valor visível associado a Gerador da ata. local_extractive sem serviço externo exige “Local extrativo (sem internet)” e “100% local no seu PC”. Claude/Anthropic, ChatGPT/OpenAI e openai_compatible com serviço externo ativo exigem identificação distinta, sem os dois textos locais. Mesmo fechado, o primeiro card informa o envio do texto e preserva o aviso de áudio no PC nos três casos externos. Voltar ao local limpa o aviso de envio. Verificar o par `dt`/`dd` no DOM renderizado, fechar de novo e conferir que o valor fica oculto. Para o serviço compatível, exigir “Serviço compatível com OpenAI configurado no PC”, sem atribuir o envio à OpenAI.
- **Comandos no G4.** `uv run pytest tests/unit/test_frontend_ai_minutes.py::test_privacy_text_is_local_when_ai_is_off -v` e `uv run pytest tests/integration/test_frontend_visual_browser.py::test_privacy_opens_with_a_short_card -v`. Ambos devem passar sem skips. A busca por literal no fonte sozinha não prova o que o usuário lê.
- Nada some: o PR traz a lista de informações antes e depois, uma por linha, com o lugar novo.
- Fecha com a varredura final das cinco rotas nas cinco janelas: rolagem lateral, contraste, alvo e foco.
- **DC-08 e RNF-07.** A linha visual mede 40 px. A V7 contém a caixa do link dentro dela (até 0,5 px de tolerância por lado, logo no máximo 41 px). O G2 mede o alvo e não prescreve a caixa DOM para esse teste. A regra de getBoundingClientRect().top da spec trata de posições iniciais. Medir separadamente a caixa visual e a superfície contínua que ativa o mesmo link, sem excluir nenhum controle da varredura.
- **Somente em tela acima de 768 px**, ampliar em app.css a área do próprio .site-footer-link com pseudo-elemento transparente retangular, posicionado em relação ao link, mesma largura, alinhado pela base e com pelo menos 44 px de altura. Com borda superior de 1 px no rodapé, 39 px do link mais 5 px acima dão 44 px. Reservar espaço livre acima e abaixo no fluxo fora da linha para a extensão e o anel (2 px com recuo de 4 px, CA-DC15.2). Não deslocar controles sobre o conteúdo, duplicar link, mudar ordem, interceptar cliques por script ou criar rolagem lateral. Preservar texto, cor, destino e informação de CA-DC08.1–3.
- **Prova em VB::test_final_sweep_scroll_contrast_target_and_focus.** Manter a matriz completa e a regra geral 44×44 px (56 px onde exigido). Nas cinco rotas, incluir 769×800 e 1265×800, IA simulada ligada e desligada, fontes prontas e rolagem no fim sem Tab. Registrar caixa do link e rodapé e limites efetivos do alvo em px CSS. Derivar o retângulo do pseudo-elemento pelos estilos computados e bloco de referência real, sem arredondar, descontar recortes e exigir largura e altura ≥44, inteiro na janela. A declaração CSS sozinha não prova o alvo.
- **Bordas e interior.** No documento do app, exigir que elementFromPoint devolva o próprio link em toda a malha de centros de pixels (passo ≤1 px), incluindo uma faixa a 0,5 px por dentro das quatro bordas e os cantos. Verificar ausência de interseção com texto, controles vizinhos e barras pelos retângulos, inclusive sob a extensão. Checar que pontos 1 px por fora não acionam o link e que os vizinhos seguem acessíveis. Repetir com foco. Até 768 px, inclusive 320, 375 e 768, exigir display none, altura zero, sem alvo ou parada de Tab.
- **Ativação.** Usar o mecanismo de entrada real do navegador de VB, compensando a posição do iframe. A partir de Gravar, clicar no centro, nos quatro cantos e nos pontos médios das quatro bordas internas, inclusive acima da caixa visual. Restaurar rota e rolagem e medir novamente antes de cada clique. Exigir #/privacidade e tela visível em cada caso. Tab e Shift+Tab alcançam e deixam o link na ordem, com anel inteiro sem corte ou cobertura, e Enter abre Privacidade. Não usar link.click() como prova da área.
- **Controles negativos na mesma prova**, em páginas isoladas e descartáveis. Remover a extensão (39 px), reduzi-la para altura total de 43 px, cortar a faixa superior e cobrir um canto com outro alvo, um caso por vez. Exigir que a mesma verificação detecte cada defeito pela causa esperada. A página sem mutação deve passar. Se o espaço livre ou a prova faltar, parar G4 e devolver ao G3.
- **G4, sem skips.** `uv run pytest tests/integration/test_frontend_visual_browser.py -k "footer_only_on_desktop or heading_focus_is_silent or last_control_and_focus or final_sweep_scroll_contrast_target_and_focus" -v` deve passar nos quatro testes.
- **Testes novos:** `VB::test_settings_has_three_sections`, `VB::test_ai_consent_is_opaque_and_starts_unchecked`, `VB::test_privacy_opens_with_a_short_card`, `VB::test_final_sweep_scroll_contrast_target_and_focus`.
- **Conferir no navegador:** Ajustes e Privacidade com a IA desligada e ligada (simulada, sem conta).

#### V18: Correções pontuais do Design Critic (DC-10 × DC-29 e DC-34 / RF-25)

DC-10, DC-29, DC-34 (RF-10, RF-18, RF-25). Dev-3 (padrão), risco baixo, cache: `v27`. Branch `feat/visual-v18`. Base `sandbox/visual-liquid-glass` após merge da V17 (#234, `7a354e56`) e aprovação desta emenda G3.

| Arquivo | Ação | O que muda |
| --- | --- | --- |
| `frontend/css/app.css` | alterado | Inclui `.time-link` na lista `:not(...)` da regra desktop (`@media (min-width: 769px)`, linhas 1903–1904) |
| `frontend/js/views.js` | alterado | Omite o `<h2>` interno em `#processamento` dentro de `renderProcessingCard` (linhas 572–574) quando `failed` |
| `frontend/sw.js` | alterado | Sobe `CACHE_NAME` para `"cras-atas-shell-v27"` |
| `tests/unit/test_frontend_shell_cache.py` | alterado | Atualiza `EXPECTED_CACHE_NAME = "cras-atas-shell-v27"` (e comentário da faixa `v12 a v27`) |
| `tests/integration/test_frontend_visual_browser.py` | alterado | Prova de regressão `VB::test_v18_compact_time_links_and_single_failed_title` |

- **Escopo estrito dentro do G1 e G2 aprovados:** `intent.md` e `spec.md` não mudam. `spec.md:378` (`CA-DC10.3`) já isenta "textos menores em linha" do `min-width` de 160 px em 1265 px, e `spec.md:66,402` (`RF-25` e `DC-34`) já exigem uma informação principal, uma vez só.
- **Desvio 1 — DC-10 × DC-29 (botões `.time-link` no desktop):** em `@media (min-width: 769px)` (`frontend/css/app.css:1903-1904`), trocar `button:not(.btn-tertiary, .btn-tertiary-danger, .audio-player-toggle, .speaker-play, .health-trigger)` por `button:not(.btn-tertiary, .btn-tertiary-danger, .audio-player-toggle, .speaker-play, .health-trigger, .time-link)`. Os botões `.time-link` em "Tópicos e decisões" e na transcrição deixam de herdar `min-width: min(160px, 100%)`, preservando `min-width: var(--target-min)` (`44px`), `min-height: 44px` e largura automática. Manter o formato textual `"(em 00:43)"` intacto para não alterar `W3T` (`tests/unit/test_frontend_wave3_transcript.py`).
- **Desvio 2 — DC-34 / RF-25 (`<h2>` duplicado em `#processamento` nos estados `failed`):** em `renderProcessingCard` (`frontend/js/views.js:572-574`), criar `#processamento` com `el("h2", { text: "Processando a reunião" })` apenas quando `!failed`, omitindo o `<h2>` interno quando `failed` (falha e sem fala), porque o título da reunião já aparece logo acima no `<h2>` de `meetingHeader`. Não alterar avisos, ícones, botões, `role="alert"` / `role="status"` ou a frase `"O áudio continua guardado no PC."`. Nenhum unitário existente (`W2S`, `W2L`, `W3G`, `W3P`, `W4F`, `E2E`) nem `VB::test_failure_is_said_once_with_its_actions` exige o `<h2>` duplicado em `failed`.
- **Cache:** reservar `cras-atas-shell-v27` em `frontend/sw.js` e atualizar apenas `EXPECTED_CACHE_NAME = "cras-atas-shell-v27"` em `tests/unit/test_frontend_shell_cache.py`.
- **Teste novo:** `VB::test_v18_compact_time_links_and_single_failed_title` em `tests/integration/test_frontend_visual_browser.py`. Deve abrir a reunião concluída em `1265×800` e comprovar que os botões `.time-link` em "Tópicos e decisões" (e na transcrição) medem `>= 44 px` e `< 100 px` de largura, `>= 44 px` de altura e preservam o texto `"(em mm:ss)"`; e abrir os estados `falha`, `sem-fala` e `processando` comprovando zero `<h2>` dentro de `#processamento` em `falha` e `sem-fala` (com o título presente uma única vez no cabeçalho da tela) e `<h2>Processando a reunião</h2>` preservado em `processando`.
- **Comandos no G4 (sem skips):**
  - `uv run pytest tests/unit/test_frontend_shell_cache.py tests/unit/test_frontend_wave3_transcript.py tests/unit/test_frontend_wave2_safety.py tests/unit/test_frontend_wave2_layout.py tests/unit/test_frontend_wave4_finish.py -v`
  - `uv run pytest tests/integration/test_frontend_visual_browser.py -k "v18_compact_time_links_and_single_failed_title or failure_is_said_once_with_its_actions or actions_show_three_lines_and_times or button_heights_widths_and_single_primary" -v`
- **Conferir no navegador:** "Tópicos e decisões" e transcrição a `1265×800` com `.time-link` compacto, e telas de falha, sem fala e em processamento.

### 4.2 Testes atuais que podem mudar (lista fechada)

A 13ª emenda (V18) estende apenas `CACHE::test_shell_has_fonts_and_expected_cache` para `cras-atas-shell-v27`. Nenhum outro teste existente pode mudar na V18 (`W3T`, `W2S`, `W2L`, `W3G`, `W3P`, `W4F`, `E2E` e `VB::test_failure_is_said_once_with_its_actions` permanecem intactos).

V17 (DC-08 e RNF-07) usa apenas a nova varredura de 4.1 para essa prova. Nenhuma linha adicional. `VB::test_footer_only_on_desktop` e as provas de foco e rolagem da V7/V8 permanecem intactas.

A emenda V5/V9 usa os testes novos de `VB` já previstos em 4.1. A simulação da V5 continua válida na V9. Nenhuma permissão adicional para alterar testes existentes, inclusive `W4R`.

Teste fora desta lista que quebrar é defeito da fatia, não do teste. O PR mostra, para cada um, a garantia antes e depois. "Ajustado para passar" não é motivo.

| Fatia | Teste | Mudança | Garantia que fica |
| --- | --- | --- | --- |
| V1 | `W3G::test_no_meeting_data_in_local_storage` | Uma chave vira lista fechada de dois pares | Nenhum dado de reunião no navegador |
| V1 | `STATIC::test_cras_tokens_and_print_stylesheet_are_present` | Lista ganha os tokens novos | 12 cores idênticas |
| V3 | `W2L::test_index_drops_static_delivery_surface_and_print_order_hack` | `_inline_print_block()` lê o fim do `print.css` | Ordem da entrega e impressão |
| V3 | `W2L::test_print_contract_does_not_depend_on_order_or_details_content` | Mesma troca de fonte | Mesmas regras de impressão |
| V3 | `W3C::test_offline_hints_are_visible_and_linked` | Dois trechos de CSS passam a ser lidos de `app.css` | Dica visível e ligada ao botão |
| V3 | `W4S::test_example_has_no_jargon` | `overflow-wrap: anywhere` lido de `app.css` | Texto longo quebra na tela |
| V3 | `CACHE::test_shell_cache_never_reuses_an_older_or_reserved_number` | Só acrescenta `number != 11` e a reserva na docstring | Garantia mais forte: nenhum número velho, nem o do rollback da `A1` |
| V3 | `GR::test_each_defect_fails_with_its_rule` | Só o caso "filter in inline css": em vez de escrever dentro do `<style>` que saiu, a cópia ganha um `<style>` com desfoque antes de `</head>` | CSS embutido no HTML com desfoque continua reprovado com `G1` |
| V4 | `W4S::test_speaker_choice_markup` | Sombra interna vira `outline` | Escolha visível sem depender de cor |
| V4 | `W3P::test_player_slider_is_accessible` | String da classe ganha `glass` | Nome, valor e teclado do controle |
| V4 | `W3T::test_print_keeps_times_as_text` | Só a string da classe: `"audio-player screen-only"` vira `"audio-player glass screen-only"` | Player só na tela, `print.css` sem citar `audio-player` e tempo impresso como texto |
| V4 | `W2L::test_minutes_editor_groups_cancel_save_and_status_in_sticky_bar` | String da classe ganha `glass` | Cancelar, salvar e status na barra |
| V4 | `AIS::test_settings_view_is_accessible` | `ai-consent-dialog` ganha `glass-sheet` | Nome e estrutura da tela |
| V4 | `CACHE::test_shell_has_fonts_and_expected_cache` | Lista passa de 20 para 23 arquivos; número da fatia | Todo arquivo do app na lista |
| V4 | `GR::test_wired_copy_passes_every_rule` | Sai o `_wire()`; passa a se chamar `test_frontend_passes_every_rule` | G1 a G13 passam, agora no `frontend/` sem ajuste nenhum |
| V4 | `GR::test_each_defect_fails_with_its_rule` | Sai o `_wire()`; os 10 casos do reset de impressão miram a regra real do `print.css`; entram os casos de seletor composto da 4.1 | Nenhum caso sai: mesmo defeito e mesmo código esperado |
| V4 | `GR::test_comment_is_not_a_false_positive` | Só sai a chamada a `_wire()` | Comentário não reprova |
| V4 | `GR::test_critique_tokens_and_twelve_colors` | Só os dois últimos `assert`: `--radius-control: 28px;` e `--radius-surface: 24px;` | 12 cores e os outros tokens idênticos; raios conferidos com o valor novo |
| V5 | `W3C::test_import_is_first_and_primary_and_record_is_outlined` | A busca aceita ícone antes do rótulo; `btn-record` ganha `btn-secondary` | Importar primeiro e principal; gravar contornado |
| V5 | `W2C::test_support_editor_and_destructive_actions_preserve_accessibility_contracts` | Só se a regra do botão discreto mudar de lugar | Alvo de 44 px, foco e cor da ação destrutiva |
| V5 | `W3P::test_player_module_is_isolated_and_wired_only_by_app` | Só a lista de nomes do import: `import { el, formatClock, setButtonLabel } from "./views.js";` | Único import do player continua `./views.js`; player ligado só por `app.js` |
| V6 | `W2C::test_meeting_delivery_styles_use_semantic_classes_and_responsive_hierarchy` | Regra de `.meeting-ready-badge` | Classe semântica e hierarquia |
| V6 | `W2C::test_support_editor_and_destructive_actions_preserve_accessibility_contracts` | `.support-card > summary` sobe de 44 para 56 px; o fundo de `.support-card` passa de `var(--bg-ice)` para `var(--bg-snow)` | Alvo mínimo de 44 px; card opaco, com a mesma borda |
| V6 | `W2S::test_engine_selectors_live_inside_closed_advanced_options` | Só a última linha: a contagem procura `"<summary>Opções avançadas de transcrição"`, sem o `</summary>`, porque a seta entra depois do texto | Duas escolhas técnicas, com o mesmo nome e fechadas |
| V6 | `W3G::test_history_unseen_badges_are_textual` | A marca "nova" vira etiqueta com ícone | Estado escrito em texto |
| V8 | `AIS::test_settings_route_is_named_ajustes_on_screen` | O link passa a ter ícone antes do rótulo | Rota atual com o nome "Ajustes" |
| V8 | `W3T::test_player_sticks_to_the_top_of_the_transcript_on_screen` | `top` no desktop desconta a barra | Player fixo só na tela e só na transcrição |
| V8 | `W4B::test_long_focused_speech_fits_or_shows_its_start` | Só a conta de `free`, com o trecho abaixo: desconta barra ou cápsula e o `top` calculado do player | Fala focada visível ou com o começo visível; todas as asserções iguais |
| V8 | `W4B::test_focused_speech_stays_visible_after_error` | Mesmo desconto, só se precisar: no protótipo passou sem mudança | Fala continua visível depois do erro |
| V8 | `VB::test_capture_tabs_preserve_wrapping_and_example_outline` | Só a parte das abas, com o trecho abaixo: sai "sem ícone, Privacidade em duas linhas"; entram ícone e rótulo inteiro em uma linha | Rótulos completos e sem corte a 360, 375, 390 e 1265 px; botão de exemplo com 48 px e o mesmo contorno |
| V9 | `W2C::test_print_styles_show_print_only_and_exclude_screen_controls` | Só acrescenta as classes novas | O que hoje sai do papel continua fora |
| V9 | `W2C::test_nested_delivery_surface_is_reset_for_print` | Só acrescenta raio e sombra | Superfície limpa no papel |
| V10 | `W2L::test_delivery_actions_bar_order_classes_and_plain_labels` | Três ações passam para dentro de "Mais" | Ordem, classes e rótulos claros |
| V10 | `W2C::test_delivery_actions_buttons_wrap_on_mobile_without_changing_other_rows` | Duas linhas no celular | Outras linhas de botões não mudam |
| V10 | `W2C::test_meeting_delivery_styles_use_semantic_classes_and_responsive_hierarchy` | Estilo da barra de ações | Entrega antes do apoio |
| V10 | `W3T::test_segment_times_are_buttons_with_accessible_name` | Desenho do botão de tempo | Botão com nome acessível |
| V10 | `W3T::test_print_keeps_times_as_text` | `" (em "` fica em `.print-only` | Tempo impresso como texto |
| V11 | `W2L::test_minutes_editor_groups_cancel_save_and_status_in_sticky_bar` | "Cancelar edição" vira "Cancelar" | Cancelar, salvar e status juntos |
| V11 | `W3I::test_server_buttons_are_marked_and_local_ones_are_free` | Mesmo rótulo novo | Cancelar funciona sem servidor |
| V11 | `W2C::test_support_editor_and_destructive_actions_preserve_accessibility_contracts` | `bottom: 0` vira a variável do teclado; `scroll-margin-bottom` novo | Barra fixa, área segura e foco |
| V12 | `W2S::test_history_delete_is_tertiary_and_keeps_accessible_name` | Marcação da linha | Exclusão discreta, confirmada e com nome |
| V12 | `W2C::test_support_editor_and_destructive_actions_preserve_accessibility_contracts` | Posição do "Excluir" | Alvo de 44 px |
| V12 | `W3G::test_history_unseen_badges_are_textual` | Lugar da etiqueta "nova" na linha | Estado escrito em texto |
| V13 | `W2S::test_processing_card_preserves_wave1_no_speech_markers` | Só a frase do card: `"Nenhuma fala detectada"` vira `"Não encontramos fala neste áudio."` | Aviso próprio e saída para a pessoa |
| V13 | `E2E::test_fullstack_wave1_contracts_and_no_speech_recovery` | A mesma troca, só na lista de textos do card. A linha de `return "Nenhuma fala detectada";` não muda | Sem fala tem aviso próprio no app servido, com os quatro caminhos de saída |
| V13 | `W2S::test_processing_card_cohere_fallback_uses_plain_language` | Só o começo da frase: "O áudio original continua guardado no PC." vira "O áudio continua guardado no PC." | Linguagem clara e as duas saídas |
| V13 | `W4F::test_error_text_comes_from_code` | `AUDIO_KEPT_HINT` vira `'"O áudio continua guardado no PC."'`; a frase reserva "Não foi possível processar este áudio." vira "Não foi possível transcrever o áudio." | Texto escolhido pelo código do erro; a dica não repete a mensagem |
| V13 | `W3G::test_eta_is_announced_only_on_state_change` | Só acrescenta a etapa | Não anunciar cada ponto percentual |
| V13 | `GR::test_each_defect_fails_with_its_rule` | Só se `className: "card"` sair de `renderProcessingCard`: o caso "glass on generated card" procura o texto novo | Vidro em card gerado por JS continua reprovado com `G8` |
| V14 | `W3P::test_player_module_is_isolated_and_wired_only_by_app` | `onPlaybackChange` na interface | Player isolado, ligado só por `app.js` |
| V14 | `W3P::test_show_error_retry_and_disabled_state` | Só o trecho do `tabindex`: `slider.setAttribute("tabindex", …)` vira `slider.disabled = disabled;` | Controle travado de verdade e fora do Tab; `aria-disabled` e `aria-describedby` ficam |
| V14 | `W3P::test_player_slider_is_accessible` | `role="slider"` vira `range` | Nome, valor lido e teclado |
| V14 | `W3P::test_slider_ignores_keys_with_modifiers` | Elemento do evento | Atalho do sistema não move o áudio |
| V14 | `W3P::test_drag_ends_on_stop_meeting_change_and_released_button` | Eventos do `range` | Arraste nunca fica preso |
| V14 | `W3P::test_disabling_mid_drag_ends_the_drag` | Eventos do `range` | Travar encerra o arraste |
| V14 | `W3P::test_slider_has_touch_target_and_no_touch_scroll` | Seletor do controle | Alvo de 44 px e `touch-action` |
| V14 | `W3P::test_disabled_state_really_blocks_every_input` | `disabled` nativo | Nenhuma entrada com o player travado |
| V14 | `W3T::test_single_delegated_click_listener` | Aceita `data-play-from` do falante | Um só ouvinte de clique |
| V14 | `W3T::test_player_sticks_to_the_top_of_the_transcript_on_screen` | Altura nova na conta | Player fixo só na transcrição |
| V14 | `W3C::test_reconnect_keeps_open_details_and_unsaved_speaker_names` | Só acrescenta o estado de "Salvar nomes" | Nomes e acordeões preservados |
| V14 | `W2L::test_render_meeting_main_puts_minutes_first_then_three_closed_accordions` | Só a chamada: `speakersForm(detail.speakers, detail.segments, handlers)`, porque "Ouvir" e a primeira frase vêm dos trechos | Ata primeiro e três acordeões fechados, na mesma ordem |
| V15 | `VB::test_accordions_open_by_keyboard_with_visible_arrow` | Só no preparo da V6 em #/gravar, selecionar áudio fictício no harness para expor #import-advanced-options e abrir “Detalhes (opcional)” no diálogo para expor #consent-advanced-options. | Preservar foco, Enter e Espaço reais (trusted) para abrir e fechar, seta, giro e geometria em 360, 375, 390 e 1265 px com movimento normal e reduzido. |
| V15 | `W3C::test_submit_is_disabled_without_file_and_explains` | Campos escondidos sem arquivo | Enviar travado e explicado |
| V15 | `W3C::test_consent_start_and_retry_upload_lock_offline` | Segunda explicação no botão | Trava de consentimento e de conexão |
| V15 | `W3C::test_advanced_options_auto_open_once_per_form_cycle` | Abre também o `<details>` de fora | Abre uma vez por ciclo |
| V15 | `W2S::test_engine_selectors_live_inside_closed_advanced_options` | Só acrescenta o nível de fora | Escolha técnica fechada por padrão |
| V16 | `W3C::test_offline_hints_are_visible_and_linked` | Só se a marcação do banner pedir | Dica visível e ligada ao botão |
| V16 | `AL::test_pairing_link_only_confirms_with_the_server` | Três frases: `EXPIRED`, "Aparelho conectado ao PC." e "Este aparelho já está conectado ao PC." | O link só confirma depois de o servidor responder; mesmos quatro casos |
| V17 | `W2S::test_privacy_runtime_uses_plain_labels` | Rótulos e unidade em GB | Linguagem clara e nenhum dado a menos |
| V17 | `AIS::test_settings_view_is_accessible` | Três seções | Nomes, títulos e estrutura acessível |
| V17 | `AIM::test_engine_labels` | A linha da origem passa a ser lida em `meetingHeader`; o resto continua lido em `minutesArticle` | Origem certa da ata na tela, uma vez, e aviso de conferência só em ata da IA |
| V3, V5 a V18 | `CACHE::test_shell_has_fonts_and_expected_cache` | Só o número da fatia, em `EXPECTED_CACHE_NAME` | Lista de arquivos e número conferidos juntos |

**Não mudam em nenhuma fatia:** `W4R`, `FONT`, `AIB`, `AVI` e `AIE`, inteiros. De `AIM`, `AL`, `W4F` e `E2E` muda só um teste cada um, o da tabela. Em `E2E` é uma frase; o resto do arquivo não muda. Em V17, `AIM::test_privacy_text_is_local_when_ai_is_off` é prova obrigatória, sem permissão de edição, inclusive na asserção de `tests/unit/test_frontend_ai_minutes.py:87`. A mudança em `W2S` não autoriza renomear o gerador.

**`GR`, caso a caso (emenda de 25/12/2026).** O teste estraga uma cópia do `frontend/` procurando um texto. Quando a fatia tira ou muda esse texto, o defeito não entra na cópia e o caso fica vermelho sem haver defeito no app.

- **V3, "filter in inline css".** O HTML deixa de ter `<style>`, então o defeito traz o bloco inteiro. Só este trecho do teste muda:

  ```python
  lambda frontend: _replace(
      frontend / "index.html",
      "</head>",
      "<style>.card { backdrop-filter: blur(2px); }</style>\n</head>",
  ),
  ```

  Usar o `_replace` que já existe no arquivo, e não `.replace` solto: se a âncora sumir, ele diz qual. Nome do caso, código esperado (`G1`), `_wire()`, os outros casos e a regra em `verify-frontend-static.ps1` não mudam.
- **V4, os 10 casos do reset de impressão:** "missing print reset", "print background translucent" e os outros oito com "print reset" no nome. Hoje procuram o texto que `_wire()` cola no fim do `print.css`. Sem `_wire()`, o ajudante `_print_reset` acha a regra real pela lista de seletores `.glass, .glass-dark, .glass-sheet`, e não pelo texto das declarações. Ele falha se não achar exatamente uma, tira essa regra da cópia e põe a versão defeituosa no lugar. `print.css` guarda as três classes numa regra só. Assim a V9 pode acrescentar raio ali sem mexer em `GR`.
- **V13, "glass on generated card".** Procura `className: "card"` em `views.js`, texto que só existe em `renderProcessingCard`. O caminho normal é a V13 manter essa string, e `GR` não muda.

**`W3T` na V4 (segunda emenda de 25/12/2026).** `player.js` tem uma string de classe só, fixada em dois testes: `W3P::test_player_slider_is_accessible` e `W3T::test_print_keeps_times_as_text`. Os dois trocam o mesmo trecho. Em `W3T`, só esta linha muda:

```python
assert 'className: "audio-player glass screen-only"' in PLAYER_JS
```

A linha seguinte, `assert "audio-player" not in PRINT_CSS`, e o resto do teste ficam iguais. Por isso o reset de impressão da V4 cita `.glass`, nunca `.audio-player`. Na V10 o teste muda de novo, em outro trecho.

**Detalhes técnicos na V8 (sétima emenda, CA-DC06.2/.3).** Em `frontend/index.html`, substituir apenas o título “Situação deste servidor” e envolver o mesmo `dl#privacy-runtime.meta-list[aria-live=polite]` em `details` nativo sem `open`. Primeiro filho `summary` com nome “Detalhes técnicos” e seta decorativa da V6 (`#i-seta`). Preservar a hierarquia de títulos da V7. Ordem de leitura e Tab seguem o DOM, sem reordenação visual. Acesso pelo celular, Configurar endereço do PC e QR continuam antes dos detalhes. Desconectar permanece depois e fora deles. Preservar IDs, pares termo/valor, unidades, atualização mesmo fechado, pareamento e regra de visibilidade do QR e logout. Sem novo estado persistido ou JS para o componente.

Em `frontend/css/app.css`, limitar ao `summary` desse bloco aberto, em tela até 768 px inclusive no zoom, `position: sticky` com `top: 6px` e fundo opaco do tema. Ele acompanha só o próprio bloco e deixa margem para o anel. Manter alvo ≥ 44 px e seta visível. Sem altura máxima, corte, rolagem interna, controle extra ou mudança no recuo da página. O conteúdo rola com a página e cada linha deve poder ser lida inteira abaixo do título. Com o fluxo simples o último controle sem logout sai pelo topo ao expandir. Inverter seções mudaria a ordem de leitura e de Tab.

**Limite de testes.** Em `tests/integration/test_frontend_visual_browser.py` (VB) ampliar apenas as provas novas abaixo da própria V8. Nenhuma troca adicional nos 55 testes preexistentes da lista. `W2S::test_privacy_runtime_uses_plain_labels` continua exclusivo da V17. Sem editar fixtures compartilhadas, renderização ou testes de outras fatias.

1. `test_last_control_and_focus_stay_clear_of_bars` mantém as cinco rotas em 320×640, 375×812 e 1265×800 com barra clássica. Esperar fontes e dados, rolar até o fim real (diferença ≤ 1 px) e medir antes de Tab, foco ou ajuste de scroll. Identificar o último controle visível e habilitado fora da navegação pela ordem real. Com cápsula exigir `0 ≤ y` **e** `bottom ≤ nav.top`, sem tolerância. No desktop manter os limites existentes abaixo da barra superior. Sem excluir `summary` ou acrescentar uma parada para passar.
2. Em Privacidade repetir com dados normais e longos, com e sem logout, fechado inicialmente, aberto e fechado de novo. Em 320×640 com QR oculto exigir também `#btn-privacy-connection` inteiro no estado inicial e após fechar, independentemente do último controle. Sem logout, último = `summary`. Pareado com autenticação, último = `#btn-logout`. Aberto, o título também fica inteiro e cada termo e valor deve ser alcançável ao rolar. O botão de configuração anterior pode sair pelo topo durante a leitura, mas deve voltar inteiro ao receber foco. Conferir também o alcance do QR no PC quando disponível.
3. Depois da geometria, manter o ciclo completo sem foco encoberto ou preso e anel de 2 px. Tab real até o título, Enter abre, Espaço fecha, foco visível no título em ambos. Tab segue para logout quando presente, Shift+Tab retorna. Conferir leitura, ordem, valores antes/depois de atualização e ausência de controles ocultos no Tab.
4. `test_short_or_narrow_window_keeps_navigation_in_flow` repete a prova em 195×422 e 640×400 nas cinco rotas, barra opaca no fluxo, limites da janela no lugar da cápsula, sem rolagem lateral nem foco coberto. Preservar todas as provas do player. V17 roda novamente ambas as provas com os dados finais, além de `test_privacy_opens_with_a_short_card` e da varredura final. Se falhar, corrigir layout sem trocar o alvo do teste.

**`VB` na V8 (quinta emenda de 26/12/2026).** `test_capture_tabs_preserve_wrapping_and_example_outline` nasceu na V5 e congela a barra **antes** da V8: nenhuma aba com ícone e "Privacidade" em duas linhas a 360, 375 e 390 px. O contrato da V8 (DC-06) pede o contrário. Só a V8 pode mudar este teste, uma vez, e só na parte das abas. Nome, quatro larguras (360, 375, 390 e 1265 px, altura 812) e rota ficam.

| | Antes (V5 a V7) | Depois (V8) |
| --- | --- | --- |
| Rótulos | Não conferidos | Os quatro inteiros e na ordem: "Gravar", "Histórico", "Privacidade", "Ajustes" |
| Linhas do rótulo | 1, 1, **2**, 1 no celular; 1 em todas a 1265 px | **1 em todas**, nas quatro larguras |
| Corte | Não conferido | O texto cabe dentro do rótulo e da aba, com folga de medida de 0,5 px |
| Ícone | Nenhum | `svg.ui-icon` nas quatro abas; visível a 360, 375 e 390 px, escondido a 1265 px |
| Botão "Ver exemplo de ata" | 48 px; borda `1px solid rgb(242, 245, 247)` e texto na mesma cor | **Igual, sem tocar nas duas linhas** |

Ícone escondido no desktop é a leitura da spec: o item é "Ícone 24 px sobre texto 12 px" até 768 px e "Texto 15 px em cápsula" a partir de 769 px. O `<svg>` fica no HTML nas duas formas, porque o `<nav>` é um só.

No roteiro, `lines` e `icons` dão lugar a `rows`:

```js
const rows = tabs.map(tab => {
  const label = tab.lastElementChild;
  const range = doc.createRange();
  range.selectNodeContents(label);
  const text = range.getBoundingClientRect();
  const fits = [label, tab].every(node => {
    const area = node.getBoundingClientRect();
    return text.left >= area.left - 0.5 && text.right <= area.right + 0.5
      && text.top >= area.top - 0.5 && text.bottom <= area.bottom + 0.5;
  });
  const icon = tab.querySelector("svg.ui-icon");
  return {text: tab.textContent.trim(), lines: range.getClientRects().length, fits,
    icon: Boolean(icon), iconVisible: Boolean(icon) && icon.checkVisibility()};
});
```

E as duas linhas de `assert` sobre `lines` e `icons` viram:

```python
assert [tab["text"] for tab in row["rows"]] == [
    "Gravar", "Histórico", "Privacidade", "Ajustes"], width
for tab in row["rows"]:
    assert tab["lines"] == 1 and tab["fits"], (width, tab)
    assert tab["icon"] and tab["iconVisible"] is (width <= 768), (width, tab)
```

**320 px continua fora deste teste** e dentro de `VB::test_navigation_fits_and_keeps_its_place`, que segue obrigatório: alvo de 44 px, rótulo sem corte e nenhuma rolagem lateral, com a barra clássica visível. É a largura apertada. Com a barra clássica sobram 305 px, e a cápsula tem 273. "Privacidade" a 12 px mede 63,3 px, e quatro abas iguais têm no máximo 68,2 px cada. Borda, recuo e espaço entre abas somados têm de caber em 4,9 px por aba. Se não couber, a fatia para e devolve ao Maestro: não encurtar rótulo, não diminuir a letra, não usar reticências.

Depois da V8 o teste volta a ficar fechado: nenhuma fatia da V9 à V17 pode mudá-lo.

**Janela estreita na V8 (sexta emenda de 26/12/2026).** Tirar o piso de 320 px resolve a rolagem lateral, mas em 195x422 o player com erro passa a medir 460 px de altura, mais que a janela. A fala tocada fica fora da tela, e os dois testes de `W4B` reprovam com razão. O piso não volta, nem com outro valor (300 px foi descartado), e nenhuma asserção muda.

**Regra:** abaixo de 320 px de largura, com o erro aberto, a linha de controles rola para fora e **o aviso de erro com "Tentar de novo" fica preso no topo**. Se um controle do player recebe foco de teclado, o player inteiro volta. Na V8 o player continua `position: sticky`, e `scroll-margin-top` não muda (CA-100.3). Sem erro, ou a partir de 320 px, nada disso se aplica.

```css
/* Aninhado no @media screen do player, logo depois da regra de scroll-margin-top. */
@media (min-width: 769px) and (min-height: 480px) {
  #audio-player-slot:has(.audio-player) { top: 64px; }
}
@media (max-width: 319.98px) {
  :root .main-content { padding-inline: var(--space-2); }
  :root .site-header { flex-wrap: wrap; }
  #apoio-transcricao > :not(summary) { padding: var(--space-2); }
  #apoio-transcricao { --player-controls: 8rem; }
  #audio-player-slot:has(.audio-player) { padding-top: var(--space-1); }
  .audio-player-controls {
    min-height: var(--player-controls);
    align-content: flex-start;
    gap: 0 var(--space-3);
  }
  #audio-player-slot:has(.audio-player-error:not([hidden])):not(:has(.audio-player-controls :focus-visible)) {
    top: calc(-1 * var(--player-controls));
  }
}
```

- `--player-controls` é o quanto o player sobe. Precisa ser igual à altura real da linha de controles; o `min-height` garante isso. Hoje a linha mede 113 px, por isso 8rem (128 px).
- As regras ficam **dentro** do `@media screen` que já existe: `W3T` só aceita `audio-player-slot` ali, com um só `position: sticky;`.
- O `:root` nos dois primeiros seletores vence as regras de `max-width: 430px`, que vêm depois no arquivo.
- O cabeçalho pode passar de 56 px **só** abaixo de 320 px. Sem a quebra, marca e status somam 189 px numa área de 180.

Medidas em protótipo descartável, no Edge sem janela, com a barra de rolagem clássica. Valores em px, contados do topo da janela:

| 195x422, erro aberto | Player (altura) | Erro | Primeira fala | Resultado |
| --- | --- | --- | --- | --- |
| Só sem o piso | 460 | fora, em parte | começa em 447 | Reprova: a janela acaba em 422 |
| Recuos menores e player no fluxo | 369 | some a partir da segunda fala | 253 a 403 | Reprova `test_long_focused…` e perde o erro de vista |
| **Regra desta emenda** | sobe 128 | **17 a 222** | **253 a 403** | **Passa** |

| Janela | Área útil | `scrollWidth` | Erro | Primeira fala |
| --- | --- | --- | --- | --- |
| 195x422 | 180 | 180 nas cinco rotas | 17 a 222 | 253 a 403 |
| 640x400 | 625 | 625 nas cinco rotas | 73 a 179 | 240 a 338 |
| 320x640 | 305 | 305 (Histórico: 320 de 320) | 168 a 298 | 463 a 561 |
| 390x844 | 375 | 375 (Histórico: 390 de 390) | 369 a 499 | 639 a 737 |

De 320 px para cima, as medidas são as mesmas com e sem a regra. Em 195x422, "Tocar" focado aparece de 5 a 49 e a posição de 49 a 93, com `top: 0px`. Trocando a regra por `top: 0`, os dois testes de `W4B` voltam a reprovar.

**O que muda em `W4B`.** Em `test_long_focused_speech_fits_or_shows_its_start`, só a conta de `free`, no mesmo ponto, com o erro à mostra. Ela já ia descontar a barra; agora desconta também o `top` calculado do player:

```js
const bar = doc.querySelector(".tab-bar");
const under = win.getComputedStyle(bar).position === "fixed" && bar.getBoundingClientRect().top > 1
  ? win.innerHeight - bar.getBoundingClientRect().top : 0;
const free = win.innerHeight - under - (parseFloat(win.getComputedStyle(slot).top) || 0)
  - (player.getBoundingClientRect().bottom - slot.getBoundingClientRect().top);
```

Mensagens, janelas, falas, tolerâncias e `assert` ficam iguais. `test_focused_speech_stays_visible_after_error` passou no protótipo **sem mudança**; a permissão "Mesmo desconto" continua, mas só se use se precisar. `test_error_announcement_and_focus_are_preserved`, `test_late_error_from_old_source_is_ignored` e `test_current_source_errors_still_reach_the_user` não mudam.

**Prova nova, dentro dos testes novos já previstos na V8** (o total não muda). `VB::test_short_or_narrow_window_keeps_navigation_in_flow` cobre também, em 195x422 e 640x400, com a barra clássica visível:

1. `scrollWidth ≤ clientWidth` nas cinco rotas e com o erro do player aberto;
2. em 195x422, com o erro aberto e uma fala focada, texto do erro e "Tentar de novo" inteiros dentro da janela;
3. foco de teclado em "Tocar" e na posição do áudio: controle inteiro na janela e `top` de volta a `0px`;
4. altura da linha de controles igual a `--player-controls`, com diferença de até 1 px;
5. sem erro, `top` do player em `0px`.

**V14 após G2 #224.** As cinco provas acima continuam obrigatórias, sem editar o teste da V8 nem `W4B`. Abaixo de 320 px, `--player-controls` em `rem` acompanha a altura real do **bloco inteiro de controles**, com uma ou duas linhas (diferença ≤ 1 px). Usar `4rem` para o bloco de 64 px do #223. Medir o limite de 64 a 72 px no player sem erro, incluindo bordas. Com erro, manter o deslocamento negativo sem transição de `top`, o retorno a zero no foco de teclado e a caixa opaca com “Tentar de novo”. Preservar `sticky` e a folga para a fala. Na V14 vale a conta já permitida em `W3T` e usada no #223, `scroll-margin-top: min(16rem, 55vh)`.

**Quando parar.** Em 180 px úteis, a segunda linha é obrigatória se faltar espaço. Parar e devolver ao Maestro se nem o layout previsto no G2 preservar os alvos, altura, texto, foco, erro ou ausência de rolagem lateral. Não reduzir fonte, impor piso de largura ou afrouxar asserções.

**Provas da V14 no #223.** Ampliar apenas os dois testes novos de `VB` abaixo, mantendo seus nomes. Permanecem os quatro testes novos da fatia e a lista fechada de 55 testes da feature. Não mudar fixtures compartilhadas. Registrar as duas falhas com as novas verificações antes da correção e o resultado depois, com SHA e medidas. Em cada estado, esperar fontes e layout estáveis, usar barra de rolagem clássica e exigir `scrollWidth ≤ clientWidth` sem esconder overflow da página.

1. **`test_player_is_one_line_and_a_native_range` (CA-DC30.1/.2).** Manter a matriz de 2.400 s do #223, atributos acessíveis, trilho, ponto, progresso, slot ≤ 72 px e bloco de controles de 64 ± 1 px. Botão e barra sempre alinhados. Aplicar a condição de §4.1 ao alinhamento do tempo também no caso curto. Em cópia local de `visual_data.longa()`, mudar apenas `meeting.duration_sec` para `7200`. Abrir Transcrição completa, focar “Posição do áudio” e enviar End pelo teclado do navegador, como em `test_player_moves_by_drag_touch_and_keys`. Conferir foco, valor 7200, `aria-valuetext` igual a “2 h de 2 h” e `02:00:00 / 02:00:00`. Medir em 195×422 (180 úteis), 320×640, 375×812, 640×400 e nos dois lados da transição.
   - Medir `L` pelo retângulo e os dois espaços pelo CSS computado (`column-gap` duas vezes, mais margens fixas). Não incluir a folga de alinhamento do relógio. Medir a largura natural em cópia de medição sem limite, em linha única com a mesma fonte e algarismos tabulares. Usar valores fracionários, sem arredondar. No texto real, `Range.getClientRects()` deve mostrar uma linha completa, inclusive a barra e ambos os tempos, contida na área visível do relógio e do player. Medir também botão, range e player por `getBoundingClientRect()`. Sem sobreposição ou corte. Em uma linha, preservar ordem horizontal e centros alinhados do #223. Em duas, topo do tempo ≥ maior borda inferior dos alvos. Em ambos os casos exigir as mesmas fontes e alturas, player de 64 a 72 px sem erro e nenhuma rolagem lateral.
   - Com End aplicado, variar a largura do mesmo frame entre 195 e 320 px, altura 422. Localizar pelo sinal de `L − M` duas larguras vizinhas (passo de 1 px) com resultados opostos. Verificar ambas nos dois sentidos, sem recarregar. Falhar se não exercitar os dois layouts. Na largura logo abaixo do limiar de End, testar Home → End → Home sem redimensionar. Recalcular o esperado para cada texto e conferir que o foco permanece no range. Registrar largura útil, `L`, `M`, retângulos e foco. Não deduzir o resultado esperado do número de linhas observado.
   - Referência isolada do G2, Edge, 195×422 após End: player 146×66, botão 44×44, range 96×44, relógio 122,0625×16 a 14 px, `L = 144` e `M = 218,0625`. O par local foi 269/270 px de viewport. São medidas de diagnóstico, nunca constantes do teste.
   - Em cenário separado de `longa` de 2 h em 195×422 e 640×400, provocar erro da fonte em reprodução pelo harness com fala 1 focada. Conferir alerta, “Tentar de novo”, fala inteira se couber ou início acessível se longa, foco preservado e retorno aos controles por teclado. Executar também os cinco casos de `W4B` de §5.1. Erro tardio da fonte antiga deve ser ignorado.
2. **`test_speakers_can_be_heard_and_named_with_transcript_closed` (CA-DC31.1/.2).** Conservar 375 e 1265 px, textos completos, áudio, troca de falante, pausa, edição, salvamento e reconexão. Incluir 195×422 e 640×400. Verificar também 319×640 e 320×640 na fronteira da prévia. Manter a transcrição fechada. Para cada falante, rolar o item à vista e medir antes, durante a reprodução e após pausar. Em janela abaixo de 320 px, a prévia deve começar abaixo do botão de pelo menos 44×44 px, ocupar a largura interna da linha e continuar assim com “Pausar”.
   - Comparar a frase com `SENTENCES[:3]`. Obter um `Range` da primeira palavra de cada frase (“Vamos”, “Pode”, “A”). Conferir o retângulo inteiro dentro da prévia visível, em uma linha, sem sobreposição. Quando a frase não couber, descontar à direita a largura de “…” medida na mesma fonte. Texto no DOM e `text-overflow` sozinhos não provam visibilidade. No protótipo a 195 px, a largura passou de 20,125 para 122 px, com fonte de 15 px.

**Se não bater na tela real:** parar e devolver. Não vale piso de largura, fonte menor, esconder o erro ou mudar asserção.

**Textos que ficam como estão, porque `GR` depende deles.** Se uma fatia precisar mudar um, ela para e devolve ao Maestro:

| Texto | Fatias que passam perto |
| --- | --- |
| `<nav class="tab-bar glass-dark"`, com as classes nesta ordem e aspas duplas | V4 cria, V8 mantém |
| `box-shadow: 0 0.3rem 1rem rgba(0, 0, 0, 0.24);` em `.capture-tile`, valor que a G13 já fixa | V4, V15 |
| As regras `.glass`, `.glass-dark` e `.glass-sheet` e o `@media` de preferências em `glass.css`. Regra nova entra ao lado; `@media` novo entra depois do de preferências | V4, V8, V14 |
| Valores de `--glass-*` em `tokens.css` | V4, que só muda os dois raios |

Nas outras fatias, `GR` não muda.

**Testes que a `F2` e os ajustes trouxeram, e o que eles travam:**

| Teste | O que a fatia precisa respeitar | Fatias |
| --- | --- | --- |
| `AIM` | Parágrafos `#privacy-intro`, `#site-footer-text`, `#consent-ai-notice` e `#import-ai-notice` com a marcação exata e no mesmo lugar; `<button type="submit" id="btn-import" class="btn-primary">`; `replaceMinutesPrompt(action, detail)` sem mudança. V17 mantém “Local extrativo (sem internet)” em `minutesEngineRuntimeText` | V5, V7, V9, V15, V17 |
| `AIB` | A linha de aviso da IA é irmã direta dos botões que ela explica: `syncAiNotices` usa `previousElementSibling`. Não pôr caixa nova entre os dois | V5, V6, V13 |
| `AL` e `AIB` | `textContent` completo dos botões: "Gerar ata novamente", "Editar ata", "Copiar texto", "Excluir definitivamente" | V5, V9, V10 |
| `AVI` | Frases de `Docs/PRIVACY.md` sobre o modelo de voz, descrição do app e README | V4, V16 |

**Textos que ficam como estão, por causa dos outros testes (terceira emenda).** O contrato da 4.1 cabe sem mexer neles. Se não couber, a fatia para e devolve ao Maestro:

| Fatia | O que não muda | Teste |
| --- | --- | --- |
| V5, V10 | As chamadas `exportButton("Copiar texto", "copy"`, `exportButton("Baixar arquivo de texto", "download"` e `exportButton("Imprimir / PDF", "print"`. Ícone e rótulo curto são escolhidos dentro de `exportButton`, pela ação | `W2L`, `W3I` |
| V5, V9 | `Ver exemplo de ata</button>` no fim de `btn-example`; `<button type="button" id="btn-example-close">Fechar exemplo</button>`, sem ícone nem classe; `<p class="example-badge">Exemplo</p>` colado no `<h2 id="example-heading"`; `<button type="submit" id="ai-consent-confirm" class="btn-primary" disabled>` | `W4S`, `AIS` |
| V6 | `.main-content .delivery-surface` com a borda, o raio e os recuos de hoje: ela não é `.card`. O fundo `var(--bg-ice)` de `#audio-player-slot` | `W2C`, `W3T` |
| V7 | A assinatura de `supportCard`, `focusElement($("speakers-heading"));` e os textos "Participantes (n) · Renomear falantes". O `<h2 id="speakers-heading">` nasce dentro do `<summary>`, em `renderMeetingMain` | `W2L` |
| V9 | `cancelLabel = "Cancelar", opener = null }` no fim da assinatura de `confirmWithDialog`: `tone` entra antes. `openDialog(dialog, { focus: cancel });` | `W4R` |
| V9 | No `print.css`: a linha `.tab-bar, .notice, .health-status, #processamento { display: none !important; }`, `.screen-only,`, `button,` e `span.print-only`. Regra nova entra ao lado | `W2L`, `W3T` |
| V10 | Nada de `print-only` em `minutesArticle` no trecho de "Ações e próximos passos": a frase impressa nasce numa função auxiliar. As duas chamadas de `evidenceNote(item.evidence_segment_ids, segmentIndex)` | `W2L`, `W3T` |
| V12 | `className: badge ? "history-item history-item-unseen" : "history-item",`, `className: "btn-tertiary-danger"` e a dica `history-offline-hint` em `view-historico` | `W3G`, `W2S`, `W3C` |
| V13 | Em `renderProcessingCard`: a assinatura, `className: "notice"`, `role: "status"`, `href: "#/gravar"`, `text: "Excluir definitivamente"` e a ordem tempo restante, barra, `processing-eta`, dica da etapa | `E2E`, `W2S`, `W3G`, `W4F` |
| V14 | `onMediaError: (meetingId, source) => handlePlayerMediaError(meetingId, source),`: `onPlaybackChange` entra ao lado. `speakersForm` sem a classe `card` e com `text: "Salvar nomes"` | `W3T`, `W4P`, `W2L`, `W3C` |
| V15 | `<div id="importar" class="card" tabindex="-1">`; `<fieldset id="import-speakers" class="speaker-choice"`; `import-advanced-options` filho direto de `import-form`. Quem esconde campos usa uma caixa sem `id` | `W3C`, `W4S`, `W2S` |

V8, V11 e V16 não têm texto fixado além do que já está na 4.2 e nas tabelas acima. Para V17, preservar também o literal da seção 4.1.

### 4.3 Siglas dos testes

| Sigla | Arquivo |
| --- | --- |
| `GR` | `tests/unit/test_frontend_glass_rule.py` |
| `PF` | `tests/unit/test_frontend_preferences.py` |
| `VB` | `tests/integration/test_frontend_visual_browser.py` |
| `W2C` | `tests/unit/test_frontend_wave2_css.py` |
| `W2L` | `tests/unit/test_frontend_wave2_layout.py` |
| `W2S` | `tests/unit/test_frontend_wave2_safety.py` |
| `W3C` | `tests/unit/test_frontend_wave3_capture.py` |
| `W3P` | `tests/unit/test_frontend_wave3_player.py` |
| `W3T` | `tests/unit/test_frontend_wave3_transcript.py` |
| `W3G` | `tests/unit/test_frontend_wave3_progress.py` |
| `W3I` | `tests/unit/test_frontend_wave3_integration.py` |
| `W4S` | `tests/unit/test_frontend_wave4_example_speakers.py` |
| `W4R` | `tests/unit/test_frontend_wave4_replace_minutes.py` |
| `W4F` | `tests/unit/test_frontend_wave4_finish.py` |
| `W4P` | `tests/unit/test_frontend_wave4_player.py` |
| `W4B` | `tests/integration/test_frontend_wave4_browser.py` |
| `CACHE` | `tests/unit/test_frontend_shell_cache.py` |
| `STATIC` | `tests/unit/test_frontend_static_and_contracts.py` |
| `AIS` | `tests/unit/test_frontend_ai_settings.py` |
| `AIM` | `tests/unit/test_frontend_ai_minutes.py` |
| `AIB` | `tests/integration/test_frontend_ai_minutes_browser.py` |
| `AIE` | `tests/integration/test_ai_minutes_e2e.py` |
| `AL` | `tests/integration/test_frontend_alerts_browser.py` |
| `AVI` | `tests/unit/test_frontend_avisos.py` |
| `FONT` | `tests/unit/test_frontend_fonts.py` |
| `E2E` | `tests/integration/test_fullstack_e2e.py` |

## 5. Testes que provam

**V15 após novo G3.** Exigir as três provas abaixo na implementação, sem skip. A primeira mantém CA-DC11.1 a .4. As outras comprovam os estados iniciais e a trava sem usar o preparo da primeira.

```powershell
uv run pytest tests/integration/test_frontend_visual_browser.py -k "accordions_open_by_keyboard_with_visible_arrow or import_without_file_shows_no_fields or consent_order_height_and_lock" -v
```

**Recorte obrigatório na retomada da V14 (§4.2).** Rodar na branch sincronizada do #223 com as provas ampliadas. As quatro provas de V14, a da V8 e os cinco casos de #99/#100 devem produzir 10 passes, nenhum skip. Anexar as medidas ao PR. O CI documental do G3 não exercita o código do #223.

```powershell
uv run pytest tests/integration/test_frontend_visual_browser.py -k "player_is_one_line_and_a_native_range or player_moves_by_drag_touch_and_keys or played_speech_stays_below_the_player or speakers_can_be_heard_and_named_with_transcript_closed or short_or_narrow_window_keeps_navigation_in_flow" -v
uv run pytest tests/integration/test_frontend_wave4_browser.py -k "late_error_from_old_source_is_ignored or current_source_errors_still_reach_the_user or focused_speech_stays_visible_after_error or long_focused_speech_fits_or_shows_its_start or error_announcement_and_focus_are_preserved" -v
```

**Toda fatia roda e passa, com exit 0, zero falha e nenhum teste pulado novo:**

```powershell
uv run ruff check backend tests
uv run pytest tests/unit tests/integration -m "not ml_e2e" -v
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-frontend-static.ps1 -Stage all
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/verify-hygiene.ps1
git diff --check
```

- **Antes de implementar:** rodar o teste novo sobre o código antigo e anotar no PR que ele **falha**. Teste que já nasce passando não prova nada.
- Teste de navegador aparece como `PASSED`, não `SKIPPED`.
- Só um critério: `uv run pytest <arquivo>::<teste> -v`.
- `-Stage all` só passa a incluir G1 a G13 na V4. Até lá, a regra nova roda em `-Stage glass` e em `GR`.

### 5.1 DC-01 a DC-36, um a um

"H" = parte conferida por pessoa em aparelho real (seção 5.5).

| Item | RF | Fatia | Arquivos principais | Critério | Teste que prova |
| --- | --- | --- | --- | --- | --- |
| **DC-01** Regra e checagem | RF-01 | V4 | `verify-frontend-static.ps1`, `glass.css` | `.1` G1 a G13 passam no `frontend/`, com a G6 endurecida | `GR::test_frontend_passes_every_rule` |
|  |  | V1 |  | `.2` 22 mutantes falham com o código certo; o 23 passa. A V4 soma os mutantes de seletor composto | `GR::test_each_defect_fails_with_its_rule`, `GR::test_comment_is_not_a_false_positive` |
|  |  | V1 |  | `.3` Vetos atuais sobre `app.css` continuam | `GR::test_wave_vetoes_and_focus_rule_stay` |
| **DC-02** Tokens | RF-02 | V4 | `tokens.css`, `app.css` | `.1` Botão 28, card 24 e campo 14 px computados | `VB::test_tokens_reach_buttons_cards_and_fields` |
|  |  | V1 |  | `.2` Tokens da crítica presentes<br>`.3` 12 cores idênticas | `GR::test_critique_tokens_and_twelve_colors` |
| **DC-03** Texto de exemplo | RF-03 | V4 | `app.css` | `.1` `#43494F`, opacidade 1, ≥ 4,5:1 na busca e em Conexão | `VB::test_placeholder_contrast` |
| **DC-04** Vidro e alternativas | RF-04, RF-05 | V4 | `glass.css`, `preferences.js`, `print.css`, `index.html`, `app.js` | `.1` Três preferências, falta de suporte e opção própria deixam tudo opaco | `VB::test_glass_falls_back_to_opaque`, `VB::test_own_option_persists_and_turns_everything_opaque` |
|  |  | V4 |  | `.2` Texto ≥ 4,5:1 com branco e com preto atrás | `VB::test_text_on_glass_keeps_contrast` |
|  |  | V4 |  | `.3` Sem JavaScript, nada translúcido | `VB::test_without_script_nothing_is_translucent` |
| **DC-05** Fontes da marca | RF-28 | Onda 4; conferência na V2 | Três `@font-face` locais (`frontend/css/tokens.css:2-26`), marca com `var(--f-logo)` (`frontend/css/app.css:124-130`), arquivos em `frontend/fonts/` e no cache (`frontend/sw.js:22-24`) | Três fontes carregadas e marca em Cinzel | `FONT::test_font_faces_are_local_and_within_budget`, `FONT::test_licenses_and_hashes_match_readme`, `CACHE::test_shell_has_fonts_and_expected_cache`, `VB::test_fonts_are_local_and_brand_uses_cinzel` |
| **DC-06** Navegação | RF-06 | V8 | `index.html`, `app.css`, `glass.css`, `viewport.js`, `app.js` | `.1` Itens ≥ 44 px em 320, 375 e 1265, sem corte nem rolagem lateral, também com barra de rolagem clássica<br>`.6` `<nav>` no mesmo ponto do HTML | `VB::test_navigation_fits_and_keeps_its_place` |
|  |  | V8 |  | `.2` Último controle inteiro nas cinco rotas, inclusive detalhes abertos e fechados. Medir também Configurar no estado inicial (4.2)<br>`.3` Volta completa de Tab sem foco escondido | `VB::test_last_control_and_focus_stay_clear_of_bars` |
|  |  | V8 |  | `.4` Com editor ou teclado, a barra sai da tela e do Tab | `VB::test_navigation_leaves_when_editing_or_typing`, `VB::test_keyboard_inset_math`; H (`.4`): Teclado real no Android e no iPhone |
|  |  | V8 |  | `.5` Janela baixa ou estreita: no fluxo e opaca | `VB::test_short_or_narrow_window_keeps_navigation_in_flow` |
| **DC-07** Títulos | RF-07 | V7 | `app.css`, `index.html`, `views.js` | `.1` 30, 40, 24 e 18 px<br>`.2` Nenhum nível pulado<br>`.3` Acordeão sem título repetido, com `aria-labelledby` | `VB::test_heading_sizes_levels_and_names_on_every_route` |
| **DC-08** Rodapé | RF-08 | V7 | `index.html`, `app.css` | `.1` Altura 0 em 375 px<br>`.2` 40 px em 1265 px, `#43494F`, link<br>`.3` Informação em Privacidade | `VB::test_footer_only_on_desktop` |
| **DC-09** Impressão | RF-09 | V9 | `print.css` | `.1` Branco, sem desfoque nem sombra, raio 0, texto preto<br>`.2` Barras, botões e ícones fora<br>`.3` PDF de `curta` e `longa`, com e sem transcrição | `VB::test_print_is_plain_white`; H (`.3`): PDF no Edge e no Firefox |
| **DC-10** Botões | RF-10 | V5, V18 | `app.css`, `views.js`, `index.html` | `.1` Quatro estilos de 56/48/44 px com as exceções, incluindo .btn-danger simulado de 56 px com cores e contraste da V5<br>`.2` Até um principal por bloco<br>`.3` 160 a 320 px em 1265 px, isentando `.time-link` em linha (`>= 44 px` e `< 100 px`, V18) | `VB::test_button_heights_widths_and_single_primary`, `VB::test_v18_compact_time_links_and_single_failed_title` |
|  |  | V5 |  | `.4` Desabilitado, inclusive .btn-danger simulado, ≥ 4,5:1 e `opacity: 1` | `VB::test_disabled_buttons_keep_contrast` |
| **DC-11** Cards e acordeões | RF-11 | V6 | `app.css`, `views.js`, `index.html` | `.1` Seta de 20 px visível<br>`.2` Enter e Espaço abrem<br>`.3` Cabeçalho ≥ 56, raio 24, recuo 20 e 24<br>`.4` Giro em 140 ms ou imediato | `VB::test_accordions_open_by_keyboard_with_visible_arrow` |
| **DC-12** Diálogos | RF-12 | V9 | `index.html`, `app.css` | `.1` Seis abrem em 320 e 1265, até 90dvh, botões visíveis<br>`.2` Esc e foco de volta<br>`.3` Ordem dos botões no celular e no desktop<br>`.4` Fundo a 0,48 sem desfoque | `VB::test_six_dialogs_fit_order_and_return_focus` |
| **DC-13** Ícones | RF-14 | V5 | `index.html`, `views.js`, `player.js` | `.1` Nenhum pedido fora da origem<br>`.2` Controle com ícone tem nome acessível<br>`.3` 24 px, traço 1,75, `currentColor` | `VB::test_icons_are_local_named_and_share_one_style` |
| **DC-14** Etiquetas | RF-15 | V6 | `views.js`, `app.css` | `.1` 28 px, 14 px, raio total<br>`.2` Par único de ícone e texto<br>`.3` Vermelho só em "Falhou"<br>`.4` Não é botão, sem foco e sem cursor de clique | `VB::test_status_tags_have_unique_icon_and_text` |
|  |  | V6 |  | `.5` Cinco estados distintos em cinza | H (`.5`): Tela em tons de cinza no aparelho |
| **DC-15** Moldura no título | RF-07 | V7 | `app.css` | `.1` Título com foco sem moldura<br>`.2` Controles com anel de 2 px e recuo de 4 px | `VB::test_heading_focus_is_silent_and_controls_keep_the_ring` |
|  |  | V1 |  | `.3` `:focus-visible` checado no CI | `GR::test_wave_vetoes_and_focus_rule_stay` |
| **DC-16** Movimento | RF-16 | V7 | `app.css`, `app.js` | `.1` 240 ms em diálogo e aba; 0,98 em 140 ms no toque<br>`.2` Só `opacity` e `transform`<br>`.3` Imediato com movimento reduzido | `VB::test_motion_is_short_and_off_when_reduced` |
| **DC-17** Confirmar substituição | RF-28 | Onda 4; continua passando em todas | `replaceMinutesPrompt` é o único ponto de decisão (`frontend/js/app.js:1936-1981`); usado por `handleReprocess` (1983) e `handleRegenerate` (2127) | CA-DC17.1 a CA-DC17.6 | `W4R::test_replace_prompt_texts_and_single_decision_point`, `W4R::test_force_only_after_strong_prompt`, `W4B::test_existing_minutes_are_never_replaced_without_confirmation`, `W4B::test_second_confirmation_never_takes_over_an_open_dialog`, `W4B::test_late_response_leaves_the_other_meeting_alone` |
| **DC-18** Reunião concluída | RF-17 | V10 | `views.js`, `app.css` | `.1` Resumo até 500 px (`curta`) e 560 px (`longa`)<br>`.2` Linhas de 56 e 48 px<br>`.5` Desktop em uma linha | `VB::test_ready_meeting_starts_with_the_summary` |
|  |  | V10 |  | `.3` "Mais" por teclado, com três itens<br>`.4` Etiqueta segue a caixa | `VB::test_more_menu_and_transcript_tag` |
| **DC-19** Exclusão | RF-13 | V9 | `views.js`, `app.js` (CSS da V5) | `.1` Só handleDelete ativa o estilo da V5, #9E2F1B com #F2F5F7, 6,67:1 e lixeira<br>`.2` Foco em "Cancelar"; Enter cancela e nada é enviado<br>`.3` Classe, ícone e rótulo restaurados ao fechar. Substituir ata sem vermelho nem lixeira | `VB::test_delete_confirmation_is_red_safe_and_resets` |
| **DC-20** Busca | RF-22 | V12 | `index.html`, `app.css`, `app.js` | `.1` Primeira reunião até 300 px<br>`.2` Campo 56 px e "Buscar" 44 px dentro<br>`.3` Contagem a 16 px<br>`.4` "Limpar" em `#43494F`, com nome<br>`.5` Enter e botão buscam | `VB::test_search_field_is_compact_and_clearable` |
| **DC-21** Conexão | RF-24 | V16 | `index.html`, `app.js` | `.1` Sem "origem", "tailnet" ou `Docs/` visível<br>`.2` Servidor em uso e dica<br>`.3` Três botões com os três tipos | `VB::test_connection_dialog_uses_plain_words` |
| **DC-22** Pareamento | RF-24 | V16 | `index.html`, `app.js` | `.1` Título e texto do intent ("No PC, procure o código na janela em que você iniciou o Cras Atas. Digite o código aqui."); campo vazio, código incorreto e aparelho ainda não conectado repetem a indicação, sem jargão<br>`.2` Mostrar e esconder com `aria-pressed`<br>`.3` Erro abaixo do campo, ligado<br>`.4` Sem "parear" ou "terminal" visível | `VB::test_pairing_dialog_explains_and_shows_the_code` |
|  |  | V16 |  | `.5` Conexão real | H (`.5`): Em segundo aparelho real, localizar e usar o código seguindo o texto, sem usar o QR, e conectar; conectar também por QR; registrar sem expor o código |
| **DC-23** Aviso de gravação | RF-23 | V15 | `index.html`, `app.js` | `.1` Ordem do aviso<br>`.2` Até 480 px sem a linha da IA<br>`.3` Com a linha da IA, tudo visível em 375x667<br>`.4` Sem a marca não inicia por clique, Enter ou script | `VB::test_consent_order_height_and_lock` |
| **DC-24** Editor | RF-21 | V11 | `views.js`, `app.css` | `.1` Barra até 80 px, dois botões de 48<br>`.2` Barra sobe com `--keyboard-inset`; último campo inteiro | `VB::test_editor_bar_is_short_and_rises_with_the_keyboard` |
|  |  | V11 |  | `.3` Igual com teclado real | H (`.3`): Android e iPhone |
| **DC-25** Sem conexão | RF-24 | V16 | `index.html`, `app.js`, `app.css` | `.1` Até 150 px, opaco<br>`.2` Textos do intent e `role="alert"`<br>`.3` Etiqueta do topo muda junto<br>`.4` Regra de foco da Onda 3 | `VB::test_offline_banner_is_compact_and_in_sync` |
| **DC-26** Gravando | RF-23 | V15 | `index.html`, `app.css` | `.1` Opaco, raio 32, tempo 56 px fixo<br>`.2` Ponto e "Gravando" juntos<br>`.3` Sem piscar com movimento reduzido | `VB::test_recording_block_is_opaque_and_steady` |
|  |  | V15 |  | `.4` Fluxo com áudio fictício | H (`.4`): Gravação fictícia no Android e no iPhone |
| **DC-27** Gravar | RF-23 | V15 | `index.html`, `app.js` | `.1` CA-34.1 preservado | `VB::test_import_without_file_shows_no_fields`, `W3C::test_import_is_first_and_primary_and_record_is_outlined` |
|  |  | V15 |  | `.2` Sem arquivo, nenhum campo<br>`.3` Mesmo número de passos<br>`.4` Trocar arquivo não apaga o digitado | `VB::test_import_without_file_shows_no_fields` |
| **DC-28** Lista | RF-22 | V12 | `views.js`, `app.js`, `app.css` | `.1` Linhas ≥ 72 px, um card, meses certos | `VB::test_history_is_one_card_grouped_by_month` |
|  |  | V12 |  | `.2` "Excluir" 44 px, a ≥ 12 px<br>`.3` Clique no link nunca abre exclusão<br>`.4` Nome "Excluir definitivamente: título" | `VB::test_delete_is_separate_from_the_link` |
| **DC-29** Ações | RF-18 | V10, V18 | `views.js`, `app.css`, `print.css` | `.1` Três linhas; tempo ≥ 44 px, compacto no desktop (`< 100 px`, V18), nunca sozinho | `VB::test_actions_show_three_lines_and_times`, `VB::test_v18_compact_time_links_and_single_failed_title` |
|  |  | V10 |  | `.2` Cópia e exportação iguais byte a byte | `VB::test_copy_export_and_print_text_do_not_change` |
|  |  | V10 |  | `.3` Frase impressa igual | `VB::test_copy_export_and_print_text_do_not_change`, `W3T::test_print_keeps_times_as_text` |
| **DC-30** Player | RF-19 | V14 | `player.js`, `app.css`, `glass.css` | `.1` 64 a 72 px sem erro. Relógio inteiro após End a 7.200 s, abaixo só se `L < M`. Provar os dois lados (§4.2)<br>`.2` `range` nomeado, trilho 6, ponto 20, dois alvos ≥ 44 px | `VB::test_player_is_one_line_and_a_native_range` |
|  |  | V14 |  | `.3` Arrastar, tocar, 5 s e 30 s movem o áudio | `VB::test_player_moves_by_drag_touch_and_keys`; H (`.3`): TalkBack e VoiceOver |
|  |  | V14 |  | `.4` Fala tocada visível abaixo do player | `VB::test_played_speech_stays_below_the_player` |
|  |  | V14 |  | `.5` #99 e #100. Ignorar erro antigo, mostrar erro atual, preservar anúncio, foco e fala. Manter as cinco provas da V8 | `VB::test_player_is_one_line_and_a_native_range`, `VB::test_short_or_narrow_window_keeps_navigation_in_flow`, `W4B::test_late_error_from_old_source_is_ignored`, `W4B::test_current_source_errors_still_reach_the_user`, `W4B::test_focused_speech_stays_visible_after_error`, `W4B::test_long_focused_speech_fits_or_shows_its_start`, `W4B::test_error_announcement_and_focus_are_preserved` |
| **DC-31** Falantes | RF-20 | V14 | `views.js`, `app.js`, `player.js`, `app.css` | `.1` Nomear os 3 com transcrição fechada, primeira palavra visível nos três casos<br>`.2` “Ouvir” toca e vira “Pausar”. Prévia sob ambos abaixo de 320 px<br>`.3` "Salvar nomes" inativo sem mudança | `VB::test_speakers_can_be_heard_and_named_with_transcript_closed` |
|  |  | V14 |  | `.4` Nome sobrevive à reconexão | `VB::test_speakers_can_be_heard_and_named_with_transcript_closed`, `W3C::test_reconnect_keeps_open_details_and_unsaved_speaker_names` |
| **DC-32** Ajustes | RF-05, RF-26 | V8 | `index.html`, `app.js`, `ai-settings.js`, `views.js`, `preferences.js` | `.1` Quatro abas em 320 px | `VB::test_navigation_fits_and_keeps_its_place` |
|  |  | V17 |  | `.2` Três seções na mesma rota<br>`.5` Origem da ata junto da data | `VB::test_settings_has_three_sections` |
|  |  | V4 |  | `.3` Opção persiste e deixa tudo opaco | `VB::test_own_option_persists_and_turns_everything_opaque` |
|  |  | V17 |  | `.4` Aviso da IA opaco, ≥ 4,5:1, desmarcado | `VB::test_ai_consent_is_opaque_and_starts_unchecked` |
|  |  | V17 |  | `.6` Testes da F1 e da F2 passam | `AIS` inteiro, `AIM` inteiro, `AIB` inteiro |
| **DC-33** Processando | RF-25 | V13 | `views.js`, `app.css` | `.1` "45%" em 40 px, etapa ao lado, barra 12 px<br>`.2` "Voltar ao histórico"<br>`.3` Só a etapa é anunciada | `VB::test_processing_shows_percentage_and_announces_stage_only`; H (`.3`): TalkBack e VoiceOver |
| **DC-34** Falha e sem fala | RF-25 | V13, V18 | `views.js`, `app.css` | `.1` Frase do problema uma vez e sem `<h2>` repetindo o título dentro de `#processamento` (V18)<br>`.2` Textos do intent<br>`.3` Vermelho 6,67:1 sobre `#F2F5F7`<br>`.4` Botões atuais | `VB::test_failure_is_said_once_with_its_actions`, `VB::test_v18_compact_time_links_and_single_failed_title` |
| **DC-35** Busca sem resultado | RF-22 | V12 | `app.js` | `.1` Texto e "Limpar busca"<br>`.2` Devolve as 23 e o foco | `VB::test_empty_search_can_be_cleared` |
| **DC-36** Privacidade | RF-27 | V17 | `index.html`, `views.js` | `.1` Card de abertura inteiro em 375 px<br>`.2` Quatro cards, preservar detalhes fechados da V8, "366 GB livres", gerador só nos detalhes<br>`.4` Aviso de envio no primeiro card conforme o serviço ativo | `VB::test_privacy_opens_with_a_short_card` e `AIM::test_privacy_text_is_local_when_ai_is_off` (inalterado) |
|  |  | V17 |  | `.3` Nenhuma informação perdida | H (`.3`): Lista antes e depois no PR, incluindo gerador, processamento e destino do texto por modo |

### 5.2 RF-01 a RF-28

| RF | Itens | Fatias |
| --- | --- | --- |
| RF-01 | DC-01 | V4, V1 |
| RF-02 | DC-02 | V4, V1 |
| RF-03 | DC-03 | V4 |
| RF-04 | DC-04 | V4 |
| RF-05 | DC-04, DC-32 | V4, V8, V17 |
| RF-06 | DC-06 | V8 |
| RF-07 | DC-07, DC-15 | V7, V1 |
| RF-08 | DC-08 | V7 |
| RF-09 | DC-09 | V9 |
| RF-10 | DC-10 | V5, V18 |
| RF-11 | DC-11 | V6 |
| RF-12 | DC-12 | V9 |
| RF-13 | DC-19 | V9 |
| RF-14 | DC-13 | V5 |
| RF-15 | DC-14 | V6 |
| RF-16 | DC-16 | V7 |
| RF-17 | DC-18 | V10 |
| RF-18 | DC-29 | V10, V18 |
| RF-19 | DC-30 | V14 (§4.2, RNF-06) |
| RF-20 | DC-31 | V14 (§4.2, RNF-06) |
| RF-21 | DC-24 | V11 |
| RF-22 | DC-20, DC-28, DC-35 | V12 |
| RF-23 | DC-23, DC-26, DC-27 | V15 |
| RF-24 | DC-21, DC-22, DC-25 | V16 |
| RF-25 | DC-33, DC-34 | V13, V18 |
| RF-26 | DC-32 | V8, V17, V4 |
| RF-27 | DC-36 | V8 só recolhimento de .2, V17 conclui |
| RF-28 | DC-05, DC-17 | Onda 4 |

### 5.3 Requisitos gerais, com medida

| RNF | Tema | Critério medido | Fatia | Teste |
| --- | --- | --- | --- | --- |
| RNF-01 | Contraste | Texto ≥ 4,5:1; anel, ícone e borda de controle ≥ 3:1. Sobre vidro, medir com branco **e** preto puros atrás. Texto vermelho nunca em barra de vidro | V4, V17 | `VB::test_text_on_glass_keeps_contrast`, `VB::test_final_sweep_scroll_contrast_target_and_focus` |
| RNF-02 | Reduzir transparência | Alfa 1, `backdrop-filter: none` e `box-shadow: none` em todas as superfícies, pela preferência do sistema e pela opção do app | V4 | `VB::test_glass_falls_back_to_opaque`, `VB::test_own_option_persists_and_turns_everything_opaque` |
| RNF-03 | Contraste alto | Tudo opaco, borda ≥ 1 px e aba ativa sublinhada, com `--force-high-contrast` | V4, V8 | `VB::test_forced_high_contrast_is_opaque_and_bordered` |
| RNF-04 | Sem suporte ao vidro | Mesmo resultado opaco depois de `deleteRule` no `@supports` | V4 | `VB::test_glass_falls_back_to_opaque` |
| RNF-05 | Movimento reduzido | Duração computada ≤ 0,01 ms em diálogo, aba, seta, toque e gravação | V6, V7, V15 | `VB::test_motion_is_short_and_off_when_reduced` |
| RNF-06 | Zoom | Em 640×400 e 195×422, `scrollWidth ≤ clientWidth`, foco livre, relógio e palavras visíveis (§4.2). Zoom real de 200% em §5.5 | V8, V14, V17 | `VB::test_short_or_narrow_window_keeps_navigation_in_flow`, `VB::test_player_is_one_line_and_a_native_range`, `VB::test_speakers_can_be_heard_and_named_with_transcript_closed`, `VB::test_final_sweep_scroll_contrast_target_and_focus` |
| RNF-07 | Foco e alvo | Todo controle alcançado por Tab, focado, inteiro e com anel de 2 px e recuo de 4 px. Alvo ≥ 44×44 px, inclusive bordas acionáveis de Privacidade na linha de 40 px, sem corte ou sobreposição | V7, V8, V17 | `VB::test_last_control_and_focus_stay_clear_of_bars`, `VB::test_final_sweep_scroll_contrast_target_and_focus` |
| RNF-08 | Desempenho | Desfoque ≤ 20 px no desktop e ≤ 14 px até 768; ≤ 2 superfícies de vidro fora de diálogo; nada animado nelas; arquivos novos ≤ 40 KB. No Android intermediário, ver a seção 5.4 | V1, V4 | `VB::test_blur_and_surface_limits`, `GR::test_new_files_stay_within_40_kb` |
| RNF-09 | Segurança | CSP igual, nenhum pedido externo, DOM só por `textContent` e `createElementNS` | todas | `VB::test_icons_are_local_named_and_share_one_style`, `STATIC` inteiro |
| RNF-10 | LGPD | Nenhum dado de reunião no navegador; trava de consentimento igual; só dado fictício em teste | V1, V15 | `W3G::test_no_meeting_data_in_local_storage`, `VB::test_consent_order_height_and_lock` |
| RNF-11 | Sem telemetria | Nenhum log ou envio novo; a opção fica só no aparelho | V1 | `PF::test_preference_contract` |
| RNF-12 | Sem regressão | Suíte inteira verde, sem teste pulado novo e só com mudança da lista fechada | todas | `E2E` inteiro |

**Valores de contraste já calculados na spec, no pior fundo:** `#0F1113` em vidro claro 10,80; `#43494F` em vidro claro 5,20; `#F2F5F7` em vidro escuro 10,49; `#BFC6CC` em vidro escuro 6,65. **Reprovam em barra:** `#9E2F1B` (4,17) e `#E86A54` (3,62). `#43494F` sobre botão secundário translúcido dentro de vidro dá 4,46 e também reprova: ali o texto é `#0F1113`.

**A alternativa opaca é provada em três camadas:** texto do CSS (G2 a G6), mutantes e navegador. A opção `--force-prefers-reduced-transparency` do Edge foi testada na spec e não funciona; por isso o teste troca `media.mediaText` por `all`.

### 5.4 Desempenho no Android intermediário

Medido por pessoa, no fim da V8 (primeiro sinal, sem bloquear) e no `VF` (vale para o Release).

1. Aparelho ligado por USB ao DevTools. Reunião `longa`, transcrição aberta, player no topo.
2. Rolar por 10 s, com o painel Performance ou um contador de `requestAnimationFrame` colado no console. **Nada de medidor no código do app.**
3. Repetir 3 vezes com vidro e 3 vezes com "Reduzir transparência".

| Medida | Passa |
| --- | --- |
| Tempo de quadro p95 (mediana das 3) | até 4 ms acima do modo opaco |
| Quadros acima de 50 ms | até 1% |
| Toque na aba | sem diferença perceptível |

**Se reprovar:** desfoque de 14 para 8 px no celular e medir de novo. Se ainda reprovar, celular opaco por padrão e desktop com vidro. As duas saídas estão na spec e não pedem nova decisão de desenho; o Maestro avisa o André.

### 5.5 Roteiro do G4 em aparelho real

**V14.** Registrar separadamente a emulação por viewport (§4.2), o zoom nativo de 200% no Edge (partir de 1280×800 e 390×844 e anotar a área útil resultante), o teste em aparelho físico e a leitura assistiva. No zoom, repetir End, transição, prévias, Tab, erro e foco sem rolagem lateral. No celular, verificar toque e ajuste do range e ouvir o nome, valor, troca Ouvir/Pausar e anúncio de erro com TalkBack ou VoiceOver conforme o aparelho. Emulação e `role="alert"` não comprovam a fala do leitor.

**V16 (`CA-DC22.5`).** Em segundo aparelho real, abrir o app sem ler o QR e seguir apenas o texto do diálogo e das mensagens de recuperação para localizar e usar o código no PC, na janela em que o Cras Atas foi iniciado, concluindo a conexão manual sem QR. Depois, conectar também por QR. Registrar aparelho, versão, resultado, se o texto bastou e os dois caminhos; nenhum código na evidência. O teste no harness não substitui essa prova manual.

O André tem um Android e um iPhone para os testes. Modelo e versão do iOS ainda não foram informados: anotar no dia.

| Aparelho | Conferir |
| --- | --- |
| **Android, Chrome** | Desempenho (5.4); teclado no editor; toque e rolagem; TalkBack no player e no processamento; gravação fictícia; app instalado; cinco estados em tons de cinza |
| **iPhone, Safari** | Vidro aparece (prefixo `-webkit-`); área segura embaixo e no topo; teclado no editor; "Reduzir transparência" do app deixa tudo opaco; VoiceOver no player; gravação fictícia; app instalado |
| **Windows, Edge** | Zoom real de 200%; tema de contraste; teclado nas cinco telas e nos seis diálogos; Narrador ou NVDA; PDF; dois tons de fundo atrás do vidro |
| **Windows, Firefox** | Cinco telas, `range` do player e impressão |
| **Segundo aparelho** | Seguindo o texto do diálogo e das mensagens de recuperação, localizar e usar o código no PC sem usar o QR e conectar; conectar também por QR; registrar aparelho, versão, resultado e se o texto bastou, sem expor o código; derrubar e voltar a rede |

- Registro: aparelho, versão, resultado e medida. **Sem captura, nome, endereço, código ou dado pessoal** no repositório.
- O que não der para testar entra como "não testado", com o motivo. Nunca como aprovado.
- No iPhone, o sistema não avisa o site que a pessoa reduziu a transparência. Vale a opção do app, e isso não é defeito.

### 5.6 Etapa final (VF): validação do Design Critic, antes do Release

1. V17 mergeada, suíte completa verde e roteiro 5.5 registrado.
2. O Maestro envia o app na ponta de `sandbox/visual-liquid-glass`, com dados fictícios, ao Design Critic, em **celular e desktop**.
3. O Design Critic confere **DC-01 a DC-36 um a um**, com DC-05 e DC-17: resolvido, parcial ou não resolvido, cada um com evidência.
4. Parcial, não resolvido ou problema novo que atrapalhe o uso vira fatia nova (`V18` em diante), com cache novo, e passa por **nova validação**. "Opcional" não bloqueia.
5. Só depois disso o Release monta o pacote. A aprovação do G5 é do André.

## 6. Riscos

| # | Risco | Como o plano reduz |
| --- | --- | --- |
| 1 | **Passo mais arriscado: V4.** Muda folha, HTML, três módulos e a regra de uma vez | A regra (V1), o harness (V2) e a mudança mecânica (V3) já entraram; atalho de rollback na seção 7 |
| 2 | V3 inverte a ordem entre `<style>` e `print.css` e muda a impressão sem ninguém ver | Comparação do estilo computado, antes e depois, em tela e impressão |
| 3 | V15 mexe no aviso de gravação, que é controle de LGPD | Funções da trava não mudam; teste tenta iniciar sem a marca por clique, Enter e script |
| 4 | V8 esconde foco ou última linha atrás da barra | Volta completa de Tab e último controle medidos em cada rota |
| 5 | Na V14, a página cabe mas o relógio ou as palavras ficam cortados. O erro pode esconder o foco | Medir o texto e o bloco de controles (§4.2), rodar as dez provas de §5 e conferir §5.5. Manter as 12 permissões da V14 mais o número de cache, sem ampliar a lista |
| 6 | CI passa de 30 min com tantos roteiros. Depois do V0 já são perto de 22 min | Um navegador por roteiro, várias medidas em cada um; todo PR anota o tempo; aviso ao Maestro a partir de 25 min; job dividido antes da V8 (seção 2.2) |
| 7 | Fila longa: 15 fatias, uma por vez | Fatias pequenas; V1 e V2 já entraram; próximo Dev adianta a leitura |
| 8 | Vidro em barra muda a posição de filhos fixos | Nada `fixed` dentro de superfície de vidro; "Mais" fica fora |
| 9 | Texto da DC-22 não bate com o que aparece no PC. O código é impresso por `scripts/start-local.ps1:193` na janela em que o Cras Atas foi iniciado, não na janela do app | A indicação do intent na spec, no plano e no kit, sem jargão; prova manual sem QR e por QR em segundo aparelho real no G4 (`CA-DC22.5`, seção 5.5); se confundir, volta ao Maestro |
| 10 | Vidro pesa no Android | Limites no script, medida na V8 e no `VF`, duas saídas já definidas |
| 11 | V1 ou V2 quebra quando a `F2` e os ajustes chegarem | Nenhum arquivo em comum; ensaio da árvore unida já feito (seção 2.1); reconferência obrigatória no PR do V0 |
| 12 | Rollback da `A1` e fila do visual usarem o mesmo número de cache | `v11` reservado e reprovado pelo teste desde a V3 (seção 2.3) |
| 13 | Mudar texto ou lugar de aviso da `F2` ou da `A1` sem perceber | Tabela do que cada teste trava, na seção 4.2 |

**Alternativas não escolhidas:**

- **V0 a partir de `sandbox/ata-ia-assinatura`:** faltaria a `A1`, e outro sync seria necessário no meio da fila.
- **Usar `v11` na V3:** colide com o número reservado ao rollback da `A1`.
- **Corrigir a rolagem em 320 px numa fatia própria:** são duas linhas de `app.css`, na mesma tela e no mesmo teste da V8.
- **Subir o limite do CI de novo como primeira saída:** resolve o estouro, mas não a espera. Fica como segunda opção.
- **Uma fatia por item, em paralelo:** quase todos dividem `app.css`, `index.html`, `app.js` e `views.js`. Seriam 30 merges com conflito.
- **Uma fatia só para tudo:** revisão impossível e rollback de tudo ou nada.
- **Dividir `app.css` por tela para ganhar paralelo:** muda a cascata inteira antes do visual e aumenta o risco sem ganho para quem usa.
- **Ligar o vidro antes da regra:** a base ficaria sem proteção justamente no passo mais arriscado.
- **Subir o cache só na última fatia:** o celular do André mostraria tela velha em cada G4.
- **Playwright ou Selenium:** dependência nova sem necessidade; o harness atual já mede tudo.

## 7. Rollback

**Atalho, sem reverter fatia:** um PR de uma linha em `preferences.js` que deixa de pôr `data-glass="on"`, com cache novo. O app inteiro fica opaco e o resto do visual continua.

**Por fatia:** `git revert -m 1 --no-edit <merge da fatia>` e depois o próximo número de cache livre, no `sw.js` e no teste. Sempre maior que o último já usado, nunca o antigo e nunca o `v11` (seção 2.3). A fila sai na ordem inversa: reverter uma fatia do meio exige reverter antes as que vieram depois dela.

| Fatia | Reverter antes | O que volta |
| --- | --- | --- |
| V0a | V0 e V1 a V17 | A sandbox volta a ter só documentos |
| V0 | V3 a V17 | A sandbox volta ao V0a, com V1 e V2, e o cache volta a `v8`: num aparelho que já abriu o app desta sandbox, o mesmo PR sobe um número novo, acima do último usado |
| V1 | V4 a V17 | Sai a regra e os três arquivos novos; tela igual |
| V2 | V4 a V17 | Sai o harness visual; nenhum efeito no app |
| V3 | V4 a V17 | O `<style>` volta para o HTML |
| V4 | V5 a V17 | App volta a ser todo opaco, com raios antigos |
| V5 | V6 a V17 | Botões voltam ao desenho anterior, só texto |
| V6 | V7 a V17 | Etiquetas e acordeões voltam ao desenho anterior |
| V7 | V8 a V17 | Títulos, foco e rodapé voltam ao anterior |
| V8 | V9 a V17 | Abas voltam ao topo, no fluxo e situação do servidor volta a ficar exposta |
| V9 | V10 a V17 | Diálogos, botão de exclusão e impressão voltam ao anterior |
| V10 | V11 a V17 | Barra com cinco botões e ação em uma frase |
| V11 | V12 a V17 | Barra do editor volta à altura anterior |
| V12 | V13 a V17 | Lista e busca voltam ao desenho anterior |
| V13 | V14 a V17 | Card de processamento e falha voltam ao anterior |
| V14 | V15 a V17 | Volta o controle da Onda 3 e a lista de falantes sem "Ouvir" |
| V15 | V16 e V17 | Volta a tela anterior; a trava de consentimento é a mesma nas duas versões |
| V16 | V17 | Voltam os textos anteriores; aparelhos conectados continuam conectados |
| V17 | V18 | Ajustes e Privacidade voltam ao desenho anterior com detalhes da V8 |
| V18 | nada | `.time-link` volta à largura anterior no desktop e `#processamento` volta a renderizar o `<h2>` interno em `failed` |

- V1 e V2 não mudaram a tela: não pedem cache novo.
- Refazer um sync depois de reverter o V0a ou o V0 exige reverter o revert; o Git não traz de novo commits que já viu.
- **Se a fila precisar parar no meio:** toda fatia deixa o app inteiro e usável. Dá para parar depois de qualquer uma e levar ao G5 só o que entrou, com nova validação do Design Critic.
- **Nenhum rollback apaga reunião, ata ou áudio.** Não há passo de banco. A chave `cras_reduce_transparency` que sobrar no aparelho não tem efeito.

## 8. Pontos de atenção

1. **O G3 original cobre 16 fatias em ordem.** Na V14 prevalece a pausa de §4.1 até o merge da emenda e a sincronização do #223. Cada uma ainda passa por CI, QA, Revisor e merge do André.
2. **Tempo do CI.** A estimativa da seção 2.2 antecede a divisão do job no #210. Conferir os dois jobs e o agregado no head atualizado.
3. **Regra do Dev na fila:** leitura adotada na seção 3; o Maestro pode trocar sem mudar o plano.
4. **iPhone e Android:** existem para o teste, sem modelo informado. Se o Android não for intermediário, a medida de desempenho não representa o pior caso; anotar isso no resultado.
5. **V14.** As medidas do protótipo do #224 mostram viabilidade em viewport emulada. O novo head do #223 precisa de medições próprias e das verificações humanas de §5.5.
6. **Frases novas da V16:** a crítica deu parte dos textos; o resto foi escrito aqui, na tabela da fatia. Três lugares continuam com "parear", e o motivo está na mesma fatia. Trocar `ai-text.js:47` exigiria nova versão do aviso de consentimento da #105, e quem já ligou a IA teria de confirmar de novo.
7. **Se a origem andar antes do V0:** o V0 usa o SHA cravado. Commit novo em `sandbox/ajustes-avisos-ui` ou em `sandbox/ata-ia-assinatura` entra por outro sync, entre fatias.

## 9. O que mudou do G3 parcial para esta versão

Os sete itens que faltavam, todos conferidos em `sandbox/ajustes-avisos-ui` @ `3005e6b7`:

| # | Item | Resultado |
| --- | --- | --- |
| 1 | Origem do V0 e previsão de conflitos | `3005e6b752a9bceaf8882a6581de3bcfb128e1af`. `git merge-tree` refeito: conflito só em `Docs/STATE.md` e `intent/BACKLOG.md` (seção 2.3) |
| 2 | Linhas e nomes citados | `app.js`, `views.js`, `ai-settings.js`, `index.html`, `app.css` e `sw.js` relidos. Mudaram: `<style>` 16 a 214, `app.css:592` e `797`, `app.js:1936-1981`, `1983` e `2127`; `actionRow` é do editor (V10) |
| 3 | Lista fechada 4.2 | Três testes novos na lista: `CACHE` (V3), `AL` (V16) e `AIM` (V17). `AVI`, `AIB` e `AIE` não mudam |
| 4 | N0 e tabela de cache | N0 = `v10`; `v11` reservado ao rollback da `A1`; visual de `v12` a `v26` (seção 2.3) |
| 5 | Tempo de CI | Medido e projetado até a V17 (seção 2.2) |
| 6 | `Docs/STATE.md` e `intent/BACKLOG.md` | Atualizados neste PR, com `F2`, `Q2`, `A0` e `A1` mergeadas |
| 7 | Aviso de G3 parcial, `spec-kit.yaml` e `locked_at` | Trocados. O kit guarda a liberação em `g3` |

Entraram também: a G6 endurecida na V4, a rolagem lateral em 320 px na V8, os textos da V16 e a matriz de paralelismo na seção 3.
