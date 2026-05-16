"""Allow `python -m drawhand` to invoke the CLI."""

import sys
from drawhand.cli import main

sys.exit(main())
