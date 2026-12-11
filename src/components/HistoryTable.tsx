import { Link } from "react-router";
import Memo from "./Memo";
import { NewTownMark } from "./ui";
import { NEW_TOWN, endsSoon, fmt, linesOf, thisMonth, type Line, type Project, type Row } from "../lib/history";

const of = (rows: Row[], ...types: Row["type"][]) => rows.filter((r) => types.includes(r.type));
const changes = (l: Line) => of(l.rows, "변경승인");
const last = <K extends keyof Row>(l: Line, k: K) => [...l.rows].reverse().find((r) => r[k] != null)?.[k];

/** 고시 종류별 점 색: 최초=진한 회색, 변경=파랑, 정정·경미=옅은 회색, 취소=빨강. */
const DOT: Record<Row["type"], string> = {
  최초승인: "bg-ink", 변경승인: "bg-gazette", "경미한 변경": "bg-ink-4", 정정고시: "bg-ink-4", 승인취소: "bg-seal",
};

/** 표 한 칸의 고시 표지(slip): 날짜·고시번호 전체가 전자관보 원문 링크. */
function Item({ r }: { r: Row }) {
  const changed = r.before != null && r.units != null && r.before !== r.units;
  return (
    <li className="whitespace-nowrap">
      <a href={r.url} target="_blank" rel="noreferrer" title={`${r.no} 전자관보 원문 열기`}
        className="group/slip grid grid-cols-[6px_auto] items-baseline gap-x-2 rounded-[4px] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-gazette/30">
        <span aria-hidden className={`size-1.5 translate-y-[-1px] rounded-full ${DOT[r.type]}`} />
        <span className={`num text-[12.5px] leading-[18px] group-hover/slip:underline group-hover/slip:decoration-ink-4 group-hover/slip:underline-offset-2 ${r.type === "승인취소" ? "text-seal" : "text-ink"}`}>{r.date}</span>
        <span className="num col-start-2 text-[11.5px] leading-4 text-ink-3 group-hover/slip:text-gazette">{r.no}{r.type === "경미한 변경" ? " · 경미" : r.type === "정정고시" ? " · 정정" : ""}</span>
      </a>
      {(r.pre2017 || changed || r.flag) && (
        <div className="mt-1 space-y-0.5 pl-3.5">
          {r.pre2017 && <span className="inline-block rounded-[4px] bg-tag px-1 text-[10.5px] text-ink-3">2017년 이전</span>}
          {changed && <div className="num text-[11px] text-ink-2">{fmt(r.before)} → {fmt(r.units)}세대</div>}
          {r.flag && <div><Memo label="⚠ 확인 메모" text={r.flag} /></div>}
        </div>
      )}
    </li>
  );
}
const Cell = ({ rows }: { rows: Row[] }) => (rows.length ? <ul className="space-y-2">{rows.map((r) => <Item key={r.no + r.date} r={r} />)}</ul> : <span aria-label="없음" className="text-ink-4/50">–</span>);

const monthsLeft = (end: string, now = thisMonth()) => (Number(end.slice(0, 4)) - Number(now.slice(0, 4))) * 12 + Number(end.slice(5, 7)) - Number(now.slice(5, 7));

/** 사업기간 종료월과 남은 기간. 현재 회차의 유효 사업만 남은 기간을 적는다. */
function EndCell({ end, live }: { end?: string; live: boolean }) {
  if (!end) return <span className="text-[12px] text-ink-4">미확인</span>;
  const m = monthsLeft(end);
  const soon = live && endsSoon(end);
  return (
    <div className="whitespace-nowrap">
      <span className="num flex items-center gap-1.5 text-[12.5px] leading-[18px] text-ink">
        {soon && <span aria-hidden className="size-1.5 rounded-full bg-due-dot" />}{end.replace("-", ".")}
      </span>
      {live && <div className={`text-[11.5px] leading-4 ${soon ? "pl-3 font-medium text-due-ink" : m < 0 ? "text-ink-4" : "text-ink-3"}`}>{m < 0 ? "기간 지남" : m === 0 ? "이번 달" : `${m}개월 남음`}</div>}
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

  if (!lines.length) return <p className="rounded-lg border border-dashed border-rule-strong px-4 py-10 text-center text-[13px] text-ink-3">조건에 맞는 사업이 없어요. 거르기를 풀어 보세요.</p>;
  return (
    <div className="overflow-auto rounded-lg border border-rule bg-sheet" style={maxHeight ? { maxHeight } : undefined}>
      <table className="w-full min-w-[960px] border-separate border-spacing-0 text-[12.5px]">
        <thead className="sticky top-0 z-20 text-left">
          <tr>
            {heads.map((h, i) => (
              <th key={h} scope="col" className={`h-9 whitespace-nowrap border-b border-rule bg-sheet-2 px-2.5 text-[12px] font-medium text-ink-3 ${showDistrict && i === 0 ? `${stickD} w-[10rem] min-w-[10rem]` : ""} ${h === "블록" ? stickB : ""} ${h === "세대수" ? "text-right" : ""}`}>
                {dot(h) && <span aria-hidden className={`mr-1.5 inline-block size-1.5 rounded-full align-[1px] ${dot(h)}`} />}{h}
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
            const border = l.top ? "border-t border-rule-strong" : l.first ? "border-t border-rule" : "border-t border-dashed border-rule";
            const bg = "bg-sheet group-hover/row:bg-wash";
            const td = `${border} px-2.5 py-2 align-top`;
            return (
              <tr key={g.district + l.project.id + l.cycle} className="group/row">
                {showDistrict && (
                  <td className={`${td} ${stickD} ${l.top ? "" : "border-t-transparent"} bg-sheet w-[10rem] min-w-[10rem] max-w-[10rem]`}>
                    {l.top && (
                      <>
                        <Link to={`/d/${encodeURIComponent(g.district)}`} className="text-[13px] font-semibold text-ink hover:underline hover:decoration-ink-4 hover:underline-offset-2">{g.district}</Link>
                        {NEW_TOWN.includes(g.district) && <NewTownMark />}
                        {g.sub && <div className="mt-0.5 text-[11.5px] text-ink-4">{g.sub}</div>}
                      </>
                    )}
                  </td>
                )}
                <th scope="row" className={`${td} ${stickB} ${bg} max-w-56 whitespace-nowrap text-left text-[12.5px] font-medium text-ink`}>
                  {l.first ? (l.project.block ?? <span className="block min-w-36 max-w-48 whitespace-normal text-[12px] font-normal text-ink-2">{l.project.label}<span className="block text-[11px] text-ink-4">블록 미기재</span></span>) : ""}
                  {l.multi && <div className={`mt-1 w-fit rounded-[4px] px-1 text-[10.5px] font-medium ${l.cycle > 1 ? "bg-tag text-ink-2" : "text-ink-4"}`}>{l.cycle}회차{l.cycle > 1 ? " · 재승인" : ""}</div>}
                </th>
                <td className={`${td} ${bg} num whitespace-nowrap text-right leading-[18px]`}>{last(l, "units") != null ? fmt(last(l, "units") as number) : <span className="text-ink-4">–</span>}</td>
                <td className={`${td} ${bg}`}><EndCell end={end} live={live} /></td>
                <td className={`${td} ${bg}`}>
                  {firsts.length ? <Cell rows={firsts} /> : start.outside != null ? (
                    <span className="block max-w-44 pl-3.5"><Memo tone="info" label="선행 승인 고시 미수록" text={start.outside || "앞선 승인이 있었지만 그 고시를 찾지 못했어요."} /><span className="block text-[11px] text-ink-4">전자관보에서 찾지 못함</span></span>
                  ) : <span className="text-ink-4/50">–</span>}
                </td>
                {finalOnly ? (
                  <td className={`${td} ${bg}`}><Cell rows={ch.slice(-1)} />{ch.length > 1 && <div className="mt-1 pl-3.5 text-[11px] text-ink-3">{ch[ch.length - 1].order}차 변경</div>}</td>
                ) : Array.from({ length: maxN }, (_, i) => <td key={i} className={`${td} ${bg}`}><Cell rows={ch.filter((r) => r.order === i + 1)} /></td>)}
                {hasUnk && <td className={`${td} ${bg}`}><Cell rows={changes(l).filter((r) => !r.order)} /></td>}
                <td className={`${td} ${bg}`}><Cell rows={of(l.rows, "정정고시", "경미한 변경")} /></td>
                <td className={`${td} ${bg}`}><Cell rows={of(l.rows, "승인취소")} /></td>
                <td className={`${td} ${bg} whitespace-nowrap`}>
                  {l.state === "취소"
                    ? <span className="inline-flex items-center gap-1 text-[12px] font-medium text-seal"><span aria-hidden className="size-1.5 rounded-full bg-seal" />취소</span>
                    : <span className="inline-flex items-center gap-1 text-[12px] text-ink-3"><span aria-hidden className="size-1.5 rounded-full border border-ink-4" />유효</span>}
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
  const dot = (c: string) => <span aria-hidden className={`mr-1 inline-block size-1.5 rounded-full align-[1px] ${c}`} />;
  return (
    <ul className="mt-4 space-y-1 text-[12px] leading-relaxed text-ink-3">
      <li>칸의 날짜·고시번호를 누르면 전자관보 원문이 새 창으로 열려요. 점 색은 고시 종류예요: {dot("bg-ink")}최초 {dot("bg-gazette")}변경 {dot("bg-ink-4")}정정·경미 {dot("bg-seal")}취소. 세대수 아래 숫자는 변경 전 → 후예요.</li>
      <li>사업기간 종료는 그 사업의 최근 고시 원문에서 읽은 값이에요. {dot("bg-due-dot")}노란 점은 이번 달부터 6개월 안에 끝나는 사업이에요.</li>
      <li>⚠ 확인 메모와 ‘선행 승인 고시 미수록’은 마우스를 올리거나 누르면 내용이 보여요.</li>
      <li>‘2017년 이전’은 선행 승인을 잇기 위해 넣은 고시예요. ‘n회차 · 재승인’ 줄은 취소 뒤 같은 블록에서 다시 승인된 사업이에요.</li>
    </ul>
  );
}
