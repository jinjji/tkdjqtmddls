import { useMemo, useState } from "react";
import { Link, useParams } from "react-router";
import Shell from "../components/Shell";
import HistoryTable, { TableNotes } from "../components/HistoryTable";
import { Chip, FilterInput, PageHead, Segmented, Toggle, Toolbar } from "../components/ui";
import { endsSoon, fmt, regionMembers, regionTitle, useIndex, useSido, type DistrictSummary } from "../lib/history";

const tag = "rounded-[4px] bg-tag px-1.5 text-[11.5px] leading-5";
export function Badges({ d }: { d: DistrictSummary }) {
  return (
    <span className="flex flex-wrap gap-1.5">
      {d.cancel > 0 && <span className={`${tag} text-seal`}>취소 {d.cancel}</span>}
      {d.pre2017 && <span className={`${tag} text-ink-2`}>2017년 이전 이력</span>}
      {d.outside > 0 && <span className={`${tag} text-ink-2`} title="선행 승인이 있으나 그 고시를 목록에서 찾지 못한 행">선행 미수록 {d.outside}</span>}
      {d.flags > 0 && <span className={`${tag} text-memo`} title="값 비교에서 차이가 있었거나 확인 메모가 있는 행">확인 메모 {d.flags}</span>}
    </span>
  );
}

const squash = (s: string) => s.toUpperCase().replace(/\s|-/g, "");

export default function Region() {
  const { sido: key = "" } = useParams();
  const members = regionMembers(key);
  const multi = members.length > 1;
  const { data, error } = useIndex();
  const s1 = useSido(members[0]);
  const s2 = useSido(members[1]);
  const detail = s1.data && (!members[1] || s2.data) ? { districts: { ...s1.data.districts, ...(s2.data?.districts ?? {}) } } : null;
  const e2 = s1.error || s2.error;
  const [sg, setSg] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [hideCancel, setHideCancel] = useState(false);
  const [finalOnly, setFinalOnly] = useState(false);
  const [soonOnly, setSoonOnly] = useState(false);

  const all = useMemo(() => (data ? data.districts.filter((d) => members.includes(d.sido)) : []), [data, key]); // eslint-disable-line react-hooks/exhaustive-deps
  const where = (d: { sido: string; sigungu: string | null }) => (multi ? `${d.sido} ${d.sigungu ?? ""}`.trim() : d.sigungu ?? "기타");
  const sigungu = useMemo(() => {
    const m = new Map<string, number>();
    all.forEach((d) => m.set(where(d), (m.get(where(d)) ?? 0) + 1));
    const order = (k: string) => members.indexOf(k.split(" ")[0]);
    return [...m].sort((a, b) => (multi ? order(a[0]) - order(b[0]) : 0) || a[0].localeCompare(b[0], "ko"));
  }, [all]); // eslint-disable-line react-hooks/exhaustive-deps

  if (data && !members.length) {
    return (
      <Shell active={null}>
        <p>‘{key}’ 지역을 찾지 못했어요. 왼쪽 탭이나 <Link to="/" className="text-gazette underline">전국 지도</Link>에서 골라 주세요.</p>
      </Shell>
    );
  }

  const term = squash(q.trim());
  const digits = q.replace(/\D/g, "");
  const groups = all
    .filter((d) => !sg || where(d) === sg)
    .sort((a, b) => a.name.localeCompare(b.name, "ko"))
    .map((d) => {
      let projects = detail?.districts[d.name] ?? [];
      const nameHit = !term || squash(d.name).includes(term) || d.aliases.some((a) => squash(a).includes(term));
      if (!nameHit) {
        projects = projects.filter((p) => squash(p.block ?? p.label).includes(term) || (digits.length >= 4 && p.rows.some((r) => r.no.replace(/\D/g, "").includes(digits))));
      }
      if (soonOnly) projects = projects.filter((p) => p.state === "유효" && endsSoon(p.end));
      return { district: d.name, sub: d.sido === "세종" ? null : multi ? where(d) : d.sigungu, projects };
    })
    .filter((g) => g.projects.length);
  const totals = data?.sido.filter((s) => members.includes(s.sido)) ?? [];
  const total = totals.length ? { districts: totals.reduce((n, s) => n + s.districts, 0), projects: totals.reduce((n, s) => n + s.projects, 0), notices: totals.reduce((n, s) => n + s.notices, 0) } : null;
  const soonCount = all.reduce((n, d) => n + (detail?.districts[d.name] ?? []).filter((p) => p.state === "유효" && endsSoon(p.end)).length, 0);

  return (
    <Shell active={key} trail={[{ label: regionTitle(key) }]}>
      <PageHead title={regionTitle(key)}
        meta={total && <>지구 <span className="num">{fmt(total.districts)}</span> · 사업 <span className="num">{fmt(total.projects)}</span> · 고시 <span className="num">{fmt(total.notices)}</span></>} />
      {(error || e2) && <p role="alert" className="mb-4 text-seal">{error || String(e2)}</p>}

      <Toolbar>
        <FilterInput id="rq" value={q} onChange={setQ} placeholder="지구·블록·고시번호로 거르기" />
        <Toggle on={soonOnly} onClick={() => setSoonOnly(!soonOnly)}>6개월 안 종료만{detail ? <span className="num ml-1.5 opacity-60">{soonCount}</span> : null}</Toggle>
        <Toggle on={hideCancel} onClick={() => setHideCancel(!hideCancel)}>취소 숨기기</Toggle>
        <Segmented label="변경승인 보기" value={finalOnly} onChange={setFinalOnly} options={[[false, "변경 전체"], [true, "최종 변경만"]] as const} />
        {sigungu.length > 1 && (
          <div role="group" aria-label="시군구로 거르기" className="flex w-full flex-wrap gap-0.5">
            <Chip on={sg === null} onClick={() => setSg(null)}>전체 <span className="num ml-0.5 opacity-50">{all.length}</span></Chip>
            {sigungu.map(([g, n]) => <Chip key={g} on={sg === g} onClick={() => setSg(sg === g ? null : g)}>{g} <span className="num ml-0.5 opacity-50">{n}</span></Chip>)}
          </div>
        )}
      </Toolbar>

      <div className="mt-4">
        {!detail && !e2 ? <p className="text-sm text-ink-3">불러오는 중이에요…</p> : (
          <HistoryTable groups={groups} showDistrict hideCancel={hideCancel} finalOnly={finalOnly} maxHeight="calc(100vh - 150px)" />
        )}
      </div>
      <TableNotes />
    </Shell>
  );
}
