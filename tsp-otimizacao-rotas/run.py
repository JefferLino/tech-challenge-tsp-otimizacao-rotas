import json
import networkx as nx
from pathlib import Path
from models import AddressInput, TargetPoint, FuelStation
from ollama import chat
from map_functions import (
    get_multidigraph,
    get_address_list,
    get_address,
    get_fuel_stations,
    save_route_image,
)
from genetic_algorithm import execute_until_no_better_result
from datetime import datetime

POPULATION_SIZE=50
REPEAT_FITNESS_GENERATIONS=500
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
# Restricao de combustivel (distancias em metros no grafo projetado).
FUEL_TANK_RANGE = 4000
FUEL_RESERVE = 300
FUEL_STATION_PROXIMITY_MAX = 1200
FUEL_INFEASIBLE_PENALTY = 300000
FUEL_REFUEL_PENALTY = 250
DEFAULT_ROUTE_IMAGE_PATH = "outputs/melhor_trajeto.png"

def print_timestamp():
    """Imprime timestamp para facilitar leitura de etapas no terminal."""
    print(datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

def get_address_input_from_string(campos: str, start: bool):
    """Converte string 'rua;numero;prioridade' em objeto de entrada."""
    spt = campos.split(";")
    return AddressInput(spt[0] + "," + spt[1], int(spt[2]), start)

def _distance_or_none(Gp, source_node: int, destination_node: int) -> float | None:
    """Retorna distancia no grafo ou None quando nao houver caminho."""
    try:
        return nx.shortest_path_length(Gp, source_node, destination_node, weight="length")
    except nx.NetworkXNoPath:
        return None

def _build_route_with_refuel_stops(
    Gp,
    route_points: list[TargetPoint],
    stations: list[FuelStation],
) -> list[dict]:
    """Monta a rota final com entregas e postos inseridos para abastecimento."""
    if len(route_points) < 2:
        return [
            {
                "point": point,
                "label": point.address,
                "is_fuel_stop": False,
            }
            for point in route_points
        ]

    output = [
        {
            "point": route_points[0],
            "label": route_points[0].address,
            "is_fuel_stop": False,
        }
    ]
    remaining_fuel = FUEL_TANK_RANGE

    for idx in range(len(route_points) - 1):
        current = route_points[idx]
        nxt = route_points[idx + 1]
        leg_distance = _distance_or_none(Gp, current.nearest_node, nxt.nearest_node)

        if leg_distance is None:
            output.append(
                {
                    "point": nxt,
                    "label": f"[ALERTA] Trecho sem caminho: {current.address} -> {nxt.address}",
                    "is_fuel_stop": False,
                }
            )
            output.append(
                {
                    "point": nxt,
                    "label": nxt.address,
                    "is_fuel_stop": False,
                }
            )
            remaining_fuel = FUEL_TANK_RANGE
            continue

        if remaining_fuel < leg_distance + FUEL_RESERVE:
            station_candidates = []
            for station in stations:
                distance_to_station = _distance_or_none(Gp, current.nearest_node, station.nearest_node)
                if distance_to_station is None:
                    continue
                if distance_to_station + FUEL_RESERVE > remaining_fuel:
                    continue

                distance_station_to_next = _distance_or_none(Gp, station.nearest_node, nxt.nearest_node)
                if distance_station_to_next is None:
                    continue
                if distance_station_to_next + FUEL_RESERVE > FUEL_TANK_RANGE:
                    continue

                station_candidates.append((station, distance_to_station, distance_station_to_next))

            if station_candidates:
                station, _, distance_station_to_next = min(station_candidates, key=lambda item: item[2])
                output.append(
                    {
                        "point": station,
                        "label": station.address + " - Posto de Gasolina",
                        "is_fuel_stop": True,
                    }
                )
                remaining_fuel = FUEL_TANK_RANGE - distance_station_to_next
            else:
                output.append(
                    {
                        "point": current,
                        "label": f"[ALERTA] Sem posto viavel no trecho: {current.address} -> {nxt.address}",
                        "is_fuel_stop": False,
                    }
                )
                remaining_fuel = max(0, FUEL_TANK_RANGE - leg_distance)
        else:
            remaining_fuel -= leg_distance

        output.append(
            {
                "point": nxt,
                "label": nxt.address,
                "is_fuel_stop": False,
            }
        )

    return output

def get_route_from(
    place,
    start_address_input: str,
    address_list_input: list[str],
    output_image_path: str | None = DEFAULT_ROUTE_IMAGE_PATH,
)-> list[str]:
    """A partir de um local, calcular uma entrega a partir de um ponto de partida inicial e uma lista de pontos a visitar, incluindo ruas e postos de gasolinas, retorna uma lista do melhor trajeto possivel

    Args:
        place: Nome da localidade onde se encontram todos os endereços, por exemplo "Tatuape, Sao Paulo, Brazil".
        start_address_input: Uma string com campos separada por ';': primeira coluna : nome da rua, segunda coluna: numero da rua, terceira coluna: prioridade(5 para urgente, 3 para alta, 2 para media e 0 para qualquer outra). Exemplo: Rua Tuiuti;567;5
        address_list_input: uma lista de strings com campos separada por ';': primeira coluna : nome da rua, segunda coluna: numero da rua, terceira coluna: prioridade(5 para urgente, 3 para alta, 2 para media e 0 para qualquer outra). Exemplo: [['Rua Tuiuti;567;5', ['Rua Tuiuti;4456;0']
    Returns:
        Uma lista numerada na ordem do nome dos lugares a serem visitadas. Alguns casos poderão ser postos de gasolina. Exibir todos os endereços sem remover nenhum.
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

    # Postos usados tambem para penalizacao de combustivel durante evolucao.
    fuel_stations = get_fuel_stations(place, Gp)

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
        fuel_stations=fuel_stations,
        fuel_tank_range=FUEL_TANK_RANGE,
        fuel_reserve=FUEL_RESERVE,
        fuel_station_proximity_max=FUEL_STATION_PROXIMITY_MAX,
        fuel_infeasible_penalty=FUEL_INFEASIBLE_PENALTY,
        fuel_refuel_penalty=FUEL_REFUEL_PENALTY,
    )

    decorated_route = _build_route_with_refuel_stops(Gp, best_individual, fuel_stations)

    print("Com postos de gasolina")
    for item in decorated_route:
        print(item["label"])

    if output_image_path:
        save_route_image(
            G,
            Gp,
            decorated_route,
            output_image_path,
            title=f"Melhor trajeto - {place}",
        )
        print(f"Imagem da rota salva em: {Path(output_image_path).resolve()}")

    ordem = []

    count = 1
    for stop in decorated_route:
        ordem.append(str(count) + ". " + stop["label"])
        count+=1

    return ordem #[stop["label"] for stop in decorated_route]
    
# Mapa de funcoes que a LLM pode invocar.
available_functions = {
    "get_route_from": get_route_from,
}

messages = [
    {
        "role": "user",
        "content": (
            "Gostaria de saber o melhor trajeto no Tatuapé, SP saindo de R. Tuiuti, 1123 "
            "e passando nos pontos: R. Serra de Bragança - 1450, R. Itapura - 129, "
            "R. Coelho Lisboa - 455, R. Apucarana - 978, R. Cantagalo - 602, "
            "R. Monte Serrat - 134, R. Antônio de Barros - 1789 (prioridade alta), "
            "R. Azevedo Soares - 990. "
        ),
    }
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
tool_calls = assistant_message.tool_calls if assistant_message.tool_calls else []
if not tool_calls and assistant_message.content:
    try:
        parsed_call = json.loads(assistant_message.content)
        if isinstance(parsed_call, dict) and "name" in parsed_call and "arguments" in parsed_call:
            tool_calls = [parsed_call]
    except json.JSONDecodeError:
        pass
if tool_calls:
    for tool_call in tool_calls:
        if isinstance(tool_call, dict):
            function_name = tool_call["name"]
            function_args = tool_call["arguments"]
        else:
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

