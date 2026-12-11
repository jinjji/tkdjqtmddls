import { useEffect, useRef, useState } from "react";
import { Bot, Download, MessageCircle, RotateCcw, Send, Sparkles, X } from "lucide-react";
import { downloadCostWorkbook, type CostChange } from "../lib/xlsx";

type Block = { id: string; district: string; sido: string; block: string; units: number | null; kind: string | null; end: string | null; monthsLeft: number | null; state: string; lastDate: string; lastNo: string; url: string; warning: string | null };
type District = { name: string; sido: string; sigungu: string | null; projects: number; notices: number; cancel: number; last: string };
type Msg = { role: "user" | "assistant"; content: string; blocks?: Block[]; districts?: District[]; costs?: CostChange[]; failed?: boolean; retry?: string };

const EXAMPLES = [
  "고양지축 블록별 최근 고시",
  "경기도에서 승인취소된 사업",
  "세대수가 가장 많은 블록 5개",
  "화성시에 있는 지구",
  "종료월이 1년 안에 오는 블록",
  "인천계양 변경승인 사업비 전후 엑셀",
];

const districtLink = (name: string) => `/d/${encodeURIComponent(name)}`;

function Result({ blocks }: { blocks: Block[] }) {
  const hasEnd = blocks.some((b) => b.end);
  const heads = ["지구", "블록", "세대수", "유형", "최근 고시", ...(hasEnd ? ["종료월", "남은 기간"] : [])];
  return (
    <div className="mt-3 overflow-x-auto rounded-xl border border-slate-200 bg-white">
      <table className="w-full min-w-[470px] text-left text-xs">
        <thead className="bg-slate-50 text-slate-600">
          <tr>{heads.map((h) => <th key={h} className="whitespace-nowrap px-2.5 py-2 font-semibold">{h}</th>)}</tr>
        </thead>
        <tbody>
          {blocks.map((b) => (
            <tr key={b.id} className="border-t border-slate-100 align-top">
              <td className="whitespace-nowrap px-2.5 py-2"><a href={districtLink(b.district)} className="text-[#173b5d] underline decoration-slate-300 underline-offset-2 hover:decoration-[#173b5d]">{b.district}</a><div className="text-[10px] text-slate-500">{b.sido}</div></td>
              <td className="max-w-32 px-2.5 py-2 font-bold text-slate-900 [word-break:keep-all]">{b.block}{b.state === "취소" && <span className="ml-1 text-red-700">취소</span>}</td>
              <td className="whitespace-nowrap px-2.5 py-2 text-right tabular-nums">{b.units != null ? `${b.units.toLocaleString()}세대` : "-"}</td>
              <td className="max-w-28 px-2.5 py-2 [word-break:keep-all]">{b.kind ?? "-"}</td>
              <td className="whitespace-nowrap px-2.5 py-2"><a href={b.url} target="_blank" rel="noreferrer" className="underline decoration-slate-300 underline-offset-2 hover:decoration-[#173b5d]" title="전자관보 원문 열기">{b.lastDate}</a><div className="text-[10px] text-slate-500">{b.lastNo}</div>{b.warning && <div className="mt-1 max-w-36 whitespace-normal text-[10px] font-medium text-amber-800 [word-break:keep-all]" title={b.warning}>⚠ 확인 메모</div>}</td>
              {hasEnd && <td className="whitespace-nowrap px-2.5 py-2 font-semibold">{b.end?.replace("-", ".") ?? "자료 없음"}</td>}
              {hasEnd && <td className="whitespace-nowrap px-2.5 py-2">{b.monthsLeft == null ? "-" : b.monthsLeft < 0 ? `${-b.monthsLeft}개월 지남` : `${b.monthsLeft}개월`}</td>}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function DistrictResult({ districts }: { districts: District[] }) {
  return (
    <ul className="mt-3 divide-y divide-slate-100 overflow-hidden rounded-xl border border-slate-200 bg-white text-xs">
      {districts.map((d) => (
        <li key={d.name}>
          <a href={districtLink(d.name)} className="flex items-baseline gap-2 px-3 py-2.5 hover:bg-cyan-50">
            <span className="font-bold text-slate-900">{d.name}</span>
            <span className="text-slate-500">{d.sido}{d.sigungu ? ` ${d.sigungu}` : ""}</span>
            <span className="ml-auto whitespace-nowrap tabular-nums text-slate-600">사업 {d.projects} · 고시 {d.notices}{d.cancel > 0 && <span className="text-red-700"> · 취소 {d.cancel}</span>}</span>
          </a>
        </li>
      ))}
    </ul>
  );
}

function CostResult({ records }: { records: CostChange[] }) {
  if (!records.length) return null;
  const money = (value: number) => `${value.toLocaleString("ko-KR")}천원`;
  return (
    <section className="mt-3 overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm" aria-label="사업비 전후 자료">
      <div className="flex items-center justify-between gap-3 border-b border-slate-200 px-3 py-2.5">
        <div className="min-w-0">
          <h3 className="text-sm font-bold text-slate-800">사업비 전후 자료</h3>
          <p className="mt-0.5 text-xs text-slate-500">{records.length}건 · 단위 천원</p>
        </div>
        <button type="button" onClick={() => downloadCostWorkbook(records)} className="inline-flex min-h-10 shrink-0 items-center gap-1.5 rounded-lg bg-[#173b5d] px-3 text-xs font-bold text-white transition-colors hover:bg-[#0e2d49] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cyan-800">
          <Download size={15} aria-hidden="true" />엑셀 다운로드
        </button>
      </div>
      <div className="max-h-72 overflow-auto overscroll-contain">
        <table className="w-full min-w-[690px] text-left text-xs">
          <caption className="sr-only">지구·블록별 사업비 변경 전후와 증감액, 고시 근거</caption>
          <thead className="sticky top-0 bg-slate-50 text-slate-600">
            <tr>{["지구", "블록", "승인 유형", "일자·고시번호", "변경 전", "변경 후", "증감액"].map((h) => <th key={h} scope="col" className="whitespace-nowrap px-2.5 py-2 font-semibold">{h}</th>)}</tr>
          </thead>
          <tbody>
            {records.map((r) => (
              <tr key={r.id} className="border-t border-slate-100 align-top">
                <td className="whitespace-nowrap px-2.5 py-2">{r.district}</td>
                <td className="px-2.5 py-2 font-bold">{r.block}</td>
                <td className="whitespace-nowrap px-2.5 py-2">{r.approvalType}</td>
                <td className="whitespace-nowrap px-2.5 py-2">{r.date}<div className="mt-0.5 text-[10px] text-slate-500">{r.notice}</div>{r.review.includes("확인 필요") && <div className="mt-1 max-w-32 whitespace-normal text-[10px] font-semibold text-red-700 [word-break:keep-all]">{r.review}</div>}</td>
                <td className="whitespace-nowrap px-2.5 py-2 text-right tabular-nums">{money(r.before)}</td>
                <td className="whitespace-nowrap px-2.5 py-2 text-right tabular-nums">{money(r.after)}</td>
                <td className={`whitespace-nowrap px-2.5 py-2 text-right font-semibold tabular-nums ${r.delta > 0 ? "text-blue-800" : r.delta < 0 ? "text-red-700" : "text-slate-500"}`}>{r.delta > 0 ? "+" : ""}{money(r.delta)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="border-t border-slate-100 px-3 py-2 text-[11px] leading-5 text-slate-500 [word-break:keep-all]">PDF 글자층 추출 자료예요. 원문 대조 전이므로 공식 제출 전 고시 원문을 확인해 주세요.</p>
    </section>
  );
}

export default function ChatWidget() {
  const [open, setOpen] = useState(false);
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const panel = useRef<HTMLElement>(null);
  const scrollArea = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const closeButton = useRef<HTMLButtonElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const requestAbort = useRef<AbortController | null>(null);

  useEffect(() => {
    if (!open) return;
    const mobile = window.matchMedia("(max-width: 767px)").matches;
    if (mobile) closeButton.current?.focus();
    else input.current?.focus();
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        closeChat();
      }
      if (mobile && event.key === "Tab") {
        const items = panel.current?.querySelectorAll<HTMLElement>('button:not([disabled]), input:not([disabled])');
        if (!items?.length) return;
        const first = items[0];
        const last = items[items.length - 1];
        if (event.shiftKey && document.activeElement === first) {
          event.preventDefault();
          last.focus();
        } else if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault();
          first.focus();
        }
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  useEffect(() => {
    if (open && scrollArea.current) {
      const behavior = window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth";
      scrollArea.current.scrollTo({ top: scrollArea.current.scrollHeight, behavior });
    }
  }, [msgs, busy, open]);

  function closeChat() {
    requestAbort.current?.abort();
    requestAbort.current = null;
    setOpen(false);
    setMsgs([]);
    setText("");
    setBusy(false);
    window.requestAnimationFrame(() => trigger.current?.focus());
  }

  async function ask(q: string, retrying = false) {
    const question = q.trim();
    if (!question || busy) return;
    const historyBeforeRetry = msgs.filter((m) => !m.failed);
    const cleanHistory = retrying && historyBeforeRetry.at(-1)?.role === "user" && historyBeforeRetry.at(-1)?.content === question ? historyBeforeRetry.slice(0, -1) : historyBeforeRetry;
    const history = [...cleanHistory, { role: "user" as const, content: question }];
    const controller = new AbortController();
    requestAbort.current = controller;
    setMsgs((current) => retrying && current.at(-1)?.failed ? [...current.slice(0, -2), { role: "user", content: question }] : [...current, { role: "user", content: question }]);
    setText("");
    setBusy(true);
    try {
      const r = await fetch("/api/chat", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ messages: history.map(({ role, content }) => ({ role, content })) }),
        signal: controller.signal,
      });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(typeof d.error === "string" ? d.error : "답을 가져오지 못했어요. 다시 시도해 주세요.");
      setMsgs((current) => [...current, { role: "assistant", content: d.answer, blocks: d.blocks, districts: d.districts, costs: d.costs }]);
    } catch (error) {
      if (controller.signal.aborted) return;
      const message = error instanceof Error && !error.message.includes("fetch") ? error.message : "연결이 원활하지 않아요. 잠시 뒤 다시 시도해 주세요.";
      setMsgs((current) => [...current, { role: "assistant", failed: true, retry: question, content: message }]);
    } finally {
      if (requestAbort.current === controller) {
        requestAbort.current = null;
        setBusy(false);
        if (window.matchMedia("(min-width: 768px)").matches) input.current?.focus();
      }
    }
  }

  return (
    <>
      {open && (
        <section
          id="approval-chat-panel"
          ref={panel}
          role="dialog"
          aria-modal={window.matchMedia("(max-width: 767px)").matches}
          aria-label="사업승인 이력 상담"
          className="fixed inset-0 z-50 flex flex-col overflow-hidden overscroll-contain bg-[#f5f7fa] text-slate-900 shadow-2xl md:inset-auto md:bottom-24 md:right-6 md:h-[min(690px,calc(100dvh-8rem))] md:w-[min(430px,calc(100vw-3rem))] md:rounded-2xl md:border md:border-slate-200"
        >
          <header className="shrink-0 bg-[#102b46] px-5 pb-5 pt-[max(1rem,env(safe-area-inset-top))] text-white md:pt-5">
            <div className="flex items-center gap-3">
              <div className="flex size-11 shrink-0 items-center justify-center rounded-2xl bg-white/10 text-cyan-200"><Bot size={23} aria-hidden="true" /></div>
              <div className="min-w-0 flex-1">
                <p className="text-xs text-slate-300">공공주택 사업승인 이력</p>
                <h2 className="mt-0.5 text-lg font-bold tracking-tight">사업승인 상담</h2>
              </div>
              <span className="mr-1 inline-flex items-center gap-1.5 rounded-full bg-white/10 px-2.5 py-1 text-xs text-cyan-100"><i className="size-1.5 rounded-full bg-emerald-400" />자료 기반</span>
              <button ref={closeButton} type="button" onClick={closeChat} aria-label="상담창 닫기" className="flex size-10 items-center justify-center rounded-full text-white/80 transition hover:bg-white/10 hover:text-white focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white"><X size={20} /></button>
            </div>
            <p className="mt-3 text-sm leading-6 text-slate-200 [word-break:keep-all]">전국 509개 지구의 블록별 승인 이력을 찾아 답해요. 사업기간 종료월과 사업비 전후 자료는 3기 신도시 6개 지구만 있어요.</p>
          </header>

          <div ref={scrollArea} className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-4 py-5 md:px-5" aria-live="polite">
            {msgs.length === 0 && (
              <div className="max-w-[94%]">
                <div className="rounded-2xl rounded-tl-sm border border-slate-200 bg-white p-4 shadow-sm">
                  <div className="mb-2 flex items-center gap-2 text-sm font-bold"><span className="flex size-7 items-center justify-center rounded-lg bg-cyan-50 text-cyan-800"><Sparkles size={15} /></span>무엇을 찾아드릴까요?</div>
                  <p className="text-sm leading-6 text-slate-600 [word-break:keep-all]">지구나 시도, 시군구, 블록, 고시번호를 넣어 물어보세요. 세대수·유형·승인 취소·최근 고시를 찾아 드려요.</p>
                </div>
                <div className="mt-4 space-y-2">
                  <p className="px-1 text-xs font-semibold text-slate-500">이렇게 물어보세요</p>
                  {EXAMPLES.map((q) => <button key={q} type="button" onClick={() => ask(q)} className="block w-full rounded-xl border border-slate-200 bg-white px-3.5 py-3 text-left text-sm text-slate-700 shadow-sm transition hover:border-cyan-700 hover:bg-cyan-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cyan-800 [word-break:keep-all]">{q}<span className="float-right text-slate-400" aria-hidden="true">↗</span></button>)}
                </div>
                <p className="mt-4 px-1 text-xs leading-5 text-slate-500 [word-break:keep-all]">전자관보 고시에서 정리한 자료예요. 공식 확인이 필요하면 표의 고시일을 눌러 원문을 확인해 주세요.</p>
              </div>
            )}
            <div className="space-y-4">
              {msgs.map((m, i) => m.role === "user" ? (
                <div key={i} className="flex justify-end"><p className="max-w-[88%] whitespace-pre-wrap rounded-2xl rounded-br-md bg-[#173b5d] px-4 py-3 text-sm leading-6 text-white [word-break:keep-all]">{m.content}</p></div>
              ) : (
                <div key={i} className="flex items-start gap-2.5">
                  <span className="mt-0.5 flex size-7 shrink-0 items-center justify-center rounded-lg bg-[#dcecf4] text-[#173b5d]"><Bot size={16} aria-hidden="true" /></span>
                  <div className="min-w-0 flex-1">
                    <p className={`whitespace-pre-wrap rounded-2xl rounded-tl-md border px-3.5 py-3 text-sm leading-6 [word-break:keep-all] ${m.failed ? "border-red-200 bg-red-50 text-red-800" : "border-slate-200 bg-white text-slate-800 shadow-sm"}`}>{m.content}</p>
                    {m.retry && <button type="button" onClick={() => ask(m.retry!, true)} disabled={busy} className="mt-2 inline-flex items-center gap-1.5 rounded-lg px-2 py-1 text-xs font-semibold text-slate-600 hover:bg-slate-200 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cyan-800 disabled:opacity-50"><RotateCcw size={13} />다시 시도</button>}
                    {m.districts && m.districts.length > 0 && <DistrictResult districts={m.districts} />}
                    {m.blocks && m.blocks.length > 0 && <Result blocks={m.blocks} />}
                    {m.costs && <CostResult records={m.costs} />}
                  </div>
                </div>
              ))}
              {busy && <div className="flex items-center gap-2.5" role="status"><span className="flex size-7 items-center justify-center rounded-lg bg-[#dcecf4] text-[#173b5d]"><Bot size={16} /></span><p className="rounded-2xl rounded-tl-md border border-slate-200 bg-white px-3.5 py-3 text-sm text-slate-500">자료를 살펴보고 있어요…</p></div>}
            </div>
          </div>

          <form onSubmit={(event) => { event.preventDefault(); ask(text); }} className="shrink-0 border-t border-slate-200 bg-white px-4 pb-[max(.75rem,env(safe-area-inset-bottom))] pt-3 md:px-5">
            <div className="flex items-center gap-2 rounded-2xl border border-slate-300 bg-slate-50 p-1.5 pl-3 focus-within:border-cyan-800 focus-within:ring-2 focus-within:ring-cyan-800/15">
              <label className="sr-only" htmlFor="approval-chat-question">질문 입력</label>
              <input ref={input} id="approval-chat-question" name="question" type="text" autoComplete="off" value={text} onChange={(event) => setText(event.target.value)} maxLength={500} placeholder="궁금한 내용을 입력해 주세요…" className="min-w-0 flex-1 bg-transparent py-2 text-sm outline-none placeholder:text-slate-400" />
              <button type="submit" disabled={busy || !text.trim()} aria-label="질문 보내기" className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-[#173b5d] text-white transition-colors hover:bg-[#0e2d49] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cyan-800 disabled:cursor-not-allowed disabled:bg-slate-300"><Send size={17} /></button>
            </div>
            <p className="mt-2 text-center text-[11px] leading-4 text-slate-500 [word-break:keep-all]">분당 6회·하루 30회까지 질문할 수 있어요 · 답변은 표에서 확인해 주세요</p>
          </form>
        </section>
      )}
      {!open && (
        <button ref={trigger} type="button" aria-label="사업승인 상담 열기" aria-expanded={false} aria-controls="approval-chat-panel" onClick={() => setOpen(true)} className="fixed bottom-4 right-4 z-40 inline-flex min-h-14 items-center gap-2.5 rounded-full bg-[#102b46] px-5 text-sm font-bold text-white shadow-[0_8px_30px_rgba(16,43,70,.28)] transition-transform transition-colors hover:-translate-y-0.5 hover:bg-[#173b5d] focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-cyan-800 motion-reduce:transition-none motion-reduce:hover:translate-y-0 md:bottom-6 md:right-6">
          <span className="relative flex size-8 items-center justify-center rounded-full bg-white/10"><MessageCircle size={19} aria-hidden="true" /><i className="absolute -right-0.5 -top-0.5 size-2.5 rounded-full border-2 border-[#102b46] bg-emerald-400" /></span>
          <span>사업승인 상담</span>
        </button>
      )}
    </>
  );
}
