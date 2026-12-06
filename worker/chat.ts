// 챗봇: 표의 데이터를 근거로 질문에 답한다. 날짜 계산·정렬은 여기서 하고, AI는 질문을 풀고 설명만 한다.
import type { Hono } from "hono";
import all from "../src/data/districts.json";
import costData from "../src/data/project_costs.json";
import { type Bindings, bad, clean, describeError, rateLimited } from "./lib";

type Env = { Bindings: Bindings & { BAZE_API_KEY?: string; BAZE_API_BASE?: string } };
type AnyRow = { date: string; no: string; type: string; cycle: number; end?: string; units?: number | null; kind?: string | null; err?: string };

const MODEL = "gpt-6-luna";
const THIS_YEAR_MONTH = () => {
  const d = new Date(Date.now() + 9 * 3600_000);
  return { y: d.getUTCFullYear(), m: d.getUTCMonth() + 1, text: d.toISOString().slice(0, 10) };
};

export type BlockInfo = {
  id: string;
  district: string;
  block: string;
  units: number | null;
  kind: string | null;
  end: string | null;
  monthsLeft: number | null;
  state: string;
  approvals: number;
  firstDate: string;
  lastDate: string;
  warning: string | null;
};

export type CostChange = {
  id: string;
  district: string;
  block: string;
  date: string;
  approvalType: string;
  notice: string;
  before: number;
  after: number;
  delta: number;
  review: string;
};

const COSTS = costData.records as CostChange[];
const COST_WORDS = /사업비|비용|예산|금액|공사비/;

function costsFor(question: string): CostChange[] {
  const district = [...all.districts]
    .sort((a, b) => b.district.length - a.district.length)
    .find((d) => question.includes(d.district))?.district;
  const normalized = question.toUpperCase();
  const mentionedBlocks = [...new Set([...normalized.matchAll(/(?:^|[^A-Z0-9])([A-Z]{1,2})\s*-?\s*(\d{1,2})(?![A-Z0-9])/g)].map((m) => `${m[1]}${m[2]}`))];
  const type = /경미한\s*변경/.test(question) ? "경미한 변경" : /변경승인/.test(question) ? "변경승인" : null;
  return COSTS.filter((r) => (!district || r.district === district)
    && (!mentionedBlocks.length || mentionedBlocks.includes(r.block.toUpperCase()))
    && (!type || r.approvalType === type));
}

export function buildBlocks(): BlockInfo[] {
  const now = THIS_YEAR_MONTH();
  const out: BlockInfo[] = [];
  for (const d of all.districts) {
    for (const b of d.blocks) {
      const rows = b.rows as AnyRow[];
      const lastCycle = Math.max(...rows.map((r) => r.cycle));
      const cur = rows.filter((r) => r.cycle === lastCycle);
      const pick = <K extends "end" | "units" | "kind">(k: K) => [...cur].reverse().find((r) => r[k] != null && r[k] !== "")?.[k] ?? null;
      const end = (pick("end") as string | null) ?? null;
      const monthsLeft = end ? (Number(end.slice(0, 4)) - now.y) * 12 + (Number(end.slice(5, 7)) - now.m) : null;
      out.push({
        id: `${d.district}|${b.block}`,
        district: d.district,
        block: b.block,
        units: (pick("units") as number | null) ?? null,
        kind: (pick("kind") as string | null) ?? null,
        end,
        monthsLeft,
        state: b.current,
        approvals: rows.length,
        firstDate: rows[0].date,
        lastDate: rows[rows.length - 1].date,
        warning: rows.find((r) => r.err)?.err ?? null,
      });
    }
  }
  return out;
}

const tableText = (blocks: BlockInfo[]) =>
  ["id\t세대수\t유형\t종료월\t오늘기준남은개월\t현재상태\t승인고시수\t최초고시일\t최근고시일\t경고"]
    .concat(blocks.map((b) => [b.id, b.units ?? "-", b.kind ?? "-", b.end ?? "자료없음", b.monthsLeft ?? "-", b.state, b.approvals, b.firstDate, b.lastDate, b.warning ?? ""].join("\t")))
    .join("\n");

const costTableText = (costs: CostChange[]) => costs.length
  ? costs.map((r) => [r.id, r.district, r.block, r.date, r.approvalType, r.notice, r.before, r.after, r.delta, r.review].join("\t")).join("\n")
  : "해당 조건의 사업비 변경 자료가 없습니다.";

const systemPrompt = (blocks: BlockInfo[], costs: CostChange[]) => `너는 공공주택 사업승인 이력 사이트의 도우미다. 아래 표만 근거로 답한다.
오늘은 ${THIS_YEAR_MONTH().text}이다. "종료월"은 사업기간 종료 년월, "오늘기준남은개월"은 종료월까지 남은 개월 수(음수는 이미 지남)이다.
표의 id는 "지구|블록"이다. 6개 지구의 PDF 추출 자료를 포함한다. 특정 항목이 "자료없음"이면 그 블록의 해당 값이 추출되지 않았거나 원문에 없는 것이므로, 다른 블록 값으로 채우지 않는다.
사업비 표의 금액 단위는 천원이다. "기정"이 변경 전, "변경"이 변경 후 값이며, 증감액은 제공된 값 그대로 사용한다. 원문 대조 전인 추출값은 확정 사실로 말하지 않는다.

규칙:
- 표에 없는 사실은 지어내지 말고 "자료에 없어요"라고 답한다.
- "임박"처럼 기준이 모호하면 12개월 이내로 보고, 답에 그 기준을 적는다.
- 정렬·개수·남은 개월은 표 값을 그대로 쓴다. 직접 새로 계산하지 않는다.
- 사업비 질문은 아래 사업비 표만 근거로 답한다. 변경승인과 경미한 변경을 구분하고, 고시일·고시번호·원문 확인 상태를 필요에 따라 안내한다.
- 사용자가 엑셀을 요청하면 한 문장으로 다운로드할 수 있다고 안내한다. 금액 행 자체는 응답 화면과 엑셀 파일에 표시되므로 답변에 길게 반복하지 않는다.
- 사용자가 찾는 블록은 blocks에 id로 넣는다. 최대 20개, 보여 줄 순서대로. 블록을 찾는 질문이 아니면 빈 배열이다.
- answer는 한두 문장의 해요체 평문이다. 마크다운 기호(**, #, -, 표)를 쓰지 않는다. 블록 목록은 blocks에 넣고 answer에 반복하지 않는다.
- 내부 표의 열 이름이나 계산 변수 이름(예: "오늘기준남은개월")을 사용자에게 그대로 말하지 않는다. "종료월이 가까운 순서로 찾았어요"처럼 자연스러운 한국어로 설명한다.
- 이 사이트와 관계없는 질문에는 "승인이력 데이터에 대한 질문만 도와드릴 수 있어요"라고 답한다.
- 반드시 JSON 한 개만 출력한다: {"answer": "...", "blocks": ["지구|블록", ...]}

표:
${tableText(blocks)}

사업비 전후 자료 (단위: 천원)
id\t지구\t블록\t고시일\t승인유형\t고시번호\t기정(변경 전)\t변경(변경 후)\t증감액\t검토상태
${costTableText(costs)}`;

export function mountChat(app: Hono<Env>) {
  app.post("/chat", async (c) => {
    const body = (await c.req.json().catch(() => ({}))) as { messages?: unknown };
    const msgs = (Array.isArray(body.messages) ? body.messages : [])
      .map((m) => ({ role: (m as { role?: string })?.role === "assistant" ? "assistant" : "user", content: clean((m as { content?: unknown })?.content, 500) }))
      .filter((m) => m.content)
      .slice(-8);
    if (!msgs.length || msgs[msgs.length - 1].role !== "user") return bad(c, "질문을 입력해 주세요");
    if (await rateLimited(c, "chat-min", 6, 60)) return bad(c, "질문이 너무 빨라요. 잠시 뒤 다시 해 주세요", 429);
    if (await rateLimited(c, "chat-day", 30, 86400)) return bad(c, "오늘 질문 횟수를 다 썼어요. 내일 다시 해 주세요", 429);
    const lastUserQuestion = [...msgs].reverse().find((m) => m.role === "user")?.content ?? "";
    const previousUserQuestion = [...msgs.slice(0, -1)].reverse().find((m) => m.role === "user")?.content ?? "";
    const costRequested = COST_WORDS.test(lastUserQuestion)
      || (COST_WORDS.test(previousUserQuestion) && /엑셀|xlsx|스프레드시트|다운로드|파일|블록|얼마|증감|전후|기정|변경/i.test(lastUserQuestion));
    const filterQuestion = COST_WORDS.test(lastUserQuestion)
      ? lastUserQuestion
      : `${previousUserQuestion} ${lastUserQuestion}`;
    const selectedCosts = costRequested ? costsFor(filterQuestion) : [];
    const wantsExcel = /엑셀|xlsx|스프레드시트|다운로드|파일/.test(lastUserQuestion);
    if (costRequested) {
      const answer = selectedCosts.length
        ? wantsExcel ? `사업비 자료 ${selectedCosts.length}건을 정리했어요. 아래에서 엑셀로 내려받을 수 있어요. 금액 단위는 천원이에요.` : `조건에 맞는 사업비 자료 ${selectedCosts.length}건을 찾았어요. 금액 단위는 천원이며, 원문 대조 전 자료예요.`
        : "조건에 맞는 사업비 자료가 없어요. 지구명이나 블록명, 승인 유형을 확인해 주세요.";
      return c.json({ answer, blocks: [], costs: selectedCosts });
    }
    if (!c.env.BAZE_API_KEY || !c.env.BAZE_API_BASE) return bad(c, "챗봇을 아직 쓸 수 없어요", 409);

    const blocks = buildBlocks();
    try {
      const r = await fetch(`${c.env.BAZE_API_BASE.replace(/\/$/, "")}/chat/completions`, {
        method: "POST",
        headers: { authorization: `Bearer ${c.env.BAZE_API_KEY}`, "content-type": "application/json" },
        body: JSON.stringify({ model: MODEL, max_tokens: 700, temperature: 0, response_format: { type: "json_object" }, messages: [{ role: "system", content: systemPrompt(blocks, selectedCosts) }, ...msgs] }),
      });
      if (!r.ok) {
        console.error("chat gateway", r.status, (await r.text()).slice(0, 300));
        return c.json({ error: "답을 가져오지 못했어요. 다시 시도해 주세요." }, 502);
      }
      const data = (await r.json()) as { choices?: { message?: { content?: string } }[] };
      const text = data.choices?.[0]?.message?.content ?? "";
      let parsed: { answer?: unknown; blocks?: unknown } = {};
      try {
        parsed = JSON.parse(text.slice(text.indexOf("{"), text.lastIndexOf("}") + 1));
      } catch {
        parsed = { answer: text };
      }
      const byId = new Map(blocks.map((b) => [b.id, b]));
      const found = (Array.isArray(parsed.blocks) ? parsed.blocks : []).map((id) => byId.get(String(id))).filter(Boolean).slice(0, 20);
      const modelAnswer = clean(parsed.answer, 600) || "답을 만들지 못했어요. 질문을 바꿔 보세요.";
      return c.json({ answer: modelAnswer, blocks: found, costs: [] });
    } catch (e) {
      console.error(describeError(e));
      return c.json({ error: "답을 가져오지 못했어요. 다시 시도해 주세요." }, 502);
    }
  });
}
