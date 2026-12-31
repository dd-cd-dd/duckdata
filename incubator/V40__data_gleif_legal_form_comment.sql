-- V37 said 9999 = none given; GLEIF's list says it is an entity without a separate legal form
-- (docs/knowledge-base/gleif/golden_copy/codes_and_identifiers.md).
comment on column lake.data.gleif.golden_copy.lei_entities.legal_form_code is
'ISO 20275 (ELF) code; 8888 = not in the list, 9999 = no separate legal form';
