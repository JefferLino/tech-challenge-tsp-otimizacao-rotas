# Projeto de Otimização de Rotas com Algoritmo Genético

Este projeto implementa um algoritmo genético para resolver o Problema do Caixeiro Viajante (TSP) adaptado para rotas urbanas, utilizando dados reais de mapas via OSMnx.
O objetivo é calcular o melhor trajeto para entregas, considerando prioridades de pontos de parada e custos de deslocamento.

------------------------------------------------------------
📂 Estrutura do Projeto
------------------------------------------------------------
- genetic_algorithm.py
  - Lógica principal do algoritmo genético
  - Geração de população inicial
  - Cálculo de distância usando grafos do OSMnx
  - Cálculo de fitness com penalidade de prioridade
  - Operadores genéticos: crossover e mutação
  - Funções de evolução da população

- map_functions.py
  - Funções auxiliares para trabalhar com mapas
  - Conversão de endereços em coordenadas
  - Obtenção de lista de pontos-alvo
  - Criação de grafo da região

- models.py
  - Classes de dados:
    - TargetPoint: ponto de entrega (endereço, coordenadas, prioridade, nó mais próximo)
    - AddressInput: entrada de endereço com prioridade e flag de início

- run.py
  - Script principal de execução
  - Recebe localidade e lista de endereços
  - Constrói grafo da região
  - Executa o algoritmo genético até encontrar a melhor rota
  - Integra com modelo de linguagem para interface de chat

- test.py
  - Arquivo de testes unitários e de integração
  - Testa crossover, mutação e ordenação de população
  - Testa funções de mapa e geração de população
  - Executa o algoritmo completo em um conjunto de endereços de exemplo

------------------------------------------------------------
⚙️ Dependências
------------------------------------------------------------
- Python 3.10+
- Bibliotecas:
  - osmnx
  - geopandas
  - shapely
  - networkx
  - ollama
  - numpy
  - scipy

Instalação:
pip install osmnx geopandas shapely networkx ollama numpy scipy

------------------------------------------------------------
🚀 Como Executar
------------------------------------------------------------
1. Configure o ambiente e instale as dependências.
2. Execute o script principal:
   python run.py
3. O sistema irá:
   - Baixar o grafo da região especificada
   - Converter os endereços em pontos no grafo
   - Rodar o algoritmo genético até encontrar a melhor rota
   - Retornar a ordem dos endereços a serem visitados

------------------------------------------------------------
📊 Exemplo de Uso
------------------------------------------------------------
place = "Tatuapé, São Paulo, Brazil"
start_address = "Rua Tuiuti;1123;5"
address_list = [
    "R. Serra de Bragança;1450;0",
    "R. Itapura;820;1",
    "R. Coelho Lisboa;455;3",
    "R. Apucarana;978;2",
    "R. Cantagalo;602;5",
    "R. Monte Serrat;134;0",
    "R. Antônio de Barros;1789;3",
    "R. Azevedo Soares;990;0"
]

best_route = get_route_from(place, start_address, address_list)
print(best_route)

Saída esperada:
['R. Tuiuti, 1123', 'R. Cantagalo, 602', 'R. Itapura, 820', ...]

------------------------------------------------------------
🧩 Funcionalidades Extras
------------------------------------------------------------
- Restrição de distância máxima da rota:
  - Define um limite de distância total permitido para a rota
  - Se a rota ultrapassa o limite, o fitness recebe penalidade proporcional ao excesso
- Restrição de prazo para prioridade alta:
  - Pontos com prioridade alta devem aparecer cedo na ordem de visitas
  - Se um ponto prioritário for visitado após a posição limite, o fitness recebe penalidade por atraso
- Restrição de pedágio por localidade de destino:
  - Permite definir custos extras por cidade/bairro/rua no destino da entrega
  - Quando o destino combina com uma chave de pedágio, o custo é somado ao fitness
- Cache de distâncias para otimizar performance
- Integração com LLM (Ollama) para interface conversacional
- Testes automatizados em test.py

------------------------------------------------------------
📏 Parâmetros das novas restrições
------------------------------------------------------------
Na função `calculate_fitness` em `genetic_algorithm.py`:

- `max_route_distance`: distância máxima permitida para a rota (em metros).
- `max_distance_penalty_factor`: fator de penalidade aplicado ao excedente de distância.
- `high_priority_min`: prioridade mínima para considerar um ponto como prioritário.
- `high_priority_max_position`: posição máxima desejada para visita dos pontos prioritários.
- `priority_deadline_penalty`: penalidade por atraso de posição para pontos prioritários.
- `toll_by_location`: dicionário com custo de pedágio por chave textual de localidade.
- `toll_penalty_factor`: fator multiplicador para calibrar o impacto dos pedágios no fitness.

Exemplo de leitura:
- Se `max_route_distance=9000` e a rota totaliza `9800`, o excesso `800` recebe penalização.
- Se `high_priority_max_position=3` e um ponto de prioridade alta é visitado em 5º, há penalidade de atraso.
- Se `toll_by_location={"coelho lisboa": 12.0}`, toda visita a destino que contenha `coelho lisboa` recebe custo extra de pedágio.

Exemplo de configuração no `run.py`:
```
TOLL_BY_LOCATION = {
    "coelho lisboa": 12.0,
    "monte serrat": 8.0,
    "azevedo soares": 10.0,
}
TOLL_PENALTY_FACTOR = 1.0
```

------------------------------------------------------------
📌 Próximos Passos
------------------------------------------------------------
- Adicionar suporte a pedágios (custos extras por cidade ou estrada)
- Melhorar operadores de mutação (inversão de segmentos)
- Persistência dos melhores resultados em arquivo
- Visualização gráfica das rotas