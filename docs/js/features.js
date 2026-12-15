// Exact 1:1 JavaScript port of shinobi/features.py (235-dim translation/scale/orientation/contact-aware extractor)

const FINGERTIP_IDS = [4, 8, 12, 16, 20];
const INDEX_MID_SEG_IDS = [6, 7, 8, 10, 11, 12];
const FINGER_ANGLE_TRIPLETS = [
  [1, 2, 4],
  [5, 6, 8],
  [9, 10, 12],
  [13, 14, 16],
  [17, 18, 20],
];
const FINGER_EXT_TRIPLETS = [
  [2, 3, 4],
  [5, 6, 8],
  [9, 10, 12],
  [13, 14, 16],
  [17, 18, 20],
];
const EPS = 1e-6;

function norm3(x, y, z) {
  return Math.hypot(x, y, z);
}

function dist3(a, b) {
  return Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
}

function unit3(x, y, z) {
  const n = Math.hypot(x, y, z);
  if (n < EPS) return [0, 0, 0];
  return [x / n, y / n, z / n];
}

function palmScale(lm) {
  const dMid = dist3(lm[9], lm[0]);
  const dWidth = dist3(lm[5], lm[17]);
  return Math.max(dMid, dWidth, 1e-4);
}

function palmNormal(lm) {
  const v1x = lm[5][0] - lm[0][0], v1y = lm[5][1] - lm[0][1], v1z = lm[5][2] - lm[0][2];
  const v2x = lm[17][0] - lm[0][0], v2y = lm[17][1] - lm[0][1], v2z = lm[17][2] - lm[0][2];
  return unit3(
    v1y * v2z - v1z * v2y,
    v1z * v2x - v1x * v2z,
    v1x * v2y - v1y * v2x
  );
}

function handDir(lm) {
  return unit3(lm[9][0] - lm[0][0], lm[9][1] - lm[0][1], lm[9][2] - lm[0][2]);
}

function indexDir(lm) {
  return unit3(lm[8][0] - lm[5][0], lm[8][1] - lm[5][1], lm[8][2] - lm[5][2]);
}

function singleHandFeatures(lm) {
  const coords = new Float32Array(60);
  const geom = new Float32Array(34);
  if (!lm) return [coords, geom];

  const sc = palmScale(lm);
  const rel = new Array(21);
  for (let i = 0; i < 21; i++) {
    rel[i] = [
      (lm[i][0] - lm[0][0]) / sc,
      (lm[i][1] - lm[0][1]) / sc,
      (lm[i][2] - lm[0][2]) / sc,
    ];
  }
  let ci = 0;
  for (let i = 1; i < 21; i++) {
    coords[ci++] = rel[i][0];
    coords[ci++] = rel[i][1];
    coords[ci++] = rel[i][2];
  }

  let gi = 0;
  // 1) Fingertip distances to wrist (5)
  for (const tip of FINGERTIP_IDS) {
    geom[gi++] = norm3(rel[tip][0], rel[tip][1], rel[tip][2]);
  }
  // 2) Pairwise fingertip distances (10)
  for (let i = 0; i < 5; i++) {
    for (let j = i + 1; j < 5; j++) {
      geom[gi++] = dist3(rel[FINGERTIP_IDS[i]], rel[FINGERTIP_IDS[j]]);
    }
  }
  // 3) Finger bend angle cosines (5)
  for (const [a, b, c] of FINGER_ANGLE_TRIPLETS) {
    const v1x = rel[a][0] - rel[b][0], v1y = rel[a][1] - rel[b][1], v1z = rel[a][2] - rel[b][2];
    const v2x = rel[c][0] - rel[b][0], v2y = rel[c][1] - rel[b][1], v2z = rel[c][2] - rel[b][2];
    const denom = norm3(v1x, v1y, v1z) * norm3(v2x, v2y, v2z) + EPS;
    const dot = v1x * v2x + v1y * v2y + v1z * v2z;
    geom[gi++] = Math.max(-1, Math.min(1, dot / denom));
  }
  // 4) Extension ratios (5)
  for (const [mcp, pip, tip] of FINGER_EXT_TRIPLETS) {
    const direct = dist3(rel[tip], rel[mcp]);
    const path = dist3(rel[pip], rel[mcp]) + dist3(rel[tip], rel[pip]) + EPS;
    geom[gi++] = direct / path;
  }
  // 5) World-axis orientation vectors (9)
  const hd = handDir(lm);
  const id = indexDir(lm);
  const pn = palmNormal(lm);
  geom[gi++] = hd[0]; geom[gi++] = hd[1]; geom[gi++] = hd[2];
  geom[gi++] = id[0]; geom[gi++] = id[1]; geom[gi++] = id[2];
  geom[gi++] = pn[0]; geom[gi++] = pn[1]; geom[gi++] = pn[2];

  return [coords, geom];
}

function clamp8(v) {
  return Math.max(-8, Math.min(8, v));
}

function interHandFeatures(leftLm, rightLm) {
  const out = new Float32Array(45);
  if (!leftLm || !rightLm) return out;

  const cs = Math.max(0.5 * (palmScale(leftLm) + palmScale(rightLm)), 1e-4);
  let k = 0;

  // Relative vectors (12)
  for (let d = 0; d < 3; d++) out[k++] = clamp8((rightLm[0][d] - leftLm[0][d]) / cs);
  const palmIds = [0, 5, 9, 13, 17];
  for (let d = 0; d < 3; d++) {
    let pl = 0, pr = 0;
    for (const id of palmIds) { pl += leftLm[id][d]; pr += rightLm[id][d]; }
    out[k++] = clamp8(((pr - pl) / 5.0) / cs);
  }
  for (let d = 0; d < 3; d++) out[k++] = clamp8((rightLm[6][d] - leftLm[6][d]) / cs);
  for (let d = 0; d < 3; d++) out[k++] = clamp8((rightLm[10][d] - leftLm[10][d]) / cs);

  // 5x5 fingertip distances (25)
  for (const lt of FINGERTIP_IDS) {
    for (const rt of FINGERTIP_IDS) {
      out[k++] = Math.min(dist3(leftLm[lt], rightLm[rt]) / cs, 8.0);
    }
  }

  // All-landmark min/mean distance (2)
  let minAll = Infinity, sumAll = 0;
  for (let i = 0; i < 21; i++) {
    for (let j = 0; j < 21; j++) {
      const d = dist3(leftLm[i], rightLm[j]) / cs;
      if (d < minAll) minAll = d;
      sumAll += d;
    }
  }
  out[k++] = Math.min(minAll, 8.0);
  out[k++] = Math.min(sumAll / 441.0, 8.0);

  // Index+mid segment min/mean distance (2)
  let minSeg = Infinity, sumSeg = 0;
  for (const li of INDEX_MID_SEG_IDS) {
    for (const ri of INDEX_MID_SEG_IDS) {
      const d = dist3(leftLm[li], rightLm[ri]) / cs;
      if (d < minSeg) minSeg = d;
      sumSeg += d;
    }
  }
  out[k++] = Math.min(minSeg, 8.0);
  out[k++] = Math.min(sumSeg / 36.0, 8.0);

  // Orientation relations (4)
  const il = indexDir(leftLm), ir = indexDir(rightLm);
  const nl = palmNormal(leftLm), nr = palmNormal(rightLm);
  const hl = handDir(leftLm), hr = handDir(rightLm);
  const dot3 = (a, b) => Math.max(-1, Math.min(1, a[0] * b[0] + a[1] * b[1] + a[2] * b[2]));
  out[k++] = dot3(il, ir);
  out[k++] = Math.max(-1, Math.min(1, il[0] * ir[1] - il[1] * ir[0]));
  out[k++] = dot3(nl, nr);
  out[k++] = dot3(hl, hr);

  return out;
}

export function extractFeatures(leftLm, rightLm) {
  const vec = new Float32Array(235);
  vec[0] = leftLm ? 1.0 : 0.0;
  vec[1] = rightLm ? 1.0 : 0.0;
  const [lc, lg] = singleHandFeatures(leftLm);
  const [rc, rg] = singleHandFeatures(rightLm);
  const inter = interHandFeatures(leftLm, rightLm);

  vec.set(lc, 2);
  vec.set(rc, 62);
  vec.set(lg, 122);
  vec.set(rg, 156);
  vec.set(inter, 190);

  for (let i = 0; i < 235; i++) {
    if (!Number.isFinite(vec[i])) vec[i] = 0.0;
  }
  return vec;
}
