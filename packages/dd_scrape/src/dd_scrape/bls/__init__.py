"""BLS flat files (``time.series`` OEWS and CES; QCEW) into ``lake.raw.bls``.

Each database code has its own schema there, and is a dataset of its own: ``OE`` -> ``oews``,
``CE`` -> ``ces``, ``SM`` -> ``sae``, ``QCEW`` -> ``qcew``. OEWS history (the yearly
``oe.oesm<YY>all`` workbooks) is part of ``OE``.
"""

from collections.abc import Mapping
from typing import Final, Literal

from dd_scrape._dataset import Flags, ScrapeError, Source, checked, files, source
from dd_scrape._run import FAILURES, told
from dd_scrape.bls import _qcew as qcew
from dd_scrape.bls._ces import CE, SM
from dd_scrape.bls._common import TimeSeries, bls_table, effective_date, lacks
from dd_scrape.bls._oews import OE, Oews
from dd_scrape.bls._qcew import QCEW, Qcew

__all__ = [
    "CE",
    "OE",
    "QCEW",
    "SM",
    "SOURCE",
    "Name",
    "bls_table",
    "effective_date",
    "fresh",
    "qcew",
]

type Name = Literal["oews", "ces", "sae", "qcew"]

DATASETS: Final[Mapping[Name, TimeSeries | Oews | Qcew]] = {
    "oews": OE,
    "ces": CE,
    "sae": SM,
    "qcew": QCEW,
}
SOURCE: Final[Source] = source(
    "bls",
    "The US Bureau of Labor Statistics: jobs, wages and hours.",
    *(files(d, d.discover) for d in DATASETS.values()),
)


@SOURCE.app.command(step={"name": "bls.fresh"})
def fresh(dataset: Name, /) -> list[str]:
    """List the files that scrape --if-changed would land, one HEAD each; land nothing.

    They are a subset to scrape. Needs the dataset's raw files on this machine (pull raw).

    Parameters
    ----------
    dataset
        One of BLS's.
    """
    d = DATASETS[dataset]
    checked([SOURCE.datasets[dataset].landings], (), Flags(if_changed=True))
    try:
        return [name for name in d.parts(()) if lacks(d.facts.key, name, d.url(name))]
    except FAILURES as e:  # an HTTPError does not pickle, so no step records it
        raise ScrapeError(f"dd-scrape: {d.facts.key}: {told(e)}") from e
