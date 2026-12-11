"""시도 경계 GeoJSON을 화면용 SVG 경로로 줄인다(한 번만 실행).

원자료: 통계청(KOSTAT) 2018 시도 경계, southkorea/southkorea-maps 저장소
  https://raw.githubusercontent.com/southkorea/southkorea-maps/master/kostat/2018/json/skorea-provinces-2018-geo.json
  (KOSTAT: free to share or remix)
사용: python -I scripts/build_korea_map.py <내려받은 geo.json> src/data/sido-paths.json
"""
import json
import math
import sys

NAMES = {"11": "서울", "21": "부산", "22": "대구", "23": "인천", "24": "광주", "25": "대전", "26": "울산",
         "29": "세종", "31": "경기", "32": "강원", "33": "충북", "34": "충남", "35": "전북", "36": "전남",
         "37": "경북", "38": "경남", "39": "제주"}
LON0, LAT0, LAT_TOP = 124.55, 36.0, 38.65
SCALE = 160.0  # 1도 = 160 단위
TOL = 0.55      # 단순화 허용 오차(단위)
MIN_AREA = 6.0  # 이보다 작은 섬은 뺀다(단위²)


def proj(p):
    lon, lat = p
    return ((lon - LON0) * SCALE * math.cos(math.radians(LAT0)), (LAT_TOP - lat) * SCALE)


def dp(pts, tol):
    if len(pts) < 3:
        return pts
    (x1, y1), (x2, y2) = pts[0], pts[-1]
    dx, dy = x2 - x1, y2 - y1
    norm = math.hypot(dx, dy) or 1e-9
    best, idx = 0.0, 0
    for i in range(1, len(pts) - 1):
        x, y = pts[i]
        d = abs(dy * x - dx * y + x2 * y1 - y2 * x1) / norm if (dx or dy) else math.hypot(x - x1, y - y1)
        if d > best:
            best, idx = d, i
    if best <= tol:
        return [pts[0], pts[-1]]
    return dp(pts[: idx + 1], tol)[:-1] + dp(pts[idx:], tol)


def area(pts):
    return abs(sum(pts[i][0] * pts[i - 1][1] - pts[i - 1][0] * pts[i][1] for i in range(len(pts)))) / 2


def centroid(pts):
    a = cx = cy = 0.0
    for i in range(len(pts)):
        x0, y0 = pts[i - 1]
        x1, y1 = pts[i]
        c = x0 * y1 - x1 * y0
        a += c
        cx += (x0 + x1) * c
        cy += (y0 + y1) * c
    a /= 2
    return (cx / (6 * a), cy / (6 * a)) if a else pts[0]


def main(src, dst):
    geo = json.load(open(src, encoding="utf-8"))
    out, xs, ys = [], [], []
    for f in geo["features"]:
        g = f["geometry"]
        polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
        rings = []
        for poly in polys:
            ring = [proj(p) for p in poly[0]]
            if area(ring) < MIN_AREA:
                continue
            ring = dp(ring, TOL)
            if len(ring) >= 4:
                rings.append(ring)
        rings.sort(key=area, reverse=True)
        d = " ".join("M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in r[:-1]) + "Z" for r in rings)
        cx, cy = centroid(rings[0])
        for r in rings:
            xs += [p[0] for p in r]
            ys += [p[1] for p in r]
        out.append({"sido": NAMES[f["properties"]["code"]], "name": f["properties"]["name"], "d": d,
                    "cx": round(cx, 1), "cy": round(cy, 1)})
    box = [math.floor(min(xs)) - 4, math.floor(min(ys)) - 4, math.ceil(max(xs) - min(xs)) + 8, math.ceil(max(ys) - min(ys)) + 8]
    json.dump({"source": "통계청(KOSTAT) 2018 시도 경계 · southkorea-maps", "viewBox": box, "regions": out},
              open(dst, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(len(out), "regions", box, sum(len(r["d"]) for r in out), "chars")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
