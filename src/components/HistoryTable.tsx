import { Link } from "react-router";
import Memo from "./Memo";
import { NEW_TOWN, endsSoon, fmt, linesOf, type Line, type Project, type Row } from "../lib/history";

const of = (rows: Row[], ...types: Row["type"][]) => rows.filter((r) => types.includes(r.type));
const changes = (l: Line) => of(l.rows, "변경승인");
const last = <K extends keyof Row>(l: Line, k: K) => [...l.rows].reverse().find((r) => r[k] != null)?.[k];

/** 표 한 칸의 고시: 날짜와 고시번호 전체가 전자관보 원문 링크. */
function Item({ r }: { r: Row }) {
  const changed = r.before != null && r.units != null && r.before !== r.units;
  return (
    <li className="whitespace-nowrap">
      <a href={r.url} target="_blank" rel="noreferrer" title={`${r.no} 전자관보 원문 열기`}
        className="group block rounded px-1 -mx-1 hover:bg-[#eaf1f9]">
        <span className="block tabular-nums text-[#18222f] underline decoration-[#c9d1db] underline-offset-2 group-hover:text-[#1f5fa8] group-hover:decoration-[#1f5fa8]">{r.date}</span>
        <span className="block text-xs text-[#5b6675] group-hover:text-[#1f5fa8]">{r.no}</span>
      </a>
      {r.pre2017 && <span className="mt-0.5 inline-block rounded bg-[#e9ecf0] px-1 py-px text-[11px] text-[#4a5563]">2017년 이전</span>}
      {changed && <div className="text-xs tabular-nums text-[#1f5fa8]">{fmt(r.before)} → {fmt(r.units)}세대</div>}
      {r.flag && <div><Memo label="⚠ 확인 메모" text={r.flag} /></div>}
    </li>
  );
}
const Cell = ({ rows }: { rows: Row[] }) => (rows.length ? <ul className="space-y-2">{rows.map((r) => <Item key={r.no + r.date} r={r} />)}</ul> : <span className="text-[#b3bbc6]">-</span>);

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
  // 고정 열: 지구(9.5rem)·블록. 모바일에서는 고정하지 않는다.
  const stickD = "md:sticky md:left-0 md:z-10";
  const stickB = showDistrict ? "md:sticky md:left-[9.5rem] md:z-10" : "md:sticky md:left-0 md:z-10";

  if (!lines.length) return <p className="rounded-lg border border-[#d7dde5] bg-white px-4 py-6 text-sm text-[#5b6675]">보여 줄 사업이 없어요.</p>;
  return (
    <div className="overflow-auto rounded-lg border border-[#d7dde5] bg-white" style={maxHeight ? { maxHeight } : undefined}>
      <table className="w-full min-w-[900px] border-separate border-spacing-0 text-sm">
        <thead className="sticky top-0 z-20 bg-[#f7f9fb] text-left text-xs text-[#5b6675]">
          <tr>
            {heads.map((h, i) => (
              <th key={h} scope="col" className={`whitespace-nowrap border-b border-[#d7dde5] bg-[#f7f9fb] px-3 py-2.5 font-medium ${showDistrict && i === 0 ? `${stickD} w-[9.5rem] min-w-[9.5rem]` : ""} ${h === "블록" ? stickB : ""}`}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {sets.flatMap(({ g, lines }) => lines.map((l) => {
            const firsts = of(l.rows, "최초승인");
            const ch = changes(l).filter((r) => r.order);
            const start = l.rows[0];
            const end = last(l, "end") as string | undefined;
            const soon = l.state === "유효" && l.cycle === Math.max(...l.project.rows.map((r) => r.cycle)) && endsSoon(end);
            const border = l.top ? "border-t-2 border-[#9aa6b5]" : l.first ? "border-t border-[#d7dde5]" : "border-t border-dashed border-[#e4e8ee]";
            const bg = l.cycle > 1 ? "bg-[#f4f1fb]" : "bg-white";
            const td = `${border} px-3 py-2.5 align-top`;
            return (
              <tr key={g.district + l.project.id + l.cycle}>
                {showDistrict && (
                  <td className={`${td} ${stickD} ${l.top ? "bg-white" : "bg-white"} w-[9.5rem] min-w-[9.5rem] max-w-[9.5rem]`}>
                    {l.top && (
                      <>
                        <Link to={`/d/${encodeURIComponent(g.district)}`} className="font-semibold text-[#18222f] hover:text-[#1f5fa8] hover:underline">{g.district}</Link>
                        {NEW_TOWN.includes(g.district) && <span className="ml-1 inline-block rounded bg-[#1f5fa8] px-1.5 py-px align-[1px] text-[10px] font-semibold text-white">3기 신도시</span>}
                        {g.sub && <div className="text-xs text-[#5b6675]">{g.sub}</div>}
                      </>
                    )}
                  </td>
                )}
                <th scope="row" className={`${td} ${stickB} ${bg} max-w-56 whitespace-nowrap text-left font-semibold`}>
                  {l.first ? (l.project.block ?? <span className="block min-w-36 max-w-48 whitespace-normal text-xs font-normal text-[#4a5563]">{l.project.label}<span className="block text-[11px] text-[#8a94a3]">블록 미기재</span></span>) : ""}
                  {l.multi && <div className="mt-1 w-fit rounded bg-[#e7e1f5] px-1.5 py-px text-[11px] font-normal text-[#4b3a7a]">{l.cycle}회차{l.cycle > 1 ? " 재승인" : ""}</div>}
                </th>
                <td className={`${td} ${bg} whitespace-nowrap text-right tabular-nums`}>{last(l, "units") != null ? `${fmt(last(l, "units") as number)}세대` : <span className="text-[#b3bbc6]">-</span>}</td>
                <td className={`${td} ${bg} whitespace-nowrap tabular-nums`}>
                  {end ? <span className={soon ? "rounded bg-[#fff1d6] px-1.5 py-0.5 font-semibold text-[#8a4b00]" : "font-semibold"} title={soon ? "6개월 안에 사업기간이 끝나요" : undefined}>{end.replace("-", ".")}</span> : <span className="text-[#b3bbc6]">-</span>}
                </td>
                <td className={`${td} ${bg}`}>
                  {firsts.length ? <Cell rows={firsts} /> : start.outside != null ? (
                    <span className="block max-w-44"><Memo tone="info" label="선행 승인 고시 미수록" text={start.outside || "앞선 승인이 있었지만 그 고시를 찾지 못했어요."} /><span className="block text-[11px] text-[#8a94a3]">(전자관보에서 찾지 못함)</span></span>
                  ) : <span className="text-[#b3bbc6]">-</span>}
                </td>
                {finalOnly ? (
                  <td className={`${td} ${bg}`}><Cell rows={ch.slice(-1)} />{ch.length > 1 && <div className="mt-1 text-xs text-[#1f7a4d]">{ch[ch.length - 1].order}차</div>}</td>
                ) : Array.from({ length: maxN }, (_, i) => <td key={i} className={`${td} ${bg}`}><Cell rows={ch.filter((r) => r.order === i + 1)} /></td>)}
                {hasUnk && <td className={`${td} ${bg}`}><Cell rows={changes(l).filter((r) => !r.order)} /></td>}
                <td className={`${td} ${bg}`}><Cell rows={of(l.rows, "정정고시", "경미한 변경")} /></td>
                <td className={`${td} ${bg}`}><Cell rows={of(l.rows, "승인취소")} /></td>
                <td className={`${td} ${bg} whitespace-nowrap`}>{l.state === "취소" ? <span className="font-semibold text-[#b42318]">취소</span> : "유효"}</td>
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
    <ul className="mt-3 space-y-1 text-xs leading-relaxed text-[#5b6675]">
      <li>칸의 날짜·고시번호를 누르면 전자관보 원문이 새 창으로 열려요. 파란 글씨는 그 고시의 세대수 변경 전 → 후예요.</li>
      <li>사업기간 종료는 그 사업의 최근 고시 원문에서 읽은 값이에요. 노란 칸은 이번 달부터 6개월 안에 끝나는 사업이에요.</li>
      <li>⚠ 확인 메모와 ‘선행 승인 고시 미수록’은 마우스를 올리거나 누르면 내용이 보여요.</li>
      <li>‘2017년 이전’은 선행 승인을 잇기 위해 넣은 고시이고, ‘선행 승인 고시 미수록’은 앞선 승인이 있었지만 그 고시를 찾지 못한 경우예요. 보라색 줄은 취소 뒤 같은 블록에서 다시 승인된 사업이에요.</li>
    </ul>
  );
}
