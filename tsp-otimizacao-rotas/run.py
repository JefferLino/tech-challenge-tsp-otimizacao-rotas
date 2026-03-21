import json
import networkx as nx
from models import TargetPoint, AddressInput, FuelStation
# from ollama import chat  # Dependencia do Ollama desativada para debug local.
from map_functions import get_multidigraph, get_address_list, get_address, get_fuel_stations
from genetic_algorithm import execute_until_no_better_result
from visualization import show_tsp_dashboard
from datetime import datetime

POPULATION_SIZE=50
REPEAT_FITNESS_GENERATIONS=50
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

def print_timestamp():
    """Imprime timestamp para facilitar leitura de etapas no terminal."""
    print(datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

def get_address_input_from_string(campos: str, start: bool):
    """Converte string 'rua;numero;prioridade' em objeto de entrada."""
    spt = campos.split(";")
    return AddressInput(spt[0] + "," + spt[1], int(spt[2]), start)

def _graph_distance(Gp, source_node: int, destination_node: int) -> float:
    """Distancia no grafo entre dois nos."""
    return nx.shortest_path_length(Gp, source_node, destination_node, weight="length")

def _get_distance_from_cache(
    Gp,
    distance_cache: dict[tuple[int, int], float | None],
    source_node: int,
    destination_node: int,
) -> float | None:
    """Retorna distancia no grafo com cache e fallback para trecho sem caminho."""
    key = (source_node, destination_node)
    if key in distance_cache:
        return distance_cache[key]
    try:
        distance_cache[key] = _graph_distance(Gp, source_node, destination_node)
    except nx.NetworkXNoPath:
        distance_cache[key] = None
    return distance_cache[key]

def _find_refuel_path_for_leg(
    Gp,
    current: TargetPoint,
    nxt: TargetPoint,
    stations: list[FuelStation],
    remaining_fuel: float,
    distance_cache: dict[tuple[int, int], float | None],
    reserve: float,
) -> list[FuelStation]:
    """
    Encontra cadeia de postos (0..N) para viabilizar current -> next.
    Preferencia: postos proximos ao ponto atual; fallback: qualquer posto viavel.
    """
    max_leg = FUEL_TANK_RANGE - reserve
    if max_leg <= 0:
        raise Exception("Configuracao invalida: FUEL_TANK_RANGE deve ser maior que a reserva de combustivel.")

    direct_distance = _get_distance_from_cache(Gp, distance_cache, current.nearest_node, nxt.nearest_node)
    if direct_distance is not None and remaining_fuel >= direct_distance + reserve:
        return []

    # 1) Filtra postos que sao alcancaveis a partir do no atual com o combustivel restante.
    reachable_stations = []
    for station in stations:
        distance_to_station = _get_distance_from_cache(
            Gp, distance_cache, current.nearest_node, station.nearest_node
        )
        if distance_to_station is None:
            continue
        if remaining_fuel >= distance_to_station + reserve:
            reachable_stations.append((station, distance_to_station))

    if not reachable_stations:
        return None

    # 2) Tenta primeiro postos "proximos" (regra original de proximidade por no/endereco).
    nearby_reachable = [
        station
        for station, distance_to_station in reachable_stations
        if distance_to_station <= FUEL_STATION_PROXIMITY_MAX
    ]
    # 3) Se nao houver proximo viavel, usa fallback global entre os alcancaveis.
    start_stations = nearby_reachable if nearby_reachable else [s for s, _ in reachable_stations]

    # Monta grafo de busca entre postos + destino. Cada aresta representa um trecho alcancavel com tanque cheio.
    station_by_node = {station.nearest_node: station for station in stations}
    adjacency: dict[int, list[int]] = {}
    target_node = nxt.nearest_node

    for station in stations:
        origin_node = station.nearest_node
        adjacency[origin_node] = []

        # Aresta para destino final.
        dist_to_target = _get_distance_from_cache(Gp, distance_cache, origin_node, target_node)
        if dist_to_target is not None and dist_to_target <= max_leg:
            adjacency[origin_node].append(target_node)

        # Arestas para outros postos.
        for other_station in stations:
            destination_node = other_station.nearest_node
            if destination_node == origin_node:
                continue
            inter_station_distance = _get_distance_from_cache(
                Gp, distance_cache, origin_node, destination_node
            )
            if inter_station_distance is not None and inter_station_distance <= max_leg:
                adjacency[origin_node].append(destination_node)

    # BFS para achar a menor cadeia de abastecimentos ate o destino.
    queue: list[tuple[int, list[int]]] = [(station.nearest_node, [station.nearest_node]) for station in start_stations]
    visited = {station.nearest_node for station in start_stations}

    while queue:
        node, path_nodes = queue.pop(0)
        for next_node in adjacency.get(node, []):
            if next_node == target_node:
                return [station_by_node[station_node] for station_node in path_nodes]
            if next_node not in visited and next_node in station_by_node:
                visited.add(next_node)
                queue.append((next_node, path_nodes + [next_node]))

    return None

def _apply_fuel_constraint(
    Gp,
    best_individual: list[TargetPoint],
    stations: list[FuelStation],
) -> list[str]:
    """Simula consumo e insere postos usados na saida, marcados com (P)."""
    if len(best_individual) < 2:
        return [item.address for item in best_individual]

    output_route = [best_individual[0].address]
    remaining_fuel = FUEL_TANK_RANGE
    distance_cache: dict[tuple[int, int], float | None] = {}

    for i in range(len(best_individual) - 1):
        current = best_individual[i]
        nxt = best_individual[i + 1]

        distance_current_to_next = _get_distance_from_cache(
            Gp, distance_cache, current.nearest_node, nxt.nearest_node
        )
        if distance_current_to_next is None:
            raise Exception(
                "Nao foi encontrado caminho viario para o trecho: "
                + current.address
                + " -> "
                + nxt.address
            )

        # Se o tanque nao cobre o trecho direto, busca cadeia viavel de abastecimentos.
        if remaining_fuel < distance_current_to_next + FUEL_RESERVE:
            stations_path = _find_refuel_path_for_leg(
                Gp, current, nxt, stations, remaining_fuel, distance_cache, FUEL_RESERVE
            )
            used_relaxed_reserve = False
            if not stations_path:
                # Fallback para nao quebrar o fluxo: relaxa reserva, mantendo validacao por alcance de tanque.
                stations_path = _find_refuel_path_for_leg(
                    Gp, current, nxt, stations, remaining_fuel, distance_cache, 0
                )
                used_relaxed_reserve = bool(stations_path)
            if not stations_path:
                # Nao interrompe o fluxo final: registra alerta e segue rota base.
                output_route.append(
                    "[ALERTA] Trecho sem posto viavel: "
                    + current.address
                    + " -> "
                    + nxt.address
                )
                remaining_fuel = max(0, FUEL_TANK_RANGE - distance_current_to_next)
                output_route.append(nxt.address)
                continue

            last_node = current.nearest_node
            available_fuel = remaining_fuel

            for station in stations_path:
                distance_to_station = _get_distance_from_cache(
                    Gp, distance_cache, last_node, station.nearest_node
                )
                required_reserve = 0 if used_relaxed_reserve else FUEL_RESERVE
                if distance_to_station is None or available_fuel < distance_to_station + required_reserve:
                    raise Exception(
                        "Falha ao validar combustivel no caminho de abastecimento para: "
                        + nxt.address
                    )

                output_route.append(station.address + " (P)")
                # Apos chegar no posto, abastece tanque completo.
                available_fuel = FUEL_TANK_RANGE
                last_node = station.nearest_node

            distance_to_next = _get_distance_from_cache(
                Gp, distance_cache, last_node, nxt.nearest_node
            )
            required_reserve = 0 if used_relaxed_reserve else FUEL_RESERVE
            if distance_to_next is None or FUEL_TANK_RANGE < distance_to_next + required_reserve:
                raise Exception(
                    "Falha ao validar trecho final apos abastecimento: "
                    + current.address
                    + " -> "
                    + nxt.address
                )

            remaining_fuel = FUEL_TANK_RANGE - distance_to_next
        else:
            remaining_fuel -= distance_current_to_next

        output_route.append(nxt.address)

    return output_route

def get_route_from(
    place,
    start_address_input: str,
    address_list_input: list[str],
    return_metadata: bool = False,
)-> list[str]:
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

    # Postos usados tambem para penalizacao de combustivel durante evolucao.
    fuel_stations = get_fuel_stations(place, Gp)

    # Executa o AG com as restricoes configuradas.
    generation, best_individual, global_best_fitness, fitness_history = execute_until_no_better_result(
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
        return_fitness_history=True,
    )

    # Aplica restricao de combustivel na saida final.
    final_route = _apply_fuel_constraint(Gp, best_individual, fuel_stations)

    if return_metadata:
        return {
            "route": final_route,
            "best_individual": best_individual,
            "fitness_history": fitness_history,
        }

    return final_route
    
# Mapa de funcoes que a LLM pode invocar.
available_functions = {
    "get_route_from": get_route_from,
}

def run_local_debug():
    """Executa o fluxo principal sem depender de LLM/Ollama."""
    place = "Tatuape, Sao Paulo, Brazil"
    start_address_input = "R. Tuiuti;1123;5"
    address_list_input = [
        "R. Serra de Braganca;1450;0",
        "R. Itapura;820;0",
        "R. Coelho Lisboa;455;0",
        "R. Apucarana;978;0",
        "R. Cantagalo;602;0",
        "R. Monte Serrat;134;0",
        "R. Antonio de Barros;1789;3",
        "R. Azevedo Soares;990;0",
        "R. Tuiuti;1534;0",
        "R. Itapura;1030;0",
        "R. Coelho Lisboa;710;0",
        "R. Apucarana;1230;0",
        "R. Cantagalo;940;0",
        "R. Monte Serrat;420;0",
        "R. Azevedo Soares;1260;0",
    ]

    print("Iniciando simulacao local (sem Ollama)")
    print_timestamp()
    result = get_route_from(place, start_address_input, address_list_input, return_metadata=True)
    print("Rota calculada")
    print_timestamp()
    for idx, address in enumerate(result["route"], start=1):
        print(f"{idx}. {address}")
    show_tsp_dashboard(result["fitness_history"])

# -------- BLOCO OLLAMA (comentado para debug local) --------
# Prompt inicial da conversa.
# messages = [
#     {
#         "role": "user",
#         "content": (
#             "Gostaria de saber o melhor trajeto no Tatuapé, SP saindo de R. Tuiuti, 1123 "
#             "e passando nos pontos: R. Serra de Bragança - 1450, R. Itapura - 820, "
#             "R. Coelho Lisboa - 455, R. Apucarana - 978, R. Cantagalo - 602, "
#             "R. Monte Serrat - 134, R. Antônio de Barros - 1789 (prioridade alta), "
#             "R. Azevedo Soares - 990. "
#         ),
#     }
# ]
#
# print("Iniciando chat")
# print_timestamp()
# # Primeira chamada: modelo decide se precisa chamar ferramenta.
# response = chat(
#     model="qwen3:4b",
#     messages=messages,
#     tools=[get_route_from]
# )
# print("Resposta do chat")
# print_timestamp()
#
# assistant_message = response.message
# messages.append(assistant_message)
#
# tool_calls = assistant_message.tool_calls if assistant_message.tool_calls else []
#
# # Alguns modelos retornam a chamada da ferramenta em JSON dentro de content.
# if not tool_calls and assistant_message.content:
#     try:
#         parsed_call = json.loads(assistant_message.content)
#         if isinstance(parsed_call, dict) and "name" in parsed_call and "arguments" in parsed_call:
#             tool_calls = [parsed_call]
#     except json.JSONDecodeError:
#         pass
#
# if tool_calls:
#     for tool_call in tool_calls:
#         # Suporta retorno padrao (objeto) e retorno manual em JSON (dict).
#         if isinstance(tool_call, dict):
#             function_name = tool_call["name"]
#             function_args = tool_call["arguments"]
#         else:
#             function_name = tool_call.function.name
#             function_args = tool_call.function.arguments
#
#         print("Chamando a funcao local")
#         print_timestamp()
#         # Executa funcao local com argumentos produzidos pela LLM.
#         result = available_functions[function_name](**function_args)
#
#         # Devolve resultado da ferramenta para a LLM finalizar a resposta em linguagem natural.
#         messages.append({
#             "role": "tool",
#             "content": str(result),
#         })
#     print("Enviando para a resposta da funcao para a LLM analisar")
#     print_timestamp()
#     final_response = chat(
#         model="qwen3:4b",
#         messages=messages,
#     )
#     print("Finalizou")
#     print_timestamp()
#
#     print(final_response.message.content)
# else:
#     print(assistant_message.content)
# -------- FIM BLOCO OLLAMA --------

if __name__ == "__main__":
    run_local_debug()
