import osmnx as ox
import geopandas as gpd
from models import TargetPoint, AddressInput
from shapely.geometry import Point
from ollama import chat
from map_functions import get_multidigraph, get_address_list, get_address
from genetic_algorithm import execute_until_no_better_result
from datetime import datetime

POPULATION_SIZE=50
REPEAT_FITNESS_GENERATIONS=1200

def print_timestamp():
    print(datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

def get_address_input_from_string(campos: str, start: bool):
    spt = campos.split(";")
    return AddressInput(spt[0] + "," + spt[1], int(spt[2]), start)

def get_route_from(place, start_address_input: str, address_list_input: list[str])-> list[str]:
    """A partir de um local, calcular uma entrega a partir de um ponto de partida inicial e uma lista de ruas, retorna uma lista da melhor trajeto possivel

    Args:
        place: Nome da localidade onde se encontram todos os endereços, por exemplo "Tatuape, Sao Paulo, Brazil".
        start_address_input: Uma string com campos separada por ';': primeira coluna : nome da rua, segunda coluna: numero da rua, terceira coluna: prioridade(5 para urgente, 3 para alta, 2 para media e 0 para qualquer outra). Exemplo: Rua Tuiuti;567;5
        address_list_input: uma lista de strings com campos separada por ';': primeira coluna : nome da rua, segunda coluna: numero da rua, terceira coluna: prioridade(5 para urgente, 3 para alta, 2 para media e 0 para qualquer outra). Exemplo: [['Rua Tuiuti;567;5', ['Rua Tuiuti;4456;0']
    Returns:
        Uma lista contendo a ordem das ruas a serem visitadas
    """
    print(start_address_input)
    print(address_list_input)
    G, Gp = get_multidigraph(place)
    
    start_address = get_address_input_from_string(start_address_input, True)
    address_list = []
    for item in address_list_input:
        address_item = get_address_input_from_string(item, False)
        address_list.append(address_item)

    start_point = get_address(place, start_address, Gp)
    address_list = get_address_list(place, address_list, Gp)

    generation, best_individual, global_best_fitness = execute_until_no_better_result(Gp,REPEAT_FITNESS_GENERATIONS, start_point, address_list, POPULATION_SIZE, 0.8 )

    return [ item.address for item in best_individual ]
    
available_functions = {
    "get_route_from": get_route_from,
}

messages = [
    {"role": "user", "content": "Gostaria de saber o melhor trajeto no Tatuapé, SP saindo de R. Tuiuti, 1123 e passando nos pontos: R. Serra de Bragança - 1450, R. Itapura - 820, R. Coelho Lisboa - 455, R. Apucarana - 978, R. Cantagalo - 602, R. Monte Serrat - 134, R. Antônio de Barros - 1789 (prioridade alta), R. Azevedo Soares - 990 "}
]

print("Iniciando chat")
print_timestamp()
response = chat(
    model="qwen3:4b",
    messages=messages,
    tools=[get_route_from]
)
print("Resposta do chat")
print_timestamp()

assistant_message = response.message
messages.append(assistant_message)

if assistant_message.tool_calls:
    for tool_call in assistant_message.tool_calls:
        function_name = tool_call.function.name
        function_args = tool_call.function.arguments

        print("Chamando a funcao local")
        print_timestamp()
        result = available_functions[function_name](**function_args)

        messages.append({
            "role": "tool",
            "content": str(result),
        })
    print("Enviando para a resposta da funcao para a LLM analisar")
    print_timestamp()
    final_response = chat(
        model="qwen3:4b",
        messages=messages,
    )
    print("Finalizou")
    print_timestamp()

    print(final_response.message.content)
else:
    print(assistant_message.content)
