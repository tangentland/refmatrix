---
name: ch-test-gen
description: Generate tests following the project's test execution rules, mock governance, and its test tiers
argument-hint: [--file FILE] [--type unit|integration|e2e|contract|scenario] [--tier backend|ui-unit|ui-browser|e2e]
allowed-tools: [Task, Read, Write, Edit, Bash, Glob, Grep]
model: inherit
enabled: true
metadata:
  version: 1.2.0
  installed_from: "0.93.2+afd96ea5395a"
---

# Test Generator

Generate tests following the project's testing architecture, mock governance, and its
test-execution rules.

Whose tests these are (process v2): for a **feature**, RED's: its architect's, written with a
spec of about 8 RED rows or fewer, else a RED `ch-builder`'s. Each is seen failing at a commit without the fix, its E line in the summary, and
GREEN never changes it. For a **change** or a **bug fix**, the lead's brief names the test and
one `ch-builder` writes it and runs it once; there is no red run.

## Test Tiers

The tiers, their runners, file patterns and markers come from the `ch-builder` agent's
stack cells for the stacks this project uses, and from its project overlay; the run command comes
from the project profile's `#commands` (`.claude/PROJECT_PROFILE.md`). For each tier the change
needs:

- **Backend unit / integration** — mirrors the production source tree under the test root; shared
  setup in the runner's fixture mechanism; workflow tests and API response-shape tests carry the
  markers the stack cell names, and no new marker without registering it in the runner's config.
- **UI unit** — *if the project has a frontend* — pure component logic in a simulated DOM, browser
  APIs mocked as needed.
- **UI browser mode** — *if applicable* — real browser DOM, for components that need real DOM
  measurement, Canvas or layout. No simulated-DOM mocks.
- **E2E (full-stack)** — *if applicable* — runs against the full app. Authenticate via the real
  auth flow (dev-mode fallback), no mock auth. Required for new user workflows.

**Rules:**
- System-dependent tests MUST run — never `--ignore` them. If imports fail, the environment is
  broken: fix it as the project profile says rather than skipping tests.
- Capture every run's output to a log file, then read it.

## Mock Governance

Every mock in test code must be classified in `workflow/test_mock_registry.md`:

| Classification | Meaning | Lifetime |
|----------------|---------|----------|
| `external` | External library, platform API, third-party service | Permanent |
| `internal-active` | Internal subsystem with an existing implementation | **Must graduate** to real impl |
| `internal-pending` | Internal subsystem not yet built | Temporary until built |

**When generating tests:**
1. Check `workflow/test_mock_registry.md` — is the dependency already registered?
2. Mocking an external dep → register as `external`.
3. Mocking an internal subsystem → if a real impl exists in the production source, use it (or flag
   for graduation); otherwise register as `internal-pending` with a graduation target.
4. New auth-protected endpoints → MUST include a real-auth test (no dependency overrides).
5. New UI-facing API responses → MUST include a contract test (marked as the stack cell says).

## Execution

1. Read the target file(s) to understand the code.
2. Check existing tests — don't duplicate coverage.
3. Check `workflow/test_mock_registry.md` for existing classifications.
4. Generate tests following the tier rules above.
5. Register any new mocks.
6. Verify tests pass (capture the output to a log, as the project profile says).

## Output

- Write test files to the correct location for their tier.
- Update `workflow/test_mock_registry.md` if new mocks were introduced.
- Report test count and pass/fail status; flag any mock-governance violations found.
