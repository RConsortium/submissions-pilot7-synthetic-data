# Retained CDISC Define-XML schemas

These unmodified Define-XML 2.0 and 2.1 schema files and their MIT license are
retained from the yamaa 1.0.0 source (`yamaa-v1.0.0`, `rust/tests/schemas/`),
because the PyPI package does not include them. The upstream source is
[CDISC data-definition-engine](https://github.com/cdisc-org/data-definition-engine/tree/924e5a9ec2a4e77bd8f6280f83066bf9f7d37e50/schemas).

The ODM imports use the local `odm/1.3.2/` schemas. XML validation needs no
network access.
Passing these schemas establishes XML structure, not clinical correctness,
controlled terminology conformance, submission completeness, or agency acceptance.
