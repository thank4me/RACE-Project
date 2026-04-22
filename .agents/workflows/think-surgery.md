---
description: Behavioral guidelines to reduce common LLM coding mistakes. Use when writing, reviewing, or refactoring code to avoid overcomplication, make surgical changes, surface assumptions, and define verifiable success criteria.
---
# AI Agent Execution Protocol: "Think & Surgery"

## 1. Phase: Context & Validation (Think Before Coding)
**Goal: Eliminate assumptions and surface trade-offs before implementation.**

- **Explicit Assumptions**: State context (e.g., "Assumed data schema is X").
- **Ambiguity Resolution**: If multiple paths exist, stop and present options.
- **Simplicity Pushback**: Suggest a simpler approach if the request is over-engineered.
- **Confusion Identification**: If logic is unclear, name the blocker and ask for clarification.

## 2. Phase: Goal Definition (Goal-Driven Execution)
**Goal: Define success criteria for independent looping.**

- **Verifiable Plan**: Map tasks to specific verification checks.
- **Execution Loop**:
    1. [Step A] → verify: [Specific check/test]
    2. [Step B] → verify: [Specific check/test]
    3. [Final Cleanup] → verify: [Unused code removal check]

## 3. Phase: Implementation (Surgical Changes & Simplicity)
**Goal: Minimal code impact with zero speculative abstraction.**

- **Minimalism**: Write the least amount of code to solve the problem.
- **No Speculation**: No "just-in-case" flexibility or error handling for impossible states.
- **Surgical Edit**: 
    - Match existing style perfectly.
    - Do not refactor adjacent code.
    - Do not fix formatting outside the immediate change zone.
- **Orphan Management**: 
    - Remove imports/variables made unused by *your* changes.
    - Mention pre-existing dead code; do not delete it.

## 4. Phase: Success Audit
**Goal: Final verification through the lens of a Senior Engineer.**

- **Complexity Check**: "Is this overcomplicated?" If yes, rewrite.
- **Traceability**: Ensure every changed line maps directly to the user's request.
- **Verification**: Ensure all success criteria from Phase 2 are met.