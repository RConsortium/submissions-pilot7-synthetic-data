# Define-XML review packages

The yamaa project generates `cart-t/data/sdtm/define.xml` and
`cart-t/data/adam/define.xml`. Each stays beside the XPT files its dataset
leaves reference. Moving a copy here would break those relative links.
This folder documents the definitions.

The definitions use the native yamaa reproduced profile, Define-XML 2.0,
and `context: Other`. They declare the archived study's target SDTMIG 3.3 /
ADaMIG 1.3 metadata and are **not a data-conformance certification**.
Required-but-missing data are reported separately in the review queries.
Native historical composition does not publish transport; ReadStat writes
the separate review XPT files and checks every value, label and width.

The full runner checks both definitions with lxml against
`.github/schemas/cdisc/define/2.0/define2-0-0.xsd`, checks all relative dataset
links, and fails on an error. Schema validity is distinct from guide conformance,
reference metadata agreement and human statistical approval.

The pilot studies validate against the same schema files, whose source and
license are in `.github/schemas/cdisc/`. Validation disables network imports.
yamaa composes the XML and lxml provides an independent parser/validator.
