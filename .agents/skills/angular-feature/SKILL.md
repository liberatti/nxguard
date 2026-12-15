---
name: angular-feature
description: Use when implementing or changing NXGuard Angular screens, components, routes, forms, frontend services, or API integrations.
---

# Implement an Angular feature

1. Read `.agents/rules/frontend-guidelines.md` and
   `.agents/rules/internationalization.md`. Inspect a sibling feature under
   `web/app/features/` before choosing component structure or Angular APIs.
2. Follow the feature-oriented structure and `kebab-case` naming conventions:
   - Place domain screens in `web/app/features/<domain>/` (`*-list`, `*-form`) and
     feature-only dialogs in `web/app/features/<domain>/dialogs/`.
   - Place components, pipes, and validators reused across multiple features or shell
     layouts in `web/app/shared/{components,pipes,validators}/`.
   - Keep singleton services in `web/app/services/` (one primary service per
     `kebab-case` file) and domain interfaces/DTOs in `web/app/models/`.
   - Use `app/...` path imports (`app/models/...`, `app/services/...`,
     `app/shared/...`, `app/features/...`) for cross-directory imports and align
     selectors (`app-<name>`) and `PascalCase` class names with folder/file names.
3. Register new or changed routes in `web/app/app.routes.ts` using lazy
   `loadComponent` and canonical plural `kebab-case` paths, keeping
   `web/assets/main.menu.json` synchronized (and preserving redirects if an existing
   route changes).
4. Keep frontend models aligned with API contracts. Preserve the local patterns for
   standalone components, Angular Material, RxJS, and `@ngx-translate/core`, and
   handle asynchronous loading, errors, empty states, and duplicate submissions
   consistently with the existing flow.
5. Translate visible text and keep `web/assets/i18n/en_US.json` and
   `web/assets/i18n/pt_BR.json` strictly synchronized and clean, pruning obsolete
   tags, unused components, unused services, and dead imports whenever elements are
   removed. Preserve accessibility, keyboard use, and responsive behavior. Ensure
   dialog action buttons are right-aligned (`align="end"`, `justify-content: flex-end`)
   and form fields maintain `floatLabel: 'always'` to prevent prefix icon collision.
6. Add focused tests only when the existing setup supports them. Run
   `npm run build` from `web/`; do not assume there is a test script.
7. Review the diff, report the checks performed, and note any validation limits.

Avoid new dependencies, global styles, or UX changes outside the requested scope.
