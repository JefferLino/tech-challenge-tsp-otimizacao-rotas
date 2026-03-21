import random
import copy 
import re
import unicodedata
from typing import List, Tuple
import networkx as nx
from models import TargetPoint

# Cache global de distancias para evitar recalculo de caminho entre os mesmos nos.
dist_cache = {}

def generate_random_population(cities_indexes: List[TargetPoint], population_size: int) -> List[List[TargetPoint]]:
    """Gera a populacao inicial como permutacoes aleatorias dos pontos de entrega."""
    return [
        random.sample(cities_indexes, len(cities_indexes))
        for _ in range(population_size)
    ]

def calculate_distance(Gp, source: TargetPoint, destination: TargetPoint) -> float:
    """Calcula a menor distancia no grafo entre dois pontos, usando cache."""
    key = (source.nearest_node, destination.nearest_node)
    if key in dist_cache:
        return dist_cache[key]
    try:
        d = nx.shortest_path_length(Gp, source.nearest_node, destination.nearest_node, weight="length")
    except nx.NetworkXNoPath:
        raise Exception("Um desses locais importados nao existem na regiao baixada, abortando. " + source.address + " ou " + destination.address)

    dist_cache[key] = d
    return d

def _normalize_location_key(value: str) -> str:
    """Normaliza texto para matching robusto de localidades/enderecos."""
    normalized = unicodedata.normalize("NFKD", value)
    normalized = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    normalized = normalized.lower()
    normalized = re.sub(r"[^a-z0-9 ]", " ", normalized)
    normalized = re.sub(r"\s+", " ", normalized).strip()
    return normalized

def _resolve_toll_cost(destination_address: str, normalized_tolls: dict) -> float:
    """Retorna o custo de pedagio para o destino atual, se houver correspondencia."""
    normalized_destination = _normalize_location_key(destination_address)
    toll_cost = 0.0
    for location_key, cost in normalized_tolls.items():
        if location_key in normalized_destination:
            toll_cost += cost
    return toll_cost

def calculate_fitness(
    Gp,
    path: List[TargetPoint],
    priority_penalty=8000,
    max_route_distance=None,
    max_distance_penalty_factor=20,
    high_priority_min=3,
    high_priority_max_position=3,
    priority_deadline_penalty=1200,
    toll_by_location=None,
    toll_penalty_factor=1.0,
    fuel_stations=None,
    fuel_tank_range=None,
    fuel_reserve=0,
    fuel_station_proximity_max=None,
    fuel_infeasible_penalty=3000,
    fuel_refuel_penalty=250,
) -> float:
    """Calcula o custo total da rota com distancia, prioridade e restricoes de negocio."""
    total_cost = 0
    # Distancia percorrida pura (sem penalidades), usada para regra de distancia maxima.
    travel_distance = 0
    n = len(path)
    # Contador de entregas realizadas (ignora o ponto inicial/final).
    delivered_count = 0

    # Soma de prioridades ainda nao atendidas; gera penalidade enquanto houver itens relevantes pendentes.
    total_priority = sum(item.priority for item in path)
    # Mapa de pedagios normalizado para matching textual por destino.
    normalized_tolls = {
        _normalize_location_key(location): float(cost)
        for location, cost in (toll_by_location or {}).items()
    }
    remaining_fuel = fuel_tank_range if fuel_tank_range is not None else None

    for i in range(n):
        # A rota e tratada como ciclo: o ultimo ponto conecta com o primeiro.
        source = path[i]
        destination = path[(i + 1) % n]
        segment_distance = calculate_distance(Gp, source, destination)
        travel_distance += segment_distance
        total_cost += segment_distance
        total_cost += _resolve_toll_cost(destination.address, normalized_tolls) * toll_penalty_factor

        # Restricao de combustivel: penaliza individuos inviaveis ao longo da evolucao.
        if remaining_fuel is not None:
            if segment_distance + fuel_reserve <= remaining_fuel:
                remaining_fuel -= segment_distance
            else:
                feasible_refuel_candidates = []
                for station in (fuel_stations or []):
                    try:
                        distance_to_station = calculate_distance(Gp, source, station)
                        distance_station_to_destination = calculate_distance(Gp, station, destination)
                    except Exception:
                        continue

                    if distance_to_station + fuel_reserve > remaining_fuel:
                        continue
                    if distance_station_to_destination + fuel_reserve > fuel_tank_range:
                        continue

                    if (
                        fuel_station_proximity_max is not None
                        and distance_to_station > fuel_station_proximity_max
                    ):
                        continue

                    feasible_refuel_candidates.append(
                        (distance_to_station, distance_station_to_destination)
                    )

                # Fallback: se nao houver posto "proximo", aceita qualquer posto alcancavel.
                if not feasible_refuel_candidates:
                    for station in (fuel_stations or []):
                        try:
                            distance_to_station = calculate_distance(Gp, source, station)
                            distance_station_to_destination = calculate_distance(Gp, station, destination)
                        except Exception:
                            continue

                        if distance_to_station + fuel_reserve > remaining_fuel:
                            continue
                        if distance_station_to_destination + fuel_reserve > fuel_tank_range:
                            continue

                        feasible_refuel_candidates.append(
                            (distance_to_station, distance_station_to_destination)
                        )

                if feasible_refuel_candidates:
                    _, best_station_to_destination = min(
                        feasible_refuel_candidates, key=lambda item: item[1]
                    )
                    total_cost += fuel_refuel_penalty
                    remaining_fuel = fuel_tank_range - best_station_to_destination
                else:
                    # Penaliza fortemente o individuo, mas sem interromper a geracao.
                    total_cost += fuel_infeasible_penalty
                    remaining_fuel = max(0, fuel_tank_range - segment_distance)

        if not destination.start:
            delivered_count += 1
            # Penaliza atendimento tardio de pontos prioritarios.
            if (
                destination.priority >= high_priority_min
                and high_priority_max_position is not None
                and delivered_count > high_priority_max_position
            ):
                delay_positions = delivered_count - high_priority_max_position
                total_cost += delay_positions * priority_deadline_penalty

        total_priority -= destination.priority
        
        if (total_priority <0):
            raise Exception("invalid priority calculation")
        
        # Mantem a penalidade original: quanto mais prioridade acumulada restante, maior o custo.
        total_cost += total_priority * priority_penalty

    # Penalidade adicional quando excede o limite de distancia da rota.
    if max_route_distance is not None and travel_distance > max_route_distance:
        exceeded_distance = travel_distance - max_route_distance
        total_cost += exceeded_distance * max_distance_penalty_factor

    if (total_priority > 0):
        raise Exception("invalid priority calculation")

    return total_cost

def order_crossover(parent1: List[TargetPoint], parent2: List[TargetPoint]) -> List[TargetPoint]:
    """Operador OX (Order Crossover): preserva ordem relativa sem duplicar cidades."""
    length = len(parent1)

    # Choose two random indices for the crossover
    start_index = random.randint(0, length - 1)
    end_index = random.randint(start_index + 1, length)

    # Initialize the child with a copy of the substring from parent1
    child = parent1[start_index:end_index]

    # Fill in the remaining positions with genes from parent2
    remaining_positions = [i for i in range(length) if i < start_index or i >= end_index]
    remaining_genes = [gene for gene in parent2 if gene not in child]

    for position, gene in zip(remaining_positions, remaining_genes):
        child.insert(position, gene)

    return child


### demonstration: crossover test code
# Example usage:
# parent1 = [(1, 1), (2, 2), (3, 3), (4,4), (5,5), (6, 6)]
# parent2 = [(6, 6), (5, 5), (4, 4), (3, 3),  (2, 2), (1, 1)]

# # parent1 = [1, 2, 3, 4, 5, 6]
# # parent2 = [6, 5, 4, 3, 2, 1]


# child = order_crossover(parent1, parent2)
# print("Parent 1:", [0, 1, 2, 3, 4, 5, 6, 7, 8])
# print("Parent 1:", parent1)
# print("Parent 2:", parent2)
# print("Child   :", child)


# # Example usage:
# population = generate_random_population(5, 10)

# print(calculate_fitness(population[0]))


# population = [(random.randint(0, 100), random.randint(0, 100))
#           for _ in range(3)]

def mutate(solution:  List[TargetPoint], mutation_probability: float) ->  List[TargetPoint]:
    """Mutacao simples por troca de vizinhos adjacentes."""
    mutated_solution = copy.deepcopy(solution)


    # Check if mutation should occur    
    if random.random() < mutation_probability:
        
        # Ensure there are at least two cities to perform a swap
        if len(solution) < 2:
            return solution
    
        # Select a random index (excluding the last index) for swapping
        index = random.randint(0, len(mutated_solution) - 2)
        
        # Swap the cities at the selected index and the next index
        mutated_solution[index], mutated_solution[index + 1] = solution[index + 1], solution[index]   
        
    return mutated_solution

def sort_population(population: List[List[TargetPoint]], fitness: List[float]) -> Tuple[List[List[TargetPoint]], List[float]]:
    """Ordena a populacao pelo fitness (menor custo primeiro)."""
    # Combine lists into pairs
    combined_lists = list(zip(population, fitness))

    # Sort based on the values of the fitness list
    sorted_combined_lists = sorted(combined_lists, key=lambda x: x[1])

    # Separate the sorted pairs back into individual lists
    sorted_population, sorted_fitness = zip(*sorted_combined_lists)

    return sorted_population, sorted_fitness

def execute_generation(
    Gp,
    start_point: TargetPoint,
    population: List[List[TargetPoint]],
    max_route_distance=None,
    max_distance_penalty_factor=20,
    high_priority_min=3,
    high_priority_max_position=3,
    priority_deadline_penalty=1200,
    toll_by_location=None,
    toll_penalty_factor=1.0,
    fuel_stations=None,
    fuel_tank_range=None,
    fuel_reserve=0,
    fuel_station_proximity_max=None,
    fuel_infeasible_penalty=300000,
    fuel_refuel_penalty=250,
):
    """Avalia todos os individuos da geracao e retorna o melhor."""
    population_fitness = [
        calculate_fitness(
            Gp,
            [start_point] + individual + [start_point],
            max_route_distance=max_route_distance,
            max_distance_penalty_factor=max_distance_penalty_factor,
            high_priority_min=high_priority_min,
            high_priority_max_position=high_priority_max_position,
            priority_deadline_penalty=priority_deadline_penalty,
            toll_by_location=toll_by_location,
            toll_penalty_factor=toll_penalty_factor,
            fuel_stations=fuel_stations,
            fuel_tank_range=fuel_tank_range,
            fuel_reserve=fuel_reserve,
            fuel_station_proximity_max=fuel_station_proximity_max,
            fuel_infeasible_penalty=fuel_infeasible_penalty,
            fuel_refuel_penalty=fuel_refuel_penalty,
        )
        for individual in population
    ]
        
    sorted_population, sorted_fitness = sort_population(population,  population_fitness)
    best_fitness = sorted_fitness[0]
    best_individual = sorted_population[0]

    return best_fitness, best_individual, sorted_population

def generate_new_population(sorted_current_population: List[List[TargetPoint]], best_individual: List[TargetPoint], population_size: int, mutation_propbability: float)-> List[TargetPoint]:
    """Cria nova populacao via elitismo + selecao + crossover + mutacao."""
    new_population = []

    new_population.append(best_individual)

    while len(new_population) < population_size:
        
        # SELECTION
        parent1, parent2 = random.choices(sorted_current_population[:10], k=2)  # Select parents from the top 10 individuals
        
        # CROSSOVER
        child1 = order_crossover(parent1, parent2)
        
        ## MUTATION
        child1 = mutate(child1, mutation_propbability)
        
        new_population.append(child1)
    return new_population

def execute_until_no_better_result(
    Gp,
    number_repeat: int,
    start_point: TargetPoint,
    targets: List[TargetPoint],
    population_size: int,
    mutation_probability: float,
    max_route_distance=None,
    max_distance_penalty_factor=20,
    high_priority_min=3,
    high_priority_max_position=3,
    priority_deadline_penalty=1200,
    toll_by_location=None,
    toll_penalty_factor=1.0,
    fuel_stations=None,
    fuel_tank_range=None,
    fuel_reserve=0,
    fuel_station_proximity_max=None,
    fuel_infeasible_penalty=300000,
    fuel_refuel_penalty=250,
    return_fitness_history=False,
):
    """Executa o AG ate ficar N geracoes sem melhorar o melhor fitness global."""
    repeated = 0
    global_best_fitness = None
    global_best_individual = None
    generation = 0
    population = generate_random_population(targets, population_size)
    fitness_history = []

    while repeated < number_repeat:
        
        best_fitness, best_individual, sorted_population = execute_generation(
            Gp,
            start_point,
            population,
            max_route_distance=max_route_distance,
            max_distance_penalty_factor=max_distance_penalty_factor,
            high_priority_min=high_priority_min,
            high_priority_max_position=high_priority_max_position,
            priority_deadline_penalty=priority_deadline_penalty,
            toll_by_location=toll_by_location,
            toll_penalty_factor=toll_penalty_factor,
            fuel_stations=fuel_stations,
            fuel_tank_range=fuel_tank_range,
            fuel_reserve=fuel_reserve,
            fuel_station_proximity_max=fuel_station_proximity_max,
            fuel_infeasible_penalty=fuel_infeasible_penalty,
            fuel_refuel_penalty=fuel_refuel_penalty,
        )

        if global_best_fitness == None:
            global_best_fitness = best_fitness
            global_best_individual = best_individual
            print("First generation: " + str(generation) +  ", best fitness " + str(global_best_fitness))
        else:
            if (best_fitness < global_best_fitness):
                global_best_fitness = best_fitness
                global_best_individual = best_individual
                
                print("Found a new best generation: " + str(generation) +  ", best fitness " + str(global_best_fitness), ", repeated " + str(repeated))
                repeated=0
            else:
                repeated+=1

        fitness_history.append((generation, global_best_fitness))

        population = generate_new_population(sorted_population, global_best_individual, population_size, mutation_probability)

        generation+=1

    print("Best result generation: " + str(generation) +  ", best fitness " + str(global_best_fitness))

    global_best_individual = [start_point] + global_best_individual  + [start_point]

    i = 1
    for item in global_best_individual:
        print(str(i) + "." + item.address)
        i+=1

    if return_fitness_history:
        return generation, global_best_individual, global_best_fitness, fitness_history

    return generation, global_best_individual, global_best_fitness
        
