# Demo video script (about 4 minutes)

**Before recording:** wear headphones. Restart the server and wait 1 minute so the Groq free quota is full. Close other tabs. Have two or three objects within reach: a book with a clear title, a coloured cup or bottle, and a phone. Use a screen recorder with system audio, so the agent's voice is captured: on macOS, press Cmd + Shift + 5 and choose "Record Entire Screen". Pause 3 to 4 seconds between questions; the free tier allows about 2 to 3 questions a minute.

| Time | Show | Say or do |
| --- | --- | --- |
| 0:00 to 0:20 | Terminal + browser | "This is a real-time multimodal voice agent: it streams my webcam and microphone and answers out loud." Show `python -m uvicorn app.main:app --port 8000` running and the providers line (`deepgram`, `qwen/qwen3.8-27b`, `cartesia`). |
| 0:20 to 0:40 | Browser | Click **Start conversation**. Point at the latency panel and the camera rate badge ("camera → 1 fps"). |
| 0:40 to 1:10 | Hold up the book | Ask: "What is the title of this book?" Wait for the answer. Point at the TTFAB number and the stage table. |
| 1:10 to 1:40 | Swap objects while asking | Show the cup, then while saying "...and now what am I holding?" switch to the phone. The answer should name the phone (newest view). |
| 1:40 to 2:00 | Memory | Ask: "What was the first thing I showed you?" (tests conversation memory). |
| 2:00 to 2:30 | Barge-in | Ask: "Describe everything you can see in detail." After 2 seconds say "Stop." Point at **Barge-in stop** (about 60 to 75 ms) and the cut-off answer. |
| 2:30 to 3:00 | Vision stats line | Point at frames received vs keyframes and images sent vs naive: "Most frames are skipped; each question sends one tiled image." |
| 3:00 to 3:40 | Terminal | Show `bench/results/.../summary_main.md` or the README results table: TTFAB median, 100% accuracy, barge-in 66 ms. Say honestly: "Median TTFAB is about 1 second from India on free tiers; the services take 984 of 986 ms, and the pipeline adds about 2 ms." |
| 3:40 to 3:50 | Transport menu | Optional: stop, switch Transport to WebRTC, start again and ask one question. "The same agent also runs over WebRTC." |
| 3:50 to 4:00 | README | "Setup is one script, Docker is included, and the benchmark and VAD evaluation reproduce every number." |

**If a rate-limit notice plays:** keep recording; it shows the graceful handling. Wait the seconds it says and continue.
