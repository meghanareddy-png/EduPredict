"""
Zero-Dependency Excel (.xlsx) & CSV Reader/Writer
Uses Python standard library (zipfile, xml, csv) so Excel templates,
bulk student imports, and multi-sheet academic reports work reliably
in every environment without requiring openpyxl.
"""

import csv
import io
import re
import zipfile
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape as xml_escape


def _col_index_to_letter(idx: int) -> str:
    """Converts 1-based column index to Excel column letters (1 -> A, 27 -> AA)."""
    letters = []
    while idx > 0:
        idx, rem = divmod(idx - 1, 26)
        letters.append(chr(65 + rem))
    return "".join(reversed(letters))


def _col_letter_to_index(cell_ref: str) -> int:
    """Converts Excel cell ref (e.g. 'C12') to 0-based column index."""
    match = re.match(r"([A-Za-z]+)", cell_ref or "")
    if not match:
        return 0
    col = 0
    for ch in match.group(1).upper():
        col = col * 26 + (ord(ch) - 64)
    return col - 1


def _sanitize_sheet_name(name: str, fallback: str) -> str:
    cleaned = re.sub(r"[\[\]\*\?/\\:]", " ", (name or fallback)).strip()
    return (cleaned or fallback)[:31]


def _cell_xml(col_idx: int, row_idx: int, value, style_idx: int = 0) -> str:
    ref = f"{_col_index_to_letter(col_idx)}{row_idx}"
    if value is None:
        return f'<c r="{ref}" s="{style_idx}" t="inlineStr"><is><t></t></is></c>'
    if isinstance(value, bool):
        text = "Yes" if value else "No"
        return f'<c r="{ref}" s="{style_idx}" t="inlineStr"><is><t>{xml_escape(text)}</t></is></c>'
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        # Avoid NaN/Inf breaking Excel XML
        if value != value or value in (float("inf"), float("-inf")):
            return f'<c r="{ref}" s="{style_idx}" t="inlineStr"><is><t></t></is></c>'
        return f'<c r="{ref}" s="{style_idx}"><v>{value}</v></c>'
    text = str(value)
    # Strip illegal XML 1.0 control characters
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)
    return f'<c r="{ref}" s="{style_idx}" t="inlineStr"><is><t xml:space="preserve">{xml_escape(text)}</t></is></c>'


def _build_sheet_xml(headers, rows) -> str:
    num_cols = max(len(headers), max((len(r) for r in rows), default=0), 1)
    # Compute reasonable column widths
    col_widths = []
    for c in range(num_cols):
        max_len = len(str(headers[c])) if c < len(headers) else 10
        for r in rows[:200]:
            if c < len(r) and r[c] is not None:
                max_len = max(max_len, len(str(r[c])))
        col_widths.append(min(48, max(12, max_len + 3)))

    cols_xml = "".join(
        f'<col min="{i + 1}" max="{i + 1}" width="{w}" customWidth="1"/>'
        for i, w in enumerate(col_widths)
    )

    row_xml_parts = []
    # Header row (style 1: bold white on EduPredict purple)
    header_cells = "".join(_cell_xml(i + 1, 1, h, style_idx=1) for i, h in enumerate(headers))
    row_xml_parts.append(f'<row r="1" ht="22" customHeight="1">{header_cells}</row>')

    # Data rows (style 2: clean bordered cell, subtle zebra fill on even rows via style 3)
    for r_i, row in enumerate(rows, start=2):
        s_idx = 3 if (r_i % 2 == 1) else 2
        cells = "".join(_cell_xml(c_i + 1, r_i, val, style_idx=s_idx) for c_i, val in enumerate(row))
        row_xml_parts.append(f'<row r="{r_i}">{cells}</row>')

    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f'<cols>{cols_xml}</cols>'
        f'<sheetData>{"".join(row_xml_parts)}</sheetData>'
        '<autoFilter ref="A1:'
        f'{_col_index_to_letter(num_cols)}{max(1, len(rows) + 1)}"/>'
        '</worksheet>'
    )


def build_xlsx_bytes(sheets) -> io.BytesIO:
    """
    Creates a valid multi-sheet .xlsx workbook in memory.
    sheets: list of tuples (sheet_name, headers_list, rows_list_of_lists)
    """
    buf = io.BytesIO()
    normalized = []
    used_names = set()
    for idx, (name, headers, rows) in enumerate(sheets, start=1):
        safe = _sanitize_sheet_name(name, f"Sheet{idx}")
        base = safe
        counter = 1
        while safe.lower() in used_names:
            suffix = f"_{counter}"
            safe = f"{base[:31 - len(suffix)]}{suffix}"
            counter += 1
        used_names.add(safe.lower())
        normalized.append((safe, list(headers), [list(r) for r in rows]))

    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<fonts count="2">'
        '<font><sz val="10"/><name val="Calibri"/><color rgb="FF1E1B4B"/></font>'
        '<font><b/><sz val="10"/><name val="Calibri"/><color rgb="FFFFFFFF"/></font>'
        '</fonts>'
        '<fills count="4">'
        '<fill><patternFill patternType="none"/></fill>'
        '<fill><patternFill patternType="gray125"/></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FF7C3AED"/></patternFill></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FFF5F3FF"/></patternFill></fill>'
        '</fills>'
        '<borders count="2">'
        '<border><left/><right/><top/><bottom/><diagonal/></border>'
        '<border>'
        '<left style="thin"><color rgb="FFE2E8F0"/></left>'
        '<right style="thin"><color rgb="FFE2E8F0"/></right>'
        '<top style="thin"><color rgb="FFE2E8F0"/></top>'
        '<bottom style="thin"><color rgb="FFE2E8F0"/></bottom>'
        '<diagonal/>'
        '</border>'
        '</borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="4">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="0" fontId="1" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf>'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf>'
        '<xf numFmtId="0" fontId="0" fillId="3" borderId="1" xfId="0" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf>'
        '</cellXfs>'
        '</styleSheet>'
    )

    content_types = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">',
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>',
        '<Default Extension="xml" ContentType="application/xml"/>',
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>',
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>',
    ]
    workbook_sheets = []
    wb_rels = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">',
    ]

    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for i, (sheet_name, headers, rows) in enumerate(normalized, start=1):
            content_types.append(
                f'<Override PartName="/xl/worksheets/sheet{i}.xml" '
                'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            )
            workbook_sheets.append(
                f'<sheet name="{xml_escape(sheet_name)}" sheetId="{i}" r:id="rId{i}"/>'
            )
            wb_rels.append(
                f'<Relationship Id="rId{i}" '
                'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
                f'Target="worksheets/sheet{i}.xml"/>'
            )
            zf.writestr(f"xl/worksheets/sheet{i}.xml", _build_sheet_xml(headers, rows))

        style_rid = len(normalized) + 1
        wb_rels.append(
            f'<Relationship Id="rId{style_rid}" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
            'Target="styles.xml"/>'
        )
        wb_rels.append("</Relationships>")
        content_types.append("</Types>")

        workbook_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            f'<sheets>{"".join(workbook_sheets)}</sheets>'
            '</workbook>'
        )
        root_rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
            'Target="xl/workbook.xml"/>'
            '</Relationships>'
        )

        zf.writestr("[Content_Types].xml", "".join(content_types))
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("xl/workbook.xml", workbook_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", "".join(wb_rels))
        zf.writestr("xl/styles.xml", styles_xml)

    buf.seek(0)
    return buf


def build_csv_bytes(headers, rows) -> io.BytesIO:
    """Builds a UTF-8 BOM CSV buffer so Excel opens accents/symbols cleanly."""
    text_buf = io.StringIO()
    writer = csv.writer(text_buf)
    writer.writerow(headers)
    for row in rows:
        writer.writerow(["" if v is None else v for v in row])
    byte_buf = io.BytesIO(text_buf.getvalue().encode("utf-8-sig"))
    byte_buf.seek(0)
    return byte_buf


def _read_xlsx_rows(raw_bytes: bytes):
    """Parses the first worksheet of an .xlsx file into a list of row value lists."""
    with zipfile.ZipFile(io.BytesIO(raw_bytes), "r") as zf:
        names = set(zf.namelist())
        ns = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}

        # Load shared strings if present
        shared_strings = []
        if "xl/sharedStrings.xml" in names:
            ss_root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in ss_root.findall("s:si", ns):
                parts = [t.text or "" for t in si.findall(".//s:t", ns)]
                shared_strings.append("".join(parts))

        # Locate first worksheet XML
        sheet_path = "xl/worksheets/sheet1.xml"
        if sheet_path not in names:
            candidates = sorted(n for n in names if n.startswith("xl/worksheets/sheet") and n.endswith(".xml"))
            if not candidates:
                raise ValueError("Uploaded Excel file contains no worksheets.")
            sheet_path = candidates[0]

        root = ET.fromstring(zf.read(sheet_path))
        rows_out = []
        for row_el in root.findall(".//s:sheetData/s:row", ns):
            row_map = {}
            max_col = -1
            for c_el in row_el.findall("s:c", ns):
                ref = c_el.attrib.get("r", "")
                col_idx = _col_letter_to_index(ref) if ref else (max_col + 1)
                c_type = c_el.attrib.get("t", "")
                val = ""
                if c_type == "s":
                    v_el = c_el.find("s:v", ns)
                    if v_el is not None and v_el.text is not None:
                        try:
                            val = shared_strings[int(v_el.text)]
                        except (ValueError, IndexError):
                            val = ""
                elif c_type == "inlineStr":
                    t_els = c_el.findall(".//s:t", ns)
                    val = "".join(t.text or "" for t in t_els)
                elif c_type == "b":
                    v_el = c_el.find("s:v", ns)
                    val = "True" if (v_el is not None and v_el.text == "1") else "False"
                else:
                    v_el = c_el.find("s:v", ns)
                    val = (v_el.text or "").strip() if v_el is not None else ""
                    # Convert clean float integer strings like '100.0' -> '100'
                    if re.fullmatch(r"\d+\.0+", val):
                        val = val.split(".")[0]
                row_map[col_idx] = str(val).strip()
                max_col = max(max_col, col_idx)

            if max_col >= 0:
                row_list = [row_map.get(i, "") for i in range(max_col + 1)]
                if any(cell != "" for cell in row_list):
                    rows_out.append(row_list)
        return rows_out


def _read_csv_rows(raw_bytes: bytes):
    text = None
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            text = raw_bytes.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise ValueError("Unable to decode CSV file encoding.")
    reader = csv.reader(io.StringIO(text))
    return [[cell.strip() for cell in row] for row in reader if any(cell.strip() for cell in row)]


def read_tabular_upload(filename: str, raw_bytes: bytes):
    """
    Reads an uploaded CSV or XLSX file and returns (headers, list_of_dicts).
    """
    ext = (filename or "").lower().rsplit(".", 1)[-1] if "." in (filename or "") else ""
    if ext == "xlsx":
        try:
            raw_rows = _read_xlsx_rows(raw_bytes)
        except zipfile.BadZipFile:
            raise ValueError("Invalid .xlsx file. Please upload a valid Excel workbook or CSV file.")
    elif ext == "csv":
        raw_rows = _read_csv_rows(raw_bytes)
    else:
        raise ValueError("Unsupported file format. Please upload a .xlsx or .csv file.")

    if not raw_rows:
        raise ValueError("The uploaded file is empty.")

    headers = [h.strip() for h in raw_rows[0]]
    records = []
    for row in raw_rows[1:]:
        row_dict = {}
        for idx, h in enumerate(headers):
            if not h:
                continue
            row_dict[h] = row[idx].strip() if idx < len(row) else ""
        if any(v != "" for v in row_dict.values()):
            records.append(row_dict)
    return headers, records
