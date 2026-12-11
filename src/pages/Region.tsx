import { useMemo, useState } from "react";
import { Link, useParams } from "react-router";
import SiteHeader from "../components/SiteHeader";
import ChatWidget from "../components/ChatWidget";
import { SIDO_NAME, fmt, useIndex, useSido, ym, type DistrictSummary } from "../lib/history";

type Sort = "name" | "last" | "projects";
const SORTS: [Sort, string][] = [["name", "이름순"], ["last", "최근 고시순"], ["projects", "사업 많은 순"]];

export function Badges({ d }: { d: DistrictSummary }) {
  return (
    <span className="flex flex-wrap gap-1.5">
      {d.cancel > 0 && <span className="rounded border border-[#b42318]/30 px-1.5 py-px text-xs text-[#b42318]">취소 {d.cancel}</span>}
      {d.pre2017 && <span className="rounded border border-[#8a94a3]/50 px-1.5 py-px text-xs text-[#4a5563]">2017년 이전 이력</span>}
      {d.outside > 0 && <span className="rounded border border-[#8a94a3]/50 px-1.5 py-px text-xs text-[#4a5563]" title="선행 승인이 있으나 그 고시를 목록에서 찾지 못한 행">선행 미수록 {d.outside}</span>}
      {d.flags > 0 && <span className="rounded border border-[#a86b12]/40 px-1.5 py-px text-xs text-[#8a560c]" title="값 비교에서 차이가 있었거나 확인 메모가 있는 행">확인 메모 {d.flags}</span>}
    </span>
  );
}

export default function Region() {
  const { sido = "" } = useParams();
  const { data, error } = useIndex();
  useSido(SIDO_NAME[sido] ? sido : undefined); // 지구 화면을 빨리 열도록 미리 받아 둔다
  const [sg, setSg] = useState<string | null>(null);
  const [sort, setSort] = useState<Sort>("name");
  const [q, setQ] = useState("");
  const all = useMemo(() => (data ? data.districts.filter((d) => d.sido === sido) : []), [data, sido]);
  const sigungu = useMemo(() => {
    const m = new Map<string, number>();
    all.forEach((d) => m.set(d.sigungu ?? "기타", (m.get(d.sigungu ?? "기타") ?? 0) + 1));
    return [...m].sort((a, b) => a[0].localeCompare(b[0], "ko"));
  }, [all]);
  const list = all
    .filter((d) => !sg || (d.sigungu ?? "기타") === sg)
    .filter((d) => !q.trim() || d.name.includes(q.trim()) || d.aliases.some((a) => a.includes(q.trim())))
    .sort((a, b) => sort === "last" ? b.last.localeCompare(a.last) : sort === "projects" ? b.projects - a.projects : a.name.localeCompare(b.name, "ko"));
  const groups = sort === "name" && !sg && sigungu.length > 1
    ? sigungu.map(([g]) => [g, list.filter((d) => (d.sigungu ?? "기타") === g)] as const).filter(([, ds]) => ds.length)
    : [[null, list] as const];

  if (data && !SIDO_NAME[sido]) {
    return (
      <div className="min-h-screen bg-[#f3f5f7]"><SiteHeader />
        <main className="mx-auto max-w-[1440px] px-4 py-10 md:px-8"><p>‘{sido}’ 시도를 찾지 못했어요. <Link to="/" className="text-[#1f5fa8] underline">전국 지도</Link>에서 골라 주세요.</p></main>
      </div>
    );
  }
  const total = data?.sido.find((s) => s.sido === sido);
  return (
    <div className="min-h-screen bg-[#f3f5f7] text-[#18222f]" style={{ wordBreak: "keep-all" }}>
      <SiteHeader trail={[{ label: SIDO_NAME[sido] ?? sido }]} />
      <main className="mx-auto max-w-[1440px] px-4 pb-16 pt-6 md:px-8">
        <h1 className="text-[26px] font-bold tracking-[-0.025em] md:text-[30px]">{SIDO_NAME[sido]}</h1>
        {total && <p className="mt-1 text-[15px] text-[#4a5563]">지구 {fmt(total.districts)}개, 사업 {fmt(total.projects)}개, 고시 {fmt(total.notices)}건</p>}
        {error && <p role="alert" className="mt-6 text-[#b42318]">{error}</p>}

        <div className="mt-5 flex flex-wrap items-center gap-3">
          <label className="sr-only" htmlFor="rq">이 지역에서 지구 찾기</label>
          <input id="rq" value={q} onChange={(e) => setQ(e.target.value)} placeholder="이 지역에서 지구 찾기" className="h-9 w-56 rounded-md border border-[#c9d1db] bg-white px-3 text-sm focus:border-[#1f5fa8] focus:outline-none focus:ring-2 focus:ring-[#1f5fa8]/25" />
          <div role="group" aria-label="정렬" className="flex overflow-hidden rounded-md border border-[#c9d1db] bg-white text-sm">
            {SORTS.map(([k, t]) => (
              <button key={k} onClick={() => setSort(k)} aria-pressed={sort === k} className={`px-3 py-1.5 ${sort === k ? "bg-[#18222f] text-white" : "hover:bg-[#eef1f5]"}`}>{t}</button>
            ))}
          </div>
        </div>
        {sigungu.length > 1 && (
          <div role="group" aria-label="시군구로 거르기" className="mt-3 flex flex-wrap gap-1.5">
            <button onClick={() => setSg(null)} aria-pressed={sg === null} className={`rounded-full border px-3 py-1 text-sm ${sg === null ? "border-[#18222f] bg-[#18222f] text-white" : "border-[#c9d1db] bg-white hover:bg-[#eef1f5]"}`}>전체 {all.length}</button>
            {sigungu.map(([g, n]) => (
              <button key={g} onClick={() => setSg(sg === g ? null : g)} aria-pressed={sg === g} className={`rounded-full border px-3 py-1 text-sm ${sg === g ? "border-[#18222f] bg-[#18222f] text-white" : "border-[#c9d1db] bg-white hover:bg-[#eef1f5]"}`}>{g} {n}</button>
            ))}
          </div>
        )}

        <div className="mt-5 overflow-hidden rounded-lg border border-[#d7dde5] bg-white">
          <table className="w-full text-sm">
            <thead className="bg-[#f7f9fb] text-left text-xs text-[#5b6675]">
              <tr>
                <th className="px-4 py-2.5 font-medium">지구</th>
                <th className="px-2 py-2.5 text-right font-medium">사업</th>
                <th className="hidden px-2 py-2.5 text-right font-medium sm:table-cell">고시</th>
                <th className="hidden px-2 py-2.5 font-medium md:table-cell">고시 기간</th>
                <th className="hidden px-4 py-2.5 font-medium lg:table-cell">표시</th>
              </tr>
            </thead>
            {groups.map(([g, ds]) => (
              <tbody key={g ?? "all"}>
                {g && <tr className="border-t border-[#d7dde5] bg-[#f3f5f7]"><th colSpan={5} scope="rowgroup" className="px-4 py-1.5 text-left text-xs font-semibold text-[#4a5563]">{g} <span className="font-normal">{ds.length}개 지구</span></th></tr>}
                {ds.map((d) => (
                  <tr key={d.name} className="border-t border-[#eef1f5] hover:bg-[#f7f9fb]">
                    <td className="px-4 py-2.5">
                      <Link to={`/d/${encodeURIComponent(d.name)}`} className="font-semibold text-[#18222f] hover:text-[#1f5fa8] hover:underline">{d.name}</Link>
                      {!g && d.sigungu && <span className="ml-2 text-xs text-[#5b6675]">{d.sigungu}</span>}
                      <div className="mt-1 lg:hidden"><Badges d={d} /></div>
                    </td>
                    <td className="px-2 py-2.5 text-right tabular-nums">{d.projects}</td>
                    <td className="hidden px-2 py-2.5 text-right tabular-nums text-[#4a5563] sm:table-cell">{d.notices}</td>
                    <td className="hidden whitespace-nowrap px-2 py-2.5 tabular-nums text-[#4a5563] md:table-cell">{ym(d.first)}{d.first.slice(0, 7) !== d.last.slice(0, 7) && ` ~ ${ym(d.last)}`}</td>
                    <td className="hidden px-4 py-2.5 lg:table-cell"><Badges d={d} /></td>
                  </tr>
                ))}
              </tbody>
            ))}
          </table>
          {data && list.length === 0 && <p className="px-4 py-6 text-sm text-[#5b6675]">조건에 맞는 지구가 없어요. 검색어나 시군구 선택을 지워 보세요.</p>}
        </div>
      </main>
      <ChatWidget />
    </div>
  );
}
