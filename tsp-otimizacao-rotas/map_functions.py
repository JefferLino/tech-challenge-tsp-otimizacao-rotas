import osmnx as ox
import geopandas as gpd
import matplotlib.pyplot as plt
import networkx as nx
from pathlib import Path
from models import TargetPoint, AddressInput, FuelStation
from shapely.geometry import Point

ox.settings.use_cache = True
ox.settings.cache_folder = "./cache"

def get_address(place, address: AddressInput, Gp)-> TargetPoint:

    lat, lon = ox.geocode(address.name + ", " + place)

    # ponto em WGS84 (lon, lat)
    p = gpd.GeoSeries([Point(lon, lat)], crs="EPSG:4326")

    # projeta para o CRS do grafo projetado
    p_proj = p.to_crs(Gp.graph["crs"])

    x = p_proj.iloc[0].x
    y = p_proj.iloc[0].y

    nearest = ox.distance.nearest_nodes(Gp, X=x, Y=y)
   
    out = TargetPoint(address.name, lat,  lon, nearest, address.priority, address.start)

    return out

def get_address_list(place,  address_list: list[AddressInput], Gp) -> list [TargetPoint]:

    result = []
    for address in address_list:
        result.append(get_address(place, address, Gp))
    return result

def get_multidigraph(place):
    G = ox.graph_from_place(place, network_type="drive", simplify=True)
    Gp = ox.project_graph(G)

    return G, Gp

def _build_station_address(station_row, fallback_index: int) -> str:
    """Monta um endereco amigavel para o posto com fallback seguro."""
    def _clean_field(value) -> str:
        if value is None:
            return ""
        # Pandas/NumPy NaN: unico valor que nao e igual a ele mesmo.
        if value != value:
            return ""
        text = str(value).strip()
        if text.lower() == "nan":
            return ""
        return text

    name = _clean_field(station_row.get("name", ""))
    street = _clean_field(station_row.get("addr:street", ""))
    number = _clean_field(station_row.get("addr:housenumber", ""))

    address_parts = [part for part in [street, number] if part]
    address = ", ".join(address_parts)

    if name and address:
        return f"{name} - {address}"
    if name:
        return name
    if address:
        return address
    return f"Posto sem nome #{fallback_index}"

def get_fuel_stations(place, Gp) -> list[FuelStation]:
    """Busca postos de combustivel no local e projeta para os nos do grafo."""
    tags = {"amenity": "fuel"}
    stations = ox.features_from_place(place, tags=tags)

    if stations.empty:
        return []

    stations = stations.to_crs(Gp.graph["crs"])
    result = []

    for idx, (_, row) in enumerate(stations.iterrows(), start=1):
        geometry = row.geometry
        if geometry is None or geometry.is_empty:
            continue

        centroid = geometry.centroid
        nearest_node = ox.distance.nearest_nodes(Gp, X=centroid.x, Y=centroid.y)
        address = _build_station_address(row, idx)

        result.append(
            FuelStation(
                address=address,
                lat=float(centroid.y),
                lon=float(centroid.x),
                nearest_node=nearest_node,
            )
        )

    return result

def save_route_image(
    G,
    Gp,
    route_points: list,
    output_path: str,
    title: str = "Melhor trajeto calculado",
) -> str:
    """Salva uma imagem com o trajeto real entre os pontos da rota."""
    if len(route_points) < 2:
        raise ValueError("A rota precisa ter pelo menos dois pontos para gerar a imagem.")

    normalized_points = []
    for item in route_points:
        if isinstance(item, dict):
            normalized_points.append(item)
        else:
            normalized_points.append(
                {
                    "point": item,
                    "label": getattr(item, "address", ""),
                    "is_fuel_stop": False,
                }
            )

    routes = []
    for source_item, destination_item in zip(normalized_points, normalized_points[1:]):
        source = source_item["point"]
        destination = destination_item["point"]
        try:
            routes.append(
                nx.shortest_path(
                    Gp,
                    source=source.nearest_node,
                    target=destination.nearest_node,
                    weight="length",
                )
            )
        except nx.NetworkXNoPath as exc:
            raise ValueError(
                f"Sem caminho entre '{source.address}' e '{destination.address}'."
            ) from exc

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    fig, ax = ox.plot_graph_routes(
        G,
        routes,
        route_colors=["#fffb00"] * len(routes),
        route_linewidths=4,
        node_size=0,
        bgcolor="white",
        edge_color="#bfc5cc",
        edge_linewidth=0.8,
        show=False,
        close=False,
    )

    delivery_xs = []
    delivery_ys = []
    fuel_xs = []
    fuel_ys = []
    for item in normalized_points:
        node_data = G.nodes[item["point"].nearest_node]
        if item["is_fuel_stop"]:
            fuel_xs.append(node_data["x"])
            fuel_ys.append(node_data["y"])
        else:
            delivery_xs.append(node_data["x"])
            delivery_ys.append(node_data["y"])

    if delivery_xs:
        ax.scatter(delivery_xs, delivery_ys, c="#003049", s=70, zorder=5)
    if fuel_xs:
        ax.scatter(fuel_xs, fuel_ys, c="#2a9d8f", s=90, marker="^", zorder=6)

    for index, item in enumerate(normalized_points, start=1):
        point = item["point"]
        node_data = G.nodes[point.nearest_node]
        ax.annotate(
            str(index),
            (node_data["x"], node_data["y"]),
            xytext=(0, 8),
            textcoords="offset points",
            ha="center",
            color="#2a9d8f" if item["is_fuel_stop"] else "#003049",
            fontsize=9,
            fontweight="bold",
            zorder=6,
        )

    ax.set_title(title)
    fig.savefig(output, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return str(output)
