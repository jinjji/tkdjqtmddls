import { useState } from "react";
import SiteHeader from "../components/SiteHeader";
import ChatWidget from "../components/ChatWidget";
import all from "../data/districts.json";

type Row = (typeof all.districts)[number]["blocks"][number]["rows"][number] & { end?: string; units?: number | null; kind?: string | null; err?: string };
const by = (rows: Row[], t: string) => rows.filter((r) => r.type === t);
const Cell = ({ rows }: { rows: Row[] }) =>
  rows.length ? (
    <ul className="space-y-1">
      {rows.map((r) => (
        <li key={r.no + r.date} className="whitespace-nowrap">{r.date}<div className="text-xs text-slate-500">{r.no}</div>{r.err && <div className="text-xs font-semibold text-red-600">⚠ {r.err}</div>}</li>
      ))}
    </ul>
  ) : <span className="text-slate-400">-</span>;

export default function Home() {
  const [sel, setSel] = useState(all.districts[0].district);
  const data = all.districts.find((d) => d.district === sel)!;
  const [hideCancel, setHideCancel] = useState(false);
  const [finalOnly, setFinalOnly] = useState(false);
  const allLines = data.blocks.flatMap((b) => {
    const rows = b.rows as Row[];
    const cycles = [...new Set(rows.map((r) => r.cycle))].sort((x, y) => x - y);
    return cycles.map((c, i) => {
      const cr = rows.filter((r) => r.cycle === c);
      const last = cr[cr.length - 1];
      return { block: b.block, cycle: c, first: i === 0, multi: cycles.length > 1, rows: cr, state: last.state, reason: i === cycles.length - 1 ? b.reason : "" };
    });
  });
  const hasEnd = allLines.some((l) => l.rows.some((r) => r.end));
  const lines = hideCancel ? allLines.filter((l) => l.state !== "취소") : allLines;
  const shown = lines.map((l, i) => ({ ...l, first: i === 0 || lines[i - 1].block !== l.block }));
  const hasUnk = lines.some((l) => by(l.rows, "변경승인").some((r) => !r.order));
  const maxN = Math.max(1, ...lines.flatMap((l) => l.rows.map((r) => parseInt(r.order) || 0)));
  return (
    <div className="min-h-screen bg-slate-50 text-slate-900" style={{ wordBreak: "keep-all", fontFamily: "Pretendard, 'Apple SD Gothic Neo', 'Malgun Gothic', sans-serif" }}>
      <SiteHeader note="전자관보 2020년 이후 · 데이터 기준일 2026-11-24 · 3기 신도시 6개 지구 · 승인차수는 잠정값이에요" />
      <div className="flex flex-col md:flex-row">
        <nav className="border-b bg-white p-4 md:sticky md:top-0 md:h-screen md:w-56 md:shrink-0 md:overflow-y-auto md:border-b-0 md:border-r">
          <ul className="space-y-1">
            {all.districts.map((d) => (
              <li key={d.district}>
                <button onClick={() => setSel(d.district)} aria-current={d.district === sel} className={`flex w-full items-center gap-2 rounded px-2 py-1.5 text-left font-semibold ${d.district === sel ? "bg-slate-200" : "hover:bg-slate-100"}`}>
                  {d.district}
                  <span className="ml-auto text-xs font-normal text-slate-500">{d.blocks.length}개 블록</span>
                </button>
              </li>
            ))}
          </ul>
        </nav>
        <main className="min-w-0 flex-1 p-4 md:p-6">
          <div className="mb-3 flex flex-wrap items-center gap-3">
            <h2 className="mr-auto text-base font-bold">{data.district} 블록별 승인이력</h2>
            <button onClick={() => setHideCancel(!hideCancel)} aria-pressed={hideCancel} className={`rounded border px-3 py-1.5 text-sm ${hideCancel ? "border-slate-800 bg-slate-800 text-white" : "bg-white hover:bg-slate-100"}`}>
              {hideCancel ? "취소된 이력 숨김 중" : "취소된 이력 숨기기"}
            </button>
            <div role="group" aria-label="변경승인 보기" className="flex overflow-hidden rounded border text-sm">
              {[[false, "변경승인 전체"], [true, "최종 변경승인만"]].map(([v, t]) => (
                <button key={String(v)} onClick={() => setFinalOnly(v as boolean)} aria-pressed={finalOnly === v} className={`px-3 py-1.5 ${finalOnly === v ? "bg-slate-800 text-white" : "bg-white hover:bg-slate-100"}`}>{t as string}</button>
              ))}
            </div>
          </div>
          <div className="overflow-x-auto rounded-lg border bg-white shadow-sm">
            <table className="w-full min-w-[760px] text-sm">
              <thead className="bg-slate-50 text-left text-slate-600">
                <tr>
                  {["블록", ...(hasEnd ? ["세대수", "유형", "최종 사업기간 종료"] : []), "최초승인(0차)", ...(finalOnly ? ["최종 변경승인"] : Array.from({ length: maxN }, (_, i) => `변경승인 ${i + 1}차`)), ...(hasUnk ? ["차수 미확정 변경"] : []), "정정·경미한 변경", "승인취소", "현재 상태"].map((h) => <th key={h} className="whitespace-nowrap px-3 py-2 font-medium">{h}</th>)}
                </tr>
              </thead>
              <tbody>
                {shown.map((l) => (
                  <tr key={l.block + l.cycle} className={`align-top ${l.first ? "border-t-2 border-slate-300" : "border-t border-dashed"} ${l.cycle > 1 ? "bg-violet-50/60" : ""}`}>
                    <td className="px-3 py-2 font-semibold">{l.first ? l.block : ""}</td>
                    
                    {hasEnd && <td className="whitespace-nowrap px-3 py-2 text-right font-medium tabular-nums">{(() => { const u = [...l.rows].reverse().find((r) => r.units != null)?.units; return u != null ? `${u.toLocaleString()}세대` : <span className="text-slate-400">-</span>; })()}</td>}
                    {hasEnd && <td className="px-3 py-2">{(() => { const k = [...l.rows].reverse().find((r) => r.kind)?.kind; return k ? k : <span className="text-slate-400">-</span>; })()}</td>}
                    {hasEnd && <td className="whitespace-nowrap px-3 py-2">{(() => { const e = [...l.rows].reverse().find((r) => r.end)?.end; return e ? <span className="rounded-md bg-sky-100 px-2.5 py-1 text-base font-bold text-sky-900">{e.replace("-", ".")}</span> : <span className="text-slate-400">-</span>; })()}</td>}
                    <td className="whitespace-nowrap px-3 py-2"><div className="flex items-start gap-2"><Cell rows={by(l.rows, "최초승인")} />{l.multi && <span className="mt-0.5 whitespace-nowrap rounded bg-violet-100 px-2 py-0.5 text-xs text-violet-800">{l.cycle}회차{l.cycle > 1 ? " (재승인)" : ""}</span>}</div></td>
                    {finalOnly ? (
                      <td className="px-3 py-2"><Cell rows={by(l.rows, "변경승인").filter((r) => r.order).slice(-1)} />{by(l.rows, "변경승인").filter((r) => r.order).length > 1 && <div className="text-xs font-medium text-emerald-700">{by(l.rows, "변경승인").filter((r) => r.order).slice(-1)[0].order}</div>}</td>
                    ) : Array.from({ length: maxN }, (_, i) => (
                      <td key={i} className="px-3 py-2"><Cell rows={by(l.rows, "변경승인").filter((r) => r.order === `${i + 1}차`)} /></td>
                    ))}
                    {hasUnk && <td className="px-3 py-2"><Cell rows={by(l.rows, "변경승인").filter((r) => !r.order)} /></td>}
                    <td className="px-3 py-2"><Cell rows={[...by(l.rows, "정정고시"), ...by(l.rows, "경미한 변경")]} /></td>
                    <td className="px-3 py-2"><Cell rows={by(l.rows, "승인취소")} /></td>
                    <td className="whitespace-nowrap px-3 py-2">
                      <span className={l.state === "취소" ? "font-semibold text-red-700" : ""}>{l.state}</span>
                      {l.reason && <div className="text-xs text-red-700">{l.reason}</div>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </main>
      </div>
      <ChatWidget />
    </div>
  );
}
