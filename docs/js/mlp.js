// Pure JavaScript StandardScaler + MLPClassifier(256, 128) inference engine (<0.3ms/frame on mobile)

export class SealMLP {
  constructor(meta, binBuffer) {
    this.classes = meta.classes;
    this.numLayers = meta.num_layers;
    const f32 = new Float32Array(binBuffer);
    const tensors = {};
    for (const t of meta.tensors) {
      tensors[t.name] = {
        shape: t.shape,
        data: f32.subarray(t.offset, t.offset + t.length),
      };
    }
    this.mean = tensors.scaler_mean.data;
    this.scale = tensors.scaler_scale.data;
    this.layers = [];
    for (let i = 0; i < this.numLayers; i++) {
      this.layers.push({
        W: tensors[`W${i}`].data,
        rows: tensors[`W${i}`].shape[0],
        cols: tensors[`W${i}`].shape[1],
        b: tensors[`b${i}`].data,
      });
    }
  }

  static async load(baseUrl = './model') {
    const [metaRes, binRes] = await Promise.all([
      fetch(`${baseUrl}/seal_mlp_meta.json`),
      fetch(`${baseUrl}/seal_mlp.bin`),
    ]);
    const meta = await metaRes.json();
    const bin = await binRes.arrayBuffer();
    return new SealMLP(meta, bin);
  }

  predictProba(feat235) {
    // 1) StandardScaler
    let cur = new Float32Array(feat235.length);
    for (let i = 0; i < feat235.length; i++) {
      cur[i] = (feat235[i] - this.mean[i]) / (this.scale[i] || 1.0);
    }

    // 2) Hidden ReLU layers + output logits
    for (let l = 0; l < this.layers.length; l++) {
      const { W, rows, cols, b } = this.layers[l];
      const next = new Float32Array(cols);
      for (let j = 0; j < cols; j++) next[j] = b[j];
      for (let i = 0; i < rows; i++) {
        const xi = cur[i];
        if (xi === 0) continue;
        const rowOff = i * cols;
        for (let j = 0; j < cols; j++) {
          next[j] += xi * W[rowOff + j];
        }
      }
      if (l < this.layers.length - 1) {
        for (let j = 0; j < cols; j++) {
          if (next[j] < 0) next[j] = 0;
        }
      }
      cur = next;
    }

    // 3) Softmax
    let maxLogit = -Infinity;
    for (let i = 0; i < cur.length; i++) {
      if (cur[i] > maxLogit) maxLogit = cur[i];
    }
    let sumExp = 0;
    const probs = new Float32Array(cur.length);
    for (let i = 0; i < cur.length; i++) {
      const e = Math.exp(cur[i] - maxLogit);
      probs[i] = e;
      sumExp += e;
    }
    let bestIdx = 0, bestProb = -1;
    for (let i = 0; i < probs.length; i++) {
      probs[i] /= sumExp;
      if (probs[i] > bestProb) {
        bestProb = probs[i];
        bestIdx = i;
      }
    }
    return { label: this.classes[bestIdx], confidence: bestProb, probs };
  }
}
