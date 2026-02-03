# AGENTS.md
# Guidance for coding agents working in this repo.

# Project overview
- Purpose: Telegram bot for lead qualification with AI (Groq) and async SQLite.
- Entry point: `main.py` (starts aiogram polling and DB init).
- Core flow:
  - `bot_handlers.py` orchestrates message handling and lead updates.
  - `ai_chat.py` builds prompts, calls Groq, extracts tags.
  - `database.py` async SQLAlchemy models and queries.
  - `utils.py` helpers (tag removal, typing delay, quiet hours).

# Workspace rules
- No Cursor rules found: `.cursor/rules/` and `.cursorrules` are absent.
- No Copilot rules found: `.github/copilot-instructions.md` is absent.

# Setup
- Python: 3.11+ (see `README.md`).
- Install deps: `pip install -r requirements.txt`.
- Env file: copy `.env.example` to `.env` and set tokens/IDs.
- DB: SQLite file `bot_database.db` created at runtime.

# Run commands
- Start bot: `python main.py`.
- Windows example: same command (project is OS-agnostic).

# Local data files
- `.env` contains secrets; never commit or paste its contents.
- `bot_database.db` is created at runtime; do not version it.
- Conversation exports are temporary; keep filenames simple ASCII.

# Build / lint / test commands
- Build step: none (pure Python runtime).
- Lint: not configured in repo.
- Format: not configured in repo.
- Tests: not configured in repo.

# Single test command (if you add pytest)
- Run one test: `pytest path/to/test_file.py::test_name`.
- Run one test module: `pytest path/to/test_file.py`.
- If you add tools, document them here and in `README.md`.

# Coding style (match existing patterns)

## Python version and typing
- Use Python 3.11+ syntax.
- Add type hints for public functions and complex data structures.
- Prefer `Optional[T]` for nullable fields and return values.
- Use `List`, `Dict` typing where already used; be consistent.

## Imports
- Group imports: standard library, third-party, local modules.
- Keep one blank line between groups.
- Avoid unused imports; remove when refactoring.
- Prefer absolute imports within repo (no relative imports used here).

## Formatting
- Follow PEP 8 line length heuristics; keep lines readable.
- Use 4 spaces indentation.
- Keep docstrings in triple quotes and in Russian if touching existing docs.
- Keep string quotes consistent within a file (current files use single quotes rarely; double quotes common).

## Naming
- Modules: lowercase snake_case (already used).
- Functions: snake_case (async where needed).
- Classes: CapWords (e.g., `Lead`, `Message`).
- Constants: UPPER_SNAKE_CASE (e.g., `SYSTEM_PROMPT`).
- Use descriptive names for bot messages and prompt blocks.

## Async and IO
- All DB operations are async; always `await` DB calls.
- Avoid blocking calls inside handlers; use async APIs when possible.
- Use aiogram async patterns (`Router`, `Dispatcher`, `Bot`).
- Keep long tasks out of handler body; batch with `asyncio.create_task` if needed.

## Error handling
- Prefer explicit try/except around external calls (Groq API, bot send).
- Return user-safe fallback messages on failures.
- Keep logs concise and actionable.
- Use `logging` for app-level events; existing code uses `print` in some paths.
  - If you touch those areas, consider migrating to logger for consistency.
- Avoid swallowing exceptions; include context in logs (lead id, user id).
- In handlers, prefer safe fallback responses over raising.

## Data and validation
- Settings are loaded via `pydantic_settings` in `config.py`.
- Treat `.env` as local-only; never commit secrets.
- Do not hardcode tokens or IDs; add new config fields to `Settings`.
- Keep settings names in UPPER_SNAKE_CASE to match env vars.
- Use `Field(..., description=...)` for required settings.

## Database usage
- Models: `Lead` and `Message` in `database.py`.
- Use `AsyncSessionLocal` and `select` queries.
- Update data via `update_lead_info` to keep timestamps consistent.
- Do not block event loop with sync SQLAlchemy engine calls.
- Keep DB access inside `async with AsyncSessionLocal()` scopes.
- Avoid returning ORM objects across event loop boundaries.

## Bot behavior conventions
- `SYSTEM_PROMPT` drives AI behavior; keep hidden tags `[NAME: ...]` etc.
- After AI response, strip tags before sending user message.
- Maintain human-like typing delay via `get_random_typing_delay()`.
- Respect quiet hours in owner notifications (`is_quiet_hours()`).
- Rate limiting uses in-memory dicts; avoid expensive global state changes.
- Preserve batching behavior: collect message bursts before AI call.
- Keep tag regexes tight; avoid matching user-visible brackets.

## Strings and localization
- Most user-facing text is Russian; keep same language tone.
- For new user messages, match style: short sentences, friendly, 1-2 emojis.
- For owner notifications, keep HTML tags consistent (`parse_mode="HTML"`).
- Avoid mixing HTML with Markdown in bot sends.

## File-level notes
- `main.py`: startup and polling; keep minimal and stable.
- `bot_handlers.py`: central handler logic; add new commands here.
- `ai_chat.py`: Groq API calls and parsing; keep extraction regexes tight.
- `database.py`: async ORM; avoid sync DB calls in handlers.
- `utils.py`: helper functions only; no side effects.

## AI prompt and tags
- Do not expose hidden tags to the user.
- If you change tags, update regexes in `ai_chat.py` and removal in `utils.py`.
- Keep the prompt in Russian and aligned with lead qualification flow.

## Rate limiting and batching
- `user_message_times` is in-memory; do not persist to DB.
- When changing limits, update `.env.example` and `Settings` defaults.
- Keep `BATCH_WAIT_TIME` small to avoid long user waits.

# Quality checklist for changes
- No secrets committed (check `.env`, tokens, API keys).
- Async correctness (no blocking IO in handlers).
- Maintain AI tag extraction behavior and tag removal.
- Update `README.md` if you add new dependencies or commands.
- If you add tests or linting, document commands here and in README.
- If you modify prompts or flows, sanity-check with a short manual run.

# Suggested future tooling (optional)
- Lint/format: `ruff` or `black`.
- Tests: `pytest` + `pytest-asyncio` for async handlers/DB.
- Type check: `mypy` or `pyright`.

# Notes for agents
- This repo is small; read the key files before large refactors.
- Do not delete or rewrite `SYSTEM_PROMPT` unless explicitly requested.
- Prefer minimal changes that preserve existing runtime behavior.
