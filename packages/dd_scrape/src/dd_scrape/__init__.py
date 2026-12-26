"""dd_scrape: external sources scraped into the lake's raw layer.

``dd_scrape.cli`` is the root app; ``dd_scrape._dataset`` is what a command and a dataset are, and
``dd_scrape._run`` what the commands pass on. Each source is a subpackage (``bls``, ``fanniemae``,
``ffiec``, ``fred``, ``orcl``, ``ukec``) with a ``SOURCE``, its app, and each of its datasets a
``_dataset.Dataset`` in a module or subpackage there, whose commands scrape into
``lake.raw.<source>.<dataset>``. ``docs/sourcing`` says what each source publishes.
"""
