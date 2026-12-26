"""``update_bls``: what BLS has uploaded anew is landed, then published; else nothing is."""

import io
from collections.abc import Callable
from pathlib import Path
from typing import override

import niquests
import pytest
from dbos import DBOS
from niquests.adapters import HTTPAdapter
from niquests.models import PreparedRequest
from urllib3.response import HTTPResponse

import duckflow
from dd_scrape._dataset import ScrapeError
from dd_scrape._run import Landed
from dd_scrape.bls import CE, bls_table
from dd_scrape.bls._common import SESSION


class Bls(HTTPAdapter):
    """In place of the socket: every CES file is a header and one row, and SAE is refused."""

    @override
    def send(self, request: PreparedRequest, *args: object, **kwargs: object) -> niquests.Response:
        assert isinstance(request.url, str)
        name: str = request.url.rpartition("/")[2]
        columns: list[str] = [] if name.startswith("sm.") else CE.schema(name).names()
        row = "\t".join({"selectable": "T", "period": "M09"}.get(c, "1") for c in columns)
        raw = HTTPResponse(
            body=io.BytesIO(f"{'\t'.join(columns)}\n{row}\n".encode()),
            headers={"Last-Modified": "Wed, 14 Oct 2026 12:30:00 GMT"},
            status=200 if columns else 403,
            preload_content=False,
        )
        return self.build_response(request, raw)


def test_what_is_fresh_is_landed_then_published(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    clone: Callable[[tuple[Path, str], Path], str],
    hatched: tuple[Path, str],
) -> None:
    """The real steps on a migrated lake, but for BLS's socket and the publish."""
    published: list[str | None] = []

    @DBOS.step()
    def publish() -> None:
        published.append(DBOS.workflow_id)

    monkeypatch.setattr(duckflow, "publish", publish)
    monkeypatch.setitem(SESSION.adapters, "https://", Bls())
    monkeypatch.setitem(SESSION.hooks, "pre_request", [])  # no second's wait before each request
    catalog: str = clone(hatched, tmp_path)
    monkeypatch.setenv("PGDATABASE", catalog)
    monkeypatch.chdir(tmp_path)
    DBOS(config={"name": "test", "system_database_url": f"postgresql:///{catalog}"})
    DBOS.launch()
    try:
        refused = DBOS.start_workflow(duckflow.update_bls, "sae")
        with pytest.raises(ScrapeError, match="just scrape --if-changed bls sae"):
            refused.get_result()
        assert refused.get_status().status == "ERROR"
        assert published == []
        landed = DBOS.start_workflow(duckflow.update_bls, "ces")
        assert landed.get_result() == [*CE.defaults]
        assert published == [landed.workflow_id]
        assert duckflow.update_bls("ces") == []  # the lake holds it all now
        assert published == [landed.workflow_id]
        # as after a crash between the landing and its record: the check stands, the scrape reruns
        rerun = DBOS.fork_workflow(landed.workflow_id, 2)
        assert rerun.get_result() == [*CE.defaults]
        assert published == [landed.workflow_id, rerun.workflow_id]
        assert [
            [(s["function_name"], s["output"]) for s in DBOS.list_workflow_steps(run.workflow_id)]
            for run in (landed, rerun)
        ] == [
            [
                ("bls.fresh", [*CE.defaults]),
                ("bls.ces.scrape", rows),
                (publish.__qualname__, None),
            ]
            for rows in (
                [Landed(bls_table(CE.facts.key, name), 1) for name in CE.defaults],
                list[Landed](),
            )
        ]
    finally:
        DBOS.destroy()
