"""The cyclopts API the workspace uses, and every command of an app as a DBOS step.

``Parameter`` and ``Token`` are cyclopts' own; ``App`` is cyclopts' own plus ``step``, so a CLI
built on it is the CLI cyclopts builds. Nothing here touches dbos until a step is asked for.
"""

from collections.abc import Callable

import cyclopts
from cyclopts import Parameter, Token

__all__ = ["App", "Parameter", "Token", "commands"]


def commands(app: cyclopts.App, path: str) -> dict[Callable[..., object], str]:
    """Every command function under ``app``, each with its CLI path from ``path``.

    The walk is cyclopts' own surface: an app's default command, then each name it lists bar its
    help and version flags, looked up as the CLI does (which imports a command registered by
    import path). A function registered under several names keeps the first.

    Parameters
    ----------
    app
        The app to walk: a console script's root app, for paths as they are typed.
    path
        The path of ``app`` itself, which prefixes every other: the root app's name.

    Returns
    -------
    dict[Callable[..., object], str]
        Command function to path, as ``{fetch: "dd-scrape bls fetch"}``.
    """
    found: dict[Callable[..., object], str] = {}
    if app.default_command is not None:
        found[app.default_command] = path
    for key in app:
        if key not in app.help_flags and key not in app.version_flags:
            for command, name in commands(app[key], f"{path} {key}").items():
                found.setdefault(command, name)
    return found


class App(cyclopts.App):
    """cyclopts' ``App``, unchanged, plus ``step``."""

    def step[**P, R](self, command: Callable[P, R]) -> Callable[P, R]:
        """``command`` as a DBOS step, named by its CLI path from this app: ask the root app.

        The tree is walked as it stands at the call and nothing is registered with DBOS, so a step
        may be asked for before or after DBOS is constructed or launched. Called in a workflow, the
        step runs ``command`` checkpointed under that name; outside one, it is a plain call, which
        still needs DBOS constructed.

        Parameters
        ----------
        command
            A function registered as a command of this app or of a sub-app under it.

        Returns
        -------
        Callable[P, R]
            The step, taking and returning what ``command`` does.

        Raises
        ------
        KeyError
            ``command`` is not a command under this app.
        """
        name: str = commands(self, self.name[0])[command]
        from dbos import DBOS  # noqa: PLC0415  the one place duckify touches dbos

        def run(*args: P.args, **kwargs: P.kwargs) -> R:
            return DBOS.run_step({"name": name}, command, *args, **kwargs)

        return run
