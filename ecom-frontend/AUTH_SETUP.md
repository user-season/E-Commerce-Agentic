# NAOH — Authentication demo patch

## Available URLs

- `/auth/login` — Demo login with `demo@naoh.shop` / `Naoh12345!`
- `/auth/register` — Validates form and creates a temporary browser-only profile.
- `/auth/forgot-password` — UI preview only (does NOT send email).
- `/checkout` — Requires a demo session; returns to checkout after signing in / signing up.

## Important security notes

These are **frontend demo pages, not a production authentication service**.

- Login accepts **only** the public demo credentials listed above.
- Registration only creates a profile in `sessionStorage`; no real account or password is saved.
- Google sign-in button displays a notice and does not authenticate via Google.
- The forgot-password form does not send any email.
- Email verification, phone OTP, user database, refresh tokens and FastAPI backend endpoints are not implemented.
- Browser-side session checks do not protect APIs. Configure secure httpOnly cookie-based sessions / backend authorization before production.

## Integration

This package updates only these existing files:

- `src/app/router.tsx`
- `src/app/layouts/StorefrontLayout.tsx`
- `src/components/layout/Header.tsx`
- `src/main.tsx`

All other files in this patch are newly added. Copy the `src` and `tests` folders into the NAOH project. Do not remove unchanged files.

Run:

```bash
npm install
npm run dev
npm run typecheck
npm test
```

No additional dependencies are necessary.
