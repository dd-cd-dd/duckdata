"""cyclopts' API, whose decorators return each command function as a DBOS step if dbos is installed.

Importing duckify checks once whether dbos is importable. If it is, ``@app.command`` and
``@app.default``, bare or called, wrap each plain function as a DBOS step named
``<module>.<qualname>`` as they register it, and return that step: imported and called in a
workflow, a command is checkpointed; called anywhere else, it is a plain call that needs no DBOS.
Without dbos, both decorators are cyclopts' own. Sub-apps, import paths and cyclopts' own bound
methods pass through untouched.
"""

import inspect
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

    def step(function: FunctionType) -> Callable[..., object]:
        """``function`` itself: dbos is not installed."""
        return function

else:

    def step(function: FunctionType) -> Callable[..., object]:
        """``function`` as a DBOS step named ``<module>.<qualname>``, unless DBOS has it already.

        cyclopts registers a command by calling ``default`` on a fresh app, so each command passes
        here twice; DBOS's own ``dbos_function_name`` marks it the second time.
        """
        if hasattr(function, "dbos_function_name"):
            return function
        return DBOS.step(name=f"{function.__module__}.{function.__qualname__}")(function)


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
        return super().command(
            step(obj) if inspect.isfunction(obj) else obj, name, alias=alias, **kwargs
        )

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
        return super().default(step(obj) if inspect.isfunction(obj) else obj, validator=validator)
