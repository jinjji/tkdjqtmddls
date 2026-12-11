// 승인 이력 데이터(public/data, pipeline/export_web.py가 만든다)를 읽고 화면용으로 묶는다.
import { useEffect, useState } from "react";

export type Row = {
  date: string;
  no: string;
  type: "최초승인" | "변경승인" | "승인취소" | "경미한 변경" | "정정고시";
  status: "연결" | "이력 시작" | "범위 밖 선행 고시";
  order: number | null;
  cycle: number;
  units: number | null;
  before: number | null;
  kind: string | null;
  url: string;
  name: string | null;
  pre2017?: boolean;
  outside?: string;
  flag?: string;
  end?: string;
  cost?: { before: number; after: number; unit: string };
};
export type Project = { id: string; block: string | null; label: string; state: "유효" | "취소"; units: number | null; end: string | null; rows: Row[] };
export type DistrictSummary = {
  name: string; sido: string; sigungu: string | null; aliases: string[];
  projects: number; notices: number; rows: number; units: number;
  first: string; last: string; cancel: number; pre2017: boolean; outside: number; flags: number;
  blocks: string[]; nos: string[];
};
export type SidoSummary = { sido: string; districts: number; projects: number; notices: number; units: number };
export type Index = {
  asOf: string;
  endCoverage: { have: number; valid: number };
  totals: { districts: number; projects: number; notices: number; rows: number; status: Record<string, number> };
  sido: SidoSummary[];
  districts: DistrictSummary[];
};
export type SidoData = { sido: string; districts: Record<string, Project[]> };
export type Ending = {
  sido: string; district: string; block: string | null; label: string; end: string; units: number | null;
  last: { date: string; no: string; type: Row["type"]; url: string };
};
export type EndingData = { base: string; blocks: Ending[] };

/** 탭 순서. 같은 묶음(부산·울산, 대전·충남, 광주·전남, 대구·경북)은 붙여서 보여 준다. */
export const SIDO_GROUPS = [["서울"], ["인천"], ["경기"], ["부산", "울산"], ["강원"], ["충북"], ["대전", "충남"], ["전북"], ["광주", "전남"], ["대구", "경북"], ["경남"], ["제주"], ["세종"]];
export const SIDO_ORDER = SIDO_GROUPS.flat();
/** 탭 하나 = 묶음 하나. 주소 키는 이름을 붙여 쓴다(예: 부산울산). */
export const regionKey = (sido: string) => (SIDO_GROUPS.find((g) => g.includes(sido)) ?? [sido]).join("");
export const regionMembers = (key: string) => SIDO_GROUPS.find((g) => g.join("") === key) ?? (SIDO_NAME[key] ? [key] : []);
export const regionLabel = (key: string) => regionMembers(key).join("·") || key;
export const regionTitle = (key: string) => regionMembers(key).map((s) => SIDO_NAME[s]).join("·") || key;

/** 3기 신도시 지구(남양주왕숙은 왕숙2 포함). 광명시흥은 3기 신도시가 아니므로 넣지 않는다(2026-12-11 사용자 확인). */
export const NEW_TOWN_KEY = "3기신도시";
export const NEW_TOWN = ["남양주왕숙", "남양주왕숙2", "하남교산", "인천계양", "고양창릉", "부천대장"];

export const SIDO_NAME: Record<string, string> = {
  서울: "서울특별시", 부산: "부산광역시", 대구: "대구광역시", 인천: "인천광역시", 광주: "광주광역시", 대전: "대전광역시",
  울산: "울산광역시", 세종: "세종특별자치시", 경기: "경기도", 강원: "강원특별자치도", 충북: "충청북도", 충남: "충청남도",
  전북: "전북특별자치도", 전남: "전라남도", 경북: "경상북도", 경남: "경상남도", 제주: "제주특별자치도",
};

const cache = new Map<string, Promise<unknown>>();
function load<T>(url: string): Promise<T> {
  if (!cache.has(url)) {
    cache.set(url, fetch(url).then((r) => {
      if (!r.ok) throw new Error(`${url} ${r.status}`);
      return r.json();
    }).catch((e) => { cache.delete(url); throw e; }));
  }
  return cache.get(url) as Promise<T>;
}

function useLoad<T>(url: string | null): { data: T | null; error: string | null } {
  const [state, setState] = useState<{ url: string | null; data: T | null; error: string | null }>({ url: null, data: null, error: null });
  useEffect(() => {
    if (!url) return;
    let live = true;
    load<T>(url).then((data) => live && setState({ url, data, error: null }))
      .catch(() => live && setState({ url, data: null, error: "자료를 불러오지 못했어요. 새로고침해 주세요." }));
    return () => { live = false; };
  }, [url]);
  return state.url === url ? state : { data: null, error: null };
}

export const useIndex = () => useLoad<Index>("/data/index.json");
export const useEnding = () => useLoad<EndingData>("/data/ending.json");
export const useSido = (sido: string | undefined) => useLoad<SidoData>(sido ? `/data/sido/${encodeURIComponent(sido)}.json` : null);

/** 한 사업(블록)의 이력을 재승인 회차별 줄로 나눈다. */
export type Line = { project: Project; cycle: number; multi: boolean; rows: Row[]; state: "유효" | "취소" };
export function linesOf(projects: Project[]): Line[] {
  return projects.flatMap((p) => {
    const cycles = [...new Set(p.rows.map((r) => r.cycle))].sort((a, b) => a - b);
    return cycles.map((c) => {
      const rows = p.rows.filter((r) => r.cycle === c);
      return { project: p, cycle: c, multi: cycles.length > 1, rows, state: rows[rows.length - 1].type === "승인취소" ? "취소" : "유효" } as Line;
    });
  });
}

export const fmt = (n: number | null | undefined) => (n == null ? "" : n.toLocaleString("ko-KR"));
export const ym = (d: string) => d.slice(0, 7).replace("-", ".");

/** 검색: 지구명·별칭·블록·고시번호. 고시번호는 "2015-667", "제2015-667호", "2015667" 모두 받는다. */
export type Hit = { d: DistrictSummary; why: string; score: number };
const norm = (s: string) => s.toUpperCase().replace(/[\s\-_.·]|지구|BL$|블록$/g, "");
export function search(index: Index, q: string, limit = 12): Hit[] {
  const raw = q.trim();
  if (!raw) return [];
  const n = norm(raw);
  const digits = raw.replace(/[^0-9]/g, "");
  const noLike = /^\D*\d{4}\D*\d+\D*$/.test(raw) && digits.length >= 5;
  const hits: Hit[] = [];
  for (const d of index.districts) {
    const name = norm(d.name);
    if (name === n) hits.push({ d, why: "지구명", score: 0 });
    else if (name.startsWith(n)) hits.push({ d, why: "지구명", score: 1 });
    else if (name.includes(n)) hits.push({ d, why: "지구명", score: 2 });
    else if (d.aliases.some((a) => norm(a).includes(n))) hits.push({ d, why: `다른 이름 ${d.aliases.find((a) => norm(a).includes(n))}`, score: 3 });
    else if (d.sigungu && norm(d.sigungu).startsWith(n) && n.length >= 2) hits.push({ d, why: d.sigungu, score: 5 });
    else if (noLike) {
      const m = d.nos.find((x) => x.replace(/[^0-9]/g, "") === digits);
      if (m) hits.push({ d, why: `고시 ${m}`, score: 0 });
    } else {
      // "고양지축 A-2" 처럼 지구와 블록을 같이 적은 경우
      const parts = raw.split(/\s+/);
      if (parts.length > 1 && norm(d.name).includes(norm(parts[0]))) {
        const b = d.blocks.find((x) => norm(x) === norm(parts.slice(1).join("")));
        if (b) hits.push({ d, why: `블록 ${b}`, score: 0 });
      }
    }
  }
  return hits.sort((a, b) => a.score - b.score || a.d.name.localeCompare(b.d.name, "ko")).slice(0, limit);
}

/** 'YYYY-MM'에 n개월을 더한다. */
export function addMonths(ymStr: string, n: number) {
  const t = Number(ymStr.slice(0, 4)) * 12 + Number(ymStr.slice(5, 7)) - 1 + n;
  return `${Math.floor(t / 12)}-${String((t % 12) + 1).padStart(2, "0")}`;
}
/** 오늘이 속한 달 'YYYY-MM'. */
export function thisMonth(d = new Date()) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
}
/** 종료월이 이번 달~6개월 뒤에 드는지. */
export function endsSoon(end: string | null | undefined, now = thisMonth()) {
  return !!end && end >= now && end <= addMonths(now, 6);
}
