# 🚚 Projeto de Otimização de Rotas com Algoritmo Genético

Este projeto implementa um **Algoritmo Genético (AG)** para resolver uma variação do Problema do Caixeiro Viajante (TSP), aplicado a **roteirização de entregas urbanas com restrições reais**.

---

# 📂 Estrutura do Projeto

## genetic_algorithm.py
Responsável pela lógica principal do algoritmo genético:
- Geração da população inicial
- Cálculo de fitness com múltiplas restrições
- Crossover (Order Crossover - OX)
- Mutação
- Evolução da população

## map_functions.py
Integração com mapas:
- Geocodificação de endereços
- Download de grafos via OSMnx
- Busca de postos de combustível
- Geração de imagem da rota

## models.py
Modelos de dados:
- TargetPoint
- AddressInput
- FuelStation

## run.py
Script principal:
- Orquestra todo o fluxo
- Executa o algoritmo genético
- Integra com LLM (Ollama)

## test.py
Arquivo de testes:
- Testa operadores genéticos
- Testa geração de população
- Testa execução completa

## visualization.py
Visualização:
- Dashboard com Pygame
- Evolução do fitness por geração

---

# ⚙️ Dependências

Instale com:

pip install osmnx geopandas shapely networkx matplotlib ollama pygame

---

# 🚀 Como Executar

python run.py

---

# 📊 Funcionalidades

- Otimização de rotas com dados reais
- Priorização de entregas
- Controle de combustível
- Pedágios por localização
- Limite máximo de rota
- Integração com IA
- Visualização gráfica

---

# 📌 Resumo

O projeto entrega uma solução de roteirização inteligente utilizando algoritmos genéticos, combinando IA, grafos e geolocalização para resolver problemas reais de logística urbana.