// Mic capture: resample the AudioContext rate (usually 48 kHz) to 16 kHz mono
// int16 and post 512-sample (32 ms) frames to the main thread.
class CaptureProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    this.ratio = sampleRate / 16000;
    this.buf = new Float32Array(0);
    this.pos = 0;
    this.out = new Int16Array(512);
    this.n = 0;
  }

  process(inputs) {
    const ch = inputs[0] && inputs[0][0];
    if (!ch) return true;
    // light 3-tap low-pass before decimation (reduces aliasing for 48k -> 16k)
    const merged = new Float32Array(this.buf.length + ch.length);
    merged.set(this.buf);
    merged.set(ch, this.buf.length);
    let pos = this.pos;
    while (pos + 2 < merged.length) {
      const i = Math.floor(pos);
      const f = pos - i;
      const a = (merged[i] + merged[i + 1] * 2 + merged[i + 2]) / 4;
      const b = (merged[i + 1] + merged[i + 2] * 2 + (merged[i + 3] ?? merged[i + 2])) / 4;
      const s = Math.max(-1, Math.min(1, a + (b - a) * f));
      this.out[this.n++] = s < 0 ? s * 0x8000 : s * 0x7fff;
      if (this.n === 512) {
        this.port.postMessage(this.out.buffer, [this.out.buffer]);
        this.out = new Int16Array(512);
        this.n = 0;
      }
      pos += this.ratio;
    }
    const keep = Math.floor(pos);
    this.buf = merged.slice(keep);
    this.pos = pos - keep;
    return true;
  }
}
registerProcessor("capture-processor", CaptureProcessor);
