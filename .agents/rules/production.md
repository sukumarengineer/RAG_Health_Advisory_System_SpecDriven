---
activation: always_on
---

# Production Engineering Standards

## 1. File & Function Sizing
- Keep every source file under 500 lines. If an edit pushes a file past 500 lines, refactor it into smaller, single-responsibility modules first.
- Keep individual functions under 50 lines with a maximum nesting depth of 3 levels.

## 2. Type Safety & Validation
- Never use `any` or suppress compiler type errors.
- Validate all external inputs, environment variables, and API responses at system boundaries using strict schemas.

## 3. Error Handling & Logging
- Never leave `catch` blocks empty. Always handle, wrap, or rethrow errors with contextual metadata.
- Use the project's structured logger instead of `console.log` or `print`.

## 4. Architecture & Dependencies
- Respect strict layer boundaries: UI -> Services -> Repositories. Never call database clients directly from controllers or UI components.
- Check existing dependencies before installing new packages. Prefer native language features over new third-party libraries.

## 5. Verification
- Write unit tests for all new business logic and edge cases.
- Run the project's type-checker, linter, and test suite to verify zero regressions before finishing any task.
