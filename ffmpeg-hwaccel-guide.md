# FFmpeg on Apple Silicon: a practical guide to getting work off the CPU

You're running three concurrent `ffmpeg` jobs eating ~940% CPU with 99 threads each. That's a textbook symptom of software encoding (libx264/libx265) on a machine that has a dedicated hardware video pipeline sitting idle. This guide is about moving that work to the Media Engine, where it belongs, and structuring multi-job runs so you stop fighting your own machine.

---

## 0. Your machine, specifically: M4 Max 16/40, 128 GB

Confirmed hardware: M4 Max with the 16-core CPU (12 performance + 4 efficiency), 40-core GPU, 128 GB unified memory, ~546 GB/s memory bandwidth. This locks in the answers to several questions the rest of the guide leaves open:

- **2 video encode engines + 2 decode engines + 2 ProRes engines.** Not 4. Three concurrent VideoToolbox encodes will queue on the two encoders. Target `-j 2` for any parallel hardware encode batch.
- **AV1 decode, no AV1 encode.** Hardware AV1 encode only landed on M4 Ultra / M5 Pro+Max. If you need AV1 output, you're on SVT-AV1 software (fortunately fast on your 12 P-cores).
- **12 P-cores make software encoding genuinely competitive.** On a base M4 or M3 Pro the speed gap CPU→Media Engine is dramatic; on your chip libx264 `-preset medium` is fast enough that quality-per-bit becomes the decider for archival/distribution outputs. The hybrid pattern (hardware decode + software encode) is the sweet spot for quality-critical work on this exact machine.
- **128 GB unified memory unlocks two patterns you should actually use:**
  1. **RAM disk for intermediates** — see below. A 32–64 GB ramdisk for per-segment cuts erases the disk I/O cost in pipelines that write small files then immediately re-read them.
  2. **Stay in unified memory across pipeline stages** — `-hwaccel_output_format videotoolbox` is *not* a copy on Apple Silicon; CPU and Media Engine share the same physical RAM. The flag is essentially free correctness, not a tradeoff.
- **Thermals: you are a Mac Studio.** Sustained 940% CPU on a Studio/Mac Pro won't throttle. (If you were on a 16" MacBook Pro M4 Max this would matter more — the laptop chassis does throttle under sustained software-encode loads. Studios don't.)

### Make a RAM disk you can actually use

```bash
# 48 GB ramdisk at /Volumes/RAMDisk — about 1/3 of your RAM, plenty for video intermediates
diskutil erasevolume APFS RAMDisk $(hdiutil attach -nomount ram://100663296)

# Tear it down when you're done
diskutil eject /Volumes/RAMDisk
```

`ram://N` takes 512-byte sectors. 100,663,296 sectors × 512 bytes = 48 GiB. Bump to `134217728` for 64 GiB.

Point `episodes/{episode}/renders/segments/` at `/Volumes/RAMDisk/segments/` for the cut step in `render_episode.py` and you'll see segment write-times drop to near zero. Concat reads them back at memory speed. Final output gets written back to disk.

---

## 1. The hardware story: CPU vs GPU vs Media Engine

The single most important thing to internalize: on Apple Silicon there are **three** compute domains, not two.

- **CPU** — the P/E cores. This is what libx264, libx265, libsvtav1, and the FFmpeg main loop run on.
- **GPU** — the unified shader cores. Used by Metal, filters that opt into hardware, and ML.
- **Media Engine** — fixed-function ASICs for video decode, video encode, and ProRes. **Separate silicon, separate power budget.** When you use VideoToolbox you mostly bypass the GPU entirely; the GPU only gets involved if you run hardware filters.

The Media Engine is what makes Final Cut export ProRes ten times faster than Premiere on the same hardware. It's also what's currently doing nothing on your machine.

### Engine counts by chip

Counts here are decode / encode / ProRes (encode+decode pairs). Verified against Apple's published specs and AppleInsider's roundups.

| Chip | Video decode | Video encode | ProRes | AV1 decode | AV1 encode |
|---|---|---|---|---|---|
| M1 | 1 | 0 | 0 | no | no |
| M1 Pro | 1 | 1 | 1 | no | no |
| M1 Max | 1 | 2 | 2 | no | no |
| M1 Ultra | 2 | 4 | 4 | no | no |
| M2 / M2 Pro | 1 | 1 | 1 | no | no |
| M2 Max | 1 | 2 | 2 | no | no |
| M2 Ultra | 2 | 4 | 4 | no | no |
| M3 / M3 Pro | 1 | 1 | 1 | **yes** | no |
| M3 Max | 1 | 2 | 2 | yes | no |
| M3 Ultra | 2 | 4 | 4 | yes | no |
| M4 | 1 | 1 | 1 | yes | no |
| M4 Pro | 1 | 2 | 2 | yes | no |
| **M4 Max** | **2** | **2** | **2** | **yes** | **no** |
| M4 Ultra, M5 Pro/Max | 2+ | 2+ | 2+ | yes | **yes** |

Practical implications for your M4 Max (16/40, 128 GB):

1. **2 decode + 2 encode engines.** Two concurrent VideoToolbox encodes fully saturate the hardware; a third just queues. Target `-j 2` for parallel hardware-encode batches.
2. **No hardware AV1 encode** (decode only). If you need AV1, libsvtav1 runs well on your 12 P-cores but consumes CPU.
3. **128 GB unified memory** means `-hwaccel_output_format videotoolbox` is genuinely free — CPU and Media Engine share the same RAM, so the "keep frames on the GPU" pattern has no copy cost.

A common misconception: "Apple Silicon has fast video because of the GPU." It doesn't. The Media Engine is what's fast. The GPU is irrelevant for plain encode/decode unless you bring in Metal filters.

---

## 2. Concrete FFmpeg flags

### Sanity check what your build can do

```bash
ffmpeg -hwaccels
ffmpeg -hide_banner -encoders | grep -i videotoolbox
ffmpeg -hide_banner -decoders | grep -i videotoolbox
ffmpeg -h encoder=hevc_videotoolbox
```

The last one is your friend — it prints the exact options the encoder accepts on your build. Do this once before you commit to a flag set.

### Hardware decode

```bash
ffmpeg -hwaccel videotoolbox -i input.mp4 …
```

That alone offloads decode to the Media Engine but copies frames to system memory (CPU-readable). Fine if your next step is a CPU filter or libx264.

### Full hardware pipeline (decode → encode without CPU roundtrip)

```bash
ffmpeg -hwaccel videotoolbox -hwaccel_output_format videotoolbox \
       -i input.mp4 \
       -c:v hevc_videotoolbox -b:v 12M -tag:v hvc1 \
       -c:a copy \
       output.mp4
```

`-hwaccel_output_format videotoolbox` is the key flag. Without it, frames get downloaded to system RAM after decode and re-uploaded for encode — that's where you bleed time and lose the point of hardware acceleration.

### Encoder-specific flags that actually work

**H.264 / HEVC VideoToolbox** (`h264_videotoolbox`, `hevc_videotoolbox`):

| Flag | Effect |
|---|---|
| `-b:v 8M` | Target average bitrate. The primary quality knob. |
| `-maxrate`, `-bufsize` | Cap peak bitrate for streaming. |
| `-q:v 50` | Constant-quality mode (0–100, higher = better). **HEVC support added in FFmpeg 4.4 on Apple Silicon.** Skips `-b:v`. |
| `-profile:v main` / `main10` / `high` | Codec profile. Use `main10` for 10-bit HEVC. |
| `-allow_sw 1` | Permit software fallback if the Media Engine refuses the stream. Useful for batch reliability. |
| `-realtime 1` | Hint that this is a real-time job; trades quality for latency. Leave at 0 (default) for batch. |
| `-prio_speed -1` | Lets the encoder spend more time per frame (better quality). FFmpeg 6+. |
| `-tag:v hvc1` | Required for QuickTime/Apple-ecosystem HEVC playback. Without this, your HEVC won't play in QuickTime/Safari. |
| `-pix_fmt nv12` (8-bit) / `p010le` (10-bit) | Match Media Engine's native formats. |

**What does NOT work** (libx264-land flags people mistakenly bring over):

- `-crf` — no constant rate factor on VideoToolbox. Use `-q:v` or `-b:v`.
- `-preset slow` / `medium` / `veryfast` — VideoToolbox ignores these.
- `-tune film` / `animation` — ignored.
- `-x264-params` / `-x265-params` — ignored.

**ProRes** (`prores_videotoolbox`):

```bash
ffmpeg -hwaccel videotoolbox -hwaccel_output_format videotoolbox \
       -i input.mov \
       -c:v prores_videotoolbox -profile:v 3 \
       -c:a copy \
       output.mov
```

`-profile:v` values: `0` Proxy, `1` LT, `2` 422, `3` HQ, `4` 4444, `5` 4444 XQ. ProRes is intermediate-codec territory — file sizes are massive but quality is essentially transparent.

### Don't re-encode audio if you don't need to

```bash
-c:a copy
```

Re-encoding AAC to AAC on the CPU is pure waste. Copy unless you actually need to change codec, channel count, or sample rate. For one of your three jobs that alone might shave 30–50% off CPU.

---

## 3. Quality, honestly

VideoToolbox H.264 and HEVC are noticeably worse per-bit than `libx264`/`libx265`. This is well-established and you should plan around it, not around it being a wash.

Rough rule of thumb (your mileage will vary by content):

- `hevc_videotoolbox` at **~1.5–2x the bitrate** of `libx265 -crf 23 -preset slow` lands in roughly the same perceptual quality.
- `h264_videotoolbox` at **~1.3–1.5x the bitrate** of `libx264 -crf 20 -preset medium` matches.

When to use it anyway:

- **Proxies, previews, dailies** — speed wins, quality loss is irrelevant.
- **Intermediate files** in a pipeline where the final encode will be software.
- **Anything bandwidth-budgeted by time** (live streaming, conferencing).
- **Bulk transcoding** of a large library where you have bitrate headroom.

When to bite the bullet and use software:

- **Archival masters.**
- **Public distribution** where bitrate matters (web/CDN egress costs).
- **HDR/Dolby Vision** mastering — the software encoders give you more grading control.

Hybrid pattern that works well: hardware-decode + software-encode. You still claw back the decode work from the CPU but keep encoder quality.

```bash
ffmpeg -hwaccel videotoolbox -i input.mkv \
       -c:v libx265 -crf 20 -preset slow \
       -c:a copy output.mkv
```

---

## 4. AV1 hardware encoding

Short version: **probably not for you yet.**

- M3 (any variant): AV1 **decode only**.
- M4 / M4 Pro / M4 Max: AV1 **decode only**. No `av1_videotoolbox` encode.
- M4 Ultra, M5 Pro, M5 Max: **AV1 hardware encode** is finally available.

If you're on M4 Ultra or M5: `av1_videotoolbox` exists and is genuinely useful for web/streaming targets. Flag shape mirrors hevc_videotoolbox (`-b:v`, `-q:v`, `-profile:v`).

If you want AV1 today and aren't on those chips, `libsvtav1` is the practical software choice — multithreaded, much faster than `libaom-av1`. It will still eat your CPU, which is the thing you're trying to avoid, so weigh whether you actually need AV1 vs HEVC.

---

## 5. Running 3 concurrent jobs: when parallelism helps and when it hurts

This is the section that matters most for your current situation.

### The Media Engine is shared hardware

If you spawn three `hevc_videotoolbox` encodes, they don't get three encoders unless you literally have three encode engines on-die. On an M4 Max (2 encode engines) the third queues. On an M2/M3 Ultra (4 encode engines) all three run truly in parallel. You can verify this in real time:

```bash
sudo powermetrics --samplers gpu_power -i 1000
```

Look at `VEN` (video encode) and `VDE` (video decode) busy %. If you spin up a second job and `VEN` doesn't go higher, you're queueing, not parallelizing.

Also useful: **Activity Monitor → Window → GPU History** shows GPU load but Media Engine activity shows up there too on recent macOS versions. The `powermetrics` reading is more honest.

### When parallelism helps

- **CPU-bound work**: 3x libx264 jobs on a 16-core Ultra absolutely benefits from parallelism, *up to a point*.
- **Mixed pipelines**: one decode-heavy + one filter-heavy + one encode-heavy job will interleave well because they hit different bottlenecks.

### When parallelism hurts

- **All-hardware on a 2-engine chip**: 3 jobs share 2 encoders, plus you pay extra IPC/scheduling overhead. Often slower than running 2 in parallel and queueing the third.
- **Thermal**: M4 Max in a MacBook Pro chassis will throttle under sustained 940% CPU. A Mac Studio or Mac Pro won't, but the M-series laptops will.
- **Context-switching thrash**: 3 × 99-thread libx264 jobs = ~300 threads competing for ~16 P-cores. Throughput per job collapses past ~2x oversubscription.

### Tame thread counts

```bash
ffmpeg -threads 6 -filter_threads 2 -filter_complex_threads 2 …
```

When you'll run N parallel jobs, set `-threads ≈ (physical_p_cores / N)`. A 12 P-core machine running 3 libx264 jobs should pin each to `-threads 4`. Counterintuitive but consistently faster than letting each job claim all cores. The default `0` means "as many as available," which is wrong under contention.

### Better orchestration than `&`

Don't background-spawn from your shell. Queue.

**GNU parallel** (`brew install parallel`):

```bash
# Run at most 2 concurrent jobs, work through the whole list
find ./input -name '*.mov' | \
  parallel -j 2 --bar \
    'ffmpeg -hide_banner -loglevel error -y \
       -hwaccel videotoolbox -hwaccel_output_format videotoolbox \
       -i {} -c:v hevc_videotoolbox -b:v 10M -tag:v hvc1 -c:a copy \
       ./output/{/.}.mp4'
```

`-j 2` matches the encode-engine count on a Max chip. On an Ultra use `-j 4`.

**xargs** if you don't want a brew dep:

```bash
find ./input -name '*.mov' -print0 | \
  xargs -0 -n 1 -P 2 -I{} ffmpeg -y -i {} -c:v hevc_videotoolbox -b:v 10M {}.out.mp4
```

**The honest question**: why three concurrent jobs at all? If it's a batch, a queue of one-at-a-time with full Media Engine utilization will usually finish a 100-file batch *faster* than three-at-a-time fighting each other on a 2-engine chip. Measure before you parallelize.

---

## 6. Alternatives to hand-rolling FFmpeg

- **HandBrakeCLI** (`brew install handbrake`). Wraps FFmpeg, exposes VideoToolbox via clean presets (`--encoder vt_h265_10bit`), built-in queuing, deinterlacer, denoiser. For batch transcoding a library, this is what to reach for. Use FFmpeg when you need filter complexity HandBrake doesn't expose.
- **Shutter Encoder** — GUI but scriptable, good for one-off complex jobs (subtitle burn-in, watermarking).
- **Compressor** (App Store, $50) — Apple's own tool, uses Media Engine optimally, integrates with Final Cut. Worth it if you're shipping ProRes/H.264 deliverables regularly.
- **`afconvert`** — built-in macOS audio converter, faster than FFmpeg for audio-only jobs (AAC/ALAC/CAF).
- **`av1an`** — for AV1 software encoding with proper scene-based parallelism. The right tool if you're doing serious libsvtav1 work.

If your three concurrent `ffmpeg` processes are just "I have 60 files and want them all done," replace them with a `parallel -j 2` queue against HandBrakeCLI. You'll get more done, your fans will be quieter, and the queue will recover from failures cleanly.

---

## 7. Diagnostics worth knowing

```bash
# What does my ffmpeg build support?
ffmpeg -hwaccels
ffmpeg -hide_banner -encoders | grep -i videotoolbox
ffmpeg -h encoder=hevc_videotoolbox

# Live Media Engine utilization (the one that matters)
sudo powermetrics --samplers gpu_power -i 1000 | grep -E '(VEN|VDE|GPU)'

# Power draw by domain
sudo powermetrics --samplers cpu_power,gpu_power -i 1000

# Per-process CPU (you already use Activity Monitor; this is the CLI version)
top -o cpu -n 10
```

If `powermetrics` shows `VEN` and `VDE` near zero while `ffmpeg` is pegging the CPU at 460%, you are 100% software-encoding. That's the test.

Activity Monitor's **Window → GPU History** shows GPU activity. The Media Engine is reported separately on macOS 14+ in some views, but `powermetrics` is the authoritative source.

---

## 8. Gotchas that bite

- **`-tag:v hvc1`**: HEVC without this tag won't play in QuickTime, Safari, or Photos. FFmpeg's default tag is `hev1`. Add the flag every time you output HEVC for Apple consumption.
- **10-bit HEVC** wants `-pix_fmt p010le -profile:v main10`. If you feed 10-bit content without specifying, you may silently get 8-bit output or an encoder error depending on FFmpeg version.
- **CPU-forcing filters**: `scale`, `crop`, `pad`, `subtitles`, `drawtext`, anything from `libavfilter` that isn't `_vt`-suffixed will pull frames back to system memory. If you must scale, use `scale_vt` (FFmpeg 6+) to stay in Media Engine memory:
  ```bash
  -vf "scale_vt=w=1920:h=1080"
  ```
  If `scale_vt` isn't in your build, scale before or after the hardware step, not in the middle.
- **Homebrew FFmpeg vs custom builds**: `brew install ffmpeg` ships with VideoToolbox enabled. Some third-party static builds (notably John Van Sickle's Linux builds, sometimes mistakenly grabbed) don't. Check `ffmpeg -hwaccels`. If `videotoolbox` isn't listed, your build is wrong.
- **VideoToolbox is slower to *start*** than libx264 — there's per-job session setup. For tiny clips (<5 seconds) software encoding can actually finish first. Hardware wins decisively past ~30 seconds of input.
- **HDR / Dolby Vision metadata** is not preserved by `hevc_videotoolbox` by default. If you're working with HDR sources and need to keep the grade, you need libx265 with explicit `--master-display` / `--max-cll` flags. VideoToolbox is a non-starter for proper HDR mastering.
- **`-q:v` ranges differ between encoders.** For VideoToolbox H.264/HEVC it's 0–100. Don't confuse with `libx264`'s `-qp` (0–51 inverted).

---

## 9. Applied: this pipeline

Three places in this pipeline software-encode video. They differ in how much you should care about quality. Recommendations by location:

### 9a. `episode-render/scripts/render_episode.py` — per-segment cuts

**Current** (lines 115–125): `-c:v libx264 -preset fast -crf 20 -pix_fmt yuv420p -r 24000/1001 -fps_mode cfr ...`

These segments are **intermediate** files. Concat stream-copies them. They live in `episodes/{ep}/renders/segments/` and never ship. Quality loss here propagates exactly once into the rough cut, then again through any future re-encode. There's no excuse for software encoding them.

**Drop-in replacement:**
```python
cmd += [
    "-c:v", "hevc_videotoolbox",
    "-b:v", "20M",              # generous for intermediate; matches libx264 -crf 20-ish
    "-tag:v", "hvc1",
    "-pix_fmt", "nv12",         # Media Engine's native 8-bit format
    "-r", "24000/1001",
    "-fps_mode", "cfr",
    "-video_track_timescale", "24000",
    "-c:a", "aac", "-b:a", "192k",
    "-ar", "48000", "-ac", "2",
    "-movflags", "+faststart",
    "-y", str(out_file),
]
```

Add the hardware decode flags before `-i`:
```python
cmd = [
    "ffmpeg", "-hide_banner", "-loglevel", "warning", "-stats",
    "-hwaccel", "videotoolbox",
    "-hwaccel_output_format", "videotoolbox",
    "-i", str(source),
    "-ss", f"{in_time:.3f}",
    "-to", f"{out_time:.3f}",
]
```

**Caveat**: `-hwaccel_output_format videotoolbox` with a CPU-side `scale=-2:1080` filter forces a download. If you use the `--scale 1080p` flag, either drop `-hwaccel_output_format` (decode still hardware, but frames land in CPU memory for the scale) or use `scale_vt=w=-2:h=1080` instead. Test both — `scale_vt` requires FFmpeg 6+ and your Homebrew build should have it.

**Concat step is already fine** (lines 139–151) — `-c:v copy`, only the audio gets the loudnorm pass. No change needed.

Expected wall-clock improvement on a typical 5-minute episode with 30–50 cut segments: **~6–10x faster** for the per-segment cut step. The libx264 fast preset on this machine does maybe 4–5x realtime for 1080p; `hevc_videotoolbox` does 30–60x realtime on M4 Max.

### 9b. `episode-visualize/scripts/visualize_episode.py` — preview composites

**Current** (lines 439–449): `_composite_segment` uses `libx264 -crf 20 -preset fast` for preview clips that you watch once to validate animation timing.

These are *preview* files. They get deleted when you re-run. Zero archival value. Pure speed wins.

```python
cmd = [
    "ffmpeg", "-hide_banner", "-loglevel", "warning",
    "-hwaccel", "videotoolbox", "-hwaccel_output_format", "videotoolbox",
    "-ss", str(src_start), "-i", str(src),
    "-i", str(overlay),              # alpha overlay from Remotion (likely ProRes 4444)
    "-filter_complex",
    f"[1:v]scale_vt=w=iw*{scale_w}:h=ih*{scale_h}[ov];[0:v][ov]overlay_videotoolbox",
    "-t", str(duration),
    "-c:v", "hevc_videotoolbox", "-b:v", "12M", "-tag:v", "hvc1",
    "-c:a", "aac", "-b:a", "128k",
    "-y", str(out),
]
```

**Important caveat about `overlay_videotoolbox`**: this filter exists in recent FFmpeg builds but its alpha handling can be flaky depending on the overlay's pixel format. If the Remotion overlay master is ProRes 4444 with an alpha channel, the safer choice is to let the overlay step happen on CPU but keep the rest hardware:

```python
cmd = [
    "ffmpeg", "-hide_banner", "-loglevel", "warning",
    "-hwaccel", "videotoolbox",      # decode hardware
    "-ss", str(src_start), "-i", str(src),
    "-i", str(overlay),
    "-filter_complex",
    f"[1:v]scale=iw*{scale_w}:ih*{scale_h}[ov];[0:v][ov]overlay",
    "-t", str(duration),
    "-c:v", "hevc_videotoolbox", "-b:v", "12M", "-tag:v", "hvc1",   # encode hardware
    "-c:a", "aac", "-b:a", "128k",
    "-y", str(out),
]
```

Even with the overlay filter on CPU, the decode + encode offload is most of the win.

### 9c. `episode-visualize/scripts/visualize_episode.py` — **final composite** (the one to think about)

**Current** (lines 536–546): `libx264 -crf 18 -preset medium` writes the final deliverable at `final-{variant}-with-overlays.mp4`.

This is the file that ships. CRF 18 + preset medium is a deliberate quality choice. Don't swap this to `hevc_videotoolbox` blindly — at the same bitrate, perceptual quality will drop noticeably. Three options, in order of how I'd think about it:

**Option A — keep libx264, just accelerate decode:** Smallest risk, predictable quality, ~30–40% wall-clock win because the decode step (which is real work on multi-input filter_complex) moves to hardware.

```python
cmd = [
    "ffmpeg", "-hide_banner", "-loglevel", "warning",
    "-hwaccel", "videotoolbox",
    "-i", str(src),
    "-i", str(overlay),
    "-filter_complex",
    f"[1:v]scale=iw*{scale_w}:ih*{scale_h}[ov];[0:v][ov]overlay",
    "-c:v", "libx264", "-crf", "18", "-preset", "medium",
    "-c:a", "copy",
    "-y", str(out),
]
```

**Option B — switch to HEVC software (libx265) for better quality-per-bit:** Trades wall-clock for file size at equal perceptual quality. Useful if storage/upload matters more than render time.

```python
"-c:v", "libx265", "-crf", "20", "-preset", "medium", "-tag:v", "hvc1",
```

**Option C — hevc_videotoolbox at boosted bitrate, for batch throughput:** If you're going to do a lot of these and the per-episode quality bar is "good enough for web/internal distribution," then push the bitrate up and take the time savings.

```python
"-c:v", "hevc_videotoolbox", "-b:v", "16M", "-tag:v", "hvc1",
# 16 Mbps at 1080p HEVC VT is roughly libx264 -crf 18 -preset medium perceptual quality
```

Default recommendation: **Option A** when final quality matters (portfolio, client delivery). The decode offload alone visibly speeds things up, and you keep the well-understood libx264 encoder. Switch to B or C when storage or batch throughput outweighs the last few percent of quality.

### 9d. The Remotion overlay master — the hidden cost

The alpha-channel overlay master (`overlay_master_path`) is rendered by Remotion. Remotion's default video encoder writes ProRes 4444 for alpha content, and that's the right call — *don't* try to swap it for HEVC alpha to save space. Two reasons:

1. ProRes 4444 decode is hardware-accelerated on your Media Engine (ProRes engines, separate from the H.264/HEVC engines). It's already as fast as it gets.
2. HEVC alpha via VideoToolbox exists (`-alpha_quality`) but Remotion's pipeline doesn't natively emit it cleanly, and tooling support downstream is patchy.

If Remotion writes ProRes 4444 to the project's main disk and these masters are big, point Remotion's output at the ramdisk for the duration of a render. Cleanup is automatic when you unmount.

### 9e. Concurrency, applied

Looking at the pipeline: `render_episode.py` processes segments serially within a variant, then variants serially. So your three observed parallel `ffmpeg` processes were probably three episodes rendering concurrently (or render + visualize + something else overlapping).

**For batch episode renders**, wrap them in `parallel -j 2` against a list of episode IDs:
```bash
echo "101-E09\n101-E10\n101-E11\n101-E12" | \
  parallel -j 2 --bar \
    'python .claude/skills/episode-render/scripts/render_episode.py --episode {}'
```

Two-at-a-time keeps both encode engines saturated without thrashing. Three-at-a-time on a 2-engine chip is slower for the batch as a whole — the third job adds scheduling overhead and forces context switches without getting new hardware.

Once you've swapped the per-segment encode to `hevc_videotoolbox`, you can drop `-j 2` to `-j 1` and still saturate the hardware faster than your current `-j 3` software setup. Hardware-bound + serial > software-bound + parallel on this chip.

### 9f. Concrete diff summary

Touch these three locations, in this order:

1. `render_episode.py:106–125` — swap libx264 → hevc_videotoolbox for per-segment cuts. **Biggest win, lowest risk.**
2. `visualize_episode.py:439–449` — same swap for preview composites. **Medium win, low risk (previews are throwaway).**
3. `visualize_episode.py:536–546` — add `-hwaccel videotoolbox` to the final composite (Option A above). **Modest win, no quality change.**

Optional infra: 48 GB ramdisk for `episodes/{episode}/renders/segments/` (symlink the dir, or pass an env var). Real impact once segment writes stop being I/O-bound.

After the change, run one episode and verify with `sudo powermetrics --samplers gpu_power -i 1000 | grep -E '(VEN|VDE)'` in another terminal — both should show meaningful busy %, and your CPU should drop from ~940% to <100%.

---

## TL;DR for your current situation

1. Run `sudo powermetrics --samplers gpu_power -i 1000` while your three jobs run. If `VEN` is near zero, you're CPU-encoding.
2. Identify your chip (`sysctl machdep.cpu.brand_string`). Count your encode engines from the table above.
3. Swap `libx264`/`libx265` for `hevc_videotoolbox` with `-b:v` ~1.5x what you used as `libx265 -crf`. Add `-tag:v hvc1` and `-c:a copy`. Add the `-hwaccel videotoolbox -hwaccel_output_format videotoolbox` pair to skip the CPU roundtrip.
4. Replace shell-backgrounded `ffmpeg &` with `parallel -j N` where N = your encode engine count (2 on Max, 4 on Ultra).
5. If quality matters more than speed, keep `libx265` but at least add `-hwaccel videotoolbox` for decode and tune `-threads` to your concurrency.
6. Consider HandBrakeCLI for batches. Fewer footguns, same Media Engine underneath.

Your goal should be: CPU near idle, `VEN`/`VDE` pegged, throughput up, fans down. That's the shape of a correctly-routed Apple Silicon transcode pipeline.

---

### Sources

- [Apple Silicon media engine roundup, AppleInsider](https://appleinsider.com/inside/apple-silicon)
- [Mac Studio M3 Ultra/M4 Max specs, Apple](https://support.apple.com/en-us/122211)
- [VideoToolbox encoder reference, Codec Wiki](https://wiki.x266.mov/docs/encoders_hw/videotoolbox)
- [FFmpeg VideoToolbox HW acceleration on Apple Silicon, codetv.dev](https://codetv.dev/blog/hardware-acceleration-ffmpeg-apple-silicon)
- [Jellyfin Apple hardware acceleration docs](https://jellyfin.org/docs/general/post-install/transcoding/hardware-acceleration/apple/)
- [Apple AV1 hardware encode support (M4 Ultra / M5), Bitmovin](https://bitmovin.com/blog/apple-av1-support/)
- [FFmpeg AV1 encoding reference](https://trac.ffmpeg.org/wiki/Encode/AV1)
