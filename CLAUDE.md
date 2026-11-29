## 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:
- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

## 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

## 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it - don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: Every changed line should trace directly to the user's request.

## 4. Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:
- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:
```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

---

**These guidelines are working if:** fewer unnecessary changes in diffs, fewer rewrites due to overcomplication, and clarifying questions come before implementation rather than after mistakes.

## Project
Scientific toolkit web app: calculators, visualizations, constants, and explanations.
Stack: Python, Django + HTMX, SymPy, NumPy/SciPy, Pint, Plotly.

## Commands
- Run: `DJANGO_DEBUG=1 python manage.py runserver` (production mode needs the variables in `.env.example`)
- Tests: `pytest`

## Structure
- `tools/<domain>/<tool>.py`: one tool per file (domains: math, physics, chemistry, units, stats, constants)
- Every tool registers itself in `tools/registry.py` and follows the same interface:
  inputs (with units) → compute() → result, steps, explanation, optional plot
- Templates and UI shared; never per-tool CSS

## Scientific correctness (highest priority)
- Physical constants come only from `scipy.constants` (CODATA). Never hardcode them. Show source + uncertainty.
- All physical quantities use Pint. Never strip or assume units silently.
- Prefer exact/symbolic results (SymPy); show numeric approximations with sensible significant figures.
- Every formula used is shown in the explanation, with variable definitions and units.
- State assumptions and valid ranges (e.g. "ideal gas", "non-relativistic").
- Reject invalid input (negative mass, division by zero) with a clear message; never return NaN or silent wrong answers.

## Testing
- Every tool has tests against known reference values (textbook examples, NIST, published tables).
- Include edge cases and unit conversions in tests.
- A tool isn't done until its tests pass.

## Explanations
- Plain language first, then the math. Short. Assume a curious student, not an expert.
- No invented facts or citations; if unsure, say so.

## UI
- Clean and minimal: Bootstrap, blue/grey/white/black; red/green only for meaning (errors, success).
- Every result shows: answer with units, formula used, steps, and optional plot.
- MathLive styling relies on ▢, --highlight-text and ML__selected; check visually after upgrading.
