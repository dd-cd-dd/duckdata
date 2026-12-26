"""dd_scrape: external sources scraped into the lake's raw layer.

``dd_scrape.cli`` is the root app and the list of sources; ``dd_scrape._dataset`` is what a source
and a dataset are, and ``dd_scrape._run`` what their commands pass on. Each source is a subpackage
(``bls``, ``fanniemae``, ``ffiec``, ``fred``, ``orcl``, ``ukec``) with a ``SOURCE``, and each of its
datasets an object in a module or subpackage there, which has the members of ``_dataset.Dataset``
and scrapes into ``lake.raw.<source>.<dataset>``. ``docs/sourcing`` says what each source publishes.
"""
