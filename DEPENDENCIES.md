# Third-party dependency audit

This branch ships two Databricks Apps and a set of jobs, deployed straight from files:

- **`src/`**: the retention-review app, the shared `telcompany_core` library and the job scripts. Python dependencies are pinned in `src/requirements.txt`.
- **`mock_salesforce/`**: the mock Salesforce sandbox app. Python dependencies are pinned in `mock_salesforce/requirements.txt`.

Python packages are installed from PyPI at deploy time; none is vendored. **Each app's `__dist__/` folder holds a prebuilt frontend bundle** that includes compiled code from the npm *runtime* packages listed below. *Build* packages were used only to produce the bundle and are not shipped. Versions below are the pinned or resolved versions.

**License summary.** All direct dependencies are permissive (MIT / BSD-3-Clause / ISC / Apache-2.0) **except `psycopg` and `psycopg-pool`, which are LGPL-3.0**. They are used unmodified as dynamically installed libraries, not copied or modified in this repository.

> **Reproduce.** Python: `pip install -r <app>/requirements.txt pip-licenses && pip-licenses`. Frontend: on `main`, `npx license-checker --summary` inside each app folder after `bun install`.

## src/ (retention-review app + shared library): Python

| Package | Constraint | Resolved | License |
|---|---|---|---|
| `fastapi` | `>=0.119.0` | 0.162.5 | MIT |
| `pydantic-settings` | `>=2.11.0` | 2.16.2 | MIT |
| `uvicorn` | `>=0.37.0` | 0.54.0 | BSD-3-Clause |
| `databricks-sdk` | `>=0.81.0` | 0.167.0 | Apache-2.0 |
| `langgraph` | `>=1.0` | 1.2.21 | MIT |
| `langgraph-checkpoint-postgres` | `>=3.0` | 3.2.0 | MIT |
| `databricks-langchain` | `>=0.8` | 0.22.0 | Apache-2.0 |
| `mlflow` | `>=3.4` | 3.18.0 | Apache-2.0 |
| `psycopg` | `[binary]>=3.2` | 3.3.9 | LGPL-3.0-only |
| `psycopg-pool` | `>=3.2` | 3.3.3 | LGPL-3.0-only |

## mock_salesforce/: Python

| Package | Constraint | Resolved | License |
|---|---|---|---|
| `fastapi` | `>=0.119.0` | 0.162.5 | MIT |
| `pydantic-settings` | `>=2.11.0` | 2.16.2 | MIT |
| `uvicorn` | `>=0.37.0` | 0.54.0 | BSD-3-Clause |
| `databricks-sdk` | `>=0.81.0` | 0.167.0 | Apache-2.0 |
| `python-multipart` | `>=0.0.9` | 0.0.33 | Apache-2.0 |
| `psycopg` | `[binary]>=3.2` | 3.3.9 | LGPL-3.0-only |
| `psycopg-pool` | `>=3.2` | 3.3.3 | LGPL-3.0-only |

## telcompany_core (shared library, also used by the jobs): Python

| Package | Constraint | Resolved | License |
|---|---|---|---|
| `databricks-sdk` | `>=0.81.0` | 0.167.0 | Apache-2.0 |
| `psycopg` | `[binary]>=3.2` | 3.3.9 | LGPL-3.0-only |
| `psycopg-pool` | `>=3.2` | 3.3.3 | LGPL-3.0-only |
| `requests` | `>=2.31` | 2.34.2 | Apache-2.0 |

## Jobs (serverless environment, `resources/jobs.yml`)

| Package | Constraint | License |
|---|---|---|
| `scikit-learn` | `==1.5.2` | BSD-3-Clause |
| `mlflow[databricks]` | `>=3.4` | Apache-2.0 |
| `databricks-sdk` | `>=0.81.0` | Apache-2.0 |
| `psycopg[binary]` / `psycopg-pool` | `>=3.2` | LGPL-3.0 |

## retention-review prebuilt UI (npm)

| Package | Type | Resolved | License |
|---|---|---|---|
| `@radix-ui/react-avatar` | runtime | 1.1.11 | MIT |
| `@radix-ui/react-dialog` | runtime | 1.1.15 | MIT |
| `@radix-ui/react-separator` | runtime | 1.1.8 | MIT |
| `@radix-ui/react-slot` | runtime | 1.5.0 | MIT |
| `@radix-ui/react-tooltip` | runtime | 1.2.8 | MIT |
| `@tanstack/react-query` | runtime | 5.90.16 | MIT |
| `@tanstack/react-router` | runtime | 1.145.7 | MIT |
| `axios` | runtime | 1.13.2 | MIT |
| `class-variance-authority` | runtime | 0.7.1 | Apache-2.0 |
| `clsx` | runtime | 2.1.1 | MIT |
| `lucide-react` | runtime | 0.562.0 | ISC |
| `motion` | runtime | 12.24.10 | MIT |
| `react` | runtime | 19.2.3 | MIT |
| `react-dom` | runtime | 19.2.3 | MIT |
| `react-error-boundary` | runtime | 6.0.2 | MIT |
| `sonner` | runtime | 2.0.7 | MIT |
| `tailwind-merge` | runtime | 3.4.0 | MIT |
| `tw-animate-css` | runtime | 1.4.0 | MIT |
| `@opentelemetry/api-logs` | build | 0.223.0 | Apache-2.0 |
| `@opentelemetry/exporter-logs-otlp-http` | build | 0.301.2 | Apache-2.0 |
| `@opentelemetry/resources` | build | 3.1.1 | Apache-2.0 |
| `@opentelemetry/sdk-logs` | build | 3.1.1 | Apache-2.0 |
| `@tailwindcss/vite` | build | 4.3.5 | MIT |
| `@tanstack/router-generator` | build | 1.168.0 | MIT |
| `@tanstack/router-plugin` | build | 1.169.0 | MIT |
| `@types/node` | build | 25.0.3 | MIT |
| `@types/react` | build | 19.2.7 | MIT |
| `@types/react-dom` | build | 19.2.3 | MIT |
| `@vitejs/plugin-react` | build | 6.3.0 | MIT |
| `smol-toml` | build | 1.6.0 | BSD-3-Clause |
| `typescript` | build | 5.9.3 | Apache-2.0 |
| `vite` | build | 8.3.8 | MIT |

## mock Salesforce prebuilt UI (npm)

| Package | Type | Resolved | License |
|---|---|---|---|
| `@radix-ui/react-avatar` | runtime | 1.1.11 | MIT |
| `@radix-ui/react-dialog` | runtime | 1.1.15 | MIT |
| `@radix-ui/react-separator` | runtime | 1.1.8 | MIT |
| `@radix-ui/react-slot` | runtime | 1.5.0 | MIT |
| `@radix-ui/react-tooltip` | runtime | 1.2.8 | MIT |
| `@tanstack/react-query` | runtime | 5.90.16 | MIT |
| `@tanstack/react-router` | runtime | 1.145.7 | MIT |
| `axios` | runtime | 1.13.2 | MIT |
| `class-variance-authority` | runtime | 0.7.1 | Apache-2.0 |
| `clsx` | runtime | 2.1.1 | MIT |
| `lucide-react` | runtime | 0.562.0 | ISC |
| `motion` | runtime | 12.24.10 | MIT |
| `react` | runtime | 19.2.3 | MIT |
| `react-dom` | runtime | 19.2.3 | MIT |
| `react-error-boundary` | runtime | 6.0.2 | MIT |
| `sonner` | runtime | 2.0.7 | MIT |
| `tailwind-merge` | runtime | 3.4.0 | MIT |
| `tw-animate-css` | runtime | 1.4.0 | MIT |
| `@opentelemetry/api-logs` | build | 0.223.0 | Apache-2.0 |
| `@opentelemetry/exporter-logs-otlp-http` | build | 0.301.2 | Apache-2.0 |
| `@opentelemetry/resources` | build | 3.1.1 | Apache-2.0 |
| `@opentelemetry/sdk-logs` | build | 3.1.1 | Apache-2.0 |
| `@tailwindcss/vite` | build | 4.3.5 | MIT |
| `@tanstack/router-generator` | build | 1.168.0 | MIT |
| `@tanstack/router-plugin` | build | 1.169.0 | MIT |
| `@types/node` | build | 25.0.3 | MIT |
| `@types/react` | build | 19.2.7 | MIT |
| `@types/react-dom` | build | 19.2.3 | MIT |
| `@vitejs/plugin-react` | build | 6.3.0 | MIT |
| `smol-toml` | build | 1.6.0 | BSD-3-Clause |
| `typescript` | build | 5.9.3 | Apache-2.0 |
| `vite` | build | 8.3.8 | MIT |

