# Backend packaging verification (Requirement 20.4)

Concern: the deployed Backend must contain every bundled Fixture file. The Fixture manifest is a `.json` file inside a namespace package, and setuptools ships only Python files unless told otherwise. `pyproject.toml` therefore lists the manifest under `[tool.setuptools.package-data]`.

## What was verified (2026-12-04, local macOS, isolated environments)

Method, outside the project environment:

1. Copy the source tree (without `.git`, `.venv`, `node_modules`, `frontend`) to a temporary folder.
2. Create a new virtual environment from the project's Python 3.12.16 and build a wheel with `pip wheel --no-deps` (build isolation downloads setuptools into a temporary build environment).
3. List the wheel. Install the pinned runtime and backend requirements and then the wheel with `--no-compile`, in a second clean environment, as the Render build command does.
4. From a different working directory, load the registry, import the Backend, and run the CLI from the installed package.

Results:

- The wheel contains `ghostproof/fixtures/payment_retry/ghostproof-fixture.json`, `payment/retry.py`, `tests_weak/test_retry.py` and `tests_improved/test_retry.py` (plus the package `__init__`), the engine modules, the Backend modules and the `ghostproof` console script.
- From the installed copy, the registry loaded `payment_retry` with **no exclusions** and no `__pycache__` was present. The Backend app had **6 routes** and served `payment_retry`.
- `ghostproof run payment_retry` from the installed package gave Evidence_Hash `31c51b18…cd1ecb`, and `ghostproof compare` against `evidence/recorded/payment_retry.json` printed `identical`.

## What was not verified

- The build on Render's Linux image. This ran on macOS. The first hosted deploy is the remaining check, and the human-reported hosted run at `0c2b723` (`docs/feasibility/gate-b-historical-observations-0c2b723.md`) is historical for an earlier revision.
- The registry ignores `__pycache__` directories so that bytecode written by `pip` or `compileall` cannot exclude the Fixture. The build uses `--no-compile` as well.
