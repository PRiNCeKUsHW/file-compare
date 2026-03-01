# File Diff Engine — Django App

A web application to compare two data files (JSON, YAML, XML) and output
the differences — new, removed, and modified entries — as a downloadable CSV.

---

## Quick Start

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Run migrations (no models, but Django needs this once)

```bash
python manage.py migrate
```

### 3. Start the development server

```bash
python manage.py runserver
```

Then open **http://127.0.0.1:8000** in your browser.

---

## How to Use

1. Upload your **Previous / Baseline** file on the left.
2. Upload the **Current / Newer** file on the right.
3. Click **Run Comparison**.
4. View the results table (filter by change type or search by name).
5. Click **Download CSV** to save `differences.csv`.

---

## Supported File Formats

| Extension | Parser |
|-----------|--------|
| `.json`   | Built-in `json` module |
| `.yaml` / `.yml` | `pyyaml` (install via `pip install pyyaml`) |
| `.xml`    | Built-in `xml.etree.ElementTree` |

---

## Expected Data Structure

Your file must deserialize into a Python dict shaped like:

```json
{
  "RuleOrGeometryName": {
    "category": "SomeCategoryLabel",
    "...any other fields...": "..."
  }
}
```

The key `"category"` is used to populate the **categories** column in the output CSV.
If your data uses a different field name (e.g. `"type"`, `"group"`), edit
`_get_category()` in `comparator/services.py`.

---

## CSV Output Columns

| Column | Description |
|--------|-------------|
| `changes` | `new`, `removed`, or `modified` |
| `categories` | The category extracted from the entry |
| `RuleName/Derivedgeometry` | The rule or geometry name (dict key) |

---

## Plugging In a New File Format

Open `comparator/services.py` and add a new parser function, then register
it in the `PARSERS` dict:

```python
def parse_csv(file_obj) -> dict:
    import csv
    reader = csv.DictReader(io.TextIOWrapper(file_obj))
    return {row['Name']: row for row in reader}

PARSERS['.csv'] = parse_csv
```

Also add the extension to the `accept` attribute in the HTML template and
the `ACCEPTED_EXTENSIONS` list in `comparator/forms.py`.

---

## Sample Data

Two sample files are provided in `sample_data/` for quick testing:
- `previous_file.json`
- `current_file.json`

Expected result: 1 modified (`RuleBeta`), 1 removed (`RuleGamma`), 2 new (`RuleDelta`, `RuleEpsilon`).

---

## Project Structure

```
file_comparator/
├── manage.py
├── requirements.txt
├── sample_data/
│   ├── previous_file.json
│   └── current_file.json
├── file_comparator/          # Django project config
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
└── comparator/               # Main app
    ├── forms.py              # Upload form + validation
    ├── services.py           # Parsing + comparison logic (edit here)
    ├── views.py              # HTTP views
    ├── urls.py               # URL routing
    ├── templatetags/
    │   └── dict_extras.py    # Custom template filter
    └── templates/
        └── comparator/
            └── index.html    # Full frontend
```
