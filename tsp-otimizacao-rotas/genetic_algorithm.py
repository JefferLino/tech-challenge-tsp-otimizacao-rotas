

import random
import math
import copy 
from typing import List, Tuple
import networkx as nx
from models import TargetPoint

dist_cache = {}

def generate_random_population(cities_indexes: List[TargetPoint], population_size: int) -> List[List[TargetPoint]]:

    return [
        random.sample(cities_indexes, len(cities_indexes))
        for _ in range(population_size)
    ]




def calculate_distance(Gp, source: TargetPoint, destination: TargetPoint) -> float:
    key = (source.nearest_node, destination.nearest_node)
    if key in dist_cache:
        return dist_cache[key]
    try:
        d = nx.shortest_path_length(Gp, source.nearest_node, destination.nearest_node, weight="length")
    except nx.NetworkXNoPath:
        raise Exception("Um desses locais importados nao existem na regiao baixada, abortando. " + source.address + " ou " + destination.address)

    dist_cache[key] = d
    return d


def calculate_fitness(Gp, path: List[TargetPoint], priority_penalty=500 ) -> float:
   
    distance = 0
    n = len(path)

    total_priority = sum(item.priority for item in path)

    for i in range(n):
        source = path[i]
        destination = path[(i + 1) % n]

        total_priority -= destination.priority
        
        if (total_priority <0):
            raise "invalid priority calculation"
        
        distance += calculate_distance(Gp, source, destination)
        distance += total_priority * priority_penalty
    if (total_priority > 0):
        raise "invalid priority calculation"        
    return distance

def order_crossover(parent1: List[TargetPoint], parent2: List[TargetPoint]) -> List[TargetPoint]:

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

    # Combine lists into pairs
    combined_lists = list(zip(population, fitness))

    # Sort based on the values of the fitness list
    sorted_combined_lists = sorted(combined_lists, key=lambda x: x[1])

    # Separate the sorted pairs back into individual lists
    sorted_population, sorted_fitness = zip(*sorted_combined_lists)

    return sorted_population, sorted_fitness

def execute_generation(Gp, start_point: TargetPoint, population: List[List[TargetPoint]]):

    population_fitness = [calculate_fitness(Gp, [start_point] + individual + [start_point]) for individual in population]  
        
    sorted_population, sorted_fitness = sort_population(population,  population_fitness)
    best_fitness = sorted_fitness[0]
    best_individual = sorted_population[0]

    return best_fitness, best_individual, sorted_population

def generate_new_population(sorted_current_population: List[List[TargetPoint]], best_individual: List[TargetPoint], population_size: int, mutation_propbability: float)-> List[TargetPoint]:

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

def execute_until_no_better_result(Gp, number_repeat: int, start_point: TargetPoint, targets: List[TargetPoint], population_size: int, mutation_probability: float):

    repeated = 0
    global_best_fitness = None
    global_best_individual = None
    generation = 0
    population = generate_random_population(targets, population_size)
    while repeated < number_repeat:
        
        best_fitness, best_individual, sorted_population = execute_generation(Gp, start_point, population)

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

        population = generate_new_population(sorted_population, global_best_individual, population_size, mutation_probability)

        generation+=1

    print("Best result generation: " + str(generation) +  ", best fitness " + str(global_best_fitness))

    global_best_individual = [start_point] + global_best_individual  + [start_point]

    for item in global_best_individual:
        print(item.address)

    return generation, global_best_individual, global_best_fitness
        
