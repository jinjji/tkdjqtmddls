import { strToU8, zipSync } from "fflate";

export type CostChange = {
  id: string;
  district: string;
  block: string;
  date: string;
  approvalType: string;
  notice: string;
  before: number;
  after: number;
  delta: number;
  review: string;
};

const escapeXml = (value: unknown) => String(value ?? "")
  .replaceAll("&", "&amp;")
  .replaceAll("<", "&lt;")
  .replaceAll(">", "&gt;")
  .replaceAll('"', "&quot;")
  .replaceAll("'", "&apos;");

const column = (n: number) => {
  let result = "";
  while (n) {
    n--;
    result = String.fromCharCode(65 + n % 26) + result;
    n = Math.floor(n / 26);
  }
  return result;
};

const textCell = (ref: string, value: unknown, style?: number) =>
  `<c r="${ref}" t="inlineStr"${style ? ` s="${style}"` : ""}><is><t>${escapeXml(value)}</t></is></c>`;

const numberCell = (ref: string, value: number, style: number) =>
  `<c r="${ref}" s="${style}"><v>${Number.isFinite(value) ? value : 0}</v></c>`;

function sheetXml(rows: string[], widths: number[], filter?: string) {
  const cols = `<cols>${widths.map((width, index) => `<col min="${index + 1}" max="${index + 1}" width="${width}" customWidth="1"/>`).join("")}</cols>`;
  return `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>${cols}<sheetData>${rows.join("")}</sheetData>${filter ? `<autoFilter ref="${filter}"/>` : ""}<pageMargins left="0.25" right="0.25" top="0.5" bottom="0.5" header="0.2" footer="0.2"/></worksheet>`;
}

export function downloadCostWorkbook(records: CostChange[]) {
  if (!records.length) return;
  const headers = ["지구", "블록", "승인유형", "변경승인일", "고시번호", "변경 전 사업비(천원)", "변경 후 사업비(천원)", "증감액(천원)", "증감률", "검토 상태"];
  const rows = [`<row r="1">${headers.map((value, i) => textCell(`${column(i + 1)}1`, value, 1)).join("")}</row>`];
  records.forEach((record, index) => {
    const row = index + 2;
    const cells = [
      textCell(`A${row}`, record.district),
      textCell(`B${row}`, record.block),
      textCell(`C${row}`, record.approvalType),
      textCell(`D${row}`, record.date),
      textCell(`E${row}`, record.notice),
      numberCell(`F${row}`, record.before, 2),
      numberCell(`G${row}`, record.after, 2),
      numberCell(`H${row}`, record.delta, 3),
      numberCell(`I${row}`, record.before ? record.delta / record.before : 0, 4),
      textCell(`J${row}`, record.review),
    ];
    rows.push(`<row r="${row}">${cells.join("")}</row>`);
  });

  const notes = [
    ["항목", "내용"],
    ["자료 범위", `${records.length}건의 PDF 추출 사업비 전후 자료`],
    ["단위", "사업비와 증감액은 천원"],
    ["산출 기준", "같은 지구·블록·고시의 기정 금액과 변경 금액을 짝지었습니다."],
    ["검토 주의", "PDF 글자층 추출값입니다. 고시 원문과 대조하기 전이므로 공식 제출 전 원문을 확인해 주세요."],
  ];
  const noteRows = notes.map((values, i) => `<row r="${i + 1}">${values.map((value, j) => textCell(`${column(j + 1)}${i + 1}`, value, i === 0 ? 1 : undefined)).join("")}</row>`);

  const contentTypes = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/worksheets/sheet2.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>`;
  const rootRels = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>`;
  const workbook = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="사업비 비교" sheetId="1" r:id="rId1"/><sheet name="읽어보기" sheetId="2" r:id="rId2"/></sheets></workbook>`;
  const workbookRels = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/><Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>`;
  const styles = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><numFmts count="2"><numFmt numFmtId="164" formatCode="#,##0;[Red]-#,##0"/><numFmt numFmtId="165" formatCode="0.0%;[Red]-0.0%"/></numFmts><fonts count="2"><font><sz val="10"/><name val="맑은 고딕"/></font><font><b/><color rgb="FFFFFFFF"/><sz val="10"/><name val="맑은 고딕"/></font></fonts><fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF173B5D"/><bgColor indexed="64"/></patternFill></fill></fills><borders count="2"><border><left/><right/><top/><bottom/><diagonal/></border><border><left style="thin"><color rgb="FFD9E2EC"/></left><right style="thin"><color rgb="FFD9E2EC"/></right><top style="thin"><color rgb="FFD9E2EC"/></top><bottom style="thin"><color rgb="FFD9E2EC"/></bottom><diagonal/></border></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="5"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="0" fontId="1" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1"/><xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/><xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/><xf numFmtId="165" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>`;

  const files = {
    "[Content_Types].xml": strToU8(contentTypes),
    "_rels/.rels": strToU8(rootRels),
    "xl/workbook.xml": strToU8(workbook),
    "xl/_rels/workbook.xml.rels": strToU8(workbookRels),
    "xl/styles.xml": strToU8(styles),
    "xl/worksheets/sheet1.xml": strToU8(sheetXml(rows, [13, 11, 17, 16, 30, 23, 23, 18, 13, 35], `A1:J${records.length + 1}`)),
    "xl/worksheets/sheet2.xml": strToU8(sheetXml(noteRows, [16, 105])),
  };
  const bytes = zipSync(files);
  const buffer = bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength) as ArrayBuffer;
  const blob = new Blob([buffer], { type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" });
  const districts = [...new Set(records.map((r) => r.district))];
  const filename = `사업비_변경전후_${districts.length === 1 ? districts[0] : "전체지구"}.xlsx`;
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.append(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
