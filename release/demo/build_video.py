# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow", "httpx", "matplotlib"]
# ///
"""Build the narrated demo video: title slides, a data-efficiency chart and the recorded terminal demo (demo.cast),
narrated with the ElevenLabs voice in .env (ELEVENLAB_API_KEY, ELEVENLAB_VOICE_ID). Needs agg and ffmpeg.

  uv run release/demo/build_video.py                          # live segment from live_raw.cast
  uv run release/demo/build_video.py --live other.cast        # a different live recording (see record_live.sh)

Writes release/demo/demo_video.mp4. Narration is cached in build/ by its text, so a rebuild only calls ElevenLabs for
changed lines.
"""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import httpx
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
W, H, FPS = 1920, 1080, 30
BG, FG, ACCENT, DIM = (18, 20, 26), (235, 236, 240), (110, 200, 140), (150, 155, 170)
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"

SLIDES = {
    "intro": ("Scoring student essays like trained graders",
              ["Qwen3-1.7B, fine-tuned with QLoRA on Claude-written assessments",
               "Input: a US grade 6-12 student essay",
               "Output: a short assessment, then  Score: N  (1-6)",
               "Pass: N equals the trained grader's score, exactly",
               "Who pays: test vendors and ed tech, at volume, privately (FERPA), cheaply"]),
    "ceiling": ("The prompt ceiling",
                ["5 frontier models, 3 families, 4 prompting strategies, the same 30 essays",
                 "",
                 "Best prompt (calibration facts):  Opus 5.5  57%   GPT-6 Sol  57%",
                 "Other models, best of their prompts:  Sonnet 40%  Gemini Flash 43%  Terra 37%",
                 "Opus, best prompt, all 180 balanced essays:  49%",
                 "",
                 "Failure that survives every prompt: scores collapse toward the middle"]),
    "method": ("How the training data was made",
               ["Teacher: Claude Sonnet 5.5 with the calibration prompt",
                "Filter pass: keep an assessment only if its score matches the grader's",
                "Answer-key pass: for misses, the teacher explains the grader's score",
                "",
                "Control, bare scores only (1,500)          28%   never said 1, 5 or 6",
                "v1  teacher assessments (1,488)            39%",
                "v2  rebalanced toward 5s and 6s (2,943)    51%   top scores fixed",
                "v3  varied rewrites for 5s and 6s (3,841)  51%   real mix 47% -> 51%"]),
    "live": ("Live: an essay neither model has seen",
             ["From the held-out real-mix set, never used in training",
              "Pasted in the way a grader's essay would be:",
              "",
              "  python demo.py --paste",
              "",
              "Same prompt and greedy decoding as the eval harness",
              "Base Qwen3-1.7B first, then the tuned model"]),
    "results": ("Results: exact match with the grader",
                ["                          Balanced (180)    Real mix (300)",
                 "Base Qwen3-1.7B                21%               30%",
                 "Tuned 1.7B (published v3)      51%               51%",
                 "Same recipe, second seed       47%               47%",
                 "Claude Opus 5.5, best prompt   49%               64%",
                 "",
                 "Tuned within one point: 91% balanced, 97% real mix",
                 "Recipe's range across seeds: 47-51% exact"]),
    "attempts": ("Seven tries to beat v3 on real essays",
                 ["                                       Real-mix exact",
                  "Published v3 (two seeds)                  47-51%",
                  "Contrastive rewrites for scores 2-4          48%   tie",
                  "1.8x the essays (5,322)                      52%   tie",
                  "Closer to the real score mix                 47%",
                  "Fixed four-sentence structure             36-44%",
                  "Qwen3-4B student, same data                  41%",
                  "Opus as the teacher                          39%",
                  "DPO on top of v3                             31%"]),
    "verify": ("Reproduce it",
               ["Model: huggingface.co/lucycccc/qwen3-1.7b-essay-scorer   commit a51fca5e",
                "",
                "  python eval.py --model lucycccc/qwen3-1.7b-essay-scorer \\",
                "      --revision a51fca5e --eval-set data/essays/eval_strat.jsonl",
                "",
                "Per-essay predictions and LLM-judge transcripts: results/eval/",
                "Live base-vs-tuned on any essay:  python demo.py --paste"]),
}

# Data-efficiency curve (nested subsets of v3's training order; docs/results.md).
CURVE_N = [375, 750, 1500, 2943, 5322]
CURVE = {"Spec adherence: exact": {"Balanced (180)": [37.2, 45.0, 42.8, 50.6, 43.9],
                                   "Real mix (300)": [38.0, 39.3, 42.0, 51.3, 52.3]},
         "Robustness: within one point": {"Balanced (180)": [76, 88, 86, 91, 95],
                                          "Real mix (300)": [84, 89, 89, 97, 98]}}
SERIES = {"Balanced (180)": "#3987e5", "Real mix (300)": "#d95926"}  # validated on the dark background

# Narration. Terminal and live clips carry the second at which they start in their recording (demo.cast, and
# the live recording as retimed by retime_live).
NARRATION = [
    ("slide", "intro", "This project fine-tunes a one point seven billion parameter model to score student essays the "
     "way trained human graders do. The model writes a short assessment and a score from one to six, and it passes "
     "only when that score matches the grader's exactly."),
    ("slide", "ceiling", "First, the prompt ceiling. Five frontier models from three families, four prompting "
     "strategies, the same thirty essays. The best prompt reached fifty-seven percent. The failure that survives every "
     "prompt is that scores collapse toward the middle. Frontier models grade like a critical adult, not like a "
     "teacher grading teenagers."),
    ("slide", "method", "The training data comes from a teacher that can't do the task itself. Claude Sonnet scores "
     "each essay, and code keeps its assessment only when the score matches the grader's. For the essays it misses, "
     "the teacher is given the grader's score and explains it. A control trained on bare scores never used a one, "
     "five or six. Version one scored top essays a point low, so version two rebalanced toward fives and sixes, "
     "lifting exact match from thirty-nine to fifty-one percent."),
    ("term", 0.8, "Here are the base model and my tuned model on one essay per score. The graders gave this first "
     "one a one. The base model says three. The tuned model says two, one point off."),
    ("term", 14.2, "A true two. The base model says three; the tuned model gets it exactly."),
    ("term", 24.5, "A true three. The base model says two; the tuned model is exact again."),
    ("term", 34.6, "A true four. Both models get this one."),
    ("term", 44.8, "A true five. Both are exact this time."),
    ("term", 55.0, "And a true six. Neither gets it: the tuned model says five, the base model four. Sixes are the "
     "weakest spot."),
    ("term", 64.8, "In the summary, the tuned model is exact on four of six, the base model on two. Next, an essay "
     "from the real-mix set that the graders scored a one. The base model calls it a four. The tuned model says two: "
     "still a point high, but much closer."),
    ("slide", "live", "Next, a live run on an essay neither model has seen, pasted in the way a grader's essay would "
     "be."),
    ("live", 0.5, "This essay comes from the held-out set, never used in training. It argues for becoming a Seagoing "
     "Cowboy, in about three hundred forty words."),
    ("live", 9.3, "The base model gives it a five and calls it well structured and engaging: generic praise that "
     "could describe almost any essay."),
    ("live", 16.8, "The tuned model gives it a three, which is exactly the trained grader's score. It names the "
     "details the essay actually uses, then says what holds it back: about three hundred fifty words, thin "
     "development, and a dangers paragraph that is only an aside. That is grader calibration."),
    ("slide", "results", "Across the full eval sets, the tuned model goes from twenty-one to fifty-one percent exact on "
     "the balanced set, tying Claude Opus with its best prompt, and from thirty to fifty-one percent on the real score "
     "mix, where Opus still leads at sixty-four. Retraining with another seed gives forty-seven, so the recipe's "
     "honest range is forty-seven to fifty-one."),
    ("slide", "curve", "The data-efficiency curve. At seven hundred fifty essays the student already uses the whole "
     "scale, but on real essays it is below what essay length alone predicts. Only at about three thousand essays "
     "does it clear that, with ninety-seven percent within one point. Nearly doubling the data added one point. So "
     "the minimum viable dataset is about three thousand essays."),
    ("slide", "attempts", "After that, I tried seven ways to close the gap on real essays, from preference tuning "
     "to a four billion parameter student to Opus as the teacher. None beat version three. The surprise: Opus was the "
     "more accurate grader but the worse teacher, because its wording separates neighboring scores less sharply."),
    ("slide", "verify", "Everything is reproducible. The model is public on Hugging Face, pinned to a commit, and one "
     "eval command regenerates the results, with every prediction and the judge's reasoning."),
]


def env(name):
    for line in (ROOT / ".env").read_text().splitlines():
        if line.startswith(name + "="):
            return line.split("=", 1)[1].strip().strip("'\"")
    sys.exit(f"{name} missing from .env")


def tts(text, path):
    if path.exists():
        return
    r = httpx.post(f"https://api.elevenlabs.io/v1/text-to-speech/{env('ELEVENLAB_VOICE_ID')}",
                   headers={"xi-api-key": env("ELEVENLAB_API_KEY")}, timeout=120,
                   json={"text": text, "model_id": "eleven_multilingual_v2"})
    r.raise_for_status()
    path.write_bytes(r.content)


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return float(json.loads(out)["format"]["duration"])


def curve_slide(path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager

    for f in (FONT, BOLD):
        font_manager.fontManager.addfont(f)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 22, "text.color": "#ebecf0",
                         "axes.labelcolor": "#969bab", "xtick.color": "#969bab", "ytick.color": "#969bab"})
    hex_bg = "#%02x%02x%02x" % BG
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=100, facecolor=hex_bg)
    fig.text(140 / W, 1 - 190 / H, "Data efficiency: minimum viable dataset", fontsize=46, fontweight="bold")
    fig.patches.append(plt.Rectangle((140 / W, 1 - 256 / H), 200 / W, 6 / H, color="#%02x%02x%02x" % ACCENT,
                                     transform=fig.transFigure))
    for k, (name, series) in enumerate(CURVE.items()):
        ax = fig.add_axes([(140 + k * 870) / W, 150 / H, 740 / W, 560 / H], facecolor=hex_bg)
        for label, ys in series.items():
            ax.plot(CURVE_N, ys, color=SERIES[label], lw=3, marker="o", ms=10, mec=hex_bg, mew=2, label=label)
            above = label.startswith("Real")
            ax.annotate(f"{ys[3]:.0f}%", (CURVE_N[3], ys[3]), textcoords="offset points",
                        xytext=(-14, 12) if above else (14, -34), ha="right" if above else "left", fontsize=22,
                        color="#ebecf0")
        if k == 0:
            ax.axhline(47, color="#969bab", lw=1.5, ls="--")
            ax.text(CURVE_N[0], 48, "essay length alone, real mix (47%)", fontsize=18, color="#969bab")
        ax.axvline(2943, color="#6ec88c", lw=1.5, ls=":")
        ax.text(2943 * 1.04, 71 if k else 31, "minimum: about 3,000", fontsize=18, color="#6ec88c")
        ax.set_xscale("log")
        ax.set_xticks(CURVE_N, [f"{n:,}" for n in CURVE_N])
        ax.minorticks_off()
        ax.set_ylim(30, 60) if k == 0 else ax.set_ylim(70, 100)
        ax.set_title(name, loc="left", fontsize=28, color="#ebecf0", pad=16)
        ax.set_xlabel("Training essays")
        ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
        ax.grid(axis="y", color="#2a2e38", lw=1)
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
        ax.spines["bottom"].set_color("#3a3f4b")
        ax.tick_params(length=0)
        if k == 1:
            ax.legend(loc="upper left", frameon=False, fontsize=22)
    fig.savefig(path, facecolor=hex_bg)
    plt.close(fig)


def slide(key, path):
    if key == "curve":
        return curve_slide(path)
    title, lines = SLIDES[key]
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.text((140, 150), title, font=ImageFont.truetype(BOLD, 64), fill=FG)
    d.rectangle((140, 250, 340, 256), fill=ACCENT)
    y = 330
    for line in lines:
        font = ImageFont.truetype(MONO if line.startswith(" ") or "%" in line else FONT, 38)
        d.text((140, y), line, font=font, fill=DIM if not line else FG)
        y += 64
    img.save(path)


# When each part of the live recording appears, in seconds, so the narration has time to describe it.
LIVE_AT = {"prompt": 0.0, "essay": 1.5, "base": 9.0, "tuned": 16.5}


def retime_live(src, dst):
    """The live recording (demo.py --paste) shows everything within two seconds of the paste. Keep only what follows
    the paste prompt, drop vLLM log lines and the closing prompt, and space the essay, the base reply and the tuned
    reply out (LIVE_AT) so a viewer can read each one while the narration describes it."""
    lines = src.read_text().splitlines()
    head = {k: v for k, v in json.loads(lines[0]).items() if k != "idle_time_limit"}
    events = [json.loads(l) for l in lines[1:] if l.strip()]
    start = next(i for i, e in enumerate(events) if "Paste the essay" in e[2])
    part, kept = "prompt", []
    for e in events[start:]:
        text = e[2]
        if "INFO " in text or "WARNING " in text:
            continue
        if part != "prompt" and "Paste the essay" in text:
            break
        if "Essay (" in text:
            part = "essay"
        elif "Base Qwen3" in text:
            part = "base"
        elif "Tuned essay scorer" in text:
            part = "tuned"
        kept.append([LIVE_AT[part], "o", text])
    dst.write_text("\n".join([json.dumps(head), *map(json.dumps, kept)]) + "\n")


def narrated_terminal(cast, clips, name, build):
    """Render a terminal recording, pad it to 16:9, and lay narration clips (at, audio, duration) at their times."""
    gif, video, out = build / f"{name}.gif", build / f"{name}_video.mp4", build / f"{name}.mp4"
    run("agg", "--font-size", "22", "--theme", "monokai", "--idle-time-limit", "30", cast, gif)
    end = max(at + dur for at, _, dur in clips) + 1.0
    run("ffmpeg", "-y", "-i", gif, "-vf",
        f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=0x121418,"
        f"fps={FPS},tpad=stop_mode=clone:stop_duration=60", "-t", end, "-c:v", "libx264", "-pix_fmt", "yuv420p",
        video)
    inputs, filters = ["-i", video], []
    for j, (at, audio, _) in enumerate(clips, 1):
        inputs += ["-i", audio]
        filters.append(f"[{j}:a]aresample=44100,aformat=channel_layouts=stereo,adelay={int(at * 1000)}:all=1[a{j}]")
    mix = "".join(f"[a{j}]" for j in range(1, len(clips) + 1))
    filters.append(f"{mix}amix=inputs={len(clips)}:normalize=0,apad[aout]")
    run("ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filters), "-map", "0:v", "-map", "[aout]", "-t", end,
        "-c:v", "copy", "-c:a", "aac", "-ar", "44100", "-ac", "2", out)
    return out


def run(*cmd):
    subprocess.run([str(c) for c in cmd], check=True, capture_output=True)


def main():
    import argparse

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--live", type=Path, default=HERE / "live_raw.cast",
                    help="raw asciinema recording of demo.py --paste (default: the held-out essay in live_raw.cast)")
    args = ap.parse_args()
    build = HERE / "build"
    build.mkdir(exist_ok=True)
    clips = []
    for i, (kind, where, text) in enumerate(NARRATION):
        audio = build / f"n_{hashlib.sha1(text.encode()).hexdigest()[:12]}.mp3"  # cached by text, not position
        tts(text, audio)
        clips.append((kind, where, audio, duration(audio)))
        print(f"narration {i}: {kind} {where} {clips[-1][3]:.1f}s", file=sys.stderr)

    parts = {}
    # Slides: still image for the length of the narration plus a short pause.
    for kind, key, audio, dur in [c for c in clips if c[0] == "slide"]:
        png, mp4 = build / f"slide_{key}.png", build / f"slide_{key}.mp4"
        slide(key, png)
        run("ffmpeg", "-y", "-loop", "1", "-i", png, "-i", audio, "-af", "apad=pad_dur=0.8", "-t", dur + 0.8,
            "-r", FPS, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "44100", "-ac", "2", mp4)
        parts[key] = mp4

    # Terminal recordings with their narration: the recorded sample essays, then the live essay.
    term = narrated_terminal(HERE / "demo.cast", [c[1:] for c in clips if c[0] == "term"], "terminal", build)
    retime_live(args.live, build / "live.cast")
    live = narrated_terminal(build / "live.cast", [c[1:] for c in clips if c[0] == "live"], "live", build)

    order = [parts["intro"], parts["ceiling"], parts["method"], term, parts["live"], live, parts["results"],
             parts["curve"], parts["attempts"], parts["verify"]]
    (build / "concat.txt").write_text("".join(f"file '{p}'\n" for p in order))
    out = HERE / "demo_video.mp4"
    run("ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", build / "concat.txt", "-c:v", "libx264", "-pix_fmt",
        "yuv420p", "-r", FPS, "-c:a", "aac", "-ar", "44100", "-ac", "2", out)
    print(f"{out}  {duration(out):.0f}s", file=sys.stderr)


if __name__ == "__main__":
    main()
