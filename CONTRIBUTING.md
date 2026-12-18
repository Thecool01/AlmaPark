# Team development

Two developers work in one repository. Keep main runnable. Each task gets an issue and a short-lived branch. Avoid direct pushes to main after the initial scaffold.

## Start a task

    git switch main
    git pull --ff-only
    git switch -c feature/short-task-name

Work only on your task, then:

    python manage.py check
    python manage.py test
    git status
    git add <changed-files>
    git commit -m "feat: describe the change"
    git push -u origin HEAD

Open a Pull Request against main. The other teammate reviews it, tests it if needed, and merges. Link the issue with Closes #N. Use small PRs; coordinate migrations before editing the same models.

## Suggested ownership (confirm together)

| Area | Developer A (UI/UX) | Developer B (backend) |
| --- | --- | --- |
| Templates, CSS, JS, map and localisation | Lead | Review |
| Accounts, parking model, operator, reservations | Review | Lead |
| Search interface | Lead | Query/backend review |
| Tests and demo | Shared | Shared |
| SRS/SDD, diagrams and presentation | Shared | Shared |

## Definition of done

- The change matches a requirement and works locally.
- Role checks are server-side, not just hidden buttons.
- Inputs are validated; no secrets or real personal data are committed.
- Tests pass; changed schema has a migration.
- All new interface text uses translation tags or translation functions.
- README or documentation is updated if needed.
- PR has a teammate review.

## Git conventions

- Branches: feature/map, feature/reservations, fix/search, docs/uml.
- Commits: feat: ..., fix: ..., test: ..., docs: ...
- Never force-push shared main. Never commit .env, .venv, db.sqlite3 or private data.
