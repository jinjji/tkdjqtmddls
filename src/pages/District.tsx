import { useState } from "react";
import { Link, useParams } from "react-router";
import Shell from "../components/Shell";
import HistoryTable, { TableNotes } from "../components/HistoryTable";
import { Badges } from "./Region";
import { SIDO_NAME, fmt, useIndex, useSido } from "../lib/history";

export default function District() {
  const { name = "" } = useParams();
  const { data: index, error } = useIndex();
  const d = index?.districts.find((x) => x.name === name);
  const { data: sido, error: e2 } = useSido(d?.sido);
  const [hideCancel, setHideCancel] = useState(false);
  const [finalOnly, setFinalOnly] = useState(false);

  if (index && !d) {
    return (
      <Shell active={null}>
        <p>‘{name}’ 지구를 찾지 못했어요. 위 검색창에서 지구명이나 고시번호로 찾아 보세요.</p>
      </Shell>
    );
  }
  const projects = (d && sido?.districts[d.name]) || [];
  const maxN = Math.max(0, ...projects.flatMap((p) => p.rows.map((r) => r.order ?? 0)));

  return (
    <Shell active={d?.sido ?? null} trail={d ? [{ to: `/r/${d.sido}`, label: SIDO_NAME[d.sido] }, { label: d.name }] : []}>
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

          {!sido && !e2 ? <p className="text-sm text-[#5b6675]">불러오는 중이에요…</p> : (
            <HistoryTable groups={[{ district: d.name, projects }]} showDistrict={false} hideCancel={hideCancel} finalOnly={finalOnly} />
          )}
          <TableNotes />
          <p className="mt-6 text-sm"><Link to={`/r/${d.sido}`} className="text-[#1f5fa8] hover:underline">{SIDO_NAME[d.sido]} 전체 표로</Link></p>
        </>
      )}
    </Shell>
  );
}
