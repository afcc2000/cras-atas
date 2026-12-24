# Estudo de diarização

Ferramentas e resultados locais do estudo ficam separados dos dados do app. A CLI é
executada na raiz do repositório:

```powershell
uv run --locked python -m scripts.diarization_eval --help
```

Antes de preparar arquivos, defina `DIAR_EVAL_CACHE` como um caminho absoluto para uma
pasta dedicada ao estudo, fora do repositório e do cache de modelos do app. A primeira
execução cria a pasta e o marcador `.diar-eval-cache`. Não reutilize uma pasta com outros
arquivos.

```powershell
$env:DIAR_EVAL_CACHE = "D:\diar-eval"
uv run --locked python -m scripts.diarization_eval prepare
```

`prepare` baixa e confere os arquivos listados em `assets.json`; é o único comando do
estudo que precisa de rede. Os demais comandos de execução usam os arquivos preparados e
o cache isolado.

`clean` só mostra os itens e tamanhos que seriam removidos. Para apagar de verdade, use
`clean --apply` depois do relatório final aprovado. A limpeza exige o marcador próprio,
recusa pastas protegidas e não segue links nem junções. O cache de modelos do app fica
intacto.

Os comandos de cada fatia são registrados desde a S1, mas os módulos de execução aparecem
nas fatias correspondentes. Um comando ainda não disponível informa qual fatia precisa
ser integrada.
