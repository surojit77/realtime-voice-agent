// Gapless playback of streamed PCM chunks with instant flush (barge-in).
class PlaybackProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    this.queue = []; // [{turn, data: Float32Array, off}]
    this.playing = false;
    this.turn = null;
    this.paused = false; // barge-in stage 1: hold the queue, output silence
    this.port.onmessage = (e) => {
      const m = e.data;
      if (m.type === "push") this.queue.push({ turn: m.turn, data: m.samples, off: 0 });
      else if (m.type === "flush") {
        const had = this.queue.length > 0 || this.playing;
        this.queue = [];
        this.playing = false;
        this.paused = false;
        this.port.postMessage({ type: "flushed", had, frame: currentFrame });
      } else if (m.type === "pause") {
        this.paused = true;
        this.port.postMessage({ type: "paused", frame: currentFrame });
      } else if (m.type === "resume") {
        this.paused = false;
      }
    };
  }

  process(_inputs, outputs) {
    const out = outputs[0][0];
    if (this.paused) {
      out.fill(0);
      return true;
    }
    let i = 0;
    while (i < out.length && this.queue.length) {
      const q = this.queue[0];
      if (!this.playing || q.turn !== this.turn) {
        this.playing = true;
        this.turn = q.turn;
        this.port.postMessage({ type: "started", turn: q.turn, frame: currentFrame + i });
      }
      const n = Math.min(out.length - i, q.data.length - q.off);
      out.set(q.data.subarray(q.off, q.off + n), i);
      q.off += n;
      i += n;
      if (q.off >= q.data.length) this.queue.shift();
    }
    if (i < out.length) {
      out.fill(0, i);
      if (this.playing && !this.queue.length) {
        this.playing = false;
        this.port.postMessage({ type: "drained", turn: this.turn });
      }
    }
    return true;
  }
}
registerProcessor("playback-processor", PlaybackProcessor);
