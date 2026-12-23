---
paths:
  - "app/**/*.py"
  - "tests/**/*.py"
---

# Python rules

- Type hints on public functions. Names should make comments unnecessary.
- Validate every request body and path parameter with Pydantic/FastAPI types.
- Use parameterised SQL or an ORM. Never build SQL from strings.
- Errors return a JSON body and the right status code; never expose stack traces.
- No secrets in code. Configuration comes from environment variables.
- Pin dependency versions in `requirements.txt`.
- Each behaviour has a happy-path test and a not-found or invalid-input test.
