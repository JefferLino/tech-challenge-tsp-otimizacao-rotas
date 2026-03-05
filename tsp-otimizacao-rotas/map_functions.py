import osmnx as ox
import geopandas as gpd
from models import TargetPoint, AddressInput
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