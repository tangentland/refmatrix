// The rmx build this mod is released with (task 24.5 R5, R7). The status line compares it with
// the store's `identity.json` version (`vX≠vY`) and `health.modVersion` carries it. It must equal
// `pyproject.toml`'s version and `.claude-plugin/plugin.json`'s: tests/test_mod_gates.py
// `test_the_mod_version_is_the_release_version` fails when one of the three is bumped alone.
export const MOD_VERSION = '0.91.0'
