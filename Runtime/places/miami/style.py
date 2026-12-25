"""Building rules that only Miami has. One module per part of the city; the hooks are described at wg_buildings.own()."""
import importlib.util
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def part(name):
    s = importlib.util.spec_from_file_location("place_miami_" + name, os.path.join(HERE, name + ".py"))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


W = part("wynwood")                                                # km 14 to 21: painted warehouses, galleries, new flats, yards, wires
STYLES = dict(W.STYLES)
classify, finish, facade, tile, props = W.classify, W.finish, W.facade, W.tile, W.props
