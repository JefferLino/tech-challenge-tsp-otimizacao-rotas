class TargetPoint:
    def __init__(self, address, lat, lon, nearest_node, priority, start):
        self.address = address
        self.lat = lat
        self.lon = lon
        self.nearest_node = nearest_node
        self.priority = priority
        self.start = start
        
    def __eq__(self, other):
            if not isinstance(other, TargetPoint):
                return False
            return self.address == other.address and self.nearest_node == other.nearest_node
    
class AddressInput:
    def __init__(self, name, priority, start=False):
        self.name = name
        self.priority = priority
        self.start = start
        
    def __eq__(self, other):
            if not isinstance(other, AddressInput):
                return False
            return self.name == other.name and self.priority == other.priority and self.start == other.start

class FuelStation:
    def __init__(self, address, lat, lon, nearest_node):
        self.address = address
        self.lat = lat
        self.lon = lon
        self.nearest_node = nearest_node

    def __eq__(self, other):
            if not isinstance(other, FuelStation):
                return False
            return self.address == other.address and self.nearest_node == other.nearest_node