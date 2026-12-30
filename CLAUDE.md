# Instruções do repositório

## Decisões com estado compartilhado

- Quando uma operação depender de estado que outra requisição ou worker pode mudar, revalide a leitura sob a mesma trava ou transação que protege a decisão. Se a leitura veio de uma chamada externa e foi superada, descarte-a antes de gravar, produzir efeitos colaterais ou escolher a resposta. Use o estado atual para decidir ou repita a leitura quando ele não for suficiente.
- Cubra a ordem em que A lê o estado, B o atualiza e A retoma. Verifique o estado persistido, a resposta da API e os efeitos colaterais aplicáveis.
