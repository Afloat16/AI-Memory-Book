from functools import partial
from packing_probe import _parts, _route, _index, pack
CONFIG = {'distance_penalty': 0.15}
_windows = partial(pack, **CONFIG)
