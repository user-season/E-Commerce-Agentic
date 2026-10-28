# NAOH backend conventions

When changing this backend, follow the official FastAPI skill and PostgreSQL best practices described in README.md. To optionally install skills into an agent project, review their source first:

```bash
npx skills add https://github.com/fastapi/fastapi --skill fastapi
npx skills add https://github.com/supabase/agent-skills --skill supabase-postgres-best-practices
npx skills add https://github.com/rebyteai-template/rebyte-skills --skill fastapi-backend-template
```

- Router: HTTP translation, dependency injection, response model; no complex business logic.
- Service: business rules, authorization decisions, transactional workflows.
- Repository: database reads, safe filtering, pagination, and locking patterns.
- Model: SQLAlchemy tables; Schema: Pydantic input/output; never return a database model containing password hashes.
- Each migration is reviewed; do not use create_all at application startup.
- Non-idempotent side effects require transactions and idempotency keys.
- Add both positive and negative authorization tests for new endpoints.
- Keep all user-controlled inputs validated; use least-privilege access and no secrets in git.
- Avoid promising full gateway/OTP/OAuth flows until verified with providers.
