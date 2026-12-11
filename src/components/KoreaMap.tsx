import { useNavigate } from "react-router";
import map from "../data/sido-paths.json";
import { SIDO_NAME, fmt, type SidoSummary } from "../lib/history";

// 지구 수 단계(5단계 파랑). 경계는 흰 선, 고른 시도는 진한 테두리.
const STEPS = [
  { min: 50, fill: "var(--color-map-1)", ink: "#ffffff" },
  { min: 35, fill: "var(--color-map-2)", ink: "#ffffff" },
  { min: 25, fill: "var(--color-map-3)", ink: "#ffffff" },
  { min: 15, fill: "var(--color-map-4)", ink: "var(--color-ink)" },
  { min: 0, fill: "var(--color-map-5)", ink: "var(--color-ink)" },
];
export const LEGEND = [["50개 이상", STEPS[0].fill], ["35~49", STEPS[1].fill], ["25~34", STEPS[2].fill], ["15~24", STEPS[3].fill], ["14개 이하", STEPS[4].fill]] as const;
const step = (n: number) => STEPS.find((s) => n >= s.min)!;

// 작은 광역시·세종은 지도 밖으로 이름표를 빼고 선으로 잇는다. 큰 도는 무게중심 근처에 적는다.
const CALLOUT: Record<string, [number, number]> = {
  서울: [150, 128], 인천: [150, 206], 세종: [150, 318], 대전: [150, 392], 광주: [150, 560],
  대구: [720, 420], 울산: [720, 488], 부산: [720, 560],
};
const NUDGE: Record<string, [number, number]> = { 경기: [380, 236], 전남: [292, 640], 충남: [282, 352] };

export default function KoreaMap({ sido, hover, onHover }: { sido: SidoSummary[]; hover: string | null; onHover: (s: string | null) => void }) {
  const nav = useNavigate();
  const by = Object.fromEntries(sido.map((s) => [s.sido, s]));
  const [x, y, w, h] = map.viewBox;
  return (
    <svg viewBox={`${x - 60} ${y + 20} ${w + 40} ${h - 10}`} className="h-auto w-full" role="group" aria-label="시도별 지구 수 지도. 시도를 누르면 그 지역의 지구 목록으로 갑니다.">
      {map.regions.map((r) => {
        const s = by[r.sido];
        const st = step(s?.districts ?? 0);
        const on = hover === r.sido;
        return (
          <a
            key={r.sido}
            href={`/r/${r.sido}`}
            aria-label={`${SIDO_NAME[r.sido]} 지구 ${s?.districts ?? 0}개`}
            onClick={(e) => { e.preventDefault(); nav(`/r/${r.sido}`); }}
            onMouseEnter={() => onHover(r.sido)}
            onMouseLeave={() => onHover(null)}
            onFocus={() => onHover(r.sido)}
            onBlur={() => onHover(null)}
            className="outline-none [&:focus-visible>path]:stroke-[var(--color-seal)] [&:focus-visible>path]:stroke-[3]"
          >
            <path d={r.d} fill={st.fill} stroke={on ? "var(--color-ink)" : "var(--color-map-line)"} strokeWidth={on ? 2.4 : 1} strokeLinejoin="round" className="cursor-pointer transition-[stroke] duration-150" style={{ paintOrder: "stroke" }} />
          </a>
        );
      })}
      {/* 이름표: 겹침을 피하려 경계를 다 그린 뒤 위에 얹는다 */}
      {map.regions.map((r) => {
        const s = by[r.sido];
        const call = CALLOUT[r.sido];
        const [lx, ly] = call ?? NUDGE[r.sido] ?? [r.cx, r.cy];
        const st = step(s?.districts ?? 0);
        const ink = call ? "var(--color-ink)" : st.ink;
        const on = hover === r.sido;
        return (
          <g key={r.sido} pointerEvents="none" aria-hidden>
            {call && <line x1={r.cx} y1={r.cy} x2={lx + (lx < r.cx ? 34 : -34)} y2={ly - 6} stroke="var(--color-ink-3)" strokeWidth={1} />}
            {call && <circle cx={r.cx} cy={r.cy} r={3} fill="var(--color-ink)" />}
            <text x={lx} y={ly - 4} textAnchor="middle" fontSize={17} fontWeight={on ? 800 : 650} fill={ink}>{r.sido}</text>
            <text x={lx} y={ly + 16} textAnchor="middle" fontSize={15} fontWeight={500} fill={ink} opacity={0.85} style={{ fontVariantNumeric: "tabular-nums" }}>{fmt(s?.districts ?? 0)}</text>
          </g>
        );
      })}
    </svg>
  );
}
