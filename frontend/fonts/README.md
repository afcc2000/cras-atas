# Fontes da marca

As três famílias são servidas pela própria origem do app, em `/fonts/`. O app nunca pede fonte a um servidor externo. As URLs abaixo registram de onde cada arquivo veio; elas só foram usadas uma vez, no desenvolvimento.

As três usam a **SIL Open Font License 1.1** (OFL). Cada família tem o texto da licença ao lado, copiado sem alteração do repositório oficial `google/fonts`.

## Arquivos

Baixados e conferidos em 2026-12-23. `Bytes` é o tamanho exato do arquivo; `SHA-256` é o hash dos bytes guardados aqui.

| Arquivo | Origem | Data | Bytes | SHA-256 |
| --- | --- | --- | --- | --- |
| `CinzelDecorative-Regular.ttf` | https://github.com/google/fonts/blob/5d2cc6c36247e1cc7077899a7f12eb92471a7d00/ofl/cinzeldecorative/CinzelDecorative-Regular.ttf | 2026-12-23 | 60408 | `5b862be329103ad287a10f0a53e27a40e8cc519999253f1a0223e2dc330b10b8` |
| `CormorantGaramond-MediumItalic-latin.woff2` | https://fonts.gstatic.com/s/cormorantgaramond/v21/co3smX5slCNuHLi8bLeY9MK7whWMhyjYrGFEsdtdc62E6zd5wDD-iNM8.woff2 | 2026-12-23 | 23924 | `4fb55a7a6d564d428061fe12c82c896264bcc8b7f0b52840bf88e0db5b91256f` |
| `RobotoFlex-wght300-700-latin.woff2` | https://fonts.gstatic.com/s/robotoflex/v31/NaN4epOXO_NexZs0b5QrzlOHb8wCikXpYqmZsWI-__OGbt8jZktqc2V3Zs0KvDLdBP8SBZtOs2IifRuUZQMsPJtUsR4DEK6cULNeUx9XgTnH37Ha_FIAp4Fm0PP1hw45DntW2x0wZGzhPmr1YNMYKYn9_1IQXGwJAiUJVUMdN5YUW4O8HtSoXjC1z3QSabshNFVe3e0O5j3ZjrZCu23Qd4G0EBysQNK-QKavMl12JoUc.woff2 | 2026-12-23 | 34672 | `6a41c00a2568e5a00c073e133db4383645a6bc6aee19aa40a6df827a5b2f90e0` |
| `OFL-CinzelDecorative.txt` | https://github.com/google/fonts/blob/5d2cc6c36247e1cc7077899a7f12eb92471a7d00/ofl/cinzeldecorative/OFL.txt | 2026-12-23 | 4393 | `1e5d6660366ddcfca4f2fc10e2acfba9fa4d97d40aec80d7dbfd41d730a420ae` |
| `OFL-CormorantGaramond.txt` | https://github.com/google/fonts/blob/28bc5f04830e4c1355ed94d407e545c36f412a9e/ofl/cormorantgaramond/OFL.txt | 2026-12-23 | 4387 | `60700d351cac4650c51f3f9db318d2a420f8b45052dba2715eb5fec41f0f6956` |
| `OFL-RobotoFlex.txt` | https://github.com/google/fonts/blob/ea38d571f5afd617cab890d5e86377c75ced3e99/ofl/robotoflex/OFL.txt | 2026-12-23 | 4488 | `9cbaed04b20c853f99840efe5dc96956f6f6120ed83a0ade35f9281a2b63e5d0` |

Total das três fontes: 119004 bytes (limite: 125000).

## Como cada fonte foi obtida

- **Cinzel Decorative:** arquivo oficial completo, byte a byte, sem recorte nem conversão. "Cinzel" é nome reservado (Reserved Font Name) na licença, e uma versão modificada não pode usá-lo. Para conferir: `git hash-object CinzelDecorative-Regular.ttf` devolve `2308d3465b2363164b4a7ee58b1a107fa7a90ff2`, igual ao blob do repositório oficial. Peso 400.
- **Cormorant Garamond:** subconjunto `latin` entregue pelo Google Fonts para `https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@1,500&display=swap`. Itálico, peso 500.
- **Roboto Flex:** subconjunto `latin` entregue pelo Google Fonts para `https://fonts.googleapis.com/css2?family=Roboto+Flex:wght@300..700&display=swap`. Variável: o arquivo declara o eixo `wght` de 100 a 1000; o limite de 300 a 700 vem do pedido ao Google Fonts (URL acima) e do `@font-face` em `frontend/css/tokens.css`.

O Google Fonts só entrega WOFF2 quando o pedido traz o identificador de um navegador atual. O arquivo de cada fonte é a URL do bloco `/* latin */` da folha de estilo devolvida; o `unicode-range` desse bloco está em `frontend/css/tokens.css`.

## Licenças

| Família | Licença | Copyright | Nome reservado |
| --- | --- | --- | --- |
| Cinzel Decorative | [`OFL-CinzelDecorative.txt`](OFL-CinzelDecorative.txt) | 2012 Natanael Gama | Sim: "Cinzel" |
| Cormorant Garamond | [`OFL-CormorantGaramond.txt`](OFL-CormorantGaramond.txt) | 2015 the Cormorant Project Authors | Não |
| Roboto Flex | [`OFL-RobotoFlex.txt`](OFL-RobotoFlex.txt) | 2017 The Roboto Flex Project Authors | Não |

- Projetos de origem: [NDISCOVER/Cinzel](https://github.com/NDISCOVER/Cinzel), [CatharsisFonts/Cormorant](https://github.com/CatharsisFonts/Cormorant) e [googlefonts/roboto-flex](https://github.com/googlefonts/roboto-flex).
- Histórico da Cinzel Decorative (`FONTLOG.txt`, recomendado pelo projeto, não exigido pela licença): [google/fonts `ofl/cinzeldecorative/FONTLOG.txt`](https://github.com/google/fonts/blob/5d2cc6c36247e1cc7077899a7f12eb92471a7d00/ofl/cinzeldecorative/FONTLOG.txt).
- Os textos de licença são guardados sem alteração. Por isso `.gitattributes` desliga, só para `OFL-*.txt`, a conversão de fim de linha e a checagem de espaço no fim da linha: os originais têm espaço no fim de uma linha, e o da Roboto Flex usa CRLF.
- O aviso de copyright da Cinzel traz o contato publicado pelo autor. Em arquivo de texto, esse contato aparece só em `OFL-CinzelDecorative.txt`. O arquivo oficial `CinzelDecorative-Regular.ttf` também o traz, nos metadados da própria fonte, e fica como está: é o arquivo oficial inteiro, e uma versão modificada não poderia manter o nome reservado.
- A auditoria `scripts/verify-hygiene.ps1` lê só arquivos de texto: ela não abre `.ttf` nem `.woff2`. Nos textos, aceita esse único endereço, conferido por hash, só em `OFL-CinzelDecorative.txt`. Qualquer outro endereço, ou esse mesmo em outro arquivo de texto, continua reprovado.
