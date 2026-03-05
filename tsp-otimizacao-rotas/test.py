from genetic_algorithm import mutate, order_crossover, generate_random_population, calculate_fitness, sort_population, execute_generation, generate_new_population, execute_until_no_better_result 
from map_functions import get_address, get_address_list, get_multidigraph
from models import TargetPoint, AddressInput


print("")
print("Testing order crossover")
parent1 = [1,2,3,4,5,6]
parent2 = [1,3,2,6,5,4]

print(parent1)
print(parent2)
print(order_crossover(parent1, parent2))
print("")
print("Testing mutate")
print(mutate(parent1, 0.8))
print("")
print("Testing sort_population")

test_routes=[]
test_routes.append([1,2,3,4,5,6])
test_routes.append([2,1,3,4,5,6])
test_routes.append([2,1,3,5,4,6])
fitness_results=[3.0,1.0,4.0]


print(sort_population(test_routes, fitness_results))


# Test get address list
place = "Tatuapé, São Paulo"
G, Gp = get_multidigraph(place)

address_list = []
address_list.append(AddressInput("R. Serra de Bragança, 1450", 0 ))
address_list.append(AddressInput("R. Itapura, 820", 1 ))
address_list.append(AddressInput("R. Coelho Lisboa, 455", 3 ))
address_list.append(AddressInput("R. Apucarana, 978", 2 ))
address_list.append(AddressInput("R. Cantagalo, 602", 5 ))
address_list.append(AddressInput("R. Monte Serrat, 134", 0 ))
address_list.append(AddressInput("R. Antônio de Barros, 1789", 0 ))
address_list.append(AddressInput("R. Azevedo Soares, 990", 0 ))
print("")
start_address = AddressInput("R. Tuiuti, 1123", 0, True)

targets = get_address_list(place,  address_list, Gp)
start_point = get_address(place, start_address, Gp)

for target in targets:
    print(target.address)

print("Random population")
test_population = generate_random_population(targets, 4)

count = 1
for item in test_population:
    print("item " + str(count))
    for item2 in item:
        print(item2.address)
    count+=1
    print("---------")

print("")
print("test fitness")
print(calculate_fitness(Gp, targets))

print("")
print("test generation")
best_fitness, best_individual, sorted_population = execute_generation(Gp, start_point, test_population)

print("Best fitiness: " + str(best_fitness))
print("Best individual: " )
for item in best_individual:
    print("        " + item.address)
print("")
new_population = generate_new_population(sorted_population, best_individual, 4, 0.8)
print("Generate new population: " )
count = 0
for item in new_population:
    print("item " + str(count))
    for item2 in item:
        print(item2.address)
    count+=1
    print("---------")


print ("testando algoritimo genetico full")
generation, global_best_individual, global_best_fitness = execute_until_no_better_result(Gp, 1000, start_point, targets, 40, 0.6)
print("")
print("Best route:")
for item in global_best_individual:
    if (item.start == True):
        print(item.address + " " + " START ")
    else:
       print(item.address + " " + " priority: " + str(item.priority))

