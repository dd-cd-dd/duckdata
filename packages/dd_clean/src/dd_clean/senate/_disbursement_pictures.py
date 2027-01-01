"""The pages of the typeset reports that are pictures, typed by a person.

The summary of appropriations is a picture in five reports, in a broken font in S. Doc. 115-5 and
without its titles on a page of 115-6, and one page of S. Doc. 118-8 has its letters drawn as
shapes. Each is in ``_disbursement_pictures.txt`` once, and ``typed`` gives it as the runs of text
the page would have, so that ``_disbursement_reader`` reads and adds it up as any other.

A page to add is one that ``parsed_documents.unread_text`` calls a picture: open it, type it below
a line ``== <package> <page of the PDF>``, and raise ``PARSER``. A blank page has that line only.

- An appropriation is its number and title. Below it each funding year has a line, a ``|`` and the
  printed figures from left to right, 0 for 0.00: six, or seven where receipts are printed.
- On any other page a line of print is a line that begins with ``@``, each text of it after how far
  across the page it stands, ``;`` between them, and ``*`` before a bold one.

What is typed has to add up: each line of a summary by itself, and all to the printed total. In
118-8 the lines come to the sum on the next page.
"""

from collections import defaultdict
from pathlib import Path
from typing import Final

from dd_clean.senate._typeset_pages import Run

APART: Final = 20.0
"""Between two lines and two texts of a typed page, in points: more than any rule of the reader."""


def typed(package_id: str) -> dict[int, list[Run]]:
    """The typed pages of a report, by page of its PDF."""
    pages: defaultdict[int, list[Run]] = defaultdict(list)
    runs: list[Run] = []  # of a page of another report, and not kept
    for n, line in enumerate(Path(__file__).with_suffix(".txt").read_text().splitlines()):
        top: float = n * APART
        match line[:2], line.partition(" | "):
            case "==", _:
                _, of, page_no = line.split()
                runs = pages[int(page_no)] if of == package_id else []
            case "@ ", _:
                for cell in line[2:].split("; "):
                    left, _, text = cell.partition(" ")
                    bold: bool = text.startswith("*")
                    runs.append(
                        Run(top, float(left), float(left) + 1, text.removeprefix("*"), bold)
                    )
            case "# ", _:
                pass
            case _, (year, "", ""):
                if not runs:
                    runs += [
                        Run(top - 2 * APART, 0, 1, "APPROPRIATION TITLE", bold=True),
                        Run(top - 2 * APART, APART, APART + 1, "BALANCE AS OF", bold=True),
                    ]
                number, _, title = year.partition(" ")
                runs += [
                    Run(top, 0, 1, number, bold=True),
                    Run(top, APART, APART + 1, title, bold=True),
                ]
            case _, (year, _, figures):
                runs += [
                    Run(top, i * APART, i * APART + 1, "0.00" if text == "0" else text, bold=False)
                    for i, text in enumerate([year, *figures.split()])
                ]
    return dict(pages)
