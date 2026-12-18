<!-- LOVABLE:BEGIN -->
> [!IMPORTANT]
> This project is connected to [Lovable](https://lovable.dev). Avoid rewriting
> published git history — force pushing, or rebasing/amending/squashing commits
> that are already pushed — as it rewrites history on Lovable's side and the
> user will likely lose their project history.
>
> Commits you push to the connected branch sync back to Lovable and show up in
> the editor, so keep the branch in a working state.
<!-- LOVABLE:END -->

- All data access goes through `src/lib/api.ts` (mock now, FastAPI later); UI never imports mock data for mutations — use `actions` in `src/lib/store.ts`. Why: backend swap without UI rewrites.
- Authenticated app pages live under `src/routes/app.*.tsx` inside the shared `AppShell`. Why: consistent navigation.
