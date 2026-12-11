import { Link } from "react-router";
import Memo from "./Memo";
import { NewTownMark } from "./ui";
import { NEW_TOWN, endsSoon, fmt, linesOf, thisMonth, type Line, type Project, type Row } from "../lib/history";

const of = (rows: Row[], ...types: Row["type"][]) => rows.filter((r) => types.includes(r.type));
const changes = (l: Line) => of(l.rows, "변경승인");
const last = <K extends keyof Row>(l: Line, k: K) => [...l.rows].reverse().find((r) => r[k] != null)?.[k];

/** 사건 종류별 표지 색: 최초=먹, 변경=관보 군청, 정정·경미=회색, 취소=인주. */
const RULE: Record<Row["type"], string> = {
  최초승인: "border-ink", 변경승인: "border-gazette", "경미한 변경": "border-ink-4", 정정고시: "border-ink-4", 승인취소: "border-seal",
};

/** 표 한 칸의 고시 표지(slip): 날짜·고시번호 전체가 전자관보 원문 링크. */
function Item({ r }: { r: Row }) {
  const changed = r.before != null && r.units != null && r.before !== r.units;
  return (
    <li className="whitespace-nowrap">
      <a href={r.url} target="_blank" rel="noreferrer" title={`${r.no} 전자관보 원문 열기`}
        className={`group/slip -ml-px block border-l-2 py-0.5 pl-2 pr-1 hover:bg-gazette-wash ${RULE[r.type]}`}>
        <span className={`num block text-[13px] font-medium leading-snug group-hover/slip:text-gazette ${r.type === "승인취소" ? "text-seal" : "text-ink"}`}>{r.date}</span>
        <span className="num block text-[11.5px] leading-snug text-ink-3 group-hover/slip:text-gazette group-hover/slip:underline">{r.no}{r.type === "경미한 변경" ? " · 경미" : r.type === "정정고시" ? " · 정정" : ""}</span>
      </a>
      {(r.pre2017 || changed || r.flag) && (
        <div className="mt-1 space-y-0.5 pl-2.5">
          {r.pre2017 && <span className="inline-block rounded-[3px] bg-tag px-1 text-[10.5px] text-ink-2">2017년 이전</span>}
          {changed && <div className="num text-[11.5px] text-gazette">{fmt(r.before)} → {fmt(r.units)}세대</div>}
          {r.flag && <div><Memo label="⚠ 확인 메모" text={r.flag} /></div>}
        </div>
      )}
    </li>
  );
}
const Cell = ({ rows }: { rows: Row[] }) => (rows.length ? <ul className="space-y-2.5">{rows.map((r) => <Item key={r.no + r.date} r={r} />)}</ul> : <span aria-label="없음" className="text-rule-strong">·</span>);

const monthsLeft = (end: string, now = thisMonth()) => (Number(end.slice(0, 4)) - Number(now.slice(0, 4))) * 12 + Number(end.slice(5, 7)) - Number(now.slice(5, 7));

/** 사업기간 종료월과 남은 기간. 현재 회차의 유효 사업만 남은 기간을 적는다. */
function EndCell({ end, live }: { end?: string; live: boolean }) {
  if (!end) return <span className="text-[12px] text-ink-4">미확인</span>;
  const m = monthsLeft(end);
  const soon = live && endsSoon(end);
  return (
    <div className="whitespace-nowrap">
      <span className={`num text-[14px] font-semibold ${soon ? "rounded-[3px] bg-due px-1.5 py-0.5 text-due-ink" : "text-ink"}`}>{end.replace("-", ".")}</span>
      {live && <div className={`mt-1 text-[11px] ${soon ? "font-medium text-due-ink" : m < 0 ? "text-ink-4" : "text-ink-3"}`}>{m < 0 ? "기간 지남" : m === 0 ? "이번 달 종료" : `${m}개월 남음`}</div>}
    </div>
  );
}

export type Group = { district: string; sub?: string | null; projects: Project[] };

/**
 * 블록별 승인 흐름 표. 행 = 지구·블록(재승인 회차는 따로), 열 = 최초승인 → 변경 n차 → 정정·경미 → 취소 → 현재.
 * showDistrict면 맨 앞에 지구 열을 두고 지구 첫 줄에만 이름(지구 화면 링크)을 적는다.
 */
export default function HistoryTable({ groups, showDistrict, hideCancel, finalOnly, maxHeight }: {
  groups: Group[]; showDistrict: boolean; hideCancel: boolean; finalOnly: boolean; maxHeight?: string;
}) {
  const sets = groups.map((g) => {
    const all = linesOf(g.projects);
    const lines = hideCancel ? all.filter((l) => l.state !== "취소") : all;
    return { g, lines: lines.map((l, i) => ({ ...l, first: i === 0 || lines[i - 1].project.id !== l.project.id, top: i === 0 })) };
  }).filter((s) => s.lines.length);
  const lines = sets.flatMap((s) => s.lines);
  const maxN = Math.max(1, ...lines.flatMap((l) => changes(l).map((r) => r.order ?? 0)));
  const hasUnk = lines.some((l) => changes(l).some((r) => !r.order));
  const heads = [
    ...(showDistrict ? ["지구"] : []), "블록", "세대수", "사업기간 종료", "최초승인",
    ...(finalOnly ? ["최종 변경승인"] : Array.from({ length: maxN }, (_, i) => `변경 ${i + 1}차`)),
    ...(hasUnk ? ["차수 미확정 변경"] : []), "정정·경미한 변경", "승인취소", "현재",
  ];
  // 고정 열: 지구(10rem)·블록. 모바일에서는 고정하지 않는다.
  const stickD = "md:sticky md:left-0 md:z-10";
  const stickB = showDistrict ? "md:sticky md:left-[10rem] md:z-10" : "md:sticky md:left-0 md:z-10";
  const dot = (h: string) => h === "최초승인" ? "bg-ink" : h.startsWith("변경") || h.startsWith("최종") || h.startsWith("차수") ? "bg-gazette" : h === "승인취소" ? "bg-seal" : h.startsWith("정정") ? "bg-ink-4" : "";

  if (!lines.length) return <p className="rounded-lg border border-rule bg-sheet px-4 py-8 text-center text-sm text-ink-3">조건에 맞는 사업이 없어요. 거르기를 풀어 보세요.</p>;
  return (
    <div className="overflow-auto rounded-lg border border-rule bg-sheet" style={maxHeight ? { maxHeight } : undefined}>
      <table className="w-full min-w-[960px] border-separate border-spacing-0 text-[13px]">
        <thead className="sticky top-0 z-20 text-left">
          <tr>
            {heads.map((h, i) => (
              <th key={h} scope="col" className={`whitespace-nowrap border-b border-rule-strong bg-sheet-2 px-3 py-2 text-[11px] font-semibold tracking-[0.02em] text-ink-3 ${showDistrict && i === 0 ? `${stickD} w-[10rem] min-w-[10rem]` : ""} ${h === "블록" ? stickB : ""} ${h === "세대수" ? "text-right" : ""}`}>
                {dot(h) && <span aria-hidden className={`mr-1.5 inline-block size-1.5 rounded-full align-middle ${dot(h)}`} />}{h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {sets.flatMap(({ g, lines }) => lines.map((l) => {
            const firsts = of(l.rows, "최초승인");
            const ch = changes(l).filter((r) => r.order);
            const start = l.rows[0];
            const end = last(l, "end") as string | undefined;
            const live = l.state === "유효" && l.cycle === Math.max(...l.project.rows.map((r) => r.cycle));
            const border = l.top ? "border-t border-rule-strong" : l.first ? "border-t border-rule" : "border-t border-dashed border-rule-soft";
            const bg = `${l.cycle > 1 ? "bg-recur-wash" : "bg-sheet"} group-hover/row:bg-wash`;
            const td = `${border} px-3 py-2.5 align-top`;
            return (
              <tr key={g.district + l.project.id + l.cycle} className="group/row">
                {showDistrict && (
                  <td className={`${td} ${stickD} ${l.top ? "" : "border-t-transparent"} bg-sheet w-[10rem] min-w-[10rem] max-w-[10rem]`}>
                    {l.top && (
                      <>
                        <Link to={`/d/${encodeURIComponent(g.district)}`} className="text-[14px] font-semibold text-ink hover:text-gazette hover:underline">{g.district}</Link>
                        {NEW_TOWN.includes(g.district) && <NewTownMark />}
                        {g.sub && <div className="mt-0.5 text-[11.5px] text-ink-3">{g.sub}</div>}
                      </>
                    )}
                  </td>
                )}
                <th scope="row" className={`${td} ${stickB} ${bg} max-w-56 whitespace-nowrap text-left text-[13.5px] font-semibold text-ink`}>
                  {l.first ? (l.project.block ?? <span className="block min-w-36 max-w-48 whitespace-normal text-[12px] font-normal text-ink-2">{l.project.label}<span className="block text-[11px] text-ink-4">블록 미기재</span></span>) : ""}
                  {l.multi && <div className="mt-1 w-fit rounded-[3px] bg-recur-wash px-1.5 text-[10.5px] font-medium text-recur-ink">{l.cycle}회차{l.cycle > 1 ? " · 재승인" : ""}</div>}
                </th>
                <td className={`${td} ${bg} num whitespace-nowrap text-right`}>{last(l, "units") != null ? <>{fmt(last(l, "units") as number)}<span className="ml-0.5 text-[11px] text-ink-3">세대</span></> : <span className="text-ink-4">-</span>}</td>
                <td className={`${td} ${bg}`}><EndCell end={end} live={live} /></td>
                <td className={`${td} ${bg}`}>
                  {firsts.length ? <Cell rows={firsts} /> : start.outside != null ? (
                    <span className="block max-w-44 border-l-2 border-dashed border-ink-4 pl-2"><Memo tone="info" label="선행 승인 고시 미수록" text={start.outside || "앞선 승인이 있었지만 그 고시를 찾지 못했어요."} /><span className="block text-[11px] text-ink-4">전자관보에서 찾지 못함</span></span>
                  ) : <span className="text-rule-strong">·</span>}
                </td>
                {finalOnly ? (
                  <td className={`${td} ${bg}`}><Cell rows={ch.slice(-1)} />{ch.length > 1 && <div className="mt-1 pl-2.5 text-[11px] text-ink-3">{ch[ch.length - 1].order}차 변경</div>}</td>
                ) : Array.from({ length: maxN }, (_, i) => <td key={i} className={`${td} ${bg}`}><Cell rows={ch.filter((r) => r.order === i + 1)} /></td>)}
                {hasUnk && <td className={`${td} ${bg}`}><Cell rows={changes(l).filter((r) => !r.order)} /></td>}
                <td className={`${td} ${bg}`}><Cell rows={of(l.rows, "정정고시", "경미한 변경")} /></td>
                <td className={`${td} ${bg}`}><Cell rows={of(l.rows, "승인취소")} /></td>
                <td className={`${td} ${bg} whitespace-nowrap`}>
                  {l.state === "취소"
                    ? <span className="inline-block rounded-[3px] border border-seal px-1.5 text-[11.5px] font-bold text-seal">취소</span>
                    : <span className="text-[12px] text-ink-3">유효</span>}
                </td>
              </tr>
            );
          }))}
        </tbody>
      </table>
    </div>
  );
}

export function TableNotes() {
  return (
    <ul className="mt-3 space-y-1 text-[12px] leading-relaxed text-ink-3">
      <li>칸의 날짜·고시번호를 누르면 전자관보 원문이 새 창으로 열려요. 왼쪽 선 색은 고시 종류예요(검정 최초 · 파랑 변경 · 회색 정정·경미 · 빨강 취소). 파란 숫자는 세대수 변경 전 → 후예요.</li>
      <li>사업기간 종료는 그 사업의 최근 고시 원문에서 읽은 값이에요. 노란 칸은 이번 달부터 6개월 안에 끝나는 사업이에요.</li>
      <li>⚠ 확인 메모와 ‘선행 승인 고시 미수록’은 마우스를 올리거나 누르면 내용이 보여요.</li>
      <li>‘2017년 이전’은 선행 승인을 잇기 위해 넣은 고시이고, ‘선행 승인 고시 미수록’은 앞선 승인이 있었지만 그 고시를 찾지 못한 경우예요. 보라색 줄은 취소 뒤 같은 블록에서 다시 승인된 사업이에요.</li>
    </ul>
  );
}
