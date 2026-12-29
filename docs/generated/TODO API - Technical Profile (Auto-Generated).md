# TODO API - Technical Profile (Auto-Generated)

## 1. Executive Summary

- **Application Name:** TODO API
- **Service Owner:** Not Found
- **Business Impact:** Not Found
- **Description:** TODO API is a REST API for keeping a list of tasks, built with Python, FastAPI and SQLite. Clients can create, list, read, update and delete tasks, each with a title, description, status, priority and due date. It is a single-user service with no login, meant to be used only from the machine it runs on.

## 2. System Architecture & Tech Stack

| Component | Specification |
|-----------|---------------|
| Language/Runtime | Python 3.11 or later |
| Frameworks | FastAPI; Starlette; Pydantic |
| Primary Database | SQLite |
| Cloud Provider | Not Found |
| Infrastructure | Not Found |

## 3. Entry Points, Integration & Dependencies

- **Entry Points:** `app.main:app`, run with `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000`
- **Endpoints:** POST /tasks; GET /tasks; GET /tasks/{task_id}; PATCH /tasks/{task_id}; DELETE /tasks/{task_id}
- **Dependency List:** fastapi==0.167.0; pydantic==2.14.4; starlette==1.10.0; uvicorn==0.56.0; httpx2==2.12.0 (dev); pytest==9.2.0 (dev); pytest-cov==7.1.0 (dev)
- **Upstream Dependencies:** Not Found
- **Downstream Consumers:** Not Found
- **External APIs:** Not Found

## 4. Technical Configuration

- **Main Branch:** main
- **Build Tool:** pip
- **Environment Variables (names only):** TODO_DB_PATH
- **Deployment Pipeline:** Not Found

## 5. Quality & Compliance

- **Test Frameworks:** pytest; pytest-cov
- **Code Coverage Goal:** 85%
- **Security Scanning:** Not Found
- **Observability/Logging:** Python logging through the `uvicorn.error` logger; the database path is logged at startup

## 6. Documentation & Resources

- **GitHub Repository:** Not Found
- **API Documentation:** Interactive API documentation at /docs (http://127.0.0.1:8000/docs)
- **JIRA Board:** Not Found
- **On-Call Rotation:** Not Found
- **Maintainers:** Not Found

## 7. Deployment Status

- **Current Version:** 1.0.0
- **Last Updated:** 2026-12-24 (via Claude Doc Sync)

## Evidence

| Field | Source |
|-------|--------|
| Application Name | `app/main.py:91` |
| Description | `README.md:152`; `README.md:153`; `README.md:154`; `README.md:155` |
| Language/Runtime | `README.md:157` |
| Frameworks | `app/main.py:11`; `app/main.py:15`; `app/schemas.py:5`; `requirements.txt:1`; `requirements.txt:2`; `requirements.txt:3` |
| Primary Database | `app/store.py:1`; `app/store.py:135`; `README.md:152` |
| Entry Points | `app/main.py:90`; `README.md:175` |
| Endpoints | `app/main.py:137`; `app/main.py:142`; `app/main.py:147`; `app/main.py:155`; `app/main.py:165` |
| Dependency List | `requirements.txt:1`; `requirements.txt:2`; `requirements.txt:3`; `requirements.txt:4`; `requirements-dev.txt:2`; `requirements-dev.txt:3`; `requirements-dev.txt:4` |
| Main Branch | `git branch --list main` |
| Build Tool | `README.md:166`; `README.md:196` |
| Environment Variables (names only) | `app/main.py:22`; `app/main.py:45`; `README.md:188` |
| Test Frameworks | `requirements-dev.txt:3`; `requirements-dev.txt:4`; `pyproject.toml:1` |
| Code Coverage Goal | `pyproject.toml:6` |
| Observability/Logging | `app/main.py:2`; `app/main.py:37`; `app/main.py:52`; `app/main.py:64` |
| API Documentation | `app/main.py:93`; `README.md:178`; `README.md:179` |
| Current Version | `app/main.py:92` |
| Last Updated | generation date |
