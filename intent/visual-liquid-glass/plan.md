# plan.md: `visual-liquid-glass` (gate G3)

> **G3 parcial. Aprovar este PR libera só três fatias: `V0a`, `V1` e `V2`.**
>
> **`V0` e `V3` a `V17` continuam bloqueadas**, mesmo com este PR mergeado. Estão aqui como contexto e ainda vão mudar. Só abrem com a lista completa da seção 2.1, que inclui a `F2` (#105), os ajustes de avisos (#133, #147, #148), o plano final e um **novo G3**.

| Campo | Valor |
| --- | --- |
| Slug | `visual-liquid-glass` |
| Issue | #115 |
| Base aprovada (G2) | `sandbox/visual-liquid-glass` @ `f71acddf1fb7e2e59132b365e6fe509ba334c9fd` (spec: PR #123; WSJF: PR #124) |
| Código lido | `sandbox/ata-ia-assinatura` @ `2d24b1c37868993ef5bbd07107d977fdfab52e49`: Onda 4, `F1` e CI desta sandbox; sem a `F2` |
| Conferido contra | `F2` @ `e9eb1a076cfbe1b4765ab579e044ead28f9a264b` (PR #159, ainda sem merge), só para V1 e V2 |
| Documentos que valem | `intent.md`, `critica-design.md`, `spec.md` e `Docs/adr/0014-vidro-so-na-camada-de-navegacao-com-alternativa-opaca.md` |
| Risco, esforço, WSJF | alto, 5, 2,20 |
| Data e autoria | 24/12/2026, Arquiteto (IA), para aprovação no G3 parcial |

> **Uso deste plano:** quem implementa precisa só deste arquivo, da `spec.md`, do `spec-kit.yaml` e da própria fatia. Texto de tela: copiar da spec ou da crítica, sem mudar palavra. Se algo não bater com o código, **pare e devolva ao Maestro**.

**Em uma frase:** primeiro a regra que prende o vidro no lugar certo, depois o vidro com todas as saídas opacas, depois os componentes e só então as telas.

### Números

| Item | Total |
| --- | --- |
| Liberadas agora | 3: V0a, V1 e V2 |
| Fatias no total | 19 (V0a e V0 a V17), mais a etapa final `VF` |
| Itens da crítica | 36: 34 feitos aqui, DC-05 e DC-17 já feitos na Onda 4 |
| Critérios de aceite | 126 dos 34 itens, 6 da DC-17 e a conferência da DC-05 |
| Testes novos | 62, em 3 arquivos |
| Testes atuais que mudam | 42, em lista fechada (seção 4.2) |
| Em paralelo | só V1 e V2. Da V3 em diante, uma por vez |
| Banco, API e dependências | nada muda |

### Palavras usadas

- **V0a e V0:** os dois syncs. O V0a é o antecipado, sem a `F2`. O V0 é o final, com a `F2` e os ajustes.
- **N0:** número do cache que vem do **V0**, o sync final. O cache é o que faz o celular pegar a versão nova do app.
- **Fila:** fatias que mexem nos mesmos arquivos e por isso entram uma por vez.
- **Harness:** o navegador sem janela, com servidor simulado, que os testes já usam.
- **Mutante:** cópia do app com um defeito proposital. O teste precisa reprovar essa cópia.

### Spec × código da base

**Aprovar o G3 aprova estas leituras.** Nenhuma muda requisito nem decisão do André.

| # | Na spec | No código ou no pedido | Como o plano resolve |
| --- | --- | --- | --- |
| 1 | A fatia 0 liga o CI em `ci.yml` | O André autorizou em 24/12 e o PR #170 já ligou, em `2d24b1c3` | Nenhuma fatia edita `ci.yml`. Ele chega pronto pelo V0a (seção 2.2) |
| 2 | "Nenhuma fatia começa antes" e "um sync só" | O Maestro concedeu exceção em 24/12. Os ajustes de avisos vieram depois da spec e mexem em `app.js` e `index.html` | Dois syncs: V0a agora, só para V1 e V2; V0 depois da `F2` **e** dos ajustes. Para V3 em diante, a regra da spec continua inteira (seção 2.1) |
| 3 | DC-01, 02, 03 e 04 juntos | O pedido da issue põe DC-01/02/03/17 primeiro | DC-17 já está feito; V1 traz a DC-01; V4 traz 02, 03 e 04. Nada visual entra antes |
| 4 | G13 aceita sombra em três lugares | `.speaker-option` usa sombra interna (`app.css:791`) | Vira `outline`, na V4, com a mesma garantia no teste |
| 5 | Só `opacity` e `transform` se movem | O medidor de som anima largura (`app.css:586`) | `transform: scaleX`, na V4 |
| 6 | Sem gradiente | O `range` nativo costuma pintar o avanço com gradiente | O `<progress>` atual fica atrás, como preenchimento (V14) |
| 7 | "Devolve as 23 reuniões" | O histórico carrega 20 por página | A contagem volta a 23 e "Carregar mais" traz o resto (V12) |
| 8 | Botões com ícone | Quatro lugares trocam o texto com `textContent`, o que apaga o ícone | `setButtonLabel()` (V5) |
| 9 | Cache: "próximo número livre" | `v8` na base, `v9` na `F2`, `v10` no plano dos ajustes | Números relativos a N0 (seção 2.3) |
| 10 | "Na janela do cras.atas" | `start-local.ps1:193` mostra o código num terminal, sem esse nome na janela | Texto da spec fica; conferir no G4 (seção 5.5) |

## 1. Arquivos que mudam

**Fora desta lista, não mexe.** A responsabilidade de cada arquivo em cada fatia está na seção 4.

| Caminho | Ação | Fatias |
| --- | --- | --- |
| `frontend/css/app.css` | alterado | V3 a V17 |
| `frontend/css/glass.css` | novo | V1, V4, V8, V14 |
| `frontend/css/print.css` | alterado | V3 a V6, V9, V10 |
| `frontend/css/tokens.css` | alterado | V1, V4 |
| `frontend/index.html` | alterado | V3 a V9, V12, V15 a V17 |
| `frontend/js/ai-settings.js` | alterado | V17 |
| `frontend/js/app.js` | alterado | V4, V5, V7 a V10, V12 a V17 |
| `frontend/js/player.js` | alterado | V4, V5, V14 |
| `frontend/js/preferences.js` | novo | V1, V4 |
| `frontend/js/viewport.js` | novo | V1, V4, V8 |
| `frontend/js/views.js` | alterado | V4 a V7, V9 a V14, V17 |
| `frontend/sw.js` | alterado | V3 a V17 |
| `Docs/ACESSO-MOBILE.md` | alterado | V16 |
| `Docs/PRIVACY.md` | alterado | V4, V16 |
| `Docs/STATE.md` | alterado | V0a, V0 |
| `intent/BACKLOG.md` | alterado | V0a, V0 |
| `scripts/verify-frontend-static.ps1` | alterado | V1, V4 |
| `tests/integration/browser_harness.py` | alterado | V2 |
| `tests/integration/test_frontend_visual_browser.py` | novo | V2, V4 a V17 |
| `tests/integration/test_frontend_wave4_browser.py` | alterado | V8 |
| `tests/integration/visual_data.py` | novo | V2 |
| `tests/unit/test_frontend_ai_settings.py` | alterado | V4, V8, V17 |
| `tests/unit/test_frontend_glass_rule.py` | novo | V1, V4 |
| `tests/unit/test_frontend_preferences.py` | novo | V1 |
| `tests/unit/test_frontend_shell_cache.py` | alterado | V3 a V17 |
| `tests/unit/test_frontend_static_and_contracts.py` | alterado | V1 |
| `tests/unit/test_frontend_wave2_css.py` | alterado | V5, V6, V9 a V12 |
| `tests/unit/test_frontend_wave2_layout.py` | alterado | V3, V4, V10, V11 |
| `tests/unit/test_frontend_wave2_safety.py` | alterado | V12, V13, V15, V17 |
| `tests/unit/test_frontend_wave3_capture.py` | alterado | V3, V5, V14 a V16 |
| `tests/unit/test_frontend_wave3_integration.py` | alterado | V11 |
| `tests/unit/test_frontend_wave3_player.py` | alterado | V4, V14 |
| `tests/unit/test_frontend_wave3_progress.py` | alterado | V1, V6, V12, V13 |
| `tests/unit/test_frontend_wave3_transcript.py` | alterado | V8, V10, V14 |
| `tests/unit/test_frontend_wave4_example_speakers.py` | alterado | V3, V4 |

**Não mudam:** `backend/`, `pyproject.toml`, `uv.lock`, `frontend/js/api.js`, `frontend/js/ai-text.js`, `frontend/fonts/`, `tests/integration/test_fullstack_e2e.py`, `scripts/start-local.ps1` e `.github/workflows/ci.yml`. `ci.yml` não é editado: chega pelo merge do V0a, igual ao da origem. `Docs/STATE.md` e `intent/BACKLOG.md` só mudam nos syncs e na versão final deste plano. Este PR não os edita, para não criar conflito com o V0a.

## 2. Ordem do trabalho

```mermaid
flowchart LR
  G3A[Este G3 parcial] --> V0a[V0a sync antecipado]
  V0a --> V1[V1 regra do vidro]
  V0a --> V2[V2 harness visual]
  F2[F2 da #105] --> AJ[Ajustes de avisos]
  AJ --> PF[Plano final e novo G3]
  PF --> V0[V0 sync final]
  V0a --> V0
  V0 --> V3[V3 estilos fora do HTML]
  V1 --> V4[V4 vidro ligado]
  V2 --> V4
  V3 --> V4
  V4 --> C[V5 a V9 componentes]
  C --> T1[V10 a V13 telas simples]
  T1 --> T2[V14 a V17 telas de risco]
  T2 --> VF[VF aparelhos reais e Design Critic]
  VF --> R[Release e G5 do André]
  classDef livre fill:#e6f4ea,stroke:#1e7e34,color:#0f1113
  class V0a,V1,V2 livre
```

Em verde, o que este G3 libera. O resto espera.

**A ordem DC-01/02/03/17 primeiro está respeitada:** DC-17 já está no código; DC-01 é a V1; DC-02 e DC-03 são a V4, junto com a DC-04. Só entram antes delas V2 (teste) e V3 (mudança sem efeito na tela).

| Leva | Fatias | Condição para mergear | Hoje |
| --- | --- | --- | --- |
| 0 | V0a | Este PR mergeado antes; conflito só nos dois documentos; CI verde | **liberada** |
| 1 | V1 e V2 | V0a mergeado. Não dividem arquivo e entram em qualquer ordem | **liberadas** |
| 2 | V0 | `F2` e ajustes mergeados, plano final e novo G3 | bloqueada |
| 3 | V3 | V0 mergeado | bloqueada |
| 4 | V4 | V1, V2 e V3 mergeadas; V1 e V2 reconferidas depois do V0 | bloqueada |
| 5 a 17 | V5 a V17, uma por leva, nesta ordem | a anterior mergeada | bloqueadas |
| final | VF | V17 mergeada e G4 de cada fatia aprovado | bloqueada |

- **Checagens de cada PR, nesta ordem: CI verde, QA e só depois o Revisor.** Se o Revisor pedir mudança, o QA confere de novo o commit novo. O merge é do André.
- Branches: as dos syncs são `integ/visual-ata-ia-sync-<data>`; as outras, `feat/visual-v<n>`. Alvo sempre `sandbox/visual-liquid-glass`.
- Merge sempre com `gh pr merge --merge`. Squash e rebase quebram o rollback com `git revert -m 1`.
- Cada fatia da fila sai do head **depois** do merge da anterior. Nunca duas abertas na fila.
- Se a linha da Ata com IA mudar depois do V0 final, outro sync entra **entre** fatias, nunca com uma fatia aberta em `app.js`.

### 2.1 Exceção concedida e o que trava V3 em diante

A spec diz "nenhuma fatia começa antes" da `F2` e "um sync só". Em 24/12/2026 o **Maestro concedeu uma exceção**, com este tamanho exato:

- um sync antecipado (**V0a**), com `2d24b1c37868993ef5bbd07107d977fdfab52e49`;
- **V1** e **V2** a partir dele.

A spec não muda. Para todo o resto, as duas regras continuam valendo.

**Por que é seguro.** Nenhum arquivo em comum, conferido em 24/12:

| Quem | Arquivos que toca |
| --- | --- |
| V1 | `verify-frontend-static.ps1`, `glass.css`, `tokens.css`, `preferences.js`, `viewport.js`, `test_frontend_glass_rule.py`, `test_frontend_preferences.py`, `test_frontend_wave3_progress.py`, `test_frontend_static_and_contracts.py` |
| V2 | `browser_harness.py`, `visual_data.py`, `test_frontend_visual_browser.py` |
| `F2` @ `e9eb1a07` | `.env.example`, `app.css`, `index.html`, `ai-settings.js`, `ai-text.js`, `app.js`, `views.js`, `sw.js`, o plano da #105, `test_frontend_ai_minutes_browser.py`, `test_frontend_ai_minutes.py`, `test_frontend_shell_cache.py`, `test_frontend_wave4_replace_minutes.py` |
| Ajustes (PR #168) | nenhum dos arquivos de V1 e V2; o plano deles proíbe editar `browser_harness.py` |

Há **uma ligação sem arquivo em comum**: os testes da `F2`, e depois os dos ajustes, herdam da `MockApi` de `browser_harness.py`. Por isso o contrato da V2 trava assinaturas e respostas atuais (seção 4.1).

**O head da `F2` ainda vai mudar:** a revisão final pediu correção em `app.js`, arquivo que V1 e V2 não tocam. Antes de abrir o PR, V1 e V2 repetem `git diff --name-only 2d24b1c3...origin/feat/ata-ia-assinatura-f2`. Se aparecer arquivo da própria fatia, parar e avisar o Maestro.

**O que trava V0 e V3 a V17.** Precisa de **todos**:

1. `F2` (#105, PR #159) mergeada;
2. ajustes de avisos (#133, #147, #148) mergeados;
3. plano final deste documento, relido sobre o código que tem os dois (seção 9);
4. **novo G3** aprovado pelo André;
5. para V3 em diante, também o **V0** mergeado, com CI verde;
6. para V4 em diante, também V1 e V2 reconferidas em cima do V0.

Até lá, ninguém abre branch de V0 nem de V3 a V17, nem "para adiantar".

**Depois do V0, reconferir V1 e V2** (Dev-1 e Dev-2, no próprio PR se ainda estiver aberto, ou em PR curto se algo quebrar):

- suíte completa e testes de navegador da `F2` e dos ajustes verdes;
- `GR` verde sobre o `index.html` novo, inclusive com diálogo que tenha nascido nos ajustes;
- `W3G::test_no_meeting_data_in_local_storage` ainda com só duas chaves;
- `VB::test_every_route_opens_in_all_windows` verde com as telas novas;
- tempo total do CI anotado.

### 2.2 CI: resolvido

O André autorizou em 24/12/2026 ligar o CI nas sandboxes da esteira. O PR #170 fez isso em `sandbox/ata-ia-assinatura`, e `2d24b1c3` já traz o `ci.yml` com `sandbox/visual-liquid-glass` e `sandbox/ajustes-avisos-ui`.

- O próprio PR do V0a já roda o job `verify`, porque leva o `ci.yml` novo. PR só de documento contra esta sandbox, como este, não roda antes do merge do V0a.
- PR de fatia sem CI verde não vai ao QA. Ninguém troca o CI por "passou na minha máquina".
- **Tempo é o ponto fraco.** O limite do job é 15 min. Medido em 24/12: cerca de 8 min na base e 12,5 min com a `F2`. V1 e V2 juntas podem somar **até 2 min**. Passou disso, ou o total passou de 13 min: anotar no PR e avisar o Maestro. Quem mexe em `ci.yml` é o Release, nunca a fatia.

### 2.3 Syncs e versão do cache

**Conflitos do V0a:** só `Docs/STATE.md` e `intent/BACKLOG.md`, conferidos com `git merge-tree` entre `f71acddf` e `2d24b1c3`.

**Conflitos do V0:** a previsão é a mesma, porque V1 e V2 não dividem arquivo com a `F2` nem com os ajustes. O plano final repete a conferência. Nos dois syncs, conflito em qualquer outro arquivo é parada obrigatória.

**Cache (`CACHE_NAME` em `frontend/sw.js`):** hoje é `cras-atas-shell-v8`; a `F2` já usa `v9`; o plano dos ajustes usa `v10`. O V0a, a V1 e a V2 ficam no **`v8`**, sem número novo. N0 é só o do sync final: previsto `v10`, e o valor real sai do arquivo. O app abre pelo cache: fatia que muda arquivo da tela **sem** subir o número deixa o celular na versão velha. Número usado nunca volta, nem depois de rollback.

| Fatia | Cache | Fatia | Cache | Fatia | Cache |
| --- | --- | --- | --- | --- | --- |
| V0a | `v8`, herdado | | | | |
| V0 | N0, herdado (previsto `v10`) | V6 | N0+4 (`v14`) | V12 | N0+10 (`v20`) |
| V1 | não muda | V7 | N0+5 (`v15`) | V13 | N0+11 (`v21`) |
| V2 | não muda | V8 | N0+6 (`v16`) | V14 | N0+12 (`v22`) |
| V3 | N0+1 (`v11`) | V9 | N0+7 (`v17`) | V15 | N0+13 (`v23`) |
| V4 | N0+2 (`v12`) | V10 | N0+8 (`v18`) | V16 | N0+14 (`v24`) |
| V5 | N0+3 (`v13`) | V11 | N0+9 (`v19`) | V17 | N0+15 (`v25`) |

V1 muda `tokens.css`, que está no cache, mas ninguém usa os tokens novos até a V4. Por isso não sobe número.

## 3. Fatias

Arquivos por nome curto; o caminho completo está nas seções 1 e 4. Da V3 em diante, `sw.js` e o teste de cache seguem a tabela 2.3. **Liberadas agora: V0a, V1 e V2.**

| Fatia | Entrega | Arquivos do app | Depende de | `F2` e ajustes | Risco | Dev |
| --- | --- | --- | --- | --- | --- | --- |
| **V0a** (liberada) | Sync antecipado, sem a `F2` | `Docs/STATE.md`, `intent/BACKLOG.md` | merge deste PR | independe | baixo | Dev-2 (padrão) |
| **V0** | Sync final, com a `F2` e os ajustes | `Docs/STATE.md`, `intent/BACKLOG.md` | V0a, `F2`, ajustes, novo G3 | **depende** | alto | Dev-1 (sênior) |
| **V1** (liberada) | Regra e camada de vidro, ainda desligadas (DC-01) | `verify-frontend-static.ps1`, `glass.css`, `tokens.css`, `preferences.js`, `viewport.js` | V0a | independe | alto | Dev-1 (sênior), quando estiver livre |
| **V2** (liberada) | Harness visual e dados fictícios (confere DC-05) | só testes | V0a | independe | baixo | Dev-2 (padrão) |
| **V3** | Estilos saem do HTML | `index.html`, `app.css`, `print.css` | V0 | **depende** | médio | Dev-3 (padrão) |
| **V4** | Vidro ligado, com todas as alternativas opacas (DC-02, DC-03, DC-04) | `index.html`, `tokens.css`, `glass.css`, `app.css`, `print.css`, `app.js`, `views.js`, `player.js`, `preferences.js`, `viewport.js`, `verify-frontend-static.ps1`, `Docs/PRIVACY.md` | V1, V2, V3 | **depende** | alto | Dev-1 (sênior) |
| **V5** | Ícones e quatro tipos de botão (DC-13, DC-10) | `index.html`, `app.css`, `views.js`, `app.js`, `player.js`, `print.css` | V4 | **depende** | médio | Dev-1 (sênior) |
| **V6** | Etiquetas de status, cards e acordeões (DC-14, DC-11) | `app.css`, `views.js`, `index.html`, `print.css` | V5 | **depende** | médio | Dev-1 (sênior) |
| **V7** | Títulos, foco, movimento e rodapé (DC-07, DC-15, DC-16, DC-08) | `app.css`, `index.html`, `views.js`, `app.js` | V6 | **depende** | médio | Dev-1 (sênior) |
| **V8** | Navegação e teclado do celular (DC-06) | `index.html`, `app.css`, `glass.css`, `app.js`, `viewport.js` | V7 | **depende** | alto | Dev-1 (sênior) |
| **V9** | Diálogos, exclusão e impressão (DC-12, DC-19, DC-09) | `index.html`, `app.css`, `print.css`, `views.js`, `app.js` | V8 | **depende** | alto | Dev-1 (sênior) |
| **V10** | Reunião pronta e lista de ações (DC-18, DC-29) | `views.js`, `app.css`, `print.css`, `app.js` | V9 | **depende** | médio | Dev-3 (padrão) |
| **V11** | Editor de ata (DC-24) | `views.js`, `app.css` | V10 | **depende** | médio | Dev-3 (padrão) |
| **V12** | Histórico e busca (DC-28, DC-20, DC-35) | `index.html`, `views.js`, `app.js`, `app.css` | V11 | **depende** | médio | Dev-3 (padrão) |
| **V13** | Processando, falha e sem fala (DC-33, DC-34) | `views.js`, `app.css`, `app.js` | V12 | **depende** | médio | Dev-3 (padrão) |
| **V14** | Player e nomes dos falantes (DC-30, DC-31) | `player.js`, `views.js`, `app.js`, `app.css`, `glass.css` | V13 | **depende** | alto | Dev-1 (sênior) |
| **V15** | Gravar, gravando e aviso de gravação (DC-27, DC-26, DC-23) | `index.html`, `app.js`, `app.css` | V14 | **depende** | alto | Dev-1 (sênior) |
| **V16** | Conexão, pareamento e aviso sem conexão (DC-21, DC-22, DC-25) | `index.html`, `app.js`, `app.css`, `Docs/ACESSO-MOBILE.md`, `Docs/PRIVACY.md` | V15 | **depende** | alto | Dev-1 (sênior) |
| **V17** | Ajustes, Privacidade e varredura final (DC-32, DC-36) | `index.html`, `views.js`, `app.js`, `ai-settings.js`, `app.css` | V16 | **depende** | alto | Dev-1 (sênior) |
| **VF** | Aparelhos reais, Design Critic e correções | nenhum; correção vira fatia nova | V17 | **depende** | alto | Maestro, Design Critic e André |

**Por que o V0a é de risco baixo:** a árvore de código fica idêntica à de `2d24b1c3`, que já está mergeada e com CI verde. O único julgamento é a união dos dois documentos, e qualquer coisa além disso é parada obrigatória.

**Sobre o Dev da fila:** o pedido traz duas regras que se chocam. Fatias que dividem arquivo ficam com o mesmo Dev, e fatias simples vão para Dev-2 ou Dev-3. Leitura adotada: **mesmo Dev dentro de cada trecho seguido, com troca só quando a fila está vazia.** Trechos: V3 (Dev-3); V4 a V9 (Dev-1); V10 a V13 (Dev-3); V14 a V17 (Dev-1). Como só uma fica aberta por vez, não há conflito de merge. Se o Maestro preferir a regra ao pé da letra, V3 e V10 a V13 também vão para o Dev-1, sem mudar mais nada.

**Caminho mais longo:** `F2`, ajustes, novo G3, V0, V3, V4, V5 … V17, VF. V0a, V1 e V2 correm em paralelo a ele.

## 4. Contratos travados

Iguais no `spec-kit.yaml`. Precisou mudar? Volta ao Maestro.

### 4.1 Por fatia

#### V0a: Sync antecipado, sem a `F2`

**Liberada.** Dev-2 (padrão), risco baixo, cache: `v8`, herdado. Branch `integ/visual-ata-ia-sync-<data>`.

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

**Bloqueada.** Dev-1 (sênior), risco alto, cache: N0, herdado (previsto `v10`). Branch `integ/visual-ata-ia-sync-<data>`.

| Arquivo | Ação | O que muda |
| --- | --- | --- |
| `Docs/STATE.md` | alterado | União das duas versões, sem apagar bloco |
| `intent/BACKLOG.md` | alterado | União das duas versões, sem apagar linha |

- **Origem a definir no plano final.** Precisa ter a `F2` **e** os ajustes. Hoje os ajustes têm sandbox própria, `sandbox/ajustes-avisos-ui`, que recebe a `F2` pelo sync dela. Então a origem é essa sandbox, ou `sandbox/ata-ia-assinatura` se os ajustes voltarem para lá. O plano final crava branch e SHA, aqui chamados `<origem>`.
- Antes: `git fetch origin`; `git merge-base --is-ancestor <sha> <origem>` sai com 0 para três SHAs: `2d24b1c3`, o merge da `F2` e o merge dos ajustes. Se um deles não sair com 0, o sync espera.
- Fazer: branch a partir de `origin/sandbox/visual-liquid-glass`; `git merge --no-ff <origem>`. PR próprio, sem código do visual.
- Conflitos previstos: só `Docs/STATE.md` e `intent/BACKLOG.md`. Resolver por união. **Conflito em qualquer outro arquivo: parar e avisar o Maestro.**
- Prova de que nada se perdeu: o mesmo `git diff` do V0a, contra `<origem>`, tirando também os 9 arquivos da V1 e os 3 da V2 que já estiverem mergeados. Sai vazio.
- Anotar no PR: SHA do head (base da V3) e **N0**, o número que está em `CACHE_NAME` de `frontend/sw.js`.
- V1 ou V2 ainda aberta nessa hora: trazer a sandbox nova por merge, sem rebase, e reconferir pela lista da seção 2.1.
- **Conferir no navegador:** Abrir Gravar, Histórico, Reunião, Ajustes e Privacidade na base unida; tela igual à da origem.

#### V1: Regra e camada de vidro, ainda desligadas

**Liberada**, a partir do merge do V0a. DC-01. Dev-1 (sênior), quando estiver livre; risco alto; cache: não muda. Branch `feat/visual-v1`.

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
- **Não tocar** em `index.html`, `app.css`, `sw.js`, `app.js`, `views.js` nem nos testes da `F2` listados na seção 2.1. Se parecer necessário, parar e avisar o Maestro.
- **Testes novos:** `GR::test_wired_copy_passes_every_rule`, `GR::test_each_defect_fails_with_its_rule`, `GR::test_comment_is_not_a_false_positive`, `GR::test_wave_vetoes_and_focus_rule_stay`, `GR::test_critique_tokens_and_twelve_colors`, `GR::test_new_files_stay_within_40_kb`, `PF::test_preference_contract`, `PF::test_viewport_contract`.
- **Conferir no navegador:** Tela igual à da base. Rodar `-Stage glass` na cópia e no `frontend/`: no `frontend/` ainda reprova por G6, G8 e G13, e isso fica escrito no PR.

#### V2: Harness visual e dados fictícios

**Liberada**, a partir do merge do V0a. Dev-2 (padrão), risco baixo, cache: não muda. Branch `feat/visual-v2`.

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
- Janelas: 320x640, 375x812, 1265x800, 640x400 e 195x422. Um navegador por roteiro, com várias medidas dentro dele, para caber nos 15 min do CI. Sem navegador no CI é **falha**, não teste pulado.
- Sem Playwright, Selenium, Node ou outra dependência. Sem captura de tela no repositório.
- **Testes novos:** `VB::test_helpers_measure_contrast_focus_and_media`, `VB::test_fonts_are_local_and_brand_uses_cinzel`, `VB::test_every_route_opens_in_all_windows`.
- **Conferir no navegador:** Rodar a suíte da Onda 4 com o harness novo: mesmos nomes e resultados. Antes do PR, rodar também `tests/integration/test_frontend_ai_minutes_browser.py` numa cópia descartável com o harness novo sobre o head atual da `F2` (PR #159), sem commit dessa mistura; o resultado vai no PR.
- **Tempo:** anotar no PR quanto o CI subiu. Meta da V2: até 60 s.

#### V3: Estilos saem do HTML

Dev-3 (padrão), risco médio, cache: N0+1 (`v11`). Branch `feat/visual-v3`.

| Arquivo | Ação | O que muda |
| --- | --- | --- |
| `frontend/index.html` | alterado | Sai o bloco `<style>` (hoje linhas 16 a 213) |
| `frontend/css/app.css` | alterado | Recebe as regras de tela, na mesma ordem, no fim |
| `frontend/css/print.css` | alterado | Recebe o `@media print`, no fim |
| `frontend/sw.js` | alterado | Número do cache |
| Testes: `W2L`, `W3C`, `W4S`, `CACHE` | alterado | Os outros, só o que está em 4.2 |

- Mudança mecânica (D9 da spec). Copiar as regras sem reescrever, sem reordenar e sem juntar seletores. Nenhum atributo `style` novo.
- Cascata: hoje o `<style>` vem **depois** de `app.css` e `print.css`. As regras de tela vão para o fim do `app.css`; o `@media print` vai para o fim do `print.css`.
- Risco real: uma regra sem mídia que hoje vence o `print.css` passa a perder dele. Comparar o estilo computado de todos os elementos, antes e depois, em tela e com as regras de impressão ativas, nas rotas e nos seis diálogos. Diferença = ajustar a ordem, não o valor.
- O roteiro dessa comparação é descartável: fica fora do commit, e o PR traz o total de elementos comparados e zero diferença. O VB é da V2, na mesma leva, e não é tocado aqui.
- Cuidado: `app.css` não pode ganhar uma regra solta `.btn-row > button {`, e `audio-player-slot` só aparece dentro do primeiro `@media screen {`. Dois testes atuais vigiam isso.
- **Conferir no navegador:** Cinco rotas e seis diálogos em 375 e 1265 px, mais visualização de impressão de `curta`: igual à base.

#### V4: Vidro ligado, com todas as alternativas opacas

DC-02, DC-03, DC-04. Dev-1 (sênior), risco alto, cache: N0+2 (`v12`). Branch `feat/visual-v4`.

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
| `scripts/verify-frontend-static.ps1` | alterado | G1 a G13 passam a valer em `shell` e `all` |
| `Docs/PRIVACY.md` | alterado | Lista a chave `cras_reduce_transparency` |
| `tests/unit/test_frontend_glass_rule.py` | alterado | Sai o `_wire()`; `test_wired_copy_passes_every_rule` vira `test_frontend_passes_every_rule` |
| `tests/integration/test_frontend_visual_browser.py` | alterado | Provas da camada |
| `tests/unit/test_frontend_shell_cache.py` | alterado | Lista e número |
| Testes: `W4S`, `W3P`, `W2L`, `AIS` | alterado | Os outros, só o que está em 4.2 |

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

DC-13, DC-10. Dev-1 (sênior), risco médio, cache: N0+3 (`v13`). Branch `feat/visual-v5`.

| Arquivo | Ação | O que muda |
| --- | --- | --- |
| `frontend/index.html` | alterado | Desenhos em `<symbol>`; ícones nos botões |
| `frontend/css/app.css` | alterado | Quatro tipos de botão |
| `frontend/js/views.js` | alterado | `icon()`, `el()` e `setButtonLabel()` |
| `frontend/js/app.js` | alterado | Troca de rótulo sem apagar ícone |
| `frontend/js/player.js` | alterado | Tocar e pausar com ícone |
| `frontend/css/print.css` | alterado | Ícone não imprime |
| `frontend/sw.js` | alterado | Número |
| Testes: `VB`, `W3C`, `W2C`, `CACHE` | alterado | `VB` ganha os testes novos; os outros, só o que está em 4.2 |

- Um só `<svg aria-hidden="true" focusable="false">` no início do `<body>` com os `<symbol>`: `i-gravar`, `i-historico`, `i-privacidade`, `i-ajustes`, `i-compartilhar`, `i-copiar`, `i-editar`, `i-mais`, `i-lixeira`, `i-tocar`, `i-pausar`, `i-seta`, `i-aviso`, `i-ok`, `i-lupa`, `i-limpar`. Desenho próprio, 24 px, traço 1,75, `currentColor`, sem gradiente. Uso: `<use href="#i-nome">`.
- `icon(name)` usa `createElementNS`, com `aria-hidden="true"` e `focusable="false"`. `el()` aceita `icon` e `short`; com eles, `text` vai para `<span class="btn-label">`. Assim os literais `text: "…"` que os testes leem continuam iguais.
- `setButtonLabel(button, text, { icon })` troca só `.btn-label` e o `<use>`. Substitui `textContent` em `btnRetryConnection`, `btnPause`, no botão do player e nos botões do `confirmWithDialog`. `textContent` direto apaga o ícone.
- Rótulo curto no celular ("Copiar", "Editar") fica visível, e o resto do nome vai num `<span>` escondido só visualmente. O nome acessível continua completo.
- Alturas: `.btn-primary` 56 px, secundário 48 px com fundo `rgba(15, 17, 19, .08)` e sem borda, discreto 44 px. A regra base `button, .button-link, .btn-secondary` vira o secundário. Exceções: "Buscar" 44, "Salvar ata" 48, "Tentar de novo" do banner 44, tocar e pausar 44.
- A partir de 769 px: largura pelo texto, de 160 a 320 px, à direita em formulário. Desabilitado: `#43494F` sobre o fundo secundário, `opacity: 1`. Contraste alto: borda de 1 px.
- Dentro do `.capture-tile`, `btn-record` recebe `btn-secondary` e continua contornado sobre o escuro, como hoje. "Importar áudio" continua o principal (CA-34.1).
- **Testes novos:** `VB::test_icons_are_local_named_and_share_one_style`, `VB::test_button_heights_widths_and_single_primary`, `VB::test_disabled_buttons_keep_contrast`.
- **Conferir no navegador:** Todos os botões das cinco rotas e dos seis diálogos em 375 e 1265 px. Pausar, continuar, tocar e tentar de novo mantêm o ícone.

#### V6: Etiquetas de status, cards e acordeões

DC-14, DC-11. Dev-1 (sênior), risco médio, cache: N0+4 (`v14`). Branch `feat/visual-v6`.

| Arquivo | Ação | O que muda |
| --- | --- | --- |
| `frontend/css/app.css` | alterado | `.status-tag`, card e acordeão |
| `frontend/js/views.js` | alterado | `statusTag()` e seta nos `<summary>` |
| `frontend/index.html` | alterado | Seta nos acordeões do HTML |
| `frontend/css/print.css` | alterado | Etiqueta sem fundo no papel |
| `frontend/sw.js` | alterado | Número |
| Testes: `VB`, `W2C`, `W3G`, `CACHE` | alterado | `VB` ganha os testes novos; os outros, só o que está em 4.2 |

- `statusTag(kind, { className, text })` devolve `<span>` com ícone e texto, 28 px de altura, letra de 14 px, raio total. Não é botão, não recebe foco e não tem cursor de clique.
- Cinco estados, par único de ícone e texto: pronta (`i-ok`), processando (ponto), falhou (`i-aviso`), sem fala (`i-gravar`) e "nova" (`i-historico`). **Os textos atuais de `statusLabel` não mudam.** Vermelho só em "Falhou".
- Na reunião, a etiqueta mantém `className: "meeting-ready-badge"` antes do texto, porque o e2e procura esse trecho.
- Card: `--bg-snow`, raio 24 px, recuo de 20 px no celular e 24 px no desktop, `--shadow-card`. Cabeçalho de acordeão com 56 px ou mais e seta de 20 px à direita. As opções internas (`.advanced-options`) continuam com 44 px.
- Seta gira 90° em `--motion-fast`; com movimento reduzido, muda na hora. `<details>` e `<summary>` nativos ficam: Enter e Espaço já abrem.
- **Testes novos:** `VB::test_status_tags_have_unique_icon_and_text`, `VB::test_accordions_open_by_keyboard_with_visible_arrow`.
- **Conferir no navegador:** Histórico com os cinco estados, também em tons de cinza; acordeões por teclado.

#### V7: Títulos, foco, movimento e rodapé

DC-07, DC-15, DC-16, DC-08. Dev-1 (sênior), risco médio, cache: N0+5 (`v15`). Branch `feat/visual-v7`.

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
- Rodapé: some até 768 px; no desktop, uma linha de 40 px, `#43494F`, com link para Privacidade. A frase que sai do rodapé precisa estar em Privacidade **no mesmo PR**.
- **Testes novos:** `VB::test_heading_sizes_levels_and_names_on_every_route`, `VB::test_heading_focus_is_silent_and_controls_keep_the_ring`, `VB::test_motion_is_short_and_off_when_reduced`, `VB::test_footer_only_on_desktop`.
- **Conferir no navegador:** Trocar de rota por teclado: título sem moldura, controles com anel. Conferir o tamanho da Cormorant na tela.

#### V8: Navegação e teclado do celular

DC-06. Dev-1 (sênior), risco alto, cache: N0+6 (`v16`). Branch `feat/visual-v8`.

| Arquivo | Ação | O que muda |
| --- | --- | --- |
| `frontend/index.html` | alterado | Ícone e rótulo nas abas; cabeçalho |
| `frontend/css/app.css` | alterado | Cápsula embaixo, barra no topo, recuos |
| `frontend/css/glass.css` | alterado | Vidro escuro só na barra |
| `frontend/js/app.js` | alterado | `speechSpace()` desconta a barra |
| `frontend/js/viewport.js` | alterado | Só se a medida real pedir |
| `frontend/sw.js` | alterado | Número |
| Testes: `VB`, `AIS`, `W3T`, `W4B`, `CACHE` | alterado | `VB` ganha os testes novos; os outros, só o que está em 4.2 |

- Um só `<nav class="tab-bar glass-dark">`, no **mesmo ponto do HTML** de hoje. O CSS muda a posição; a ordem do Tab não muda.
- Até 768 px: cápsula fixa de 64 px, 16 px das laterais, `bottom: max(12px, env(safe-area-inset-bottom))`, ícone de 24 px sobre rótulo de 12 px. Cabeçalho de até 56 px, opaco, que rola com a página. Recuo no fim da página de 104 px e `scroll-padding-bottom: 96px`.
- A partir de 769 px: barra fixa no topo com 64 px e rótulo de 15 px. Marca e status ficam no `<header>`, transparente e por cima, sem bloquear cliques das abas. `scroll-padding-top: 80px`; o player fica logo abaixo da barra.
- Aba ativa: cápsula `#F2F5F7`, texto `#0F1113` e `aria-current`. Anel de foco `#F2F5F7`. Em contraste alto, a ativa também fica sublinhada.
- No celular, com `data-editing` ou `data-keyboard="open"`, a barra some com `visibility: hidden`: sai da tela e do Tab. Abaixo de 480 px de altura ou 320 px de largura, ela fica no fluxo e opaca, por media query.
- `speechSpace()` em `app.js` passa a descontar a cápsula no celular e a barra no desktop. É o que mantém a fala tocada visível.
- **Testes novos:** `VB::test_navigation_fits_and_keeps_its_place`, `VB::test_last_control_and_focus_stay_clear_of_bars`, `VB::test_navigation_leaves_when_editing_or_typing`, `VB::test_short_or_narrow_window_keeps_navigation_in_flow`, `VB::test_keyboard_inset_math`.
- **Conferir no navegador:** Quatro abas em 320, 375 e 1265 px; Tab em todas as rotas; editor aberto no celular.

#### V9: Diálogos, exclusão e impressão

DC-12, DC-19, DC-09. Dev-1 (sênior), risco alto, cache: N0+7 (`v17`). Branch `feat/visual-v9`.

| Arquivo | Ação | O que muda |
| --- | --- | --- |
| `frontend/index.html` | alterado | Cabeçalho, miolo e botões nos seis diálogos |
| `frontend/css/app.css` | alterado | Folha no celular, janela no desktop, `.btn-danger` |
| `frontend/css/print.css` | alterado | Barras, botões e ícones fora do papel |
| `frontend/js/views.js` | alterado | `tone` em `confirmWithDialog` |
| `frontend/js/app.js` | alterado | `handleDelete` usa `tone: "danger"` |
| `frontend/sw.js` | alterado | Número |
| Testes: `VB`, `W2C`, `CACHE` | alterado | `VB` ganha os testes novos; os outros, só o que está em 4.2 |

- Seis diálogos: `consent-dialog`, `confirm-dialog`, `pair-dialog`, `connection-dialog`, `ai-consent-dialog` e `example-dialog`. Altura até `90dvh`, rolagem só no miolo, título e botões sempre visíveis.
- HTML: "Cancelar" e depois o principal. Desktop na mesma ordem. Celular: `column-reverse`, folha colada embaixo, 32 px só nos cantos de cima, recuo com área segura. `::backdrop` a 0,48, **sem** desfoque.
- `confirmWithDialog(dialog, { title, message, confirmLabel, tone = "default", cancelLabel, opener })`. Com `tone: "danger"`: `.btn-danger` (`#9E2F1B` com `#F2F5F7`), lixeira e foco inicial em "Cancelar". Ao fechar, classe, ícone e rótulo voltam ao padrão.
- **Só `handleDelete` usa vermelho.** `replaceMinutesPrompt` e o que a `F2` acrescentou não usam. Esc e a volta do foco para quem abriu não mudam.
- Papel: fundo branco, texto preto, raio 0, sem sombra e sem desfoque. A reunião `curta` e a `longa` imprimem o mesmo texto de hoje.
- **Testes novos:** `VB::test_six_dialogs_fit_order_and_return_focus`, `VB::test_delete_confirmation_is_red_safe_and_resets`, `VB::test_print_is_plain_white`.
- **Conferir no navegador:** Abrir os seis em 320 e 1265 px; excluir com dado fictício; confirmar substituição de ata sem vermelho; PDF de `curta` e `longa`, com e sem transcrição.

#### V10: Reunião pronta e lista de ações

DC-18, DC-29. Dev-3 (padrão), risco médio, cache: N0+8 (`v18`). Branch `feat/visual-v10`.

| Arquivo | Ação | O que muda |
| --- | --- | --- |
| `frontend/js/views.js` | alterado | `deliveryActionsBar`, `actionRow`, `timeLink` |
| `frontend/css/app.css` | alterado | Linhas de ação e botão de tempo |
| `frontend/css/print.css` | alterado | "Mais" fora do papel |
| `frontend/js/app.js` | alterado | Etiqueta "Com transcrição" |
| `frontend/sw.js` | alterado | Número |
| Testes: `VB`, `W2L`, `W2C`, `W3T`, `CACHE` | alterado | `VB` ganha os testes novos; os outros, só o que está em 4.2 |

- Celular: linha 1 "Compartilhar" (56 px); linha 2 "Copiar", "Editar" e "Mais" (48 px). Sem `navigator.share`, "Copiar texto" ocupa a linha 1, como hoje. Desktop: uma linha, "Copiar texto" principal.
- "Mais" é um `<details>` com id, para `readMeetingUi` guardar o estado. Dentro: "Baixar arquivo de texto", "Imprimir / PDF" e "Incluir a transcrição". Etiqueta "Com transcrição" junto do botão quando a caixa estiver marcada.
- Ação em três linhas: o texto, "Responsável: Lia" e "Prazo: até sexta-feira"; tempo como botão `▶ 01:11` de 44 px, sem parênteses, preso à última palavra para nunca ficar sozinho numa linha.
- **Só a tela muda.** O texto copiado e o arquivo vêm de `/export`, no servidor. A frase impressa atual, com `(em 01:11)`, fica num elemento `.print-only`.
- Os literais que o e2e procura continuam: `"Compartilhar"`, `"Copiar texto"`, `text: "Editar ata"`, `"Baixar arquivo de texto"`, `"Imprimir / PDF"` e `className: "delivery-actions-bar"`.
- **Testes novos:** `VB::test_ready_meeting_starts_with_the_summary`, `VB::test_more_menu_and_transcript_tag`, `VB::test_actions_show_three_lines_and_times`, `VB::test_copy_export_and_print_text_do_not_change`.
- **Conferir no navegador:** `curta` e `longa` em 375 e 1265 px; copiar, baixar e imprimir com e sem transcrição.

#### V11: Editor de ata

DC-24. Dev-3 (padrão), risco médio, cache: N0+9 (`v19`). Branch `feat/visual-v11`.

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

DC-28, DC-20, DC-35. Dev-3 (padrão), risco médio, cache: N0+10 (`v20`). Branch `feat/visual-v12`.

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

DC-33, DC-34. Dev-3 (padrão), risco médio, cache: N0+11 (`v21`). Branch `feat/visual-v13`.

| Arquivo | Ação | O que muda |
| --- | --- | --- |
| `frontend/js/views.js` | alterado | `renderProcessingCard` e `updateProcessingCard` |
| `frontend/css/app.css` | alterado | Percentual, barra e aviso |
| `frontend/js/app.js` | alterado | Só se o anúncio de etapa pedir |
| `frontend/sw.js` | alterado | Número |
| Testes: `VB`, `W2S`, `W3G`, `CACHE` | alterado | `VB` ganha os testes novos; os outros, só o que está em 4.2 |

- Percentual em 40 px só quando existir; etapa ao lado; barra de 12 px com pontas redondas; "Voltar ao histórico" continua. A região anunciada fala só a troca de etapa.
- Falha: aviso único com ícone sobre `#F2F5F7`, texto `#9E2F1B`. O título da tela não repete a frase. Textos: "Não foi possível transcrever o áudio.", "Não encontramos fala neste áudio." e "O áudio continua guardado no PC."
- `return "Nenhuma fala detectada";` continua em `statusLabel`, porque o e2e e a lista usam. Só o card muda. **Não mexer em `TRANSCRIPTION_ERROR_TEXTS`.**
- Botões atuais ficam, com os literais `text: "Processar novamente"` e `text: "Gravar ou importar outro áudio"`.
- **Testes novos:** `VB::test_processing_shows_percentage_and_announces_stage_only`, `VB::test_failure_is_said_once_with_its_actions`.
- **Conferir no navegador:** `processando`, `falha` e `sem-fala` em 375 e 1265 px.

#### V14: Player e nomes dos falantes

DC-30, DC-31. Dev-1 (sênior), risco alto, cache: N0+12 (`v22`). Branch `feat/visual-v14`.

| Arquivo | Ação | O que muda |
| --- | --- | --- |
| `frontend/js/player.js` | alterado | `range` nativo e aviso de reprodução |
| `frontend/js/views.js` | alterado | "Ouvir" e primeira frase por falante |
| `frontend/js/app.js` | alterado | "Salvar nomes" e clique em "Ouvir" |
| `frontend/css/app.css` | alterado | Trilho, ponto e linha do falante |
| `frontend/css/glass.css` | alterado | Player abaixo da barra no desktop |
| `frontend/sw.js` | alterado | Número |
| Testes: `VB`, `W3P`, `W3T`, `W3C`, `CACHE` | alterado | `VB` ganha os testes novos; os outros, só o que está em 4.2 |

- É **troca sem regressão**: o player já arrasta hoje. `role="slider"` vira `<input type="range" min="0" step="1" aria-label="Posição do áudio">` com `aria-valuetext` em minutos e segundos.
- Linha: tocar ou pausar (44 px), trilho, tempo. 64 px de altura e no máximo 72 sem erro. Trilho 6 px, ponto 20 px, alvo 44 px.
- O preenchimento vem do `<progress aria-hidden="true">` que já existe, atrás do `range` de trilho transparente. Não usar gradiente (G10) nem sombra (G13).
- `handleSliderKey` continua: setas 5 s, Page Up e Page Down 30 s, ignora tecla com modificador. Parar, trocar de reunião, travar ou soltar o botão termina o arraste.
- Player desabilitado bloqueia toda entrada. Erro abre abaixo da linha, em caixa opaca, com `.audio-player-error` e `.audio-player-error-text`. `.audio-player-toggle`, "Tocar" e "Pausar" ficam.
- Falante: botão "Ouvir" com `data-play-from` no primeiro trecho e a primeira frase numa linha com corte visual. Enquanto toca, vira "Pausar": `player.js` ganha `onPlaybackChange`. Um só ouvinte de clique, delegado, como hoje.
- "Salvar nomes" só fica ativo com nome diferente do salvo. `applyConnectivityLock`, `restoreMeetingUi` e o `catch` de `handleRename` chamam a **mesma** função de sincronização. Nome digitado sobrevive à reconexão.
- **Testes novos:** `VB::test_player_is_one_line_and_a_native_range`, `VB::test_player_moves_by_drag_touch_and_keys`, `VB::test_played_speech_stays_below_the_player`, `VB::test_speakers_can_be_heard_and_named_with_transcript_closed`.
- **Conferir no navegador:** `longa`: tocar, arrastar, setas, erro de áudio; nomear os 3 falantes com a transcrição fechada; Edge e Firefox.

#### V15: Gravar, gravando e aviso de gravação

DC-27, DC-26, DC-23. Dev-1 (sênior), risco alto, cache: N0+13 (`v23`). Branch `feat/visual-v15`.

| Arquivo | Ação | O que muda |
| --- | --- | --- |
| `frontend/index.html` | alterado | Ordem do aviso; campos depois do arquivo |
| `frontend/js/app.js` | alterado | `updateFilePicker` e explicação do botão apagado |
| `frontend/css/app.css` | alterado | Bloco de gravação |
| `frontend/sw.js` | alterado | Número |
| Testes: `VB`, `W3C`, `W2S`, `CACHE` | alterado | `VB` ganha os testes novos; os outros, só o que está em 4.2 |

- **Controle de LGPD: o que trava o início não muda.** `askConsent`, `syncCaptureLock` e o foco inicial em `consent-check` ficam. Sem a marca, não grava por clique, Enter ou script.
- Ordem do aviso: texto, linha da IA quando houver, confirmação obrigatória, "Detalhes (opcional)" fechado, botões. Até 480 px em 375 px de largura sem a linha da IA; com ela, confirmação e "Iniciar gravação" visíveis sem rolar em 375x667.
- "Detalhes (opcional)" envolve título, participantes e o `<details id="consent-advanced-options">` atual. Quando a regra atual abre as opções avançadas sozinha, abre também o de fora. Os ids ficam.
- Botão apagado explica: "Marque a confirmação para começar.", ligado por `aria-describedby` com `toggleDescribedBy`; some quando a marca entra.
- Gravando: bloco opaco `#07080A`, raio 32 px, tempo em 56 px com `tabular-nums`, ponto e "Gravando" sempre juntos. "Encerrar e enviar" principal, "Pausar" secundário, "Descartar gravação" discreta e a 24 px ou mais das outras.
- Importar: sem arquivo, só formatos e "Escolher arquivo de áudio". Com arquivo, nome, título, participantes e "Enviar arquivo". Trocar o arquivo não apaga o que foi digitado. Mesmo número de passos.
- **Testes novos:** `VB::test_consent_order_height_and_lock`, `VB::test_recording_block_is_opaque_and_steady`, `VB::test_import_without_file_shows_no_fields`.
- **Conferir no navegador:** Gravar com áudio fictício do harness, pausar, descartar, encerrar; aviso com e sem a linha da IA.

#### V16: Conexão, pareamento e aviso sem conexão

DC-21, DC-22, DC-25. Dev-1 (sênior), risco alto, cache: N0+14 (`v24`). Branch `feat/visual-v16`.

| Arquivo | Ação | O que muda |
| --- | --- | --- |
| `frontend/index.html` | alterado | Textos e botões dos dois diálogos e do banner |
| `frontend/js/app.js` | alterado | Mensagens em `app.js`; mostrar e esconder o código |
| `frontend/css/app.css` | alterado | Banner baixo e erro do campo |
| `Docs/ACESSO-MOBILE.md` | alterado | Nomes novos das telas |
| `Docs/PRIVACY.md` | alterado | Nome novo do botão "Voltar ao padrão" |
| `frontend/sw.js` | alterado | Número |
| Testes: `VB`, `W3C`, `CACHE` | alterado | `VB` ganha os testes novos; os outros, só o que está em 4.2 |

- **Só texto e aparência.** Rotas `/auth/*`, cookie, código, limite de tentativas e `localStorage["cras_api_base"]` não mudam.
- Conexão: "Servidor em uso: este computador (padrão)"; dica "Só preencha se o app foi aberto por outro endereço. Copie o endereço mostrado no PC."; botões "Testar e salvar" (principal), "Fechar" (secundário) e "Voltar ao padrão" (discreto).
- Pareamento: "Conectar este celular" e "Digite o código que aparece no PC, na janela do cras.atas."; botão mostra e esconde o código com `aria-pressed`; ao fechar, volta a esconder; erro logo abaixo do campo, por `aria-describedby`.
- Banner: "Sem conexão com o PC", "Veja se o PC está ligado e com o cras.atas aberto.", "Tentar de novo" e "Ajustar conexão". Até 150 px, opaco, `role="alert"`. A etiqueta do topo muda junto. A regra de foco da Onda 3 fica.
- Trocar também em `app.js`: "Aparelho pareado com o PC.", "Digite o código de pareamento.", "Código incorreto. Confira o código exibido no terminal do PC.", "Mesma origem (padrão)" e "Usando a mesma origem desta página." Nada visível com "origem", "tailnet", "Tailscale", "parear", "terminal" ou `Docs/`.
- O código não vai para log, URL, `localStorage` nem captura.
- **Testes novos:** `VB::test_connection_dialog_uses_plain_words`, `VB::test_pairing_dialog_explains_and_shows_the_code`, `VB::test_offline_banner_is_compact_and_in_sync`.
- **Conferir no navegador:** Derrubar e voltar o servidor simulado; código errado, código certo e endereço inválido.

#### V17: Ajustes, Privacidade e varredura final

DC-32, DC-36. Dev-1 (sênior), risco alto, cache: N0+15 (`v25`). Branch `feat/visual-v17`.

| Arquivo | Ação | O que muda |
| --- | --- | --- |
| `frontend/index.html` | alterado | Três seções em Ajustes; cards em Privacidade |
| `frontend/js/views.js` | alterado | `renderPrivacyRuntime` e origem da ata |
| `frontend/js/app.js` | alterado | Conexão dentro de Ajustes |
| `frontend/js/ai-settings.js` | alterado | Aviso da IA em card opaco |
| `frontend/css/app.css` | alterado | Cards e seções |
| `frontend/sw.js` | alterado | Número |
| `tests/integration/test_frontend_visual_browser.py` | alterado | Provas e varredura final |
| Testes: `W2S`, `AIS`, `CACHE` | alterado | Os outros, só o que está em 4.2 |

- Mesma rota `configuracoes` e mesmo rótulo "Ajustes". Três seções, nesta ordem: Aparência, Conexão e Ata com IA.
- Aviso de envio à IA em card opaco dentro da folha, confirmação **desmarcada** ao abrir. **`ai-text.js` não muda:** os textos são guardados por hash. Origem da ata em texto, junto da data.
- Privacidade abre com "Suas reuniões ficam no seu PC.", inteiro sem rolar em 375 px. Com a IA ligada, esse card inclui a frase de envio já aprovada na F1 e na F2.
- Quatro cards curtos, e "Situação deste servidor" vira "Detalhes técnicos", fechado. Espaço livre em GB inteiros, 1 GB = 1.024 MB: 374.583 MB aparece como "366 GB livres". O QR de conexão continua em Privacidade.
- Nada some: o PR traz a lista de informações antes e depois, uma por linha, com o lugar novo.
- Fecha com a varredura final das cinco rotas nas cinco janelas: rolagem lateral, contraste, alvo e foco.
- **Testes novos:** `VB::test_settings_has_three_sections`, `VB::test_ai_consent_is_opaque_and_starts_unchecked`, `VB::test_privacy_opens_with_a_short_card`, `VB::test_final_sweep_scroll_contrast_target_and_focus`.
- **Conferir no navegador:** Ajustes e Privacidade com a IA desligada e ligada (simulada, sem conta).

### 4.2 Testes atuais que podem mudar (lista fechada)

Teste fora desta lista que quebrar é defeito da fatia, não do teste. O PR mostra, para cada um, a garantia antes e depois. "Ajustado para passar" não é motivo.

| Fatia | Teste | Mudança | Garantia que fica |
| --- | --- | --- | --- |
| V1 | `W3G::test_no_meeting_data_in_local_storage` | Uma chave vira lista fechada de dois pares | Nenhum dado de reunião no navegador |
| V1 | `STATIC::test_cras_tokens_and_print_stylesheet_are_present` | Lista ganha os tokens novos | 12 cores idênticas |
| V3 | `W2L::test_index_drops_static_delivery_surface_and_print_order_hack` | `_inline_print_block()` lê o fim do `print.css` | Ordem da entrega e impressão |
| V3 | `W2L::test_print_contract_does_not_depend_on_order_or_details_content` | Mesma troca de fonte | Mesmas regras de impressão |
| V3 | `W3C::test_offline_hints_are_visible_and_linked` | Dois trechos de CSS passam a ser lidos de `app.css` | Dica visível e ligada ao botão |
| V3 | `W4S::test_example_has_no_jargon` | `overflow-wrap: anywhere` lido de `app.css` | Texto longo quebra na tela |
| V4 | `W4S::test_speaker_choice_markup` | Sombra interna vira `outline` | Escolha visível sem depender de cor |
| V4 | `W3P::test_player_slider_is_accessible` | String da classe ganha `glass` | Nome, valor e teclado do controle |
| V4 | `W2L::test_minutes_editor_groups_cancel_save_and_status_in_sticky_bar` | String da classe ganha `glass` | Cancelar, salvar e status na barra |
| V4 | `AIS::test_settings_view_is_accessible` | `ai-consent-dialog` ganha `glass-sheet` | Nome e estrutura da tela |
| V4 | `CACHE::test_shell_has_fonts_and_expected_cache` | Lista passa de 20 para 23 arquivos, mais o que a `F2` e os ajustes trouxerem; número da fatia | Todo arquivo do app na lista |
| V5 | `W3C::test_import_is_first_and_primary_and_record_is_outlined` | A busca aceita ícone antes do rótulo; `btn-record` ganha `btn-secondary` | Importar primeiro e principal; gravar contornado |
| V5 | `W2C::test_support_editor_and_destructive_actions_preserve_accessibility_contracts` | Só se a regra do botão discreto mudar de lugar | Alvo de 44 px, foco e cor da ação destrutiva |
| V6 | `W2C::test_meeting_delivery_styles_use_semantic_classes_and_responsive_hierarchy` | Regra de `.meeting-ready-badge` | Classe semântica e hierarquia |
| V6 | `W2C::test_support_editor_and_destructive_actions_preserve_accessibility_contracts` | `.support-card > summary` sobe de 44 para 56 px | Alvo mínimo de 44 px |
| V6 | `W3G::test_history_unseen_badges_are_textual` | A marca "nova" vira etiqueta com ícone | Estado escrito em texto |
| V8 | `AIS::test_settings_route_is_named_ajustes_on_screen` | O link passa a ter ícone antes do rótulo | Rota atual com o nome "Ajustes" |
| V8 | `W3T::test_player_sticks_to_the_top_of_the_transcript_on_screen` | `top` no desktop desconta a barra | Player fixo só na tela e só na transcrição |
| V8 | `W4B::test_long_focused_speech_fits_or_shows_its_start` | Espaço livre desconta barra ou cápsula | Fala focada visível ou com o começo visível |
| V8 | `W4B::test_focused_speech_stays_visible_after_error` | Mesmo desconto | Fala continua visível depois do erro |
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
| V13 | `W2S::test_processing_card_preserves_wave1_no_speech_markers` | Frase do card | Aviso próprio e saída para a pessoa |
| V13 | `W3G::test_eta_is_announced_only_on_state_change` | Só acrescenta a etapa | Não anunciar cada ponto percentual |
| V14 | `W3P::test_player_module_is_isolated_and_wired_only_by_app` | `onPlaybackChange` na interface | Player isolado, ligado só por `app.js` |
| V14 | `W3P::test_player_slider_is_accessible` | `role="slider"` vira `range` | Nome, valor lido e teclado |
| V14 | `W3P::test_slider_ignores_keys_with_modifiers` | Elemento do evento | Atalho do sistema não move o áudio |
| V14 | `W3P::test_drag_ends_on_stop_meeting_change_and_released_button` | Eventos do `range` | Arraste nunca fica preso |
| V14 | `W3P::test_disabling_mid_drag_ends_the_drag` | Eventos do `range` | Travar encerra o arraste |
| V14 | `W3P::test_slider_has_touch_target_and_no_touch_scroll` | Seletor do controle | Alvo de 44 px e `touch-action` |
| V14 | `W3P::test_disabled_state_really_blocks_every_input` | `disabled` nativo | Nenhuma entrada com o player travado |
| V14 | `W3T::test_single_delegated_click_listener` | Aceita `data-play-from` do falante | Um só ouvinte de clique |
| V14 | `W3T::test_player_sticks_to_the_top_of_the_transcript_on_screen` | Altura nova na conta | Player fixo só na transcrição |
| V14 | `W3C::test_reconnect_keeps_open_details_and_unsaved_speaker_names` | Só acrescenta o estado de "Salvar nomes" | Nomes e acordeões preservados |
| V15 | `W3C::test_submit_is_disabled_without_file_and_explains` | Campos escondidos sem arquivo | Enviar travado e explicado |
| V15 | `W3C::test_consent_start_and_retry_upload_lock_offline` | Segunda explicação no botão | Trava de consentimento e de conexão |
| V15 | `W3C::test_advanced_options_auto_open_once_per_form_cycle` | Abre também o `<details>` de fora | Abre uma vez por ciclo |
| V15 | `W2S::test_engine_selectors_live_inside_closed_advanced_options` | Só acrescenta o nível de fora | Escolha técnica fechada por padrão |
| V16 | `W3C::test_offline_hints_are_visible_and_linked` | Só se a marcação do banner pedir | Dica visível e ligada ao botão |
| V17 | `W2S::test_privacy_runtime_uses_plain_labels` | Rótulos e unidade em GB | Linguagem clara e nenhum dado a menos |
| V17 | `AIS::test_settings_view_is_accessible` | Três seções | Nomes, títulos e estrutura acessível |
| V3, V5 a V17 | `CACHE::test_shell_has_fonts_and_expected_cache` | Só o número da fatia, em `EXPECTED_CACHE_NAME` | Lista de arquivos e número conferidos juntos |

**Não mudam em nenhuma fatia:** `test_fullstack_e2e.py`, `test_frontend_wave4_replace_minutes.py`, `test_frontend_fonts.py`, `test_frontend_ai_minutes.py` e `test_frontend_ai_minutes_browser.py`. Os dois últimos são da `F2`; se a versão que entrar pedir mudança, a lista é refeita na versão final do plano.

### 4.3 Siglas dos testes

| Sigla | Arquivo |
| --- | --- |
| `GR` | `tests/unit/test_frontend_glass_rule.py` (novo) |
| `PF` | `tests/unit/test_frontend_preferences.py` (novo) |
| `VB` | `tests/integration/test_frontend_visual_browser.py` (novo) |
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
| `W4B` | `tests/integration/test_frontend_wave4_browser.py` |
| `CACHE` | `tests/unit/test_frontend_shell_cache.py` |
| `STATIC` | `tests/unit/test_frontend_static_and_contracts.py` |
| `AIS` | `tests/unit/test_frontend_ai_settings.py` |
| `AIM` | `tests/unit/test_frontend_ai_minutes.py` (chega com a `F2`) |
| `AIB` | `tests/integration/test_frontend_ai_minutes_browser.py` (chega com a `F2`) |
| `FONT` | `tests/unit/test_frontend_fonts.py` |
| `E2E` | `tests/integration/test_fullstack_e2e.py` |

## 5. Testes que provam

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
- Exceção de `-Stage all`: na V1 a regra nova ainda não entra em `all`; entra na V4.

### 5.1 DC-01 a DC-36, um a um

"H" = parte conferida por pessoa em aparelho real (seção 5.5).

| Item | RF | Fatia | Arquivos principais | Critério | Teste que prova |
| --- | --- | --- | --- | --- | --- |
| **DC-01** Regra e checagem | RF-01 | V4 | `verify-frontend-static.ps1`, `glass.css` | `.1` G1 a G13 passam no `frontend/` | `GR::test_frontend_passes_every_rule` |
|  |  | V1 |  | `.2` 22 mutantes falham com o código certo; o 23 passa | `GR::test_each_defect_fails_with_its_rule`, `GR::test_comment_is_not_a_false_positive` |
|  |  | V1 |  | `.3` Vetos atuais sobre `app.css` continuam | `GR::test_wave_vetoes_and_focus_rule_stay` |
| **DC-02** Tokens | RF-02 | V4 | `tokens.css`, `app.css` | `.1` Botão 28, card 24 e campo 14 px computados | `VB::test_tokens_reach_buttons_cards_and_fields` |
|  |  | V1 |  | `.2` Tokens da crítica presentes<br>`.3` 12 cores idênticas | `GR::test_critique_tokens_and_twelve_colors` |
| **DC-03** Texto de exemplo | RF-03 | V4 | `app.css` | `.1` `#43494F`, opacidade 1, ≥ 4,5:1 na busca e em Conexão | `VB::test_placeholder_contrast` |
| **DC-04** Vidro e alternativas | RF-04, RF-05 | V4 | `glass.css`, `preferences.js`, `print.css`, `index.html`, `app.js` | `.1` Três preferências, falta de suporte e opção própria deixam tudo opaco | `VB::test_glass_falls_back_to_opaque`, `VB::test_own_option_persists_and_turns_everything_opaque` |
|  |  | V4 |  | `.2` Texto ≥ 4,5:1 com branco e com preto atrás | `VB::test_text_on_glass_keeps_contrast` |
|  |  | V4 |  | `.3` Sem JavaScript, nada translúcido | `VB::test_without_script_nothing_is_translucent` |
| **DC-05** Fontes da marca | RF-28 | Onda 4; conferência na V2 | Três `@font-face` locais (`frontend/css/tokens.css:2-26`), marca com `var(--f-logo)` (`frontend/css/app.css:124-130`), arquivos em `frontend/fonts/` e no cache (`frontend/sw.js:22-24`) | Três fontes carregadas e marca em Cinzel | `FONT::test_font_faces_are_local_and_within_budget`, `FONT::test_licenses_and_hashes_match_readme`, `CACHE::test_shell_has_fonts_and_expected_cache`, `VB::test_fonts_are_local_and_brand_uses_cinzel` |
| **DC-06** Navegação | RF-06 | V8 | `index.html`, `app.css`, `glass.css`, `viewport.js`, `app.js` | `.1` Itens ≥ 44 px em 320, 375 e 1265, sem corte nem rolagem lateral<br>`.6` `<nav>` no mesmo ponto do HTML | `VB::test_navigation_fits_and_keeps_its_place` |
|  |  | V8 |  | `.2` Último controle de cada rota inteiro acima da barra<br>`.3` Volta completa de Tab sem foco escondido | `VB::test_last_control_and_focus_stay_clear_of_bars` |
|  |  | V8 |  | `.4` Com editor ou teclado, a barra sai da tela e do Tab | `VB::test_navigation_leaves_when_editing_or_typing`, `VB::test_keyboard_inset_math`; H (`.4`): Teclado real no Android e no iPhone |
|  |  | V8 |  | `.5` Janela baixa ou estreita: no fluxo e opaca | `VB::test_short_or_narrow_window_keeps_navigation_in_flow` |
| **DC-07** Títulos | RF-07 | V7 | `app.css`, `index.html`, `views.js` | `.1` 30, 40, 24 e 18 px<br>`.2` Nenhum nível pulado<br>`.3` Acordeão sem título repetido, com `aria-labelledby` | `VB::test_heading_sizes_levels_and_names_on_every_route` |
| **DC-08** Rodapé | RF-08 | V7 | `index.html`, `app.css` | `.1` Altura 0 em 375 px<br>`.2` 40 px em 1265 px, `#43494F`, link<br>`.3` Informação em Privacidade | `VB::test_footer_only_on_desktop` |
| **DC-09** Impressão | RF-09 | V9 | `print.css` | `.1` Branco, sem desfoque nem sombra, raio 0, texto preto<br>`.2` Barras, botões e ícones fora<br>`.3` PDF de `curta` e `longa`, com e sem transcrição | `VB::test_print_is_plain_white`; H (`.3`): PDF no Edge e no Firefox |
| **DC-10** Botões | RF-10 | V5 | `app.css`, `views.js`, `index.html` | `.1` Alturas 56, 48 e 44 com as exceções<br>`.2` Até um principal por bloco<br>`.3` 160 a 320 px em 1265 px | `VB::test_button_heights_widths_and_single_primary` |
|  |  | V5 |  | `.4` Desabilitado ≥ 4,5:1 e `opacity: 1` | `VB::test_disabled_buttons_keep_contrast` |
| **DC-11** Cards e acordeões | RF-11 | V6 | `app.css`, `views.js`, `index.html` | `.1` Seta de 20 px visível<br>`.2` Enter e Espaço abrem<br>`.3` Cabeçalho ≥ 56, raio 24, recuo 20 e 24<br>`.4` Giro em 140 ms ou imediato | `VB::test_accordions_open_by_keyboard_with_visible_arrow` |
| **DC-12** Diálogos | RF-12 | V9 | `index.html`, `app.css` | `.1` Seis abrem em 320 e 1265, até 90dvh, botões visíveis<br>`.2` Esc e foco de volta<br>`.3` Ordem dos botões no celular e no desktop<br>`.4` Fundo a 0,48 sem desfoque | `VB::test_six_dialogs_fit_order_and_return_focus` |
| **DC-13** Ícones | RF-14 | V5 | `index.html`, `views.js`, `player.js` | `.1` Nenhum pedido fora da origem<br>`.2` Controle com ícone tem nome acessível<br>`.3` 24 px, traço 1,75, `currentColor` | `VB::test_icons_are_local_named_and_share_one_style` |
| **DC-14** Etiquetas | RF-15 | V6 | `views.js`, `app.css` | `.1` 28 px, 14 px, raio total<br>`.2` Par único de ícone e texto<br>`.3` Vermelho só em "Falhou"<br>`.4` Não é botão, sem foco e sem cursor de clique | `VB::test_status_tags_have_unique_icon_and_text` |
|  |  | V6 |  | `.5` Cinco estados distintos em cinza | H (`.5`): Tela em tons de cinza no aparelho |
| **DC-15** Moldura no título | RF-07 | V7 | `app.css` | `.1` Título com foco sem moldura<br>`.2` Controles com anel de 2 px e recuo de 4 px | `VB::test_heading_focus_is_silent_and_controls_keep_the_ring` |
|  |  | V1 |  | `.3` `:focus-visible` checado no CI | `GR::test_wave_vetoes_and_focus_rule_stay` |
| **DC-16** Movimento | RF-16 | V7 | `app.css`, `app.js` | `.1` 240 ms em diálogo e aba; 0,98 em 140 ms no toque<br>`.2` Só `opacity` e `transform`<br>`.3` Imediato com movimento reduzido | `VB::test_motion_is_short_and_off_when_reduced` |
| **DC-17** Confirmar substituição | RF-28 | Onda 4; continua passando em todas | `replaceMinutesPrompt` é o único ponto de decisão (`frontend/js/app.js:1743-1787`); usado por `handleReprocess` (1790) e `handleRegenerate` (1916) | CA-DC17.1 a CA-DC17.6 | `W4R::test_replace_prompt_texts_and_single_decision_point`, `W4R::test_force_only_after_strong_prompt`, `W4B::test_existing_minutes_are_never_replaced_without_confirmation`, `W4B::test_second_confirmation_never_takes_over_an_open_dialog`, `W4B::test_late_response_leaves_the_other_meeting_alone` |
| **DC-18** Reunião concluída | RF-17 | V10 | `views.js`, `app.css` | `.1` Resumo até 500 px (`curta`) e 560 px (`longa`)<br>`.2` Linhas de 56 e 48 px<br>`.5` Desktop em uma linha | `VB::test_ready_meeting_starts_with_the_summary` |
|  |  | V10 |  | `.3` "Mais" por teclado, com três itens<br>`.4` Etiqueta segue a caixa | `VB::test_more_menu_and_transcript_tag` |
| **DC-19** Exclusão | RF-13 | V9 | `views.js`, `app.js`, `app.css` | `.1` `#9E2F1B` com `#F2F5F7`, 6,67:1, lixeira<br>`.2` Foco em "Cancelar"; Enter cancela e nada é enviado<br>`.3` Uso seguinte não é vermelho | `VB::test_delete_confirmation_is_red_safe_and_resets` |
| **DC-20** Busca | RF-22 | V12 | `index.html`, `app.css`, `app.js` | `.1` Primeira reunião até 300 px<br>`.2` Campo 56 px e "Buscar" 44 px dentro<br>`.3` Contagem a 16 px<br>`.4` "Limpar" em `#43494F`, com nome<br>`.5` Enter e botão buscam | `VB::test_search_field_is_compact_and_clearable` |
| **DC-21** Conexão | RF-24 | V16 | `index.html`, `app.js` | `.1` Sem "origem", "tailnet" ou `Docs/` visível<br>`.2` Servidor em uso e dica<br>`.3` Três botões com os três tipos | `VB::test_connection_dialog_uses_plain_words` |
| **DC-22** Pareamento | RF-24 | V16 | `index.html`, `app.js` | `.1` Título e texto do intent<br>`.2` Mostrar e esconder com `aria-pressed`<br>`.3` Erro abaixo do campo, ligado<br>`.4` Sem "parear" ou "terminal" visível | `VB::test_pairing_dialog_explains_and_shows_the_code` |
|  |  | V16 |  | `.5` Conexão real | H (`.5`): Segundo aparelho, com código e com QR |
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
| **DC-29** Ações | RF-18 | V10 | `views.js`, `app.css`, `print.css` | `.1` Três linhas; tempo ≥ 44 px, nunca sozinho | `VB::test_actions_show_three_lines_and_times` |
|  |  | V10 |  | `.2` Cópia e exportação iguais byte a byte | `VB::test_copy_export_and_print_text_do_not_change` |
|  |  | V10 |  | `.3` Frase impressa igual | `VB::test_copy_export_and_print_text_do_not_change`, `W3T::test_print_keeps_times_as_text` |
| **DC-30** Player | RF-19 | V14 | `player.js`, `app.css`, `glass.css` | `.1` Até 72 px sem erro<br>`.2` `range` nomeado; trilho 6, ponto 20, alvo 44 | `VB::test_player_is_one_line_and_a_native_range` |
|  |  | V14 |  | `.3` Arrastar, tocar, 5 s e 30 s movem o áudio | `VB::test_player_moves_by_drag_touch_and_keys`; H (`.3`): TalkBack e VoiceOver |
|  |  | V14 |  | `.4` Fala tocada visível abaixo do player | `VB::test_played_speech_stays_below_the_player` |
|  |  | V14 |  | `.5` Critérios de #99 e #100 | `W4B::test_long_focused_speech_fits_or_shows_its_start`, `W4B::test_focused_speech_stays_visible_after_error` |
| **DC-31** Falantes | RF-20 | V14 | `views.js`, `app.js` | `.1` Nomear os 3 com a transcrição fechada<br>`.2` "Ouvir" toca e vira "Pausar"<br>`.3` "Salvar nomes" inativo sem mudança | `VB::test_speakers_can_be_heard_and_named_with_transcript_closed` |
|  |  | V14 |  | `.4` Nome sobrevive à reconexão | `VB::test_speakers_can_be_heard_and_named_with_transcript_closed`, `W3C::test_reconnect_keeps_open_details_and_unsaved_speaker_names` |
| **DC-32** Ajustes | RF-05, RF-26 | V8 | `index.html`, `app.js`, `ai-settings.js`, `views.js`, `preferences.js` | `.1` Quatro abas em 320 px | `VB::test_navigation_fits_and_keeps_its_place` |
|  |  | V17 |  | `.2` Três seções na mesma rota<br>`.5` Origem da ata junto da data | `VB::test_settings_has_three_sections` |
|  |  | V4 |  | `.3` Opção persiste e deixa tudo opaco | `VB::test_own_option_persists_and_turns_everything_opaque` |
|  |  | V17 |  | `.4` Aviso da IA opaco, ≥ 4,5:1, desmarcado | `VB::test_ai_consent_is_opaque_and_starts_unchecked` |
|  |  | V17 |  | `.6` Testes da F1 e da F2 passam | `AIS` inteiro, `AIM` inteiro, `AIB` inteiro |
| **DC-33** Processando | RF-25 | V13 | `views.js`, `app.css` | `.1` "45%" em 40 px, etapa ao lado, barra 12 px<br>`.2` "Voltar ao histórico"<br>`.3` Só a etapa é anunciada | `VB::test_processing_shows_percentage_and_announces_stage_only`; H (`.3`): TalkBack e VoiceOver |
| **DC-34** Falha e sem fala | RF-25 | V13 | `views.js`, `app.css` | `.1` Frase do problema uma vez<br>`.2` Textos do intent<br>`.3` Vermelho 6,67:1 sobre `#F2F5F7`<br>`.4` Botões atuais | `VB::test_failure_is_said_once_with_its_actions` |
| **DC-35** Busca sem resultado | RF-22 | V12 | `app.js` | `.1` Texto e "Limpar busca"<br>`.2` Devolve as 23 e o foco | `VB::test_empty_search_can_be_cleared` |
| **DC-36** Privacidade | RF-27 | V17 | `index.html`, `views.js` | `.1` Card de abertura inteiro em 375 px<br>`.2` Quatro cards; detalhes fechados; "366 GB livres"<br>`.4` Com IA, a frase de envio vem junto | `VB::test_privacy_opens_with_a_short_card` |
|  |  | V17 |  | `.3` Nenhuma informação perdida | H (`.3`): Lista antes e depois no PR |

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
| RF-10 | DC-10 | V5 |
| RF-11 | DC-11 | V6 |
| RF-12 | DC-12 | V9 |
| RF-13 | DC-19 | V9 |
| RF-14 | DC-13 | V5 |
| RF-15 | DC-14 | V6 |
| RF-16 | DC-16 | V7 |
| RF-17 | DC-18 | V10 |
| RF-18 | DC-29 | V10 |
| RF-19 | DC-30 | V14 |
| RF-20 | DC-31 | V14 |
| RF-21 | DC-24 | V11 |
| RF-22 | DC-20, DC-28, DC-35 | V12 |
| RF-23 | DC-23, DC-26, DC-27 | V15 |
| RF-24 | DC-21, DC-22, DC-25 | V16 |
| RF-25 | DC-33, DC-34 | V13 |
| RF-26 | DC-32 | V8, V17, V4 |
| RF-27 | DC-36 | V17 |
| RF-28 | DC-05, DC-17 | Onda 4 |

### 5.3 Requisitos gerais, com medida

| RNF | Tema | Critério medido | Fatia | Teste |
| --- | --- | --- | --- | --- |
| RNF-01 | Contraste | Texto ≥ 4,5:1; anel, ícone e borda de controle ≥ 3:1. Sobre vidro, medir com branco **e** preto puros atrás. Texto vermelho nunca em barra de vidro | V4, V17 | `VB::test_text_on_glass_keeps_contrast`, `VB::test_final_sweep_scroll_contrast_target_and_focus` |
| RNF-02 | Reduzir transparência | Alfa 1, `backdrop-filter: none` e `box-shadow: none` em todas as superfícies, pela preferência do sistema e pela opção do app | V4 | `VB::test_glass_falls_back_to_opaque`, `VB::test_own_option_persists_and_turns_everything_opaque` |
| RNF-03 | Contraste alto | Tudo opaco, borda ≥ 1 px e aba ativa sublinhada, com `--force-high-contrast` | V4, V8 | `VB::test_forced_high_contrast_is_opaque_and_bordered` |
| RNF-04 | Sem suporte ao vidro | Mesmo resultado opaco depois de `deleteRule` no `@supports` | V4 | `VB::test_glass_falls_back_to_opaque` |
| RNF-05 | Movimento reduzido | Duração computada ≤ 0,01 ms em diálogo, aba, seta, toque e gravação | V6, V7, V15 | `VB::test_motion_is_short_and_off_when_reduced` |
| RNF-06 | Zoom | Em 640x400 e 195x422, `scrollWidth ≤ clientWidth` e nada coberto | V8, V17 | `VB::test_final_sweep_scroll_contrast_target_and_focus` |
| RNF-07 | Foco e alvo | Todo controle alcançado por Tab, focado, inteiro e com anel de 2 px; alvo ≥ 44 px | V7, V8, V17 | `VB::test_last_control_and_focus_stay_clear_of_bars`, `VB::test_final_sweep_scroll_contrast_target_and_focus` |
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

O André tem um Android e um iPhone para os testes. Modelo e versão do iOS ainda não foram informados: anotar no dia.

| Aparelho | Conferir |
| --- | --- |
| **Android, Chrome** | Desempenho (5.4); teclado no editor; toque e rolagem; TalkBack no player e no processamento; gravação fictícia; app instalado; cinco estados em tons de cinza |
| **iPhone, Safari** | Vidro aparece (prefixo `-webkit-`); área segura embaixo e no topo; teclado no editor; "Reduzir transparência" do app deixa tudo opaco; VoiceOver no player; gravação fictícia; app instalado |
| **Windows, Edge** | Zoom real de 200%; tema de contraste; teclado nas cinco telas e nos seis diálogos; Narrador ou NVDA; PDF; dois tons de fundo atrás do vidro |
| **Windows, Firefox** | Cinco telas, `range` do player e impressão |
| **Segundo aparelho** | Conectar com código e com QR; o texto "na janela do cras.atas" faz sentido para quem lê?; derrubar e voltar a rede |

- Registro: aparelho, versão, resultado e medida. **Sem captura, nome, endereço ou dado pessoal** no repositório.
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
| 5 | V14 troca um player que já funciona | Lista fechada de 10 testes, cada um com a garantia mantida |
| 6 | CI passa de 15 min com tantos roteiros. Com a `F2` já são 12,5 min | Um navegador por roteiro, várias medidas em cada um; V1, V2 e V4 anotam o tempo no PR; aviso ao Maestro a partir de 13 min |
| 7 | Fila longa: 15 fatias, uma por vez | Fatias pequenas; V1 e V2 já adiantadas pela exceção (seção 2.1) |
| 8 | Vidro em barra muda a posição de filhos fixos | Nada `fixed` dentro de superfície de vidro; "Mais" fica fora |
| 9 | Texto da DC-22 não bate com o que aparece no PC | Conferência no G4; se confundir, volta ao Maestro |
| 10 | Vidro pesa no Android | Limites no script, medida na V8 e no `VF`, duas saídas já definidas |
| 11 | V1 ou V2 passa agora e quebra quando a `F2` e os ajustes chegarem | Nenhum arquivo em comum; assinaturas da `MockApi` travadas; reconferência obrigatória depois do V0 |
| 12 | Alguém ler este G3 como liberação do visual inteiro | Aviso no topo, coluna "Hoje" na seção 2 e `partial_g3` no `spec-kit.yaml` |

**Alternativas não escolhidas:**

- **Esperar a `F2` para começar tudo:** é a regra da spec e continua valendo da V3 em diante. V1 e V2 não ganham nada com a espera.
- **Trazer a `F2` junto no V0a:** ela ainda não foi mergeada; traria código sem revisão final.
- **Uma fatia por item, em paralelo:** quase todos dividem `app.css`, `index.html`, `app.js` e `views.js`. Seriam 30 merges com conflito.
- **Uma fatia só para tudo:** revisão impossível e rollback de tudo ou nada.
- **Dividir `app.css` por tela para ganhar paralelo:** muda a cascata inteira antes do visual e aumenta o risco sem ganho para quem usa.
- **Ligar o vidro antes da regra:** a base ficaria sem proteção justamente no passo mais arriscado.
- **Subir o cache só na última fatia:** o celular do André mostraria tela velha em cada G4.
- **Playwright ou Selenium:** dependência nova sem necessidade; o harness atual já mede tudo.

## 7. Rollback

**Atalho, sem reverter fatia:** um PR de uma linha em `preferences.js` que deixa de pôr `data-glass="on"`, com cache novo. O app inteiro fica opaco e o resto do visual continua.

**Por fatia:** `git revert -m 1 --no-edit <merge da fatia>` e depois o próximo número de cache livre, no `sw.js` e no teste. Nunca voltar ao número antigo. A fila sai na ordem inversa: reverter uma fatia do meio exige reverter antes as que vieram depois dela.

| Fatia | Reverter antes | O que volta |
| --- | --- | --- |
| V0a | V0 e V1 a V17 | A sandbox volta a ter só documentos |
| V0 | V3 a V17 | A sandbox volta ao V0a, com V1 e V2 |
| V1 | V4 a V17 | Sai a regra e os três arquivos novos; tela igual |
| V2 | V4 a V17 | Sai o harness visual; nenhum efeito no app |
| V3 | V4 a V17 | O `<style>` volta para o HTML |
| V4 | V5 a V17 | App volta a ser todo opaco, com raios antigos |
| V5 | V6 a V17 | Botões voltam ao desenho anterior, só texto |
| V6 | V7 a V17 | Etiquetas e acordeões voltam ao desenho anterior |
| V7 | V8 a V17 | Títulos, foco e rodapé voltam ao anterior |
| V8 | V9 a V17 | Abas voltam ao topo, no fluxo |
| V9 | V10 a V17 | Diálogos, botão de exclusão e impressão voltam ao anterior |
| V10 | V11 a V17 | Barra com cinco botões e ação em uma frase |
| V11 | V12 a V17 | Barra do editor volta à altura anterior |
| V12 | V13 a V17 | Lista e busca voltam ao desenho anterior |
| V13 | V14 a V17 | Card de processamento e falha voltam ao anterior |
| V14 | V15 a V17 | Volta o controle da Onda 3 e a lista de falantes sem "Ouvir" |
| V15 | V16 e V17 | Volta a tela anterior; a trava de consentimento é a mesma nas duas versões |
| V16 | V17 | Voltam os textos anteriores; aparelhos conectados continuam conectados |
| V17 | nada | Ajustes e Privacidade voltam ao desenho anterior |

- V1 e V2 não mudaram a tela: não pedem cache novo.
- Refazer um sync depois de reverter o V0a ou o V0 exige reverter o revert; o Git não traz de novo commits que já viu.
- **Se este G3 parcial precisar parar no meio:** V0a, V1 e V2 podem ficar como estão. Nenhuma delas muda a tela.
- **Nenhum rollback apaga reunião, ata ou áudio.** Não há passo de banco. A chave `cras_reduce_transparency` que sobrar no aparelho não tem efeito.

## 8. Pontos de atenção

1. **Este G3 é parcial.** Libera V0a, V1 e V2, por exceção do Maestro. O resto pede novo G3 (seção 2.1).
2. **Tempo do CI:** folga de cerca de 2,5 min com a `F2`. Se V1 e V2 gastarem essa folga, o limite do job precisa de decisão antes da V4 (seção 2.2).
3. **Regra do Dev na fila:** leitura adotada na seção 3; o Maestro pode trocar sem mudar o plano.
4. **iPhone e Android:** existem para o teste, sem modelo informado. Se o Android não for intermediário, a medida de desempenho não representa o pior caso; anotar isso no resultado.
5. **Nada do visual novo foi medido ainda.** Contraste é cálculo da spec; limites de desempenho são proposta aprovada no G2.
6. **Origem do sync final** ainda sem definição, porque os ajustes têm sandbox própria (contrato do V0).

## 9. Para virar versão final e pedir o novo G3

**Já resolvido neste G3 parcial:** CI autorizado e ligado (PR #170) e exceção para V0a, V1 e V2.

**Falta, depois da `F2` e dos ajustes mergeados.** O Arquiteto:

1. define a origem do V0, com branch e SHA, e repete a previsão de conflitos;
2. relê `app.js`, `views.js`, `ai-settings.js`, `index.html`, `app.css` e `sw.js`, e corrige linhas e nomes citados;
3. refaz a lista fechada 4.2 com os testes que a `F2` e os ajustes trouxerem;
4. troca N0 pelo número real e refaz a tabela 2.3;
5. registra o tempo de CI medido em V1 e V2;
6. atualiza `Docs/STATE.md` e `intent/BACKLOG.md`;
7. tira o aviso de G3 parcial, atualiza `partial_g3` e `locked_at` no `spec-kit.yaml` e pede o novo G3.
