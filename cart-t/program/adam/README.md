# ADaM execution

After ODM preparation and SDTM execution, run:

```bash
.venv/bin/python cart-t/program/adam/run.py
```

The runner executes `spec/yamaa/project.yaml`, section `adam`, in yamaa.
Each dataset has its own executable YAML under `spec/yamaa/adam/`.
ADSL is the shared source for subject attributes and population flags.
Other ADaM datasets read only SDTM and ADSL; no raw-data shortcut or
archived analysis output is used.

Native yamaa `copy` entries inherit types, labels and content metadata from
the linked SDTM/ADSL producer. Study-specific derivations stay explicit.
The export and audit programs use the engine's resolved specification;
they do not expand inheritance or interpret clinical YAML themselves.

Use the full runner, `cart-t/program/run.py`, to refresh datasets,
Define-XML and quality evidence.
