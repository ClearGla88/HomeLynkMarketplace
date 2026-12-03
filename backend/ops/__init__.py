"""Operations commands for manage.py.

Every module in this package that defines ``register(commands)`` adds its own
subcommands. ``commands`` is the argparse subparsers object. Each parser a module
adds must call ``set_defaults(handler=...)`` with a function that takes the parsed
arguments and returns an exit code.

Import app modules (database, models, settings...) inside handlers, not at the top
of the module, so ``python manage.py --help`` stays fast and works before the
database is reachable.
"""

from __future__ import annotations

import importlib
import pkgutil


def register_all(commands) -> None:
    for module_info in sorted(pkgutil.iter_modules(__path__), key=lambda info: info.name):
        if module_info.name.startswith("_"):
            continue
        module = importlib.import_module(f"{__name__}.{module_info.name}")
        register = getattr(module, "register", None)
        if register is not None:
            register(commands)
