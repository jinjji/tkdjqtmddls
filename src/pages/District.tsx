import { useState } from "react";
import { Link, useParams } from "react-router";
import Shell from "../components/Shell";
import HistoryTable, { TableNotes } from "../components/HistoryTable";
import { NewTownMark, PageHead, Segmented, Stat, StatRow, Toggle, Toolbar } from "../components/ui";
import { Badges } from "./Region";
import { NEW_TOWN, SIDO_NAME, endsSoon, fmt, regionKey, regionTitle, useIndex, useSido } from "../lib/history";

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
    <Shell active={d ? regionKey(d.sido) : null} trail={d ? [{ to: `/r/${regionKey(d.sido)}`, label: regionTitle(regionKey(d.sido)) }, { label: d.name }] : []}>
      {(error || e2) && <p role="alert" className="mb-4 text-seal">{error || e2}</p>}
      {d && (
        <>
          <PageHead title={<>{d.name}{NEW_TOWN.includes(d.name) && <NewTownMark />}</>} meta={`${SIDO_NAME[d.sido]}${d.sigungu && d.sido !== "세종" ? ` ${d.sigungu}` : ""}`}>
            {d.aliases.length > 0 && <p className="mt-1.5 text-[12.5px] text-ink-3">고시에 적힌 다른 이름: {d.aliases.join(", ")}</p>}
            <div className="mt-2"><Badges d={d} /></div>
          </PageHead>
          <StatRow>
            <Stat label="사업(블록)" value={d.projects} />
            <Stat label="고시" value={d.notices} />
            <Stat label="유효 세대수" value={fmt(d.units)} />
            <Stat label="취소" value={d.cancel} tone={d.cancel ? "seal" : undefined} />
            <Stat label="6개월 안 종료" value={sido ? projects.filter((p) => p.state === "유효" && endsSoon(p.end)).length : "–"} tone="due" />
          </StatRow>

          <Toolbar>
            <h2 className="mr-auto text-[13px] font-semibold text-ink">블록별 승인 흐름</h2>
            {d.cancel > 0 && <Toggle on={hideCancel} onClick={() => setHideCancel(!hideCancel)}>취소 숨기기</Toggle>}
            {maxN > 1 && <Segmented label="변경승인 보기" value={finalOnly} onChange={setFinalOnly} options={[[false, "변경 전체"], [true, "최종 변경만"]] as const} />}
          </Toolbar>
          <div className="mt-4" />
          {!sido && !e2 ? <p className="text-sm text-ink-3">불러오는 중이에요…</p> : (
            <HistoryTable groups={[{ district: d.name, projects }]} showDistrict={false} hideCancel={hideCancel} finalOnly={finalOnly} />
          )}
          <TableNotes />
          <p className="mt-6 text-sm"><Link to={`/r/${regionKey(d.sido)}`} className="text-ink-2 underline decoration-ink-4 underline-offset-2 hover:text-ink">{regionTitle(regionKey(d.sido))} 전체 표로 →</Link></p>
        </>
      )}
    </Shell>
  );
}
