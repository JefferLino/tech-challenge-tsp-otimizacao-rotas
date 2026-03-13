import osmnx as ox
import geopandas as gpd
import json
from models import TargetPoint, AddressInput
from shapely.geometry import Point
from ollama import chat
from map_functions import get_multidigraph, get_address_list, get_address
from genetic_algorithm import execute_until_no_better_result
from datetime import datetime

POPULATION_SIZE=50
REPEAT_FITNESS_GENERATIONS=1200
# Restricoes de negocio usadas no fitness.
MAX_ROUTE_DISTANCE = 9000
MAX_DISTANCE_PENALTY_FACTOR = 25
HIGH_PRIORITY_MIN = 3
HIGH_PRIORITY_MAX_POSITION = 3
PRIORITY_DEADLINE_PENALTY = 1500
# Pedagio por localidade de destino (matching textual no endereco final).
TOLL_BY_LOCATION = {
    "coelho lisboa": 12.0,
    "monte serrat": 8.0,
    "azevedo soares": 10.0,
}
TOLL_PENALTY_FACTOR = 1.0

def print_timestamp():
    """Imprime timestamp para facilitar leitura de etapas no terminal."""
    print(datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

def get_address_input_from_string(campos: str, start: bool):
    """Converte string 'rua;numero;prioridade' em objeto de entrada."""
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
    # Baixa/projeta o grafo viario da regiao.
    G, Gp = get_multidigraph(place)
    
    start_address = get_address_input_from_string(start_address_input, True)
    address_list = []
    for item in address_list_input:
        address_item = get_address_input_from_string(item, False)
        address_list.append(address_item)

    # Geocodifica os enderecos e mapeia para os nos mais proximos do grafo.
    start_point = get_address(place, start_address, Gp)
    address_list = get_address_list(place, address_list, Gp)

    # Executa o AG com as restricoes configuradas.
    generation, best_individual, global_best_fitness = execute_until_no_better_result(
        Gp,
        REPEAT_FITNESS_GENERATIONS,
        start_point,
        address_list,
        POPULATION_SIZE,
        0.8,
        max_route_distance=MAX_ROUTE_DISTANCE,
        max_distance_penalty_factor=MAX_DISTANCE_PENALTY_FACTOR,
        high_priority_min=HIGH_PRIORITY_MIN,
        high_priority_max_position=HIGH_PRIORITY_MAX_POSITION,
        priority_deadline_penalty=PRIORITY_DEADLINE_PENALTY,
        toll_by_location=TOLL_BY_LOCATION,
        toll_penalty_factor=TOLL_PENALTY_FACTOR,
    )

    return [ item.address for item in best_individual ]
    
# Mapa de funcoes que a LLM pode invocar.
available_functions = {
    "get_route_from": get_route_from,
}

# Prompt inicial da conversa.
messages = [
    {
        "role": "user",
        "content": (
            "Gostaria de saber o melhor trajeto no Tatuapé, SP saindo de R. Tuiuti, 1123 "
            "e passando nos pontos: R. Serra de Bragança - 1450, R. Itapura - 820, "
            "R. Coelho Lisboa - 455, R. Apucarana - 978, R. Cantagalo - 602, "
            "R. Monte Serrat - 134, R. Antônio de Barros - 1789 (prioridade alta), "
            "R. Azevedo Soares - 990. "
        ),
    }
]

print("Iniciando chat")
print_timestamp()
# Primeira chamada: modelo decide se precisa chamar ferramenta.
response = chat(
    model="qwen3:4b",
    messages=messages,
    tools=[get_route_from]
)
print("Resposta do chat")
print_timestamp()

assistant_message = response.message
messages.append(assistant_message)

tool_calls = assistant_message.tool_calls if assistant_message.tool_calls else []

# Alguns modelos retornam a chamada da ferramenta em JSON dentro de content.
if not tool_calls and assistant_message.content:
    try:
        parsed_call = json.loads(assistant_message.content)
        if isinstance(parsed_call, dict) and "name" in parsed_call and "arguments" in parsed_call:
            tool_calls = [parsed_call]
    except json.JSONDecodeError:
        pass

if tool_calls:
    for tool_call in tool_calls:
        # Suporta retorno padrao (objeto) e retorno manual em JSON (dict).
        if isinstance(tool_call, dict):
            function_name = tool_call["name"]
            function_args = tool_call["arguments"]
        else:
            function_name = tool_call.function.name
            function_args = tool_call.function.arguments

        print("Chamando a funcao local")
        print_timestamp()
        # Executa funcao local com argumentos produzidos pela LLM.
        result = available_functions[function_name](**function_args)

        # Devolve resultado da ferramenta para a LLM finalizar a resposta em linguagem natural.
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
