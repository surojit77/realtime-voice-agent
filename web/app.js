// Browser client. Two transports with the same server-side Session:
//   WebSocket: mic as 32 ms PCM frames + JPEG frames + JSON on one socket; reply audio as PCM
//              chunks played by an AudioWorklet. Latency is measured on this clock.
//   WebRTC:    mic and agent voice as real audio tracks (Opus, jitter buffer, echo cancellation);
//              JPEG frames + JSON on a data channel. Latency shown is the server's measurement.
(() => {
  const $ = (id) => document.getElementById(id);
  const AUDIO_IN = 1, VIDEO_IN = 2, AUDIO_OUT = 0x10;

  let mode = "ws";
  let ws = null, pc = null, dc = null;
  let stream = null, capCtx = null, playCtx = null, capNode = null, playNode = null, levelCtx = null;
  let videoTimer = null, pingTimer = null, levelTimer = null;
  let seq = 0, vseq = 0;
  const sendT = new Map(); // WebSocket mode: audio frame seq -> performance.now() when sent
  const turns = {};
  const interrupted = new Set();
  const ttfabs = [];
  const metrics = [];
  let videoCfg = { fps: 1, max_side: 640, enabled: true };
  let pendingInterrupt = null;
  let pendingPause = null;
  let lastPauseAt = 0;

  const canvas = document.createElement("canvas");
  const ctx2d = canvas.getContext("2d");

  // ------------------------------------------------------------------ UI helpers
  function setState(s) {
    $("state").textContent = s.replace("_", " ");
    $("state").className = "pill " + s;
    document.body.className = s;
  }
  const cls = (ms, good, ok) => (ms <= good ? "good" : ms <= ok ? "meh" : "slow");
  function showMs(el, ms, good = 500, ok = 800) {
    el.textContent = `${Math.round(ms)} ms`;
    el.className = "big " + cls(ms, good, ok);
  }
  function pctl(arr, p) {
    const a = [...arr].sort((x, y) => x - y);
    return a[Math.min(a.length - 1, Math.floor((p / 100) * a.length))];
  }
  function addMsg(role, text, meta = "") {
    const empty = $("log").querySelector(".empty");
    if (empty) empty.remove();
    const div = document.createElement("div");
    div.className = "msg " + role;
    div.innerHTML = '<span class="t"></span><span class="meta"></span>';
    div.querySelector(".t").textContent = text;
    div.querySelector(".meta").textContent = meta;
    $("log").appendChild(div);
    $("log").scrollTop = $("log").scrollHeight;
    return div;
  }
  function recordTtfab(ms) {
    ttfabs.push(ms);
    showMs($("ttfab"), ms);
    $("ttfab-p").textContent = `${Math.round(pctl(ttfabs, 50))} / ${Math.round(pctl(ttfabs, 95))} ms`;
    drawSpark();
  }
  function drawSpark() {
    const svg = $("spark"), W = 320, H = 64, pad = 6;
    const vals = ttfabs.slice(-30);
    const max = Math.max(1500, ...vals);
    const y = (v) => H - pad - (v / max) * (H - 2 * pad);
    const bw = (W - 2 * pad) / Math.max(vals.length, 10);
    let html = `<line x1="0" x2="${W}" y1="${y(500)}" y2="${y(500)}" stroke="#98a1b0" stroke-dasharray="4 4" stroke-width="1"/>`;
    vals.forEach((v, i) => {
      const color = v <= 500 ? "#36c27c" : v <= 800 ? "#f0b341" : "#ef5b5b";
      html += `<rect x="${pad + i * bw + 1}" y="${y(v)}" width="${Math.max(2, bw - 2)}" height="${H - pad - y(v)}" rx="2" fill="${color}"><title>${Math.round(v)} ms</title></rect>`;
    });
    svg.innerHTML = html;
    $("spark-caption").textContent = `Last ${vals.length} turns; dashed line = 500 ms target.`;
  }

  // ------------------------------------------------------------------ sending
  function send(obj) {
    const text = JSON.stringify(obj);
    if (ws && ws.readyState === 1) ws.send(text);
    else if (dc && dc.readyState === "open") dc.send(text);
  }
  function sendBinary(bytes) {
    if (ws && ws.readyState === 1) ws.send(bytes);
    else if (dc && dc.readyState === "open" && dc.bufferedAmount < 1e6) dc.send(bytes);
  }
  function sendAudio(buf) {
    if (!ws || ws.readyState !== 1) return;
    seq += 1;
    const msg = new Uint8Array(5 + buf.byteLength);
    const dv = new DataView(msg.buffer);
    dv.setUint8(0, AUDIO_IN);
    dv.setUint32(1, seq, true);
    msg.set(new Uint8Array(buf), 5);
    sendT.set(seq, performance.now());
    if (sendT.size > 4000) sendT.delete(seq - 4000);
    ws.send(msg);
  }
  function scheduleVideo() {
    clearTimeout(videoTimer);
    const fps = Math.max(0.5, videoCfg.fps || 1);
    videoTimer = setTimeout(async () => {
      if ($("vision").checked && videoCfg.enabled !== false) await sendFrame();
      scheduleVideo();
    }, 1000 / fps);
    $("fps").textContent = `camera → ${fps} fps`;
  }
  async function sendFrame() {
    const v = $("video");
    if (!v.videoWidth) return;
    const scale = Math.min(1, (videoCfg.max_side || 640) / Math.max(v.videoWidth, v.videoHeight));
    canvas.width = Math.round(v.videoWidth * scale);
    canvas.height = Math.round(v.videoHeight * scale);
    ctx2d.drawImage(v, 0, 0, canvas.width, canvas.height);
    const blob = await new Promise((r) => canvas.toBlob(r, "image/jpeg", 0.7));
    const jpeg = new Uint8Array(await blob.arrayBuffer());
    const msg = new Uint8Array(5 + jpeg.length);
    new DataView(msg.buffer).setUint8(0, VIDEO_IN);
    new DataView(msg.buffer).setUint32(1, ++vseq, true);
    msg.set(jpeg, 5);
    sendBinary(msg);
  }

  // ------------------------------------------------------------------ start / stop
  async function start() {
    mode = $("transport").value;
    $("start").disabled = true;
    $("transport").disabled = true;
    stream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 },
      video: { width: { ideal: 640 }, height: { ideal: 480 }, frameRate: { ideal: 15 } },
    });
    $("video").srcObject = stream;
    startLevelMeter();
    $("ttfab-label").textContent = mode === "ws" ? "Time to first audio (last)" : "Time to first audio (server, last)";
    $("barge-label").textContent = mode === "ws" ? "Barge-in: voice stopped" : "Barge-in: voice stopped (server)";
    if (mode === "ws") await startWs();
    else await startRtc();
    pingTimer = setInterval(() => send({ type: "ping", t: performance.now() }), 2000);
    $("stop").disabled = false;
    $("reset").disabled = false;
    $("export").disabled = false;
  }

  function startLevelMeter() {
    levelCtx = new AudioContext();
    const an = levelCtx.createAnalyser();
    an.fftSize = 512;
    levelCtx.createMediaStreamSource(stream).connect(an);
    const data = new Float32Array(an.fftSize);
    levelTimer = setInterval(() => {
      an.getFloatTimeDomainData(data);
      let s = 0;
      for (const v of data) s += v * v;
      const db = 20 * Math.log10(Math.sqrt(s / data.length) + 1e-9);
      $("level").style.width = `${Math.max(0, Math.min(100, (db + 60) * 2))}%`;
    }, 60);
  }

  async function startWs() {
    playCtx = new AudioContext({ sampleRate: 24000, latencyHint: "interactive" });
    await playCtx.audioWorklet.addModule("/static/playback-worklet.js");
    playNode = new AudioWorkletNode(playCtx, "playback-processor", { outputChannelCount: [1] });
    playNode.connect(playCtx.destination);
    playNode.port.onmessage = onPlayback;
    capCtx = new AudioContext({ latencyHint: "interactive" });
    await capCtx.audioWorklet.addModule("/static/capture-worklet.js");
    capNode = new AudioWorkletNode(capCtx, "capture-processor");
    capCtx.createMediaStreamSource(stream).connect(capNode);
    const proto = location.protocol === "https:" ? "wss" : "ws";
    ws = new WebSocket(`${proto}://${location.host}/ws`);
    ws.binaryType = "arraybuffer";
    ws.onmessage = (ev) => handle(ev.data);
    ws.onclose = () => setState("offline");
    await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
    capNode.port.onmessage = (e) => sendAudio(e.data);
    scheduleVideo();
  }

  async function startRtc() {
    pc = new RTCPeerConnection();
    pc.addTrack(stream.getAudioTracks()[0], stream);
    dc = pc.createDataChannel("ctl", { ordered: true });
    dc.binaryType = "arraybuffer";
    dc.onmessage = (ev) => handle(ev.data);
    dc.onopen = () => scheduleVideo();
    pc.ontrack = (e) => {
      const el = $("rtc-audio");
      el.srcObject = e.streams[0] || new MediaStream([e.track]);
      el.play().catch(() => {});
    };
    pc.onconnectionstatechange = () => {
      if (["failed", "closed", "disconnected"].includes(pc.connectionState)) setState("offline");
    };
    await pc.setLocalDescription(await pc.createOffer());
    await new Promise((res) => {
      if (pc.iceGatheringState === "complete") return res();
      pc.onicegatheringstatechange = () => pc.iceGatheringState === "complete" && res();
      setTimeout(res, 2000);
    });
    const r = await fetch("/rtc/offer", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sdp: pc.localDescription.sdp, type: pc.localDescription.type }),
    });
    if (!r.ok) throw new Error((await r.json()).error || `WebRTC signalling failed (${r.status})`);
    await pc.setRemoteDescription(await r.json());
  }

  function stop() {
    clearTimeout(videoTimer);
    clearInterval(pingTimer);
    clearInterval(levelTimer);
    ws && ws.close();
    pc && pc.close();
    ws = pc = dc = null;
    stream && stream.getTracks().forEach((t) => t.stop());
    for (const c of [capCtx, playCtx, levelCtx]) c && c.close();
    capCtx = playCtx = levelCtx = null;
    $("start").disabled = false;
    $("transport").disabled = false;
    $("stop").disabled = true;
    $("fps").textContent = "camera off";
    $("level").style.width = "0";
    setState("offline");
  }

  // ------------------------------------------------------------------ receiving
  function onPlayback(e) {
    const m = e.data, now = performance.now();
    if (m.type === "started") {
      const t = turns[m.turn];
      if (t && t.eosSeq != null && sendT.has(t.eosSeq) && !t.playMs) {
        const outLat = ((playCtx.outputLatency || 0) + (playCtx.baseLatency || 0)) * 1000;
        t.playMs = now + outLat - sendT.get(t.eosSeq);
        recordTtfab(t.playMs);
        if (t.el) setMeta(t);
      }
    } else if (m.type === "paused" && pendingPause) {
      const p = pendingPause;
      pendingPause = null;
      if (sendT.has(p.onset_seq)) showMs($("barge"), now - sendT.get(p.onset_seq), 150, 250);
    } else if (m.type === "flushed" && pendingInterrupt) {
      const p = pendingInterrupt;
      pendingInterrupt = null;
      if (sendT.has(p.onset_seq) && !p.afterPause) showMs($("barge"), now - sendT.get(p.onset_seq), 150, 250);
    } else if (m.type === "drained") {
      send({ type: "playback", event: "drained", turn: m.turn });
    }
  }

  function setMeta(t) {
    if (!t.el) return;
    const parts = [];
    if (t.playMs) parts.push(`TTFAB ${Math.round(t.playMs)} ms`);
    else if (t.serverMs) parts.push(`TTFAB ${Math.round(t.serverMs)} ms (server)`);
    if (t.llm) parts.push(`model: ${t.llm}`);
    t.el.querySelector(".meta").textContent = parts.join(" · ");
  }

  function handle(data) {
    const now = performance.now();
    if (data instanceof ArrayBuffer) {
      const dv = new DataView(data);
      if (dv.getUint8(0) !== AUDIO_OUT || !playNode) return;
      const turn = dv.getUint32(1, true);
      if (interrupted.has(turn)) return;
      const pcm = new Int16Array(data.slice(9)); // 9-byte header: copy to realign
      const f = new Float32Array(pcm.length);
      for (let i = 0; i < pcm.length; i++) f[i] = pcm[i] / 32768;
      const t = (turns[turn] ||= {});
      if (!t.firstAudio) t.firstAudio = now;
      playNode.port.postMessage({ type: "push", turn, samples: f }, [f.buffer]);
      return;
    }
    const m = JSON.parse(data);
    switch (m.type) {
      case "ready": {
        const c = m.config;
        $("providers").textContent = `${m.transport} · ASR ${c.asr} (${c.turn_detection}) · LLM ${c.llm} · TTS ${c.tts}`;
        setState("listening");
        break;
      }
      case "state": setState(m.state); break;
      case "transcript": $("live").textContent = m.text ? `“${m.text}”` : ""; break;
      case "turn_start": {
        const t = (turns[m.turn] ||= {});
        t.eosSeq = m.eos_seq;
        t.userEl = addMsg("user", m.user_text);
        $("live").textContent = "";
        break;
      }
      case "turn_cancel": {
        const t = turns[m.turn];
        if (t && t.userEl) t.userEl.remove();
        break;
      }
      case "agent_text": {
        const t = (turns[m.turn] ||= {});
        if (!t.el) { t.el = addMsg("agent", ""); t.text = ""; }
        t.text += m.text;
        t.el.querySelector(".t").textContent = t.text;
        break;
      }
      case "turn_end": {
        const t = turns[m.turn];
        if (t && t.el && m.interrupted) {
          t.el.classList.add("interrupted");
          t.el.querySelector(".t").textContent = (m.text || "") + " …";
        }
        setState("listening");
        break;
      }
      case "pause": // barge-in stage 1: probably speech, stop the voice now
        lastPauseAt = now;
        if (playNode) {
          pendingPause = m;
          playNode.port.postMessage({ type: "pause" });
        }
        break;
      case "resume": // not speech after all: carry on where it paused
        if (playNode) playNode.port.postMessage({ type: "resume" });
        break;
      case "interrupt": // stage 2: confirmed, drop the rest of the reply
        if (m.turn != null) interrupted.add(m.turn);
        if (playNode) {
          pendingInterrupt = { ...m, afterPause: now - lastPauseAt < 1000 };
          playNode.port.postMessage({ type: "flush" });
        }
        break;
      case "metrics": {
        metrics.push(m);
        renderStages(m);
        const t = (turns[m.turn] ||= {});
        t.llm = m.llm;
        if (mode === "rtc" && m.ttfab_server_ms != null && !m.interrupted) {
          t.serverMs = m.ttfab_server_ms;
          recordTtfab(m.ttfab_server_ms);
        }
        if (mode === "rtc" && m.barge_in) {
          const b = m.barge_in;
          showMs($("barge"), b.onset_to_pause_ms != null ? b.onset_to_pause_ms
            : (b.onset_to_detect_ms || 0) + (b.detect_to_cancel_ms || 0), 150, 250);
        }
        setMeta(t);
        break;
      }
      case "video_config": videoCfg = m; scheduleVideo(); break;
      case "capture_now": // the user just paused: send the current view immediately
        if ($("vision").checked && videoCfg.enabled !== false) sendFrame();
        break;
      case "vision_stats":
        $("vstats").textContent =
          `Vision: ${m.frames_in} frames in, ${m.keyframes} keyframes (${Math.round(m.compute_saving * 100)}% skipped), ` +
          `${m.images_sent} images sent vs ${m.naive_images} naive (${Math.round(m.image_saving * 100)}% fewer), ` +
          `retention ${Math.round(m.retention * 100)}%.`;
        break;
      case "pong": $("rtt").textContent = `${Math.round(now - m.t)} ms`; break;
      case "error": addMsg("error", m.message); setState("listening"); break;
    }
  }

  function renderStages(m) {
    const rows = [
      ["Transcript final", m.asr_final_ms],
      ["End of turn confirmed", m.eou_commit_ms],
      ["Response started", m.run_start_ms],
      ["Frame selection (duration)", m.vision_select_ms],
      [`Model first token (duration${m.llm ? ", " + m.llm : ""})`, m.llm_ttft_ms],
      ["First phrase ready", m.first_phrase_ms],
      ["Voice first byte (duration)", m.tts_ttfb_ms],
      ["First audio sent (server TTFAB)", m.ttfab_server_ms],
    ];
    if (m.barge_in) {
      const b = m.barge_in;
      if (b.onset_to_pause_ms != null) rows.push(["Barge-in: speech → voice paused (server)", b.onset_to_pause_ms]);
      rows.push(["Barge-in: speech → confirmed", b.onset_to_detect_ms]);
      rows.push(["Barge-in: confirmed → generation cancelled", b.detect_to_cancel_ms]);
    }
    const body = rows
      .filter(([, v]) => v != null)
      .map(([k, v]) => `<tr><td>${k}</td><td>${Math.round(v)} ms</td></tr>`)
      .join("");
    $("stages").querySelector("tbody").innerHTML =
      body + `<tr><td>Images sent</td><td>${m.images ?? 0}</td></tr>`;
  }

  function exportMetrics() {
    const blob = new Blob([JSON.stringify({ exported: new Date().toISOString(), transport: mode, ttfab_client_ms: ttfabs, turns: metrics }, null, 2)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `session-metrics-${Date.now()}.json`;
    a.click();
  }

  window.__agentDebug = { pc: () => pc, metrics: () => metrics };
  $("start").onclick = () => start().catch((e) => { alert(e.message); stop(); });
  $("stop").onclick = stop;
  $("reset").onclick = () => { send({ type: "reset" }); $("log").innerHTML = ""; };
  $("vision").onchange = (e) => send({ type: "config", vision_enabled: e.target.checked });
  $("export").onclick = exportMetrics;
})();
