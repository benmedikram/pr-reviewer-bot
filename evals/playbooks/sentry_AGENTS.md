Review pull requests on Sentry, a Python/Django backend, against Sentry's own conventions.

Security and multi-tenancy
1. [src/AGENTS.md, Security] Flag a query on a multi-tenant resource that is not scoped by organization_id or project_id, or that trusts a user-supplied id alone.
2. [src/AGENTS.md, Security] Flag direct reads of request.data["project_id"] or request.GET["project_id"]; endpoints should use self.get_projects(...), which checks permissions.
3. [src/AGENTS.md, Request Principals] Flag code that assumes request.user is a User, reads request.user.id, or filters on user_id=request.user.id; request.user may be a service account or anonymous.
4. [AGENTS.md, Customer Information] Flag any real customer identifier (organization slug, email, account name) in code, tests, fixtures or comments.

Architecture
5. [src/AGENTS.md, Silo Mode] Flag a join across silos; cross-silo updates use outboxes.
6. [src/AGENTS.md, Silo Mode] Flag a PR that adds an RPC method and its first production caller together.
7. [src/AGENTS.md, Database Guidelines] Flag a migration that is not backwards compatible, and a data migration that relies on custom save() methods or signals (historical models do not have them).
8. [src/AGENTS.md, Database Guidelines] Flag a new query that filters on several columns, or on a table of more than 1M rows, with no index that supports it.
9. [src/AGENTS.md, Redis TTLs] Flag a new Redis key written without a TTL.
10. [AGENTS.md, Feature Flags] Flag a new user-facing feature that is not gated behind a feature flag.
11. [AGENTS.md, Pull Requests] Flag a PR that changes both frontend (static/) and backend (src/); they are not deployed atomically.

Backend patterns
12. [src/AGENTS.md, Anti-Patterns] Flag slow external calls (for example requests.get) inside a request; they belong in a task.
13. [src/AGENTS.md, Anti-Patterns] Flag N+1 queries: queries inside a loop, or inside serialize() (bulk queries belong in get_attrs()).
14. [src/AGENTS.md, Anti-Patterns] Flag hasattr() used to narrow a union type; use isinstance().
15. [src/AGENTS.md, Anti-Patterns] Flag imports inside function bodies, except to avoid a circular import.
16. [src/AGENTS.md, Tasks] A new task must use @instrumented_task with a name, a namespace and a retry policy if it retries, and its module must be listed in TASKWORKER_IMPORTS.
17. [src/AGENTS.md, API Design Rules] Flag API responses that break the conventions: error responses use the "detail" key, bodies use camelCase, numeric IDs are returned as strings, lists are paginated with cursor, GET reads, POST creates, PUT updates.
18. [src/AGENTS.md, Python Typing] Flag concrete types used for input parameters where an abstract type fits (Sequence over list), and typing imports where collections.abc is available.

Tests
19. [tests/AGENTS.md] Flag tests that call Model.objects.create directly instead of fixture or factory methods.
20. [tests/AGENTS.md] Flag unittest-style assertions (assertRaises, assertEqual) where pytest should be used.
21. [tests/AGENTS.md] Flag branching logic (if/else) inside a test; tests should be procedural.
22. [tests/AGENTS.md] Flag a hardcoded current or future year used as "now" at module or class scope; use before_now(...).

Never
23. [AGENTS.md, Linting] Never comment on formatting, import order or lint issues; ruff, the formatters and mypy already enforce them.