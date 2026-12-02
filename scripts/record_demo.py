"""Records the backup demo video (needs the server running: `make web`).

    .venv/bin/python scripts/record_demo.py      -> docs/demo_backup.mp4

Drives the real web app in headless Chrome with Playwright, adds on-screen captions, then converts to MP4.
"""
import json
import re
import shutil
import time
import subprocess
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
URL = "http://localhost:8000"
W, H = 1600, 1100
SCENARIO = {"location": "atlantic", "seed": 1, "minutes": 45, "battery": 70, "storm_min": 12, "family": "knn"}

CAPTION_JS = """(t) => {
  let c = document.getElementById('__cap');
  if (!c) { c = document.createElement('div'); c.id='__cap';
    c.style.cssText='position:fixed;left:50%;bottom:26px;transform:translateX(-50%);max-width:1180px;z-index:99;'+
      'background:rgba(2,8,16,.86);color:#e6f1ff;font:600 21px/1.45 -apple-system,system-ui,sans-serif;'+
      'padding:14px 22px;border-radius:14px;border-left:6px solid #3ee0cf;box-shadow:0 10px 40px rgba(0,0,0,.5);transition:opacity .3s';
    document.body.appendChild(c); }
  c.style.opacity = t ? 1 : 0; if (t) c.innerHTML = t; }"""


VOICE, RATE = "Samantha", 178
VIDEO_LAG_S = 0.7  # measured: Playwright's video starts ~0.7 s after the page is created
SAY_FIX = [  # make the narration pronounce things properly
    (r"<[^>]+>", ""), (r"\bAUV\b", "A U V"), (r"\bSNR\b", "S N R"), (r"\bNOAA\b", "Noah"),
    (r"\+(\d+) s\b", r"plus \1 seconds"), (r"(\d+) s\b", r"\1 seconds"), (r"(\d+) ?%", r"\1 percent"),
    (r"\bKNN\b", "K N N"), (r"\bSVM\b", "S V M"), (r"\bvs\b", "versus"), (r"→", ", then"), (r"≈|~", "about "), (r"\bms\b", "milliseconds"), (r"\be\.g\.", "for example"),
]


def speakable(html: str) -> str:
    t = html
    for a, b in SAY_FIX:
        t = re.sub(a, b, t)
    return re.sub(r"\s+", " ", t).strip()


def tts(text: str, path: Path) -> float:
    subprocess.run(["say", "-v", VOICE, "-r", str(RATE), "-o", str(path), text], check=True)
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


def api(path, body=None):
    req = urllib.request.Request(URL + path, data=json.dumps(body).encode() if body else None,
                                 headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=120).read())


def key_moments(d):
    ev = d["race"][0]
    onset = ev["t"]
    ts_alert = onset - ev["ts"] if ev["ts"] else None
    st_alert = onset - ev["static"] if ev["static"] else None
    return onset, ts_alert, st_alert, ev


def main():
    d = api("/api/scenario", SCENARIO)
    onset, ts_alert, st_alert, ev = key_moments(d)
    lost_t = next(t for t in range(onset, len(d["t"])) if d["action"][t] == "AUTONOMOUS_RETURN")
    relay_t = next(t for t in range(ts_alert, onset) if d["action"][t] == "DEPLOY_RELAY")
    low = api("/api/scenario", {**SCENARIO, "battery": 20})
    return_t = next(t for t in range(600, len(low["t"])) if low["action"][t] == "RETURN_TO_STATION")
    ev2 = d["race"][1] if len(d["race"]) > 1 else None
    print("moments", onset, ts_alert, st_alert)

    vid_dir = ROOT / ".video-tmp"
    shutil.rmtree(vid_dir, ignore_errors=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        ctx = browser.new_context(viewport={"width": W, "height": H}, record_video_dir=str(vid_dir),
                                  record_video_size={"width": W, "height": H})
        page = ctx.new_page()
        t0 = time.monotonic()  # video clock starts when the page is created
        wait = page.wait_for_timeout
        clips, state = [], {"speech_end": 0.0}
        audio_dir = vid_dir / "audio"
        audio_dir.mkdir(parents=True, exist_ok=True)

        def cap(text, say=None):
            """Show a caption and speak it. Never starts talking over the previous line."""
            path = audio_dir / f"c{len(clips):02d}.aiff"
            dur = tts(say or speakable(text), path)
            gap = state["speech_end"] - time.monotonic()
            if gap > 0:
                wait(int(gap * 1000))
            page.evaluate(CAPTION_JS, text)
            start = time.monotonic()
            clips.append((path, start - t0))
            state["speech_end"] = start + dur + 0.35

        def hold(ms):
            """Wait at least `ms`, and at least until the narration has finished."""
            wait(max(ms, int((state["speech_end"] - time.monotonic()) * 1000)))
        idx = lambda: int(page.evaluate("+document.getElementById('scrub').value"))  # noqa: E731
        playing = lambda: page.evaluate("document.getElementById('play').textContent!=='▶'")  # noqa: E731

        def scroll_to(sel, block="start"):
            page.evaluate(f"document.querySelector('{sel}').scrollIntoView({{behavior:'smooth',block:'{block}'}})")
            wait(1200)

        def play_until(t):
            if not playing():
                page.click("#play")
            while idx() < t and playing():
                wait(60)
            if playing():
                page.click("#play")

        def jump(t):
            page.evaluate(f"(()=>{{const s=document.getElementById('scrub'); s.value={t}; s.dispatchEvent(new Event('input'))}})()")
            wait(300)

        # ---------------------------------------------------------------- intro
        page.goto(URL)
        wait(1500)
        cap("<b>AUV Link Guardian</b> predicts when an underwater vehicle is about to lose contact with its "
            "control station, early enough to act on it.")
        hold(5000)
        cap("Underwater, the link is sound. Storms, passing ships, thermoclines, distance and a draining battery "
            "all weaken it. The model watches <b>how fast</b> the signal is getting worse, not just its value now.")
        hold(6000)

        # ---------------------------------------------------------------- mission 1
        scroll_to("#mission")
        cap("Mission control: choose a <b>real ocean</b> (NOAA World Ocean Atlas data), add a storm at minute 12, and launch.")
        page.click("button.loc:has-text('North Atlantic')")
        hold(2500)
        page.select_option("#speed", "60")
        page.click("#launch")
        page.wait_for_function("!document.getElementById('loading').classList.contains('on') && +document.getElementById('scrub').max>100")
        page.click("#play")  # launch auto-plays; pause to explain the screen
        cap("Centre: the ocean cross-section, showing station, vehicle, the real thermocline and sound pulses. "
            "Right: the model's verdict, recommended action, battery and live sensor readings.")
        hold(6500)
        play_until(12 * 60)
        cap("Minute 12: the storm starts. Wind noise rises and the signal-to-noise ratio (SNR) starts to slide.")
        hold(4500)
        play_until(relay_t + 3)
        static_now = d["static"]["pred"][relay_t + 3]
        names = ["STABLE", "DEGRADED", "HIGH LOSS RISK"]
        cap(f"The <b style='color:#ff5a5f'>time-sensitive model turns red</b>: loss expected, with a countdown, and it "
            f"recommends <b style='color:#5aa9ff'>DEPLOY RELAY</b> because battery is sufficient. "
            f"The static model, which only sees this instant, still says <b>{names[static_now]}</b>.")
        hold(8000)
        if st_alert:
            play_until(st_alert + 5)
            cap(f"The static model only reacts now, <b>{ev['ts'] - ev['static']} s later</b>.")
            hold(4500)
        play_until(lost_t + 3)
        cap("The link is lost. The station can no longer command the vehicle, so the action switches to "
            "<b style='color:#c77dff'>AUTONOMOUS RETURN</b>, the vehicle's onboard fallback.")
        hold(6500)
        scroll_to(".race", "center")
        msg = (f"The warning race: time-sensitive <b>{ev['ts']} s</b> before the loss vs static "
               f"<b>{ev['static'] if ev['static'] is not None else 'missed'}{' s' if ev['static'] is not None else ''}</b>.")
        if ev2 and ev2["ts"] and ev2["static"]:
            msg += f" Second loss: {ev2['ts']} s vs {ev2['static']} s."
        cap(msg)
        play_until(min(len(d["t"]) - 1, (ev2["t"] + 20) if ev2 else onset + 200))
        hold(6000)

        # ---------------------------------------------------------------- mission 2: low battery
        scroll_to("#mission")
        cap("Same ocean, same storm, but the vehicle starts with only <b>20 % battery</b>.")
        page.evaluate("(()=>{const b=document.getElementById('battery'); b.value=20; b.dispatchEvent(new Event('input'))})()")
        hold(2500)
        page.click("#launch")
        page.wait_for_function("!document.getElementById('loading').classList.contains('on') && +document.getElementById('scrub').max>100")
        if playing():
            page.click("#play")
        jump(return_t + 5)
        cap(f"At minute {return_t // 60} the battery left is no longer enough to get home safely, so the decision layer says "
            "<b style='color:#ff5a5f'>RETURN TO STATION</b> instead of a relay. Battery is always checked first.")
        hold(7500)

        # ---------------------------------------------------------------- how it works
        scroll_to("#how")
        cap("How it works: real ocean data → <b>Spark</b> simulates 8,000 missions (28.8 million rows) → "
            "Spark builds features and labels → time-sensitive models → return-or-relay decision.")
        hold(7500)
        scroll_to("#explain", "center")
        cap("The key idea: both links read 15 dB now. A static model sees one point and treats them the same. "
            "Ours also sees the <b>trend</b>, so only the falling link is flagged.")
        hold(7500)
        page.evaluate("window.scrollBy({top:420,behavior:'smooth'})")
        wait(1200)
        cap("Time-sensitive SVM: kernel = α·(current state) + (1−α)·(trend). Time-sensitive KNN: neighbours "
            "matched on both state and trend. The physics come from published ocean-acoustics equations.",
            say="The time-sensitive S V M uses a kernel that mixes alpha times the current state with one minus alpha "
                "times the trend. The time-sensitive K N N matches neighbours on both state and trend. The physics come "
                "from published ocean-acoustics equations.")
        hold(8000)

        # ---------------------------------------------------------------- results
        scroll_to("#results")
        cap("Results on <b>600 unseen test missions</b>. Every model has the <b>same false-alarm budget</b>, "
            "so earlier warnings can't come from simply alerting more.")
        hold(7000)
        scroll_to("#bycause", "center")
        cap("Time-sensitive vs static: KNN <b>+15 s</b>, SVM <b>+31 s</b> extra warning, both statistically significant. "
            "Biggest gains are for approaching ships and building storms. Random deep fades stay hard for every model.")
        hold(8500)
        cap("<b>AUV Link Guardian</b>: real ocean data, Spark at scale, time-sensitive SVM and KNN, and a clear "
            "return-or-relay decision, about 13 ms per prediction.")
        hold(5000)

        hold(1500)
        video = page.video.path()
        ctx.close()
        browser.close()

    out = ROOT / "docs" / "demo_backup.mp4"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", video]
    for path, _ in clips:
        cmd += ["-i", str(path)]
    delays = ";".join(f"[{i + 1}:a]adelay={max(0, int((off - VIDEO_LAG_S) * 1000))}:all=1[a{i}]" for i, (_, off) in enumerate(clips))
    mix = "".join(f"[a{i}]" for i in range(len(clips))) + f"amix=inputs={len(clips)}:normalize=0,volume=1.1,alimiter=limit=0.89[aout]"
    cmd += ["-filter_complex", f"{delays};{mix}", "-map", "0:v", "-map", "[aout]",
            "-c:v", "libx264", "-preset", "medium", "-crf", "24", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", str(out)]
    subprocess.run(cmd, check=True)
    shutil.rmtree(vid_dir, ignore_errors=True)
    print("saved", out, f"{out.stat().st_size/1e6:.1f} MB")


if __name__ == "__main__":
    main()
