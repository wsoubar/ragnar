"""Extração de texto e localização em documentos do Word e planilhas do Excel."""

from io import BytesIO

from docx import Document
from docx.text.paragraph import Paragraph
from openpyxl import load_workbook


def word_sections(raw):
    """Lê parágrafos e tabelas do corpo, na ordem do documento."""
    document = Document(BytesIO(raw))
    paragraph_number = table_number = 0
    for block in document.iter_inner_content():
        if isinstance(block, Paragraph):
            paragraph_number += 1
            yield {"paragraph": paragraph_number}, block.text
        else:
            table_number += 1
            for row_number, row in enumerate(block.rows, 1):
                cells = [cell.text for cell in row.cells]
                if any(cell.strip() for cell in cells):
                    yield {"table": table_number, "row": row_number}, " | ".join(cells)


def excel_sections(raw):
    """Lê valores salvos e associa cada linha aos cabeçalhos da aba."""
    workbook = load_workbook(BytesIO(raw), read_only=True, data_only=True, keep_links=False)
    try:
        for sheet in workbook.worksheets:
            # Evita truncar a leitura caso as dimensões declaradas estejam incorretas.
            sheet.reset_dimensions()
            headers = {}
            for row in sheet.iter_rows():
                cells = [cell for cell in row if cell.value is not None and str(cell.value).strip()]
                if not cells:
                    continue
                parts = []
                for cell in cells:
                    header = headers.get(cell.column)
                    label = f"{header} ({cell.coordinate})" if header else cell.coordinate
                    parts.append(f"{label}: {cell.value}")
                first, last = cells[0].coordinate, cells[-1].coordinate
                cell_range = first if first == last else f"{first}:{last}"
                yield {"sheet": sheet.title, "cell_range": cell_range}, " | ".join(parts)
                if not headers:
                    headers = {cell.column: str(cell.value) for cell in cells}
    finally:
        workbook.close()
