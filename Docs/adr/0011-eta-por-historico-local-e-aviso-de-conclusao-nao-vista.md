# ADR-0011: ETA por Histórico Local e Aviso de Conclusão com Marca "Não Vista" no Backend

- **Status:** Proposto (Gate G2 — `confianca-e-ergonomia-ui`)
- **Data:** 2026-12-22
- **Contexto:** `intent/confianca-e-ergonomia-ui/spec.md` (#31) · Issue [#83](https://github.com/afcc2000/cras-atas/issues/83) · Complementa [ADR-0005](0005-persistencia-local-sqlite-exclusao-lgpd-e-prontidao-play-store.md) e [ADR-0006](0006-asr-alternativo-cohere-transcribe.md)

## Contexto

A `#31` pede tempo restante durante o processamento e aviso quando a ata fica pronta (ou falha), com destaque no Histórico até a reunião ser aberta.

- `progress_pct` vem de `STAGE_PROGRESS` (`schemas.py:117-125`): marca etapas, não tempo.
- O PC muda de reunião para reunião (CPU, carga, motor `faster_whisper` ou `cohere_transcribe`, modelo). Uma constante fixa seria um número inventado.
- `processing_jobs` já guarda `asr_model` e `duration_ms`; `meetings.duration_sec` é gravado logo após a decodificação.
- As especificações da Onda 2 e da `#51` fixam que `localStorage` **não guarda informação de reunião**.
- Não existe push de servidor; o app é local (ADR-0004).

## Decisão

1. **ETA calculado no servidor a partir do histórico local:** mediana de `duration_ms/1000 ÷ duration_sec` dos últimos ≤10 jobs concluídos com o mesmo `asr_model` e áudio ≥ 60 s; mínimo de 2 amostras. `restante = razão × duration_sec − decorrido` (decorrido sem o tempo de `preparing_model`). Daqui para frente, `finish_job` grava `duration_ms` sem o download do modelo; o log mantém o total.
2. **Campo aditivo opcional** em `GET /api/v1/meetings/{id}/status`: `eta: {state, remaining_sec} | null`, com `state` ∈ `queued`, `preparing_model`, `measuring`, `learning`, `estimated`, `overrun`. Com histórico, mas antes de a duração do áudio ser conhecida, o estado é `measuring` ("Calculando a estimativa…"). Sem histórico suficiente, o estado é `learning` e a tela diz "Ainda sem estimativa neste PC", nunca um número.
3. **Marca "não vista" no backend:** coluna aditiva `meetings.result_unseen INTEGER NOT NULL DEFAULT 0` (mesmo padrão idempotente de `init_db` da ADR-0006), ligada pelo worker ao concluir ou falhar, desligada por `POST /api/v1/meetings/{id}/seen` (idempotente, `204`) quando a reunião é aberta e zerada ao reprocessar. Exposta em `MeetingSummaryOut`, fora do export JSON e do contexto do LLM. Reuniões antigas ficam `0` (sem destaque retroativo).
4. **Aviso:** com a página aberta, observador leve da lista (~10 s, só enquanto houver reunião ativa) + `registration.showNotification()` via Service Worker quando o usuário tiver pedido "Avisar quando terminar" e concedido permissão; destaque com texto no Histórico em todos os casos. Sem push, sem dependência nova.

## Alternativas descartadas

- **Constante/benchmark por motor:** número inventado em PCs diferentes; descartada.
- **Medição no startup (benchmark sintético):** atrasa a abertura e mede outro áudio; descartada.
- **"Não vista" em `localStorage`/`IndexedDB`:** guardaria ids de reunião no aparelho, contra a política das specs anteriores, e não sincroniza entre PC e celular; descartada.
- **Web Push (VAPID) para avisar com o app fechado:** exige serviço de push de terceiros e chave, fora do escopo do intent e da proposta 100% local; descartada.
- **Progresso dentro da etapa pelos segmentos do ASR:** útil, mas mexe no pipeline; registrada como melhoria futura.

## Consequências

### Positivas
- Estimativa honesta, que melhora com o uso no próprio PC e responde a motor/modelo e duração (CA-31.2).
- Destaque consistente entre PC e celular, apagado junto com a reunião na exclusão definitiva.

### Negativas / Trade-offs
- Uma migração SQLite aditiva (1 coluna), com teste de banco legado.
- Primeiras reuniões em um PC novo ficam sem estimativa.
- Notificação só com a página aberta (ou PWA instalada ativa); no iPhone só como app de Tela de Início (iOS 16.4+), nunca com o app fechado.
