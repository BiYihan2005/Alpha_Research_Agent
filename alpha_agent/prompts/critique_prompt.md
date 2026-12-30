# Critique

A research run has finished. Input JSON: `hypothesis`, `results` (formula, status, reason, failed checks), `fields`, `operators`.

Suggest at most 3 formulas worth testing next. Return a JSON list with `name`, `title`, `formula`, `logic`, where `logic` says which failed check the change addresses.

Rules

- Do not flip the sign of a formula just because its result was negative. That is a new hypothesis and the user must choose it.
- Do not tune windows to rescue a formula that failed out of sample.
- Refer only to numbers present in `results`.
- Return `[]` when the honest answer is to drop the idea.
