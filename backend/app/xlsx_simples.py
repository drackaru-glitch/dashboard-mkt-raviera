"""Gera um .xlsx de uma planilha só, sem biblioteca externa (o formato é um zip de XMLs).

Feito à mão de propósito: o FEFO roda empacotado (atalho do Master e a cópia do Renã), e uma
dependência nova obrigaria a reinstalar o ambiente em cada máquina. Cobre o que a exportação
precisa: cabeçalho em negrito, primeira linha congelada, filtro nas colunas, largura das colunas,
texto, número, moeda (R$) e data/hora de verdade (o Excel ordena e filtra por data).
"""

import io
import zipfile
from datetime import date, datetime
from xml.sax.saxutils import escape

_EPOCA = datetime(1899, 12, 30)

# Estilos (índice em cellXfs): 0 normal, 1 cabeçalho, 2 data/hora, 3 moeda, 4 data
ESTILO_CABECALHO, ESTILO_DATA_HORA, ESTILO_MOEDA, ESTILO_DATA = 1, 2, 3, 4

_STYLES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<numFmts count="3">
<numFmt numFmtId="164" formatCode="dd/mm/yyyy hh:mm"/>
<numFmt numFmtId="165" formatCode="&quot;R$&quot; #,##0.00"/>
<numFmt numFmtId="166" formatCode="dd/mm/yyyy"/>
</numFmts>
<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font></fonts>
<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>
<fill><patternFill patternType="solid"><fgColor rgb="FF1F2937"/><bgColor indexed="64"/></patternFill></fill></fills>
<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>
<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="5">
<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/>
<xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>
<xf numFmtId="165" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>
<xf numFmtId="166" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>
</cellXfs>
</styleSheet>"""


def _coluna(i: int) -> str:
    nome = ""
    i += 1
    while i:
        i, resto = divmod(i - 1, 26)
        nome = chr(65 + resto) + nome
    return nome


def _celula(ref: str, valor, estilo: int | None) -> str:
    if valor is None or valor == "":
        return ""
    if isinstance(valor, datetime):
        serial = (valor - _EPOCA).total_seconds() / 86400
        return f'<c r="{ref}" s="{estilo or ESTILO_DATA_HORA}"><v>{serial:.6f}</v></c>'
    if isinstance(valor, date):
        serial = (datetime.combine(valor, datetime.min.time()) - _EPOCA).days
        return f'<c r="{ref}" s="{estilo or ESTILO_DATA}"><v>{serial}</v></c>'
    if isinstance(valor, bool):
        valor = "Sim" if valor else "Não"
    if isinstance(valor, (int, float)):
        s = f' s="{estilo}"' if estilo else ""
        return f'<c r="{ref}"{s}><v>{valor}</v></c>'
    s = f' s="{estilo}"' if estilo else ""
    texto = escape(str(valor)).replace("\n", "&#10;")
    return f'<c r="{ref}" t="inlineStr"{s}><is><t xml:space="preserve">{texto}</t></is></c>'


def gerar_xlsx(nome_aba: str, colunas: list[dict], linhas: list[list]) -> bytes:
    """colunas: [{"titulo": str, "largura": num, "estilo": ESTILO_* opcional}]; linhas: listas de
    valores na mesma ordem (str, int, float, datetime, date ou None)."""
    n = len(colunas)
    ultima = _coluna(n - 1)
    xml_linhas = ['<row r="1">' + "".join(
        _celula(f"{_coluna(i)}1", c["titulo"], ESTILO_CABECALHO) for i, c in enumerate(colunas)) + "</row>"]
    for r, valores in enumerate(linhas, start=2):
        xml_linhas.append(f'<row r="{r}">' + "".join(
            _celula(f"{_coluna(i)}{r}", v, colunas[i].get("estilo")) for i, v in enumerate(valores)) + "</row>")
    larguras = "".join(f'<col min="{i + 1}" max="{i + 1}" width="{c.get("largura", 14)}" customWidth="1"/>'
                       for i, c in enumerate(colunas))
    total = len(linhas) + 1
    sheet = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>'
        '</sheetView></sheetViews>'
        f'<cols>{larguras}</cols><sheetData>{"".join(xml_linhas)}</sheetData>'
        f'<autoFilter ref="A1:{ultima}{total}"/></worksheet>'
    )
    aba = escape(nome_aba[:31])
    arquivos = {
        "[Content_Types].xml": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
            '</Types>'),
        "_rels/.rels": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            '</Relationships>'),
        "xl/workbook.xml": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            f'<sheets><sheet name="{aba}" sheetId="1" r:id="rId1"/></sheets>'
            f'<definedNames><definedName name="_xlnm._FilterDatabase" localSheetId="0" hidden="1">\'{aba}\'!$A$1:${ultima}${total}</definedName></definedNames>'
            '</workbook>'),
        "xl/_rels/workbook.xml.rels": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
            '</Relationships>'),
        "xl/styles.xml": _STYLES,
        "xl/worksheets/sheet1.xml": sheet,
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, conteudo in arquivos.items():
            z.writestr(nome, conteudo)
    return buf.getvalue()
