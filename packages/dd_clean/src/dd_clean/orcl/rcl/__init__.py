"""The Register of Consultant Lobbyists: ``lake.raw.orcl.rcl`` to ``lake.data.orcl.rcl``.

Thirteen tables, declared by ``incubator/V32__data_orcl_rcl.sql``. ``_raw`` declares the raw tables
and ``_shared`` holds what several tables need: the finding of a registrant and of a client record
by name, what a firm's returns show, and the checks a column carries into every table that has it.
Each other module builds the tables of one publication:

- ``_registrants``: ``registrants``, ``register_editions``, ``officers``
- ``_returns``: ``returns``, ``return_clients``
- ``_clients``: ``clients``, ``client_page_registrants``
- ``_files``: ``quarterly_file_clients``, ``bulk_files``
- ``_accounts``: ``accounts_years``, ``civil_penalties``, ``accounts_documents``, ``accounts_pages``
"""
