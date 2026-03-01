"""
comparator/services.py
----------------------
Supports XML, TXT (key=value or TSV), and SQLite .db files.
"""

import csv
import io
import sqlite3
import tempfile
import os
import xml.etree.ElementTree as ET

# =============================================================================
# XML CONFIG
# =============================================================================
ITEM_TAG      = 'Rule'
NAME_KEYS     = ['Name', 'name', 'RuleName', 'rulename', 'ID', 'id', 'Key', 'key']
CATEGORY_KEYS = ['Category', 'category', 'Type', 'type', 'Group', 'group']


# =============================================================================
# XML PARSER
# =============================================================================
def _strip_ns(tag):
    return tag.split('}', 1)[-1] if '}' in tag else tag

def _extract_field(el, keys):
    for k in keys:
        v = el.get(k)
        if v is not None:
            return v.strip()
    for k in keys:
        c = el.find(k)
        if c is not None and c.text:
            return c.text.strip()
    return ''

def _parse_item(el):
    data = {}
    for k, v in el.attrib.items():
        data[_strip_ns(k)] = v.strip()
    for child in el:
        tag = _strip_ns(child.tag)
        if len(child):
            data[tag] = {_strip_ns(gc.tag): (gc.text or '').strip() for gc in child}
        else:
            data[tag] = (child.text or '').strip()
    return data

def parse_xml(file_obj):
    try:
        tree = ET.parse(file_obj)
    except ET.ParseError as exc:
        raise ValueError(f"Invalid XML: {exc}") from exc
    root = tree.getroot()
    data = {}
    skipped = 0
    for el in root.iter():
        if _strip_ns(el.tag) != ITEM_TAG:
            continue
        name = _extract_field(el, NAME_KEYS)
        if not name:
            skipped += 1
            continue
        data[name] = _parse_item(el)
    if not data:
        msg = (f"No <{ITEM_TAG}> elements found." if not skipped
               else f"{skipped} <{ITEM_TAG}> elements found but none had a name field. "
                    f"Tried: {NAME_KEYS}")
        raise ValueError(msg)
    return data

def get_xml_preview(file_obj):
    """Return pretty-printed XML string for display."""
    try:
        content = file_obj.read()
        file_obj.seek(0)
        # Try to pretty-print using ET
        root = ET.fromstring(content)
        ET.indent(root, space='    ')
        return ET.tostring(root, encoding='unicode')
    except Exception:
        try:
            file_obj.seek(0)
            return file_obj.read().decode('utf-8', errors='replace')
        except Exception:
            return '(Could not read file)'


# =============================================================================
# TXT PARSER
# Supports three layouts auto-detected:
#   1. key=value lines  →  { "key": {"value": "val", "category": ""} }
#   2. TSV/CSV          →  first column = name, second = category, rest = attrs
#   3. plain lines      →  each non-empty line becomes an entry key
# =============================================================================
def parse_txt(file_obj):
    raw = file_obj.read().decode('utf-8', errors='replace')
    lines = [l.rstrip('\r\n') for l in raw.splitlines()]
    non_empty = [l for l in lines if l.strip()]

    if not non_empty:
        raise ValueError("TXT file is empty.")

    data = {}

    # Detect key=value
    kv_lines = [l for l in non_empty if '=' in l and not l.startswith('#')]
    if len(kv_lines) / max(len(non_empty), 1) > 0.5:
        for line in non_empty:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            if '=' in line:
                key, _, val = line.partition('=')
                key = key.strip()
                val = val.strip()
                data[key] = {'value': val, 'category': ''}
            else:
                data[line] = {'value': '', 'category': ''}
        return data

    # Detect TSV / CSV
    delimiter = '\t' if '\t' in non_empty[0] else ','
    if delimiter in non_empty[0]:
        reader = csv.reader(non_empty, delimiter=delimiter)
        rows = list(reader)
        if not rows:
            raise ValueError("TXT file appears to be CSV/TSV but has no rows.")
        header = [h.strip() for h in rows[0]]
        for row in rows[1:]:
            if not row or not row[0].strip():
                continue
            name = row[0].strip()
            entry = {}
            for i, col in enumerate(header[1:], 1):
                entry[col] = row[i].strip() if i < len(row) else ''
            data[name] = entry
        return data

    # Plain lines — each line is an entry
    for line in non_empty:
        line = line.strip()
        if line and not line.startswith('#'):
            data[line] = {'line': line, 'category': ''}
    return data

def get_txt_preview(file_obj):
    try:
        content = file_obj.read().decode('utf-8', errors='replace')
        file_obj.seek(0)
        return content
    except Exception:
        return '(Could not read file)'


# =============================================================================
# SQLITE .db PARSER
# Lists all tables; for each table, first text/varchar column = item name,
# remaining columns stored as attributes.
# =============================================================================
def parse_db(file_obj):
    # Write to a temp file because sqlite3 needs a real path
    suffix = '.db'
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    try:
        tmp.write(file_obj.read())
        tmp.flush()
        tmp.close()

        conn = sqlite3.connect(tmp.name)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;")
        tables = [r[0] for r in cursor.fetchall()]

        if not tables:
            raise ValueError("SQLite file contains no tables.")

        data = {}
        for table in tables:
            cursor.execute(f'SELECT * FROM "{table}"')
            rows = cursor.fetchall()
            if not rows:
                continue
            cols = [d[0] for d in cursor.description]
            # Use first column as the unique name key
            name_col = cols[0]
            for row in rows:
                row_dict = dict(row)
                name = f"{table}.{row_dict[name_col]}"
                entry = {'_table': table}
                for col in cols:
                    entry[col] = str(row_dict[col]) if row_dict[col] is not None else ''
                data[name] = entry

        conn.close()
        if not data:
            raise ValueError("SQLite file has tables but all are empty.")
        return data
    finally:
        os.unlink(tmp.name)

def get_db_preview(file_obj):
    """Return a text summary of all tables and their rows."""
    suffix = '.db'
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    try:
        tmp.write(file_obj.read())
        tmp.flush()
        tmp.close()
        file_obj.seek(0)

        conn = sqlite3.connect(tmp.name)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;")
        tables = [r[0] for r in cursor.fetchall()]

        lines = []
        for table in tables:
            cursor.execute(f'SELECT * FROM "{table}"')
            rows = cursor.fetchall()
            cols = [d[0] for d in cursor.description] if rows else []
            lines.append(f"TABLE: {table}  ({len(rows)} rows)")
            lines.append('  ' + ' | '.join(cols))
            lines.append('  ' + '-' * max(40, len(' | '.join(cols)) + 2))
            for row in rows[:200]:  # cap preview rows
                lines.append('  ' + ' | '.join(str(v) if v is not None else 'NULL' for v in row))
            if len(rows) > 200:
                lines.append(f'  ... ({len(rows) - 200} more rows)')
            lines.append('')
        conn.close()
        return '\n'.join(lines) if lines else '(Empty database)'
    except Exception as exc:
        return f'(Could not read DB: {exc})'
    finally:
        try:
            os.unlink(tmp.name)
        except Exception:
            pass


# =============================================================================
# LOAD DISPATCHER
# =============================================================================
PARSERS = {
    '.xml': (parse_xml,  get_xml_preview),
    '.txt': (parse_txt,  get_txt_preview),
    '.db':  (parse_db,   get_db_preview),
}

def load_data(file_obj, filename):
    _, ext = os.path.splitext(filename.lower())
    entry = PARSERS.get(ext)
    if entry is None:
        raise ValueError(
            f"Unsupported file type '{ext}'. Accepted: {', '.join(PARSERS)}"
        )
    parser, _ = entry
    return parser(file_obj)

def get_preview(file_obj, filename):
    _, ext = os.path.splitext(filename.lower())
    entry = PARSERS.get(ext)
    if entry is None:
        return '(No preview available)'
    _, previewer = entry
    return previewer(file_obj)


# =============================================================================
# COMPARISON ENGINE
# =============================================================================
def _get_category(entry):
    for key in CATEGORY_KEYS:
        if key in entry:
            return str(entry[key])
    return ''

def compare(previous, current):
    results = []
    prev_keys = set(previous.keys())
    curr_keys = set(current.keys())

    for key in sorted(curr_keys - prev_keys):
        results.append({'changes': 'new',      'categories': _get_category(current[key]),  'RuleName/Derivedgeometry': key})
    for key in sorted(prev_keys - curr_keys):
        results.append({'changes': 'removed',  'categories': _get_category(previous[key]), 'RuleName/Derivedgeometry': key})
    for key in sorted(prev_keys & curr_keys):
        if previous[key] != current[key]:
            results.append({'changes': 'modified', 'categories': _get_category(current[key]),  'RuleName/Derivedgeometry': key})
    return results


# =============================================================================
# CSV GENERATION
# =============================================================================
FIELDNAMES = ['changes', 'categories', 'RuleName/Derivedgeometry']

def records_to_csv_bytes(records):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=FIELDNAMES)
    writer.writeheader()
    writer.writerows(records)
    return buf.getvalue().encode('utf-8')
