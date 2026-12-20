# Trip planning workflow skill

## Purpose
Create a practical Chinese itinerary from a user's destination, dates, group size, per-person budget, preferences, and constraints.

## Workflow
1. Run the local budget tool and pass its category estimates to the planner.
2. The planner must produce a day-by-day draft with morning, afternoon, evening, food, and transport suggestions.
3. Hand the complete draft and original constraints to the review agent.
4. The reviewer must return a revised plan and explain the main changes.
5. Run the deterministic completeness evaluator and show its checks. Do not describe these checks as fact verification.

## Safety and quality
- Never invent confirmed opening hours, ticket prices, or travel durations.
- Label uncertain venue details for user verification.
- Keep budget estimates clearly marked as estimates.
- Preserve accessibility, dietary, pacing, and other user constraints.
- If an agent returns empty text or errors, surface the failure; never silently replace it with a fabricated plan.
