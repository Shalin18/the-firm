export const COUNTS = [[2018, 212], [2019, 305], [2020, 468], [2021, 731], [2022, null], [2023, 1240], [2024, 1522], [2025, 1904]];
/** The edges of each fully grown bar, in pixels. */
export function bars(W, H) {
  const tall = H > W, left = W * .08, width = W * .84, base = H * (tall ? .78 : .82), high = H * (tall ? .48 : .55), step = width / COUNTS.length;
  return COUNTS.map(([year, n], i) => n === null ? null : { year, left: Math.round(left + i * step + step * .1), right: Math.round(left + i * step + step * .9), top: Math.round(base - high * n / 1904), bottom: Math.round(base) });
}
