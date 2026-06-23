# Publishing `docstudio` to PyPI

The package is **build-ready and validated** (`twine check` passed, installs and
runs from a clean venv). Below is everything to actually publish. I can't upload
for you — that needs your own PyPI account/token — but these are the exact steps.

## 0. Name check
`docstudio` was **available** on PyPI at packaging time. Names are first-come,
so verify again right before uploading: <https://pypi.org/project/docstudio/>
(404 = still free). If taken, change `name = "..."` in `pyproject.toml`.

## 1. Edit the placeholders (required)
Before the first upload, replace the placeholders in:

- `pyproject.toml` → `authors` (name + email) and the three `project.urls`.
- `LICENSE` → `Copyright (c) 2026 YOUR NAME`.

## 2. Create accounts + API tokens
1. Register at <https://pypi.org/account/register/> (and, for testing,
   <https://test.pypi.org/account/register/>).
2. Enable 2FA, then create an **API token**:
   PyPI → Account settings → *API tokens* → *Add API token*
   (scope "Entire account" for the first upload).
   The token looks like `pypi-AgEI...`.

## 3. Build (already done; rebuild after any edit)
```bash
cd docstudio-py
python -m pip install --upgrade build twine
rm -rf dist
python -m build          # creates dist/*.whl and dist/*.tar.gz
python -m twine check dist/*
```

## 4. Upload to **TestPyPI** first (recommended)
```bash
python -m twine upload --repository testpypi dist/*
#   username: __token__
#   password: <your TestPyPI token>

# verify it installs from TestPyPI:
python -m pip install --index-url https://test.pypi.org/simple/ \
    --extra-index-url https://pypi.org/simple/ docstudio
docstudio --list-formats
```

## 5. Upload to the real PyPI
```bash
python -m twine upload dist/*
#   username: __token__
#   password: <your PyPI token>
```
Done — it's live at `https://pypi.org/project/docstudio/` and installable with
`pip install docstudio`.

### Non-interactive / CI
```bash
export TWINE_USERNAME=__token__
export TWINE_PASSWORD=pypi-AgEI...        # store as a CI secret, never commit
python -m twine upload dist/*
```
For GitHub Actions, prefer **Trusted Publishing** (OIDC, no token in secrets):
PyPI → your project → *Publishing* → add a trusted publisher for your repo.

## 6. Releasing a new version
1. Bump `version` in `pyproject.toml` (PyPI rejects re-uploading the same
   version).
2. `rm -rf dist && python -m build && twine check dist/*`
3. `twine upload dist/*`

## Notes
- Core install (`pip install docstudio`) only pulls `markdown` + `markdownify`.
  Heavy converters come from extras: `docstudio[office,pdf,ocr,llm,markitdown]`.
- High-fidelity Markdown→PDF/Word/EPUB also needs `pandoc` + a TeX engine on the
  system (documented in `README.md`); that's not a pip dependency.
