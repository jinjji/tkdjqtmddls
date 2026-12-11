// 상담 챗봇이 쓸 자료: 전국 509개 지구의 블록별 이력(public/data, pipeline/export_web.py가 만든다)을
// 질문에 맞는 범위만 골라 표로 만든다. 날짜 계산·정렬은 여기서 하고 AI는 설명만 한다.
// 이 파일은 다른 모듈을 import 하지 않는다(로컬에서 node 로 바로 시험할 수 있게).

export type Row = {
  date: string; no: string; type: string; status: string; order: number | null; cycle: number;
  units: number | null; before: number | null; kind: string | null; url: string; name: string | null;
  pre2017?: boolean; outside?: string; flag?: string; end?: string;
};
export type Project = { id: string; block: string | null; label: string; state: string; units: number | null; rows: Row[] };
export type DistrictSummary = {
  name: string; sido: string; sigungu: string | null; aliases: string[]; projects: number; notices: number; rows: number;
  units: number; first: string; last: string; cancel: number; pre2017: boolean; outside: number; flags: number; blocks: string[]; nos: string[];
};
export type Index = { asOf: string; totals: { districts: number; projects: number; notices: number }; sido: { sido: string; districts: number; projects: number; notices: number }[]; districts: DistrictSummary[] };
export type SidoData = { sido: string; districts: Record<string, Project[]> };

export type BlockInfo = {
  id: string; district: string; sido: string; sigungu: string | null; block: string;
  units: number | null; kind: string | null; end: string | null; monthsLeft: number | null; state: string;
  approvals: number; changes: number; firstDate: string; lastDate: string; lastNo: string; url: string; warning: string | null;
};

export const SIDO_WORDS: Record<string, string[]> = {
  서울: ["서울"], 부산: ["부산"], 대구: ["대구"], 인천: ["인천"], 광주: ["광주광역시", "광주시"], 대전: ["대전"], 울산: ["울산"],
  세종: ["세종", "행복도시", "행정중심복합도시"], 경기: ["경기"], 강원: ["강원"], 충북: ["충북", "충청북도"], 충남: ["충남", "충청남도"],
  전북: ["전북", "전라북도"], 전남: ["전남", "전라남도"], 경북: ["경북", "경상북도"], 경남: ["경남", "경상남도"], 제주: ["제주"],
};

// 지구명 일부 검색에서 빼는 흔한 낱말
const STOP = new Set(["블록", "블럭", "이력", "사업", "승인", "변경", "취소", "최초", "세대", "세대수", "목록", "알려줘", "알려주세요", "어디", "어느", "고시", "최근", "가장", "많은", "개수", "몇개", "공공", "주택", "공공주택", "행복주택", "임대", "분양", "유형", "종료", "종료월", "사업비", "엑셀", "전국", "지역", "시도", "현재", "상태", "보여줘", "찾아줘", "있는", "없는", "언제", "얼마", "기간", "블록별", "지구별", "순서", "가까운"]);
const squash = (s: string) => s.replace(/\s+/g, "").toUpperCase();
const bnorm = (s: string) => squash(s).replace(/(BL|블록|블럭)$/, "").replace(/-/g, "");

export type Scope = { districts: DistrictSummary[]; sido: string[]; sigungu: string[]; blocks: string[]; notice: string | null; label: string };

/** 질문에서 지구·시도·시군구·블록·고시번호를 찾는다. 지구명은 긴 것부터, 별칭 포함. */
export function scopeOf(index: Index, question: string): Scope {
  const q = squash(question);
  const hit = new Map<string, DistrictSummary>();
  const names = index.districts.flatMap((d) => [d.name, ...d.aliases].map((n) => [squash(n), d] as const)).filter(([n]) => n.length >= 2).sort((a, b) => b[0].length - a[0].length);
  let rest = q;
  for (const [n, d] of names) {
    if (rest.includes(n)) { hit.set(d.name, d); rest = rest.split(n).join(" "); }
  }
  if (!hit.size) {
    // "왕숙 A-13"처럼 지구명 일부만 적은 경우: 두 글자 이상 한글 낱말이 지구명에 들어 있으면(후보 10개 이하) 그 지구로 본다.
    const words = (question.match(/[가-힣]{2,}/g) ?? [])
      .map((w) => w.replace(/(에서|으로|에게|지구|에|의|은|는|이|가|을|를|도|만)$/, ""))
      .filter((w) => w.length >= 2 && !STOP.has(w) && !Object.values(SIDO_WORDS).flat().some((s) => w.startsWith(s.slice(0, 2))));
    for (const w of words) {
      const found = index.districts.filter((d) => squash(d.name).includes(w));
      if (found.length && found.length <= 10 && !index.districts.some((d) => d.sigungu && (d.sigungu === w || d.sigungu.slice(0, -1) === w))) found.forEach((d) => hit.set(d.name, d));
    }
  }
  const digits = question.match(/(\d{4})\s*-\s*(\d{1,4})/);
  let notice: string | null = null;
  if (digits) {
    notice = `제${digits[1]}-${digits[2]}호`;
    index.districts.filter((d) => d.nos.includes(notice!)).forEach((d) => hit.set(d.name, d));
  }
  const sido = hit.size ? [] : Object.entries(SIDO_WORDS).filter(([, ws]) => ws.some((w) => rest.includes(squash(w)))).map(([s]) => s);
  const sgAll = [...new Set(index.districts.map((d) => d.sigungu).filter(Boolean) as string[])];
  const sigungu = hit.size ? [] : sgAll.filter((g) => g.length >= 2 && (rest.includes(g) || (g.length >= 3 && rest.includes(g.slice(0, -1)) && !["광주", "고성"].includes(g.slice(0, -1)))));
  const blocks = [...new Set([...question.toUpperCase().matchAll(/(?:^|[^A-Z0-9가-힣])([A-Z]{1,3}\s*-?\s*\d{1,3}(?:-\d{1,2})?)\s*(?:BL|블록|블럭)?(?![0-9])/g)].map((m) => bnorm(m[1])))];
  let districts = [...hit.values()];
  if (!districts.length && (sido.length || sigungu.length)) {
    districts = index.districts.filter((d) => sido.includes(d.sido) || (d.sigungu && sigungu.includes(d.sigungu)));
  }
  const label = hit.size ? [...hit.keys()].join(", ") : [...sido, ...sigungu].join(", ") || "전국";
  return { districts, sido, sigungu, blocks, notice, label };
}

export function monthsLeft(end: string | null, now: { y: number; m: number }) {
  return end ? (Number(end.slice(0, 4)) - now.y) * 12 + (Number(end.slice(5, 7)) - now.m) : null;
}

/** 사업 하나를 마지막 회차 기준으로 한 줄로 줄인다. */
export function blockInfo(d: DistrictSummary, p: Project, now: { y: number; m: number }): BlockInfo {
  const lastCycle = Math.max(...p.rows.map((r) => r.cycle || 1));
  const cur = p.rows.filter((r) => (r.cycle || 1) === lastCycle);
  const pick = <K extends "end" | "units" | "kind">(k: K) => [...cur].reverse().find((r) => r[k] != null && r[k] !== "")?.[k] ?? null;
  const end = (pick("end") as string | null) ?? null;
  const last = p.rows[p.rows.length - 1];
  return {
    id: `${d.name}|${p.label}`, district: d.name, sido: d.sido, sigungu: d.sigungu, block: p.label,
    units: (pick("units") as number | null) ?? null, kind: (pick("kind") as string | null) ?? null,
    end, monthsLeft: monthsLeft(end, now), state: p.state, approvals: p.rows.length,
    changes: cur.filter((r) => r.type === "변경승인").length,
    firstDate: p.rows[0].date, lastDate: last.date, lastNo: last.no, url: last.url,
    warning: p.rows.find((r) => r.flag)?.flag?.slice(0, 120) ?? null,
  };
}

/** 표에 넣을 블록 수가 많으면 질문 뜻에 맞는 순서로 앞부분만 남긴다. */
export function rank(blocks: BlockInfo[], question: string, limit: number): BlockInfo[] {
  const by = /종료|만료|끝나|임박|남은/.test(question) ? (a: BlockInfo, b: BlockInfo) => (a.monthsLeft ?? 1e9) - (b.monthsLeft ?? 1e9)
    : /세대|규모|큰|많은/.test(question) ? (a: BlockInfo, b: BlockInfo) => (b.units ?? -1) - (a.units ?? -1)
    : /취소/.test(question) ? (a: BlockInfo, b: BlockInfo) => Number(b.state === "취소") - Number(a.state === "취소") || b.lastDate.localeCompare(a.lastDate)
    : /변경.*(많|잦|여러)|차수/.test(question) ? (a: BlockInfo, b: BlockInfo) => b.changes - a.changes
    : /오래|처음|최초|먼저/.test(question) ? (a: BlockInfo, b: BlockInfo) => a.firstDate.localeCompare(b.firstDate)
    : /확인|경고|메모|불일치/.test(question) ? (a: BlockInfo, b: BlockInfo) => Number(!!b.warning) - Number(!!a.warning) || b.lastDate.localeCompare(a.lastDate)
    : (a: BlockInfo, b: BlockInfo) => b.lastDate.localeCompare(a.lastDate);
  return [...blocks].sort(by).slice(0, limit);
}

export const blockTable = (blocks: BlockInfo[]) =>
  ["id\t시도\t시군구\t세대수\t유형\t종료월\t오늘기준남은개월\t현재상태\t승인고시수\t변경승인수\t최초고시일\t최근고시일\t최근고시번호\t확인메모"]
    .concat(blocks.map((b) => [b.id, b.sido, b.sigungu ?? "-", b.units ?? "-", b.kind ?? "-", b.end ?? "자료없음", b.monthsLeft ?? "-", b.state, b.approvals, b.changes, b.firstDate, b.lastDate, b.lastNo, b.warning ?? ""].join("\t")))
    .join("\n");

export const districtTable = (ds: DistrictSummary[]) =>
  ["지구\t시도\t시군구\t사업수\t고시수\t유효사업세대수합계\t취소사업수\t첫고시일\t최근고시일"]
    .concat(ds.map((d) => [d.name, d.sido, d.sigungu ?? "-", d.projects, d.notices, d.units, d.cancel, d.first, d.last].join("\t")))
    .join("\n");
