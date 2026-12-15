# Engineering standards (mandatory)

Provided by the project owner on 15 Dec 2026. Every change must follow them.

## Architectural principles
- Backend-driven architecture is mandatory.
- The backend owns all authoritative business logic.
- Frontend and mobile applications are thin clients.
- Business rules must have a single authoritative owner.
- Business behaviour must remain independent of UI technology.
- All business operations must be accessible through appropriate backend interfaces.
- Business rules must be independently testable.

## Frontend standards
- UI components handle presentation and interaction.
- Do not implement authoritative business calculations.
- Do not hardcode business configuration.
- Do not directly access application databases.
- Do not independently enforce business permissions.
- Client-side validations are for user experience.
- Consume backend-provided business decisions.

## Backend standards
- Controllers handle transport concerns.
- Application services coordinate use cases.
- Domain modules implement business rules.
- Repositories handle persistence.
- Independently validate all incoming business data.
- Enforce permissions on the server.
- Manage transactional consistency.
- Keep business rules independent of UI frameworks.

## API standards
- Maintain explicit request and response schemas.
- Use consistent error structures.
- Document public API contracts.
- Maintain backward compatibility where required.
- Define pagination for large collections.
- Define idempotency for relevant business operations.
- Maintain API contract tests.

## Database standards
- All schema changes require migrations.
- Enforce appropriate database constraints.
- Use appropriate monetary data types.
- Define transaction boundaries.
- Maintain referential integrity.
- Document indexes and their intended query patterns.
- Avoid destructive migrations without a reviewed data migration and recovery plan.

## Testing standards
- Every critical business rule requires automated tests.
- Every critical workflow requires integration tests.
- Every API requires appropriate contract validation.
- Every defect fix requires a regression test where practical.
- UI changes must preserve business behaviour.

## Development governance
- Identify requirement conflicts before coding.
- Document significant architectural decisions.
- Do not introduce unnecessary dependencies.
- Do not change unrelated modules.
- Do not silently change existing API contracts.
- Do not silently change database schemas.
- Report architectural violations encountered during work.
