// 챗봇: 표의 데이터를 근거로 질문에 답한다. 날짜 계산·정렬은 여기서 하고, AI는 질문을 풀고 설명만 한다.
import type { Hono } from "hono";
import costData from "../src/data/project_costs.json";
import { type Bindings, bad, clean, describeError, rateLimited } from "./lib";
import { type BlockInfo, type Index, type SidoData, blockInfo, blockTable, districtTable, rank, scopeOf } from "./chatData";

type Env = { Bindings: Bindings & { BAZE_API_KEY?: string; BAZE_API_BASE?: string } };

const MODEL = "gpt-6-luna";
const THIS_YEAR_MONTH = () => {
  const d = new Date(Date.now() + 9 * 3600_000);
  return { y: d.getUTCFullYear(), m: d.getUTCMonth() + 1, text: d.toISOString().slice(0, 10) };
};

export type { BlockInfo };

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
  const district = [...new Set(COSTS.map((r) => r.district))]
    .sort((a, b) => b.length - a.length)
    .find((d) => question.includes(d));
  const normalized = question.toUpperCase();
  const mentionedBlocks = [...new Set([...normalized.matchAll(/(?:^|[^A-Z0-9])([A-Z]{1,2})\s*-?\s*(\d{1,2})(?![A-Z0-9])/g)].map((m) => `${m[1]}${m[2]}`))];
  const type = /경미한\s*변경/.test(question) ? "경미한 변경" : /변경승인/.test(question) ? "변경승인" : null;
  return COSTS.filter((r) => (!district || r.district === district)
    && (!mentionedBlocks.length || mentionedBlocks.includes(r.block.toUpperCase()))
    && (!type || r.approvalType === type));
}

// 전국 자료는 정적 파일(ASSETS)에서 한 번만 읽어 Worker 인스턴스에 둔다.
let INDEX: Promise<Index> | null = null;
const SIDO = new Map<string, Promise<SidoData>>();
const asset = <T,>(env: Bindings, origin: string, path: string) =>
  env.ASSETS.fetch(new Request(new URL(path, origin))).then((r) => {
    if (!r.ok) throw new Error(`asset ${path} ${r.status}`);
    return r.json() as Promise<T>;
  });
function loadIndex(env: Bindings, origin: string) {
  INDEX ??= asset<Index>(env, origin, "/data/index.json").catch((e) => { INDEX = null; throw e; });
  return INDEX;
}
function loadSido(env: Bindings, origin: string, sido: string) {
  if (!SIDO.has(sido)) SIDO.set(sido, asset<SidoData>(env, origin, `/data/sido/${encodeURIComponent(sido)}.json`).catch((e) => { SIDO.delete(sido); throw e; }));
  return SIDO.get(sido)!;
}

const BLOCK_LIMIT = 200;

/** 질문 범위의 블록 표와(여러 지구면) 지구 요약 표를 만든다. */
async function contextFor(env: Bindings, origin: string, question: string, previous = "") {
  const index = await loadIndex(env, origin);
  // "그중 취소된 것은?"처럼 범위를 안 적은 후속 질문은 앞 질문의 범위를 이어 쓴다.
  let scope = scopeOf(index, question);
  if (previous && scope.label === "전국" && !scope.blocks.length) scope = scopeOf(index, `${previous} ${question}`);
  const targets = scope.districts.length ? scope.districts : index.districts;
  const now = THIS_YEAR_MONTH();
  const sidoData = new Map<string, SidoData>();
  for (const s of new Set(targets.map((d) => d.sido))) sidoData.set(s, await loadSido(env, origin, s));
  let blocks: BlockInfo[] = targets.flatMap((d) => (sidoData.get(d.sido)?.districts[d.name] ?? []).map((p) => blockInfo(d, p, now)));
  // 같은 지구에 이름이 같은 사업(취소 뒤 새로 승인된 블록 등)이 있으면 id 뒤에 (2), (3)을 붙여 구분한다.
  const seen = new Map<string, number>();
  blocks = blocks.map((b) => {
    const n = (seen.get(b.id) ?? 0) + 1;
    seen.set(b.id, n);
    return n > 1 ? { ...b, id: `${b.id}(${n})`, block: `${b.block}(${n})` } : b;
  });
  if (scope.blocks.length) {
    const norm = (x: string) => x.replace(/\s+/g, "").toUpperCase().replace(/(BL|블록|블럭)$/, "").replace(/-/g, "");
    const only = blocks.filter((b) => scope.blocks.includes(norm(b.block)));
    if (only.length) blocks = only;
  }
  const total = blocks.length;
  blocks = rank(blocks, question, BLOCK_LIMIT);
  // 지구 요약표는 여러 지구 범위에서만. 전국 범위는 지구를 묻는 질문일 때만 넣어 프롬프트를 줄인다.
  const districts = targets.length > 1 && (scope.label !== "전국" || /지구|지역|시도|어디|몇\s*개/.test(question)) ? targets : [];
  return { index, scope, blocks, total, districts };
}

const costTableText = (costs: CostChange[]) => costs.length
  ? costs.map((r) => [r.id, r.district, r.block, r.date, r.approvalType, r.notice, r.before, r.after, r.delta, r.review].join("\t")).join("\n")
  : "해당 조건의 사업비 변경 자료가 없습니다.";

type Ctx = Awaited<ReturnType<typeof contextFor>>;
const systemPrompt = (ctx: Ctx, costs: CostChange[]) => `너는 공공주택 사업승인 이력 사이트의 도우미다. 아래 표만 근거로 답한다. 답은 반드시 한국어로 한다.
오늘은 ${THIS_YEAR_MONTH().text}이다. 자료는 2017년 1월~${ctx.index.asOf.slice(0, 7)} 전자관보 국토교통부 공공주택 건설사업계획 고시이며, 전국 ${ctx.index.totals.districts}개 지구, 사업 ${ctx.index.totals.projects}개다.
이번 질문의 범위: ${ctx.scope.label}. 이 범위의 블록 ${ctx.total}개 중 질문에 맞게 정렬한 앞 ${ctx.blocks.length}개를 블록 표에 넣었다.${ctx.total > ctx.blocks.length ? " 표에 없는 블록은 '목록이 길어 일부만 보여요'라고 말하고 지구나 시도를 좁혀 다시 물어보라고 안내한다." : ""}
블록 표의 id는 "지구|블록"이다. 블록이 없는 사업은 사업명이 블록 자리에 있다. "현재상태"가 취소면 그 사업은 승인취소된 것이다.
"종료월"(사업기간 종료 년월)은 3기 신도시 6개 지구(남양주왕숙, 남양주왕숙2, 하남교산, 인천계양, 고양창릉, 부천대장)만 자료가 있다. 다른 지구의 종료월 질문에는 "종료월 자료는 3기 신도시 6개 지구만 있어요"라고 답한다. "오늘기준남은개월"은 종료월까지 남은 개월 수(음수는 이미 지남)이다.
사업비 표의 금액 단위는 천원이다. "기정"이 변경 전, "변경"이 변경 후 값이며, 증감액은 제공된 값 그대로 사용한다. 원문 대조 전인 추출값은 확정 사실로 말하지 않는다.

규칙:
- 표에 없는 사실은 지어내지 말고 "자료에 없어요"라고 답한다.
- "임박"처럼 기준이 모호하면 12개월 이내로 보고, 답에 그 기준을 적는다.
- 정렬·개수·남은 개월·합계는 표 값을 그대로 쓴다. 직접 새로 계산하지 않는다. 지구 단위 질문(지구 수, 지구별 사업 수 등)은 지구 표를 쓴다.
- 사용자가 엑셀을 요청하면 한 문장으로 다운로드할 수 있다고 안내한다.
- 사용자가 찾는 블록은 blocks에 id로 넣는다. 최대 20개, 보여 줄 순서대로. 블록을 찾는 질문이 아니면 빈 배열이다.
- 지구를 묻는 질문이면 districts에 지구명을 넣는다(최대 20개). 아니면 빈 배열이다.
- answer는 한두 문장의 해요체 한국어 평문이다. 마크다운 기호(**, #, -, 표)를 쓰지 않는다. 목록은 blocks·districts에 넣고 answer에 반복하지 않는다.
- 내부 표의 열 이름이나 계산 변수 이름(예: "오늘기준남은개월")을 사용자에게 그대로 말하지 않는다.
- 이 사이트와 관계없는 질문에는 "승인이력 자료에 대한 질문만 도와드릴 수 있어요"라고 답한다.
- 반드시 JSON 한 개만 출력한다: {"answer": "...", "blocks": ["지구|블록", ...], "districts": ["지구", ...]}

블록 표:
${blockTable(ctx.blocks)}
${ctx.districts.length ? `\n지구 표 (${ctx.districts.length}개 지구):\n${districtTable(ctx.districts)}\n` : ""}
사업비 전후 자료 (단위: 천원, 3기 신도시 일부)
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
      return c.json({ answer, blocks: [], districts: [], costs: selectedCosts });
    }
    if (!c.env.BAZE_API_KEY || !c.env.BAZE_API_BASE) return bad(c, "챗봇을 아직 쓸 수 없어요", 409);

    try {
      const ctx = await contextFor(c.env, new URL(c.req.url).origin, lastUserQuestion, previousUserQuestion);
      const blocks = ctx.blocks;
      const r = await fetch(`${c.env.BAZE_API_BASE.replace(/\/$/, "")}/chat/completions`, {
        method: "POST",
        headers: { authorization: `Bearer ${c.env.BAZE_API_KEY}`, "content-type": "application/json" },
        body: JSON.stringify({ model: MODEL, max_tokens: 900, temperature: 0, response_format: { type: "json_object" }, messages: [{ role: "system", content: systemPrompt(ctx, selectedCosts) }, ...msgs] }),
      });
      if (!r.ok) {
        console.error("chat gateway", r.status, (await r.text()).slice(0, 300));
        return c.json({ error: "답을 가져오지 못했어요. 다시 시도해 주세요." }, 502);
      }
      const data = (await r.json()) as { choices?: { message?: { content?: string } }[] };
      const text = data.choices?.[0]?.message?.content ?? "";
      let parsed: { answer?: unknown; blocks?: unknown; districts?: unknown } = {};
      try {
        parsed = JSON.parse(text.slice(text.indexOf("{"), text.lastIndexOf("}") + 1));
      } catch {
        parsed = { answer: text };
      }
      const byId = new Map(blocks.map((b) => [b.id, b]));
      const found = (Array.isArray(parsed.blocks) ? parsed.blocks : []).map((id) => byId.get(String(id))).filter(Boolean).slice(0, 20);
      const byName = new Map(ctx.index.districts.map((d) => [d.name, d]));
      const districts = (Array.isArray(parsed.districts) ? parsed.districts : []).map((n) => byName.get(String(n))).filter(Boolean).slice(0, 20)
        .map((d) => ({ name: d!.name, sido: d!.sido, sigungu: d!.sigungu, projects: d!.projects, notices: d!.notices, cancel: d!.cancel, last: d!.last }));
      const modelAnswer = clean(parsed.answer, 600) || "답을 만들지 못했어요. 질문을 바꿔 보세요.";
      return c.json({ answer: modelAnswer, blocks: found, districts, costs: [] });
    } catch (e) {
      console.error(describeError(e));
      return c.json({ error: "답을 가져오지 못했어요. 다시 시도해 주세요." }, 502);
    }
  });
}
