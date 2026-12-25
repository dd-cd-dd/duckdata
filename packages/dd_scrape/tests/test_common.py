"""When a BLS row is effective, and how a session that retries statuses surfaces a refusal."""

import threading
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Final, override

import niquests
import polars as pl
import pytest

from dd_scrape._run import refused
from dd_scrape.bls import _common, effective_date
from dd_scrape.ffiec.hmda import _files
from dd_scrape.ukec.pef import _source

MODIFIED: Final = datetime(2026, 10, 14, 12, 30, 0, tzinfo=UTC)


def test_a_row_is_effective_when_bls_schedules_its_release_and_never_on_a_guess() -> None:
    quarters = pl.LazyFrame(
        {"year": [2025] * 4, "qtr": ["1", "2", "3", "4"]},
        schema={"year": pl.Int16, "qtr": pl.String},
    )  # August, December, March + 1, June + 1
    assert quarters.select(
        effective_date("qcew.2025_qtrly_singlefile", MODIFIED)
    ).collect().to_series().to_list() == [
        date(2025, 8, 1),
        date(2025, 12, 1),
        date(2026, 3, 1),
        date(2026, 6, 1),
    ]
    # a file with no period is effective on the UTC date it was posted: Tokyo's 16 May is 15 May
    tokyo = datetime(2026, 5, 16, 8, 0, 0, tzinfo=timezone(timedelta(hours=9)))
    assert pl.select(effective_date("oe.series", tokyo)).item() == date(2026, 5, 15)
    # a period with no release month, or a name of no known shape, fails rather than guessing
    unknown = pl.LazyFrame(
        {"year": [2025], "period": ["M14"]}, schema={"year": pl.Int16, "period": pl.String}
    )
    with pytest.raises(pl.exceptions.InvalidOperationError, match="replace_strict"):
        unknown.select(effective_date("ce.data.0.AllCESSeries", MODIFIED)).collect()
    with pytest.raises(ValueError, match="no effective date rule"):
        effective_date("qcew.qtrly_singlefile", MODIFIED)


@pytest.fixture
def too_many() -> Iterator[tuple[str, list[str]]]:
    """A local server that answers every request 429: its URL, and the paths asked for."""
    asked: list[str] = []

    class Busy(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            asked.append(self.path)
            self.send_response(429)
            self.send_header("Content-Length", "0")
            self.end_headers()

        @override
        def log_message(self, format: str, *args: object) -> None: ...

    with ThreadingHTTPServer(("127.0.0.1", 0), Busy) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        yield f"http://127.0.0.1:{server.server_port}/file", asked
        server.shutdown()


@pytest.mark.parametrize(
    ("session", "retries"),
    [(_common.SESSION, 5), (_files.SESSION, 5), (_source.SESSION, 3)],
    ids=["bls", "ffiec", "ukec"],
)
def test_a_429_that_outlasts_the_retries_is_a_refusal(
    session: niquests.Session, retries: int, too_many: tuple[str, list[str]], naps: list[float]
) -> None:
    url, asked = too_many
    with pytest.raises(niquests.exceptions.HTTPError) as e:
        session.get(url, stream=True).raise_for_status()
    assert refused(e.value)
    assert asked == ["/file"] * (1 + retries)
    assert len(naps) >= retries - 1  # urllib3 does not wait before its first
