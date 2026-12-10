"""cyclopts' API, whose decorators return each command function as a DBOS step if dbos is installed.

Importing duckify checks once whether dbos is importable. If it is, ``@app.command`` and
``@app.default``, bare or called, wrap each plain function as a DBOS step named
``<module>.<qualname>`` as they register it, and return that step: imported and called in a
workflow, a command is checkpointed; called anywhere else, it is a plain call that needs no DBOS.
Without dbos, both decorators are cyclopts' own. Sub-apps, import paths and cyclopts' own bound
methods pass through untouched.
"""

from collections.abc import Callable, Iterable
from types import FunctionType
from typing import overload, override

import cyclopts
from cyclopts import Parameter, Token

__all__ = ["App", "Parameter", "Token"]

try:
    from dbos import DBOS
except ModuleNotFoundError as missing:
    if missing.name != "dbos":  # dbos is installed but broken: say so rather than go inert
        raise

    def step[T](obj: T) -> T | Callable[..., object]:
        """``obj`` itself: dbos is not installed."""
        return obj

else:

    def step[T](obj: T) -> T | Callable[..., object]:
        """``obj`` as a DBOS step named ``<module>.<qualname>`` if a plain function, else ``obj``.

        cyclopts registers a command by calling ``default`` on a fresh app, so a command passes here
        twice: the second time, DBOS's ``dbos_function_name`` marks it wrapped, as it marks any
        function DBOS decorated.
        """
        if not isinstance(obj, FunctionType) or hasattr(obj, "dbos_function_name"):
            return obj
        return DBOS.step(name=f"{obj.__module__}.{obj.__qualname__}")(obj)


class App(cyclopts.App):
    """cyclopts' ``App``, whose ``command`` and ``default`` return a function as a DBOS step."""

    @overload
    def command[T: Callable[..., object]](
        self,
        obj: T,
        name: str | Iterable[str] | None = None,
        *,
        alias: str | Iterable[str] | None = None,
        **kwargs: object,
    ) -> T: ...
    @overload
    def command[T: Callable[..., object]](
        self,
        obj: None = None,
        name: str | Iterable[str] | None = None,
        *,
        alias: str | Iterable[str] | None = None,
        **kwargs: object,
    ) -> Callable[[T], T]: ...
    @overload
    def command(
        self,
        obj: str,
        name: str | Iterable[str] | None = None,
        *,
        alias: str | Iterable[str] | None = None,
        **kwargs: object,
    ) -> None: ...
    @override
    def command(
        self,
        obj: Callable[..., object] | str | None = None,
        name: str | Iterable[str] | None = None,
        *,
        alias: str | Iterable[str] | None = None,
        **kwargs: object,
    ) -> object:
        return super().command(step(obj), name, alias=alias, **kwargs)

    @overload
    def default[T: Callable[..., object]](
        self, obj: T, *, validator: Callable[..., object] | None = None
    ) -> T: ...
    @overload
    def default[T: Callable[..., object]](
        self, obj: None = None, *, validator: Callable[..., object] | None = None
    ) -> Callable[[T], T]: ...
    @override
    def default(
        self,
        obj: Callable[..., object] | None = None,
        *,
        validator: Callable[..., object] | None = None,
    ) -> object:
        return super().default(step(obj), validator=validator)
