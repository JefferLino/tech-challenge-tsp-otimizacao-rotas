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

Instalação:
pip install osmnx geopandas shapely networkx ollama numpy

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
- Penalidade de prioridade: pontos com maior prioridade influenciam o cálculo de fitness
- Cache de distâncias para otimizar performance
- Integração com LLM (Ollama) para interface conversacional
- Testes automatizados em test.py

------------------------------------------------------------
📌 Próximos Passos
------------------------------------------------------------
- Adicionar suporte a pedágios (custos extras por cidade ou estrada)
- Melhorar operadores de mutação (inversão de segmentos)
- Persistência dos melhores resultados em arquivo
- Visualização gráfica das rotas