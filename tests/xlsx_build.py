"""Stdlib-only xlsx writer for test fixtures: write_xlsx(path, {sheet: [[cell, ...], ...]})."""
import zipfile
from xml.sax.saxutils import escape

_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_PR = "http://schemas.openxmlformats.org/package/2006/relationships"


def _col(i: int) -> str:
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def _cell(ref: str, v) -> str:
    if v is None or v == "":
        return ""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return f'<c r="{ref}"><v>{v}</v></c>'
    return f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{escape(str(v))}</t></is></c>'


def write_xlsx(path, sheets: dict) -> None:
    names = list(sheets)
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("[Content_Types].xml",
                    '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                    '<Default Extension="xml" ContentType="application/xml"/></Types>')
        zf.writestr("_rels/.rels",
                    f'<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="{_PR}">'
                    f'<Relationship Id="rId1" Type="{_R}/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        zf.writestr("xl/workbook.xml",
                    f'<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="{_NS}" xmlns:r="{_R}"><sheets>'
                    + "".join(f'<sheet name="{escape(n)}" sheetId="{i+1}" r:id="rId{i+1}"/>' for i, n in enumerate(names))
                    + "</sheets></workbook>")
        zf.writestr("xl/_rels/workbook.xml.rels",
                    f'<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="{_PR}">'
                    + "".join(f'<Relationship Id="rId{i+1}" Type="{_R}/worksheet" Target="worksheets/sheet{i+1}.xml"/>'
                              for i in range(len(names)))
                    + "</Relationships>")
        for i, n in enumerate(names):
            rows = "".join(
                f'<row r="{r+1}">' + "".join(_cell(f"{_col(c)}{r+1}", v) for c, v in enumerate(row)) + "</row>"
                for r, row in enumerate(sheets[n]) if any(v not in (None, "") for v in row))
            zf.writestr(f"xl/worksheets/sheet{i+1}.xml",
                        f'<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="{_NS}"><sheetData>{rows}</sheetData></worksheet>')
