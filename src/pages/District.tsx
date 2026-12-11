import { useState } from "react";
import { Link, useParams } from "react-router";
import SiteHeader from "../components/SiteHeader";
import ChatWidget from "../components/ChatWidget";
import { Badges } from "./Region";
import { SIDO_NAME, fmt, linesOf, useIndex, useSido, type Line, type Row } from "../lib/history";

const of = (rows: Row[], ...types: Row["type"][]) => rows.filter((r) => types.includes(r.type));

function Item({ r }: { r: Row }) {
  const changed = r.before != null && r.units != null && r.before !== r.units;
  return (
    <li className="whitespace-nowrap">
      <a href={r.url} target="_blank" rel="noreferrer" className="tabular-nums text-[#18222f] underline decoration-[#c9d1db] underline-offset-2 hover:text-[#1f5fa8] hover:decoration-[#1f5fa8]" title="전자관보 원문 열기">{r.date}</a>
      {r.pre2017 && <span className="ml-1.5 rounded bg-[#e9ecf0] px-1 py-px text-[11px] text-[#4a5563]">2017년 이전</span>}
      <div className="text-xs text-[#5b6675]">{r.no}</div>
      {changed && <div className="text-xs tabular-nums text-[#1f5fa8]">{fmt(r.before)} → {fmt(r.units)}세대</div>}
      {r.flag && <div className="max-w-52 whitespace-normal text-xs text-[#8a560c]" title={r.flag}>⚠ 확인 메모</div>}
    </li>
  );
}
const Cell = ({ rows }: { rows: Row[] }) => (rows.length ? <ul className="space-y-2">{rows.map((r) => <Item key={r.no + r.date} r={r} />)}</ul> : <span className="text-[#b3bbc6]">-</span>);

export default function District() {
  const { name = "" } = useParams();
  const { data: index, error } = useIndex();
  const d = index?.districts.find((x) => x.name === name);
  const { data: sido, error: e2 } = useSido(d?.sido);
  const [hideCancel, setHideCancel] = useState(false);
  const [finalOnly, setFinalOnly] = useState(false);

  if (index && !d) {
    return (
      <div className="min-h-screen bg-[#f3f5f7]"><SiteHeader />
        <main className="mx-auto max-w-[1440px] px-4 py-10 md:px-8"><p>‘{name}’ 지구를 찾지 못했어요. 위 검색창에서 지구명이나 고시번호로 찾아 보세요.</p></main>
      </div>
    );
  }
  const projects = (d && sido?.districts[d.name]) || [];
  const all = linesOf(projects);
  const lines = hideCancel ? all.filter((l) => l.state !== "취소") : all;
  const shown = lines.map((l, i) => ({ ...l, first: i === 0 || lines[i - 1].project.id !== l.project.id }));
  const changes = (l: Line) => of(l.rows, "변경승인");
  const maxN = Math.max(1, ...lines.flatMap((l) => changes(l).map((r) => r.order ?? 0)));
  const hasUnk = lines.some((l) => changes(l).some((r) => !r.order));
  const hasEnd = lines.some((l) => l.rows.some((r) => r.end));
  const last = <K extends keyof Row>(l: Line, k: K) => [...l.rows].reverse().find((r) => r[k] != null)?.[k];
  const heads = ["블록", "세대수", "유형", ...(hasEnd ? ["사업기간 종료"] : []), "최초승인", ...(finalOnly ? ["최종 변경승인"] : Array.from({ length: maxN }, (_, i) => `변경 ${i + 1}차`)), ...(hasUnk ? ["차수 미확정 변경"] : []), "정정·경미한 변경", "승인취소", "현재"];

  return (
    <div className="min-h-screen bg-[#f3f5f7] text-[#18222f]" style={{ wordBreak: "keep-all" }}>
      <SiteHeader trail={d ? [{ to: `/r/${d.sido}`, label: SIDO_NAME[d.sido] }, { label: d.name }] : []} />
      <main className="mx-auto max-w-[1440px] px-4 pb-16 pt-6 md:px-8">
        {(error || e2) && <p role="alert" className="mb-4 text-[#b42318]">{error || e2}</p>}
        {d && (
          <>
            <div className="flex flex-wrap items-end gap-x-4 gap-y-2">
              <h1 className="text-[26px] font-bold tracking-[-0.025em] md:text-[30px]">{d.name}</h1>
              <p className="pb-1 text-[15px] text-[#4a5563]">{SIDO_NAME[d.sido]}{d.sigungu && d.sido !== "세종" ? ` ${d.sigungu}` : ""}</p>
            </div>
            {d.aliases.length > 0 && <p className="mt-1 text-sm text-[#5b6675]">고시에 적힌 다른 이름: {d.aliases.join(", ")}</p>}
            <p className="mt-2 text-[15px] text-[#4a5563]">사업 {d.projects}개, 고시 {d.notices}건{d.units > 0 && <>, 유효 사업 세대수 합계 {fmt(d.units)}세대</>}</p>
            <div className="mt-2"><Badges d={d} /></div>

            <div className="mb-3 mt-6 flex flex-wrap items-center gap-3">
              <h2 className="mr-auto text-base font-bold">블록별 승인 이력</h2>
              {d.cancel > 0 && (
                <button onClick={() => setHideCancel(!hideCancel)} aria-pressed={hideCancel} className={`rounded-md border px-3 py-1.5 text-sm ${hideCancel ? "border-[#18222f] bg-[#18222f] text-white" : "border-[#c9d1db] bg-white hover:bg-[#eef1f5]"}`}>
                  {hideCancel ? "취소된 사업 숨기는 중" : "취소된 사업 숨기기"}
                </button>
              )}
              {maxN > 1 && (
                <div role="group" aria-label="변경승인 보기" className="flex overflow-hidden rounded-md border border-[#c9d1db] bg-white text-sm">
                  {([[false, "변경 전체"], [true, "최종 변경만"]] as const).map(([v, t]) => (
                    <button key={t} onClick={() => setFinalOnly(v)} aria-pressed={finalOnly === v} className={`px-3 py-1.5 ${finalOnly === v ? "bg-[#18222f] text-white" : "hover:bg-[#eef1f5]"}`}>{t}</button>
                  ))}
                </div>
              )}
            </div>

            {!sido && !e2 && <p className="text-sm text-[#5b6675]">불러오는 중이에요…</p>}
            {sido && (
              <div className="overflow-x-auto rounded-lg border border-[#d7dde5] bg-white">
                <table className="w-full min-w-[820px] text-sm">
                  <thead className="bg-[#f7f9fb] text-left text-xs text-[#5b6675]">
                    <tr>{heads.map((h) => <th key={h} scope="col" className="whitespace-nowrap px-3 py-2.5 font-medium">{h}</th>)}</tr>
                  </thead>
                  <tbody>
                    {shown.map((l) => {
                      const start = l.rows[0];
                      const firsts = of(l.rows, "최초승인");
                      const ch = changes(l).filter((r) => r.order);
                      return (
                        <tr key={l.project.id + l.cycle} className={`align-top ${l.first ? "border-t border-[#d7dde5]" : "border-t border-dashed border-[#e4e8ee]"} ${l.cycle > 1 ? "bg-[#f4f1fb]" : ""}`}>
                          <th scope="row" className="max-w-56 whitespace-nowrap px-3 py-2.5 text-left font-semibold">
                            {l.first ? (l.project.block ?? <span className="block min-w-40 whitespace-normal text-xs font-normal text-[#4a5563]">{l.project.label}<span className="block text-[11px] text-[#8a94a3]">블록 미기재</span></span>) : ""}
                            {l.multi && <div className="mt-1 w-fit rounded bg-[#e7e1f5] px-1.5 py-px text-[11px] font-normal text-[#4b3a7a]">{l.cycle}회차{l.cycle > 1 ? " 재승인" : ""}</div>}
                          </th>
                          <td className="whitespace-nowrap px-3 py-2.5 text-right tabular-nums">{last(l, "units") != null ? `${fmt(last(l, "units") as number)}세대` : <span className="text-[#b3bbc6]">-</span>}</td>
                          <td className="max-w-40 px-3 py-2.5 text-[13px]">{(last(l, "kind") as string) ?? <span className="text-[#b3bbc6]">-</span>}</td>
                          {hasEnd && <td className="whitespace-nowrap px-3 py-2.5 font-semibold tabular-nums">{(last(l, "end") as string)?.replace("-", ".") ?? <span className="font-normal text-[#b3bbc6]">-</span>}</td>}
                          <td className="px-3 py-2.5">
                            {firsts.length ? <Cell rows={firsts} /> : start.outside != null ? (
                              <span className="block max-w-44 text-xs text-[#5b6675]" title={start.outside}>선행 승인 고시 미수록<span className="block text-[11px] text-[#8a94a3]">(전자관보에서 찾지 못함)</span></span>
                            ) : <span className="text-[#b3bbc6]">-</span>}
                          </td>
                          {finalOnly ? (
                            <td className="px-3 py-2.5"><Cell rows={ch.slice(-1)} />{ch.length > 1 && <div className="mt-1 text-xs text-[#1f7a4d]">{ch[ch.length - 1].order}차</div>}</td>
                          ) : Array.from({ length: maxN }, (_, i) => <td key={i} className="px-3 py-2.5"><Cell rows={ch.filter((r) => r.order === i + 1)} /></td>)}
                          {hasUnk && <td className="px-3 py-2.5"><Cell rows={changes(l).filter((r) => !r.order)} /></td>}
                          <td className="px-3 py-2.5"><Cell rows={of(l.rows, "정정고시", "경미한 변경")} /></td>
                          <td className="px-3 py-2.5"><Cell rows={of(l.rows, "승인취소")} /></td>
                          <td className="whitespace-nowrap px-3 py-2.5">{l.state === "취소" ? <span className="font-semibold text-[#b42318]">취소</span> : "유효"}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
            <ul className="mt-4 space-y-1 text-xs leading-relaxed text-[#5b6675]">
              <li>날짜를 누르면 전자관보 원문이 새 창으로 열려요. 파란 글씨는 그 고시의 세대수 변경 전 → 후예요.</li>
              <li>‘2017년 이전’은 2017년 이후 고시의 선행 승인을 잇기 위해 넣은 고시예요. ‘선행 승인 고시 미수록’은 변경 고시에 변경 전 값이 있어 앞선 승인이 있었지만 그 고시를 찾지 못한 경우예요.</li>
              <li>⚠ 확인 메모에 마우스를 올리면 값 비교 결과를 볼 수 있어요. 보라색 줄은 취소 뒤 같은 블록에서 다시 승인된 사업이에요.</li>
            </ul>
            <p className="mt-6 text-sm"><Link to={`/r/${d.sido}`} className="text-[#1f5fa8] hover:underline">{SIDO_NAME[d.sido]} 지구 목록으로</Link></p>
          </>
        )}
      </main>
      <ChatWidget />
    </div>
  );
}
