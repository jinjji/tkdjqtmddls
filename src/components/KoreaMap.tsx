import map from "../data/sido-paths.json";
import { SIDO_NAME, fmt } from "../lib/history";

/**
 * 시도 지도. 값(지구 수, 종료 예정 건수 등)에 따라 파랑 5단계로 칠하고, 0은 회색으로 둔다.
 * 이름표는 모두 흰 알약(이름 + 값). 고른 시도는 검은 알약. 작은 광역시·세종은 지도 밖으로 빼고 가는 선으로 잇는다.
 * 마우스를 올리거나 고른 시도는 살짝 떠오른다(위로 이동 + 그림자 + 진한 테두리).
 */
const FILLS = ["var(--color-map-5)", "var(--color-map-4)", "var(--color-map-3)", "var(--color-map-2)", "var(--color-map-1)"];

const CALLOUT: Record<string, [number, number]> = {
  서울: [140, 120], 인천: [140, 214], 세종: [140, 318], 대전: [140, 400], 광주: [140, 556],
  대구: [728, 412], 울산: [728, 486], 부산: [728, 560],
};
const NUDGE: Record<string, [number, number]> = { 경기: [388, 246], 전남: [296, 640], 충남: [276, 362], 강원: [498, 150], 경북: [556, 352] };

/** 값을 단계(0~4)로. 0은 -1(회색). cuts는 오름차순 경계 4개. */
const level = (v: number, cuts: number[]) => (v <= 0 ? -1 : cuts.filter((c) => v >= c).length);

export type MapScale = { cuts: number[]; labels: string[] };

export function MapLegend({ scale, zero }: { scale: MapScale; zero?: string }) {
  return (
    <ul className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[12px] text-ink-3" aria-label="지도 색 범례">
      {zero && <li className="flex items-center gap-1.5"><span className="inline-block size-2.5 rounded-full bg-map-0" />{zero}</li>}
      {scale.labels.map((t, i) => (
        <li key={t} className="flex items-center gap-1.5"><span className="inline-block size-2.5 rounded-full" style={{ background: FILLS[i] }} />{t}</li>
      ))}
    </ul>
  );
}

export default function KoreaMap({ values, scale, unit, hover, selected, onHover, onSelect }: {
  values: Record<string, number>; scale: MapScale; unit: string;
  hover: string | null; selected: string | null;
  onHover: (s: string | null) => void; onSelect: (s: string) => void;
}) {
  const [x, y, w, h] = map.viewBox;
  const lift = [hover, selected].filter((s, i, a) => s && a.indexOf(s) === i) as string[];
  const fillOf = (s: string) => { const l = level(values[s] ?? 0, scale.cuts); return l < 0 ? "var(--color-map-0)" : FILLS[l]; };

  return (
    <svg viewBox={`${x + 40} ${y + 40} ${w - 60} ${h - 40}`} className="h-auto w-full select-none" role="group" aria-label={`시도별 ${unit} 지도. 시도를 누르면 오른쪽 목록이 그 시도로 바뀝니다.`}>
      <defs>
        <filter id="lift" x="-20%" y="-20%" width="140%" height="140%">
          <feDropShadow dx="0" dy="8" stdDeviation="10" floodColor="#0b1f3a" floodOpacity="0.22" />
        </filter>
        <filter id="pill" x="-30%" y="-50%" width="160%" height="220%">
          <feDropShadow dx="0" dy="2" stdDeviation="3" floodColor="#0b1f3a" floodOpacity="0.14" />
        </filter>
      </defs>

      {/* 바닥 지도 */}
      {map.regions.map((r) => (
        <path key={r.sido} d={r.d} fill={fillOf(r.sido)} stroke="var(--color-map-line)" strokeWidth={1.6} strokeLinejoin="round"
          className="cursor-pointer transition-[fill] duration-200"
          role="button" tabIndex={0} aria-pressed={selected === r.sido} aria-label={`${SIDO_NAME[r.sido]} ${unit} ${fmt(values[r.sido] ?? 0)}`}
          onClick={() => onSelect(r.sido)}
          onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onSelect(r.sido); } }}
          onMouseEnter={() => onHover(r.sido)} onMouseLeave={() => onHover(null)}
          onFocus={() => onHover(r.sido)} onBlur={() => onHover(null)}
          style={{ outline: "none" }} />
      ))}

      {/* 떠오른 시도: 같은 모양을 위에 한 번 더 그린다 */}
      {lift.map((s) => {
        const r = map.regions.find((x) => x.sido === s)!;
        return (
          <path key={`lift-${s}`} d={r.d} fill={fillOf(s)} stroke={s === selected ? "var(--color-ink)" : "#ffffff"} strokeWidth={s === selected ? 2.6 : 2.2}
            strokeLinejoin="round" filter="url(#lift)" transform="translate(0 -6)" pointerEvents="none" />
        );
      })}

      {/* 이름표 */}
      {map.regions.map((r) => {
        const v = values[r.sido] ?? 0;
        const call = CALLOUT[r.sido];
        const [lx, ly] = call ?? NUDGE[r.sido] ?? [r.cx, r.cy];
        const on = hover === r.sido || selected === r.sido;
        const up = on && !call ? -6 : 0;
        const num = fmt(v);
        const sel = selected === r.sido;
        const fs = call || on ? 16 : 14;
        const wPill = r.sido.length * (fs + 0.5) + num.length * (fs * 0.6) + (call || on ? 30 : 24);
        const hPill = call || on ? 34 : 28;
        return (
          <g key={`label-${r.sido}`} pointerEvents="none" aria-hidden transform={`translate(0 ${up})`}>
            {call && (
              <>
                <line x1={r.cx} y1={r.cy} x2={lx + (lx < r.cx ? wPill / 2 : -wPill / 2)} y2={ly} stroke="var(--color-ink-4)" strokeWidth={1.2} />
                <circle cx={r.cx} cy={r.cy} r={3.5} fill="var(--color-ink)" stroke="#fff" strokeWidth={1.5} />
              </>
            )}
            <rect x={lx - wPill / 2} y={ly - hPill / 2} width={wPill} height={hPill} rx={hPill / 2}
              fill={sel ? "var(--color-ink)" : call || on ? "#ffffff" : "rgb(255 255 255 / 0.92)"} filter="url(#pill)" />
            <text x={lx - wPill / 2 + (call || on ? 14 : 11)} y={ly + fs * 0.35} fontSize={fs} fontWeight={700} fill={sel ? "#ffffff" : "var(--color-ink)"}>{r.sido}</text>
            <text x={lx + wPill / 2 - (call || on ? 14 : 11)} y={ly + fs * 0.35} textAnchor="end" fontSize={fs} fontWeight={700}
              fill={sel ? "#9cc6ff" : v ? "var(--color-gazette)" : "var(--color-ink-4)"} style={{ fontVariantNumeric: "tabular-nums" }}>{num}</text>
          </g>
        );
      })}
    </svg>
  );
}
