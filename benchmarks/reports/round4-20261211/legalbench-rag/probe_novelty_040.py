from functools import partial
from packing_probe import _parts, _route, _index, pack
CONFIG = {'novelty_penalty': 0.4}
_windows = partial(pack, **CONFIG)
