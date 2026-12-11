from functools import partial
from packing_probe import _parts, _route, _index, pack
CONFIG = {'passage_fraction': 0.6}
_windows = partial(pack, **CONFIG)
