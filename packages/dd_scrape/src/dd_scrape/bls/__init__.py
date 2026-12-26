"""BLS flat files (``time.series`` OEWS and CES; QCEW) into ``lake.raw.bls``.

Each database code has its own schema there, and is a dataset of its own: ``OE`` -> ``oews``,
``CE`` -> ``ces``, ``SM`` -> ``sae``, ``QCEW`` -> ``qcew``. OEWS history (the yearly
``oe.oesm<YY>all`` workbooks) is part of ``OE``.
"""

from collections.abc import Callable, Mapping
from typing import Final, Literal

from dd_scrape._dataset import Dataset, ScrapeError, checked, source
from dd_scrape._run import FAILURES, told
from dd_scrape.bls import _oews as oews
from dd_scrape.bls import _qcew as qcew
from dd_scrape.bls._ces import CE, CES, SAE, SM
from dd_scrape.bls._common import bls_table, effective_date, lacks
from duckify import App

__all__ = [
    "CE",
    "DATASETS",
    "SM",
    "SOURCE",
    "Name",
    "bls_table",
    "effective_date",
    "fresh",
    "oews",
    "qcew",
]

type Name = Literal["oews", "ces", "sae", "qcew"]

DATASETS: Final[Mapping[Name, Dataset]] = {
    "oews": oews.OEWS,
    "ces": CES,
    "sae": SAE,
    "qcew": qcew.QCEW,
}
URLS: Final[Mapping[Name, Callable[[str], str]]] = {
    "oews": oews.url,
    "ces": CE.url,
    "sae": SM.url,
    "qcew": qcew.url,
}
"""Where each dataset's file of a name is."""
SOURCE: Final[App] = source(
    "bls", "The US Bureau of Labor Statistics: jobs, wages and hours.", *DATASETS.values()
)


@SOURCE.command(step={"name": "bls.fresh"})
def fresh(dataset: Name, /) -> list[str]:
    """List the files that scrape --if-changed would land, one HEAD each; land nothing.

    They are a subset to scrape. Needs the dataset's raw files on this machine (pull raw).

    Parameters
    ----------
    dataset
        One of BLS's.
    """
    d, url = DATASETS[dataset], URLS[dataset]
    [run] = checked([d], if_changed=True)
    try:
        names = [name for part in d.parts(run) for name in part.subset]
        return [name for name in names if lacks(d.key, name, url(name))]
    except FAILURES as e:  # an HTTPError does not pickle, so no step records it
        raise ScrapeError(f"dd-scrape: {d.key}: {told(e)}") from e
