# ADR-0017: Preparo com download retomável e manifesto

- **Status:** Proposto, adiado em 24/12/2026 com a onda `primeiro-uso` ([decisão](https://github.com/afcc2000/cras-atas/issues/154#issuecomment-8031764367)); rever na retomada
- **Data:** 2026-12-24
- **Contexto:** `intent/primeiro-uso/spec.md` · Issue [#154](https://github.com/afcc2000/cras-atas/issues/154) · Complementa a ADR-0002 e a ADR-0006

## Contexto

O primeiro uso baixa 572 MB de três origens. Os scripts e o downloader atual recomeçam do zero a cada falha. O modelo de transcrição é baixado pela própria biblioteca na primeira reunião, sem aviso, revisão fixa ou hash do projeto.

As origens dos modelos aceitam pedidos parciais. Um corte real, com continuação e hash final correto, foi testado em 24/12/2026.

## Decisão

1. Um **manifesto versionado** fixa URL, revisão, tamanho, SHA-256 e licença de cada arquivo.
2. O backend tem **um downloader próprio** para o app instalado, com `.part` de nome estável e `Range`. Resposta sem suporte recomeça só aquele arquivo.
3. **O hash do arquivo inteiro decide.** Antes dele, nada sai de `.part`; depois, `os.replace`. Não dependemos de `ETag`.
4. Um **recibo** com tamanho e data evita refazer o hash a cada abertura. Qualquer diferença refaz.
5. O cache atual é compartilhado e aproveitado, inclusive o formato da biblioteca do Whisper. O app só acrescenta arquivos.
6. No app instalado, a transcrição abre o modelo **por caminho conferido, sem rede**. Não há download escondido.
7. O estado aparece em rotas próprias, só do PC, com códigos de erro fechados. `/api/v1/health` não muda.

## Alternativas descartadas

1. **Biblioteca do Hugging Face:** retoma, mas não confere nosso hash, não alimenta a tela e não cobre GitHub e PyPI.
2. **Download pelo instalador:** a retomada não é documentada no Inno Setup, e um arquivo perdido depois exigiria reinstalar.
3. **BITS:** retoma bem, mas soma uma API do Windows, política de empresa e estado fora do app.
4. **Modelos dentro do instalador:** passa de 600 MB e repete tudo a cada versão.
5. **Mudar os scripts atuais junto:** amplia o risco para quem desenvolve. Eles ficam como estão.

## Consequências

- **Positivas:** queda de rede custa pouco, o progresso é real e cada byte usado foi conferido.
- **Negativas:** trocar de modelo exige editar o manifesto. Os scripts de desenvolvimento e o app mantêm dois caminhos de download, com os mesmos hashes.
- Se uma origem remover o arquivo, o preparo falha com mensagem. Não há espelho nesta onda.
