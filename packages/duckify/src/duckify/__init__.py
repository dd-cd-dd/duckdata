"""cyclopts' API, whose decorators return each command function as a DBOS step if dbos is installed.

Importing duckify checks once whether dbos is importable. If it is, ``@app.command`` and
``@app.default``, bare or called, wrap each plain function as a DBOS step named
``<module>.<qualname>`` as they register it, and return that step: imported and called in a
workflow, a command is checkpointed; called anywhere else, it is a plain call that needs no DBOS.
Both take ``step``, the options of ``DBOS.step``: ``@app.command(step={"retries_allowed": True})``.
Without dbos, both decorators are cyclopts' own and ``step`` does nothing. Sub-apps, import paths
and bound methods pass through untouched: a method that is a command is made a step where it is
defined, by the decorator ``step``.
"""

from collections.abc import Callable, Iterable
from functools import partial, wraps
from types import FunctionType
from typing import TYPE_CHECKING, Concatenate, overload, override

import cyclopts
from cyclopts import Parameter, Token

if TYPE_CHECKING:
    import dbos

    class StepOptions(dbos.StepOptions, closed=True):
        """The options of ``DBOS.step``; closed, as only a closed TypedDict unpacks into a call."""

else:
    StepOptions = dict[str, object]  # importable without dbos

__all__ = ["App", "Parameter", "StepOptions", "Token", "step"]

try:
    from dbos import DBOS
except ModuleNotFoundError as missing:
    if missing.name != "dbos":  # dbos is installed but broken: say so rather than go inert
        raise

    def as_step[T](obj: T, _step: StepOptions | None) -> T | Callable[..., object]:
        """``obj`` itself: dbos is not installed."""
        return obj

    def step[S, **P, R](method: Callable[Concatenate[S, P], R]) -> Callable[Concatenate[S, P], R]:
        """``method`` itself: dbos is not installed."""
        return method

else:

    def as_step[T](obj: T, step: StepOptions | None) -> T | Callable[..., object]:
        """``obj`` as a DBOS step named ``<module>.<qualname>`` if a plain function, else ``obj``.

        cyclopts registers a command by calling ``default`` on a fresh app, so a command passes here
        twice: the second time, DBOS's ``dbos_function_name`` marks it wrapped, as it marks any
        function DBOS decorated.

        Raises
        ------
        TypeError
            Options are given for an ``obj`` that is not wrapped, which would drop them.
        """
        if not isinstance(obj, FunctionType) or hasattr(obj, "dbos_function_name"):
            if step is not None:
                raise TypeError(f"step options given for {obj!r}, which duckify does not wrap")
            return obj
        options: StepOptions = {"name": f"{obj.__module__}.{obj.__qualname__}", **(step or {})}
        return DBOS.step(**options)(obj)

    def step[S, **P, R](method: Callable[Concatenate[S, P], R]) -> Callable[Concatenate[S, P], R]:
        """``method`` as a DBOS step of its instance, named ``<str(instance)>.<method>``.

        ``DBOS.step`` names a function once, as it is defined, and refuses a bound method; here the
        name is read at the call, so two instances of one class are two steps. ``str(instance)``
        must stay the same while a workflow that called it is unfinished.
        """

        @wraps(method)
        def call(self: S, /, *args: P.args, **kwargs: P.kwargs) -> R:
            if DBOS.workflow_id is None:  # run_step needs a DBOS instance, a command does not
                return method(self, *args, **kwargs)
            name = f"{self}.{method.__name__}"
            return DBOS.run_step({"name": name}, partial(method, self, *args, **kwargs))

        return call


class App(cyclopts.App):
    """cyclopts' ``App``, whose ``command`` and ``default`` return a function as a DBOS step."""

    @overload
    def command[T: Callable[..., object]](
        self,
        obj: T,
        name: str | Iterable[str] | None = None,
        *,
        alias: str | Iterable[str] | None = None,
        step: StepOptions | None = None,
        **kwargs: object,
    ) -> T: ...
    @overload
    def command[T: Callable[..., object]](
        self,
        obj: None = None,
        name: str | Iterable[str] | None = None,
        *,
        alias: str | Iterable[str] | None = None,
        step: StepOptions | None = None,
        **kwargs: object,
    ) -> Callable[[T], T]: ...
    @overload
    def command(
        self,
        obj: str,
        name: str | Iterable[str] | None = None,
        *,
        alias: str | Iterable[str] | None = None,
        step: None = None,
        **kwargs: object,
    ) -> None: ...
    @override
    def command(
        self,
        obj: Callable[..., object] | str | None = None,
        name: str | Iterable[str] | None = None,
        *,
        alias: str | Iterable[str] | None = None,
        step: StepOptions | None = None,
        **kwargs: object,
    ) -> object:
        if obj is None:
            return partial(self.command, name=name, alias=alias, step=step, **kwargs)
        return super().command(as_step(obj, step), name, alias=alias, **kwargs)

    @overload
    def default[T: Callable[..., object]](
        self,
        obj: T,
        *,
        validator: Callable[..., object] | None = None,
        step: StepOptions | None = None,
    ) -> T: ...
    @overload
    def default[T: Callable[..., object]](
        self,
        obj: None = None,
        *,
        validator: Callable[..., object] | None = None,
        step: StepOptions | None = None,
    ) -> Callable[[T], T]: ...
    @override
    def default(
        self,
        obj: Callable[..., object] | None = None,
        *,
        validator: Callable[..., object] | None = None,
        step: StepOptions | None = None,
    ) -> object:
        if obj is None:
            return partial(self.default, validator=validator, step=step)
        return super().default(as_step(obj, step), validator=validator)
