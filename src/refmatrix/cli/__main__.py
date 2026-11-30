"""`python -m refmatrix.cli`: the package's entry, with one copy of the CLI in the process.

Task 29.5 (ADR 0006 #one-copy, plan-29 D24, bug-383): `cli.py` used to run as `__main__` under
`-m`, so `handoff`'s and `telemetry`'s import of `refmatrix.cli` loaded a second copy with its own
`_partition_override`. This file imports the package by its absolute name and calls its entry,
so the commands run in `refmatrix.cli` and an engine import of it returns the same module. The
fork-safety re-exec re-runs this file as a plain script (`sys.argv[0]`), with
`src/refmatrix/cli/` first on the import path: no member is named like a standard-library or
installed module (`tests/test_split_module.py::test_the_naming_check_names_a_stdlib_stem`)."""
from refmatrix.cli import cli_entry

if __name__ == "__main__":
    cli_entry()
