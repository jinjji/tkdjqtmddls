import map from "../data/sido-paths.json";
import { Link } from "react-router";
import { NEW_TOWN_KEY, SIDO_NAME, fmt } from "../lib/history";

/**
 * 시도 지도. 값(지구 수, 종료 예정 건수 등)에 따라 파랑 5단계로 칠하고, 0은 회색으로 둔다.
 * 이름표는 모두 흰 알약(이름 + 값). 고른 시도는 검은 알약. 작은 광역시·세종은 지도 밖으로 빼고 가는 선으로 잇는다.
 * 마우스를 올리거나 고른 시도는 살짝 떠오른다(위로 이동 + 그림자 + 진한 테두리).
 */
const FILLS = ["var(--color-map-5)", "var(--color-map-4)", "var(--color-map-3)", "var(--color-map-2)", "var(--color-map-1)"];

const CALLOUT: Record<string, [number, number]> = {
  서울: [150, 110], 인천: [150, 214], 세종: [150, 318], 대전: [150, 400], 광주: [150, 556],
  대구: [725, 410], 울산: [725, 486], 부산: [725, 562],
};
const NUDGE: Record<string, [number, number]> = { 경기: [388, 246], 전남: [296, 640], 충남: [276, 362], 강원: [498, 150], 경북: [556, 352] };

/**
 * 3기 신도시 확대 구획. 수도권 일부(경도·위도 창)를 오른쪽 위 바다 자리에 크게 다시 그리고 지구 위치를 핀으로 찍는다.
 * 투영은 scripts/build_korea_map.py의 proj와 같다. 위치는 지구 중심의 대략 좌표.
 */
const proj = (lon: number, lat: number): [number, number] => [(lon - 124.55) * 160 * Math.cos((36 * Math.PI) / 180), (38.65 - lat) * 160];
const NT_PINS: { name: string; short: string; at: [number, number]; dx: number; dy: number }[] = [
  { name: "남양주왕숙", short: "왕숙", at: proj(127.165, 37.655), dx: 0, dy: -11 },
  { name: "남양주왕숙2", short: "왕숙2", at: proj(127.205, 37.607), dx: 16, dy: 4 },
  { name: "하남교산", short: "교산", at: proj(127.215, 37.52), dx: 0, dy: 16 },
  { name: "고양창릉", short: "창릉", at: proj(126.875, 37.635), dx: 0, dy: -11 },
  { name: "인천계양", short: "계양", at: proj(126.745, 37.565), dx: -16, dy: -6 },
  { name: "부천대장", short: "대장", at: proj(126.785, 37.53), dx: 0, dy: 16 },
];
const WIN = { x: 258, y: 136, w: 110, h: 62 }; // 확대할 창(지도 단위)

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
  const lift = [hover, selected].filter((s, i, a) => s && s !== NEW_TOWN_KEY && a.indexOf(s) === i) as string[];
  const fillOf = (s: string) => { const l = level(values[s] ?? 0, scale.cuts); return l < 0 ? "var(--color-map-0)" : FILLS[l]; };

  return (
    <svg viewBox={`${x + 50} ${y + 50} ${w - 40} ${h - 50}`} className="h-auto w-full select-none" role="group" aria-label={`시도별 ${unit} 지도. 시도를 누르면 오른쪽 목록이 그 시도로 바뀝니다.`}>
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

      {/* 3기 신도시 자리: 점선 상자 + 이름표. 누르면 3기 신도시를 고른다. 확대 구획은 NewTownInset(지도 아래). */}
      {(() => {
        const sel = selected === NEW_TOWN_KEY;
        const on = sel || hover === NEW_TOWN_KEY;
        const pick = () => onSelect(NEW_TOWN_KEY);
        const tw = 124;
        return (
          <g role="button" tabIndex={0} aria-pressed={sel} aria-label="3기 신도시만 보기" className="cursor-pointer" style={{ outline: "none" }}
            onClick={pick} onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(); } }}
            onMouseEnter={() => onHover(NEW_TOWN_KEY)} onMouseLeave={() => onHover(null)} onFocus={() => onHover(NEW_TOWN_KEY)} onBlur={() => onHover(null)}>
            <rect x={WIN.x} y={WIN.y} width={WIN.w} height={WIN.h} rx={8} fill={on ? "rgb(255 255 255 / 0.25)" : "transparent"} stroke="var(--color-ink)" strokeWidth={on ? 2.6 : 1.8} strokeDasharray="6 5" />
            <rect x={WIN.x + WIN.w - tw + 30} y={WIN.y - 44} width={tw} height={32} rx={16} fill={sel ? "var(--color-ink)" : "var(--color-gazette)"} filter="url(#pill)" />
            <text x={WIN.x + WIN.w - tw / 2 + 30} y={WIN.y - 22} textAnchor="middle" fontSize={17} fontWeight={800} fill="#ffffff">3기 신도시</text>
          </g>
        );
      })()}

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
        const fs = call || on ? 18 : 16;
        const wPill = r.sido.length * (fs + 0.5) + num.length * (fs * 0.6) + (call || on ? 34 : 28);
        const hPill = call || on ? 34 : 30;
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
            <text x={lx - wPill / 2 + (call || on ? 15 : 12)} y={ly + fs * 0.35} fontSize={fs} fontWeight={700} fill={sel ? "#ffffff" : "var(--color-ink)"}>{r.sido}</text>
            <text x={lx + wPill / 2 - (call || on ? 15 : 12)} y={ly + fs * 0.35} textAnchor="end" fontSize={fs} fontWeight={700}
              fill={sel ? "#9cc6ff" : v ? "var(--color-gazette)" : "var(--color-ink-4)"} style={{ fontVariantNumeric: "tabular-nums" }}>{num}</text>
          </g>
        );
      })}
    </svg>
  );
}


/** 3기 신도시 확대 구획(지도 아래 카드 안). 수도권 창을 크게 그리고 지구 위치를 핀으로 찍는다. 글자는 화면 크기 그대로 보이게 크게 둔다. */
export function NewTownInset({ selected, onSelect }: { selected: boolean; onSelect: () => void }) {
  const u = WIN.w / 100; // 1% 폭 = u 단위
  return (
    <div className={`overflow-hidden rounded-2xl bg-sheet-2 ring-2 transition-shadow ${selected ? "ring-ink" : "ring-transparent hover:ring-gazette/40"}`}>
      <div className="flex items-center justify-between gap-3 px-4 pt-3.5">
        <p className="flex items-center gap-2 text-[17px] font-bold text-ink">
          <span aria-hidden className="inline-block h-3.5 w-5 rounded-[4px] border-2 border-dashed border-ink" />3기 신도시 확대
        </p>
        <button type="button" onClick={onSelect} aria-pressed={selected}
          className={`h-9 rounded-full px-3.5 text-[14px] font-semibold ${selected ? "bg-ink text-sheet" : "bg-gazette text-sheet hover:bg-gazette-deep"}`}>
          {selected ? "선택됨" : "목록에서 모아 보기"}
        </button>
      </div>
      <svg viewBox={`${WIN.x} ${WIN.y} ${WIN.w} ${WIN.h}`} className="block h-auto w-full" role="group" aria-label="3기 신도시 지구 위치">
        {map.regions.filter((r) => ["서울", "인천", "경기"].includes(r.sido)).map((r) => (
          <path key={r.sido} d={r.d} fill={r.sido === "서울" ? "var(--color-map-4)" : "var(--color-map-5)"} stroke="#ffffff" strokeWidth={0.5} />
        ))}
        {[["서울", 126.985, 37.555], ["인천", 126.66, 37.47]].map(([t, lo, la]) => {
          const [px, py] = proj(lo as number, la as number);
          return <text key={t as string} x={px} y={py} textAnchor="middle" fontSize={3.4 * u} fontWeight={800} fill="var(--color-gazette-deep)" opacity={0.45}>{t}</text>;
        })}
        {NT_PINS.map((pn) => {
          const [px, py] = pn.at;
          const lx = px + pn.dx * 0.32 * u, ly = py + pn.dy * 0.32 * u;
          return (
            <Link key={pn.name} to={`/d/${encodeURIComponent(pn.name)}`} aria-label={`${pn.name} 지구 화면`} className="group">
              <circle cx={px} cy={py} r={1.9 * u} fill="var(--color-gazette)" stroke="#ffffff" strokeWidth={0.7 * u} className="transition-[fill] group-hover:fill-[var(--color-ink)]" />
              <text x={lx} y={ly + 1.1 * u} textAnchor={pn.dx > 0 ? "start" : pn.dx < 0 ? "end" : "middle"} fontSize={3.2 * u} fontWeight={700} fill="var(--color-ink)"
                stroke="#ffffff" strokeWidth={0.9 * u} paintOrder="stroke" className="group-hover:underline">{pn.name}</text>
            </Link>
          );
        })}
      </svg>
    </div>
  );
}
