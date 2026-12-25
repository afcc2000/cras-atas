# ADR-0010: Leitura Autenticada do Áudio com `Range`, sem Handle Persistente e sem Token na URL

- **Status:** Proposto (Gate G2 — `confianca-e-ergonomia-ui`)
- **Data:** 2026-12-22
- **Contexto:** `intent/confianca-e-ergonomia-ui/spec.md` (#46) · Issue [#83](https://github.com/afcc2000/cras-atas/issues/83) · Complementa [ADR-0004](0004-conectividade-tailscale-serve-e-pareamento-local.md), [ADR-0005](0005-persistencia-local-sqlite-exclusao-lgpd-e-prontidao-play-store.md) e ADR-0007 (chega com a integração da `#51`)

## Contexto

A `#46` pede um player do áudio da reunião com tempos clicáveis. Hoje não existe rota que entregue o áudio; o caminho interno (`audio_path`) vive só no banco (`db.get_meeting_record`).

Restrições:

- `<audio src>` **não envia cabeçalho** `X-Cras-Token`; só o cookie de sessão `cras_session` (pareamento da ADR-0004/0007).
- Token ou ticket na URL vazaria em histórico, logs e cabeçalhos `Referer`.
- A exclusão definitiva (RF-10/LGPD) apaga a pasta do áudio com `worker.remove_audio_dir(attempts=20)` (~2 s). No Windows, um arquivo aberto impede a remoção; se falhar, o DELETE registra `deleted_audio_cleanup_pending` e **nada tenta de novo depois**.
- `FileResponse` do Starlette 1.10.0 já trata `Range`/206/416, mas **mantém o arquivo aberto durante todo o envio**; um player pausado com *backpressure* segura o handle por tempo indeterminado.
- Experimento em Chromium (gravação `audio/webm;codecs=opus` com `timeslice` 1000 ms, como o gravador do app): `duration = Infinity`, mas o *seek* por `Range` funcionou (pedidos `bytes=0-`, `bytes=327680-`, `bytes=622592-`). Safari/iPhone e arquivos ≥ 30 min não foram testados.

## Decisão

1. **Rota** `GET /api/v1/meetings/{id}/audio`, protegida pelo middleware de autenticação existente (cookie ou `X-Cras-Token`), sem token, ticket ou id de arquivo na URL.
2. **Resposta por blocos sem handle persistente:** cada bloco (256 KiB a 1 MiB) faz abrir → `seek` → ler → fechar. Entre blocos nenhum handle fica aberto. Se o arquivo sumir no meio (exclusão), o envio é interrompido. A resposta é uma classe **ASGI própria** que também escuta `http.disconnect` e para de ler quando o cliente fecha.
3. **Contrato:** `200` (sem `Range`) ou `206` (um intervalo), `Accept-Ranges: bytes`, `Content-Range`, `416` com `Content-Range: bytes */N`; vários intervalos, `If-Range` ou `Range` com sintaxe inválida → resposta `200` completa; sem `ETag`/`Last-Modified`; `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, `Cross-Origin-Resource-Policy: same-origin`, `Content-Disposition: inline` sem nome de arquivo; `Content-Type` do `audio_mime` gravado. `404` no envelope padrão para reunião inexistente ou sem áudio no disco.
4. **Caminho resolvido** precisa estar dentro de `audio_root_dir/<id>`; nunca exposto nem registrado em log. Sem log por intervalo (o uvicorn já roda com `--no-access-log`).
5. **Cliente:** controles próprios (tocar/pausar, controle deslizante, posição/duração) com a duração total vinda de `meeting.duration_sec`, não de `<audio controls>`; `preload="none"`; `crossorigin="use-credentials"` só quando `API_BASE` for de outra origem. Antes de excluir, sair da tela ou desconectar: `pause()`, remover `src`, `load()`.
6. **Zero remux/arquivo derivado e zero dependência nova.**

## Alternativas descartadas

- **`FileResponse` direto:** handle aberto durante o envio impede a exclusão LGPD no Windows (medido no G3: falha após ~2 s com `PermissionError`). Descartada.
- **`StreamingResponse` com gerador de blocos:** libera o arquivo, mas a exclusão no meio do envio gera traceback de `Content-Length` no servidor (medido no G3 com uvicorn 0.57.0, Windows 11). Descartada.
- **Resposta própria sem escutar a desconexão:** depois que o cliente fecha, o servidor lê o arquivo inteiro à toa (400 de 400 blocos em 100 MB; com a escuta, 1 de 400). Descartada.
- **Token ou ticket assinado na URL (`?t=`):** vaza em histórico/log/`Referer`. Descartada.
- **`fetch` + `Blob`/`MediaSource` com cabeçalho:** carrega o áudio inteiro na memória do celular (até 250 MB) ou exige MSE, que não toca `webm/opus` em todos os iPhones. Descartada.
- **Remux com `ffmpeg -c copy` para corrigir a duração:** cria cópia do áudio (mais um arquivo pessoal para apagar) e custo por reunião; a duração do backend resolve a interface. Descartada.

## Consequências

### Positivas
- Áudio só sai com sessão válida; nada sensível em URL ou log; exclusão definitiva continua funcionando.
- Compatível com pareamento e CORS opt-in da `#51` sem mudar a configuração de CORS (`Range` simples é cabeçalho seguro e mídia não precisa de cabeçalhos expostos).

### Negativas / Trade-offs
- Abrir/fechar por bloco custa um pouco mais de E/S (irrelevante para áudio local).
- `<audio>` não revela o código HTTP do erro: o cliente consulta `GET /{id}/status` para distinguir sessão expirada, rede e áudio ausente.
- Em HTTP cross-origin ou com bloqueio de cookie de terceiros no Safari, o player não abre: a mensagem orienta abrir pela URL HTTPS de mesma origem.
- Reprodução de `webm/opus` em iPhones antigos depende do sistema; a validação em aparelho real é manual, no G5, e não bloqueia o G4.
