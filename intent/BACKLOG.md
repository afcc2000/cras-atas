# Backlog Priorizado (WSJF) — Cras Atas

Fórmula: `WSJF = (valor + urgência + redução de risco) / esforço`.
Sem estimativa formal do Arquiteto (G2), utiliza-se esforço `3 (est.)`.

| slug | título | valor 1–5 | urgência 1–5 | redução de risco 1–5 | esforço 1–5 | WSJF | status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ata-confiavel | Onda 1 — Confiabilidade da ata extrativa e eliminação de bugs silenciosos (#28, #33, #30, #32) | 5 | 5 | 4 | 2 | 7.00 | release (G5) |
| hierarquia-ata-ui | Onda 2 — Hierarquia da ata no topo, padrões seguros e UI sem jargão ASR (#38, #45, #47, #42, #44, #29 parcial) | 5 | 4 | 4 | 2 | 6.50 | release (G5) |
| cohere-transcribe-asr | Motor ASR alternativo Cohere Transcribe 2 Nano (450M, Apache 2.0) selecionável em PT-BR | 4 | 3 | 3 | 3 | 3.33 | release (G5) |
| mvp-cras-atas | Cras Atas — MVP de reuniões presenciais em PT-BR com diarização open-source e geração de atas | 5 | 4 | 4 | 4 | 3.25 | release (G5) |

> **Justificativa de ordenação (Onda 2):** Com a estimativa formal do Arquiteto no G2 (`esforço = 2`, `risk:low`, alterações 100% restritas à PWA sem mudança de backend/API/SQLite), `hierarquia-ata-ui` passa a `WSJF = 6.50`, posicionando-se imediatamente após a Onda 1 (`ata-confiavel`, `WSJF = 7.00`, já com `G4` concluído em `9489eb51`) e acima das entregas anteriores já em fila de promoção G5 (`cohere-transcribe-asr` e `mvp-cras-atas`).

## Detalhamento WSJF por item — Onda 2 (`hierarquia-ata-ui` · Issue #69)

> **Corte explícito de escopo (#29):** Na Onda 2 entra **apenas** ocultar o jargão técnico do motor ASR no fluxo principal (opções avançadas recolhidas por padrão + rótulos em linguagem de benefício). A *"demo interativa em 1 clique na primeira tela"* está **fora de escopo desta onda**. Itens `#27`, `#35`, `#36`, `#37`, `#48` e `#51` também permanecem fora do escopo desta rodada.
>
> **Estado da onda:** `G4` 100% concluído em `sandbox/hierarquia-ata-ui` (`17b253fe`); pacote de release `v0.2.2-hierarquia-ata-ui` em `release/hierarquia-ata-ui` → `sandbox/hierarquia-ata-ui`, aguardando aprovação humana de `@afcc2000` (**G5**). Promoção à `main`: ver **Caminhos de promoção** em `Docs/STATE.md` e `CHANGELOG.md`; recomendação **Caminho A** (merge do PR #82 na sandbox e 1 novo PR `sandbox/hierarquia-ata-ui` → `main`); alternativa **Caminho B** (um PR para `main` por sandbox, na ordem MVP → Cohere → Onda 1 → Onda 2).

| item | título | valor 1–5 | urgência 1–5 | redução de risco 1–5 | esforço 1–5 | WSJF | status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| #42 | Reprocessar com padrão seguro (não pré-selecionar motor que baixa `~340 MB`) | 4 | 4 | 5 | 1 | 13.00 | concluído (G4 · H2) |
| #45 | `"Compartilhar"` como ação primária no mobile e download em PT-BR claro sem jargão `.md` | 5 | 4 | 3 | 1 | 12.00 | concluído (G4 · H1/H3) |
| #44 | Ações destrutivas com peso visual menor no Histórico e durante o processamento | 3 | 4 | 5 | 1 | 12.00 | concluído (G4 · H1/H2/H3) |
| #29 (corte) | Primeira tela: ocultar jargão técnico do motor ASR em opções avançadas (*sem demo em 1 clique*) | 4 | 4 | 4 | 1 | 12.00 | concluído (G4 · H1/H2/H3) |
| #47 | Editar ata: barra de Salvar e Cancelar acessível sem rolar o formulário inteiro | 4 | 3 | 3 | 1 | 10.00 | concluído (G4 · H1/H3) |
| #38 | Ata primeiro na tela da reunião (entregável no topo, ações fixas sem rolagem e sem metadados duplicados) | 5 | 5 | 4 | 2 | 7.00 | concluído (G4 · H1/H3) |
