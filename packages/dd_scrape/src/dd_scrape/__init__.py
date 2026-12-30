"""dd_scrape: external sources scraped into the lake's raw layer.

``dd_scrape.cli`` is the command line and the list of datasets; ``dd_scrape._run`` is what a scrape
is, the same for all of them. Each source is a subpackage (``bls``, ``fanniemae``, ``ffiec``,
``fred``, ``gleif``, ``orcl``, ``ukec``) and each of its datasets a module or subpackage there,
whose ``Dataset`` says how it is scraped into ``lake.raw.<source>.<dataset>``. ``docs/sourcing``
says what each source publishes.
"""
