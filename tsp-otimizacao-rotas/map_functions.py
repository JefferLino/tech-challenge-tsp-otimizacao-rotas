import osmnx as ox
import geopandas as gpd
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