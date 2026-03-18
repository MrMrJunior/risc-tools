import os

import nuke

_THIS_DIR = os.path.dirname(__file__)
nuke.pluginAddPath(os.path.join(_THIS_DIR, "python"))