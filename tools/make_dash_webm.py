import argparse
import subprocess
from pathlib import Path
import json
import random


def run(cmd: list[str], cwd: Path | None = None):
    print("[make_dash_webm] Running:")
    print("  " + " ".join(f'"{c}"' if " " in c else c for c in cmd))
    subprocess.run(cmd, check=True, cwd=str(cwd) if cwd else None)


def ensure_dir(dir_path: Path):
    dir_path.mkdir(parents=True, exist_ok=True)


def probe_video_height(in_file: Path) -> int:
    cmd = [
        "ffprobe",
        "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=height",
        "-of", "json",
        str(in_file),
    ]
    out = subprocess.check_output(cmd, text=True)
    j = json.loads(out)
    return int(j["streams"][0]["height"])


def probe_video_duration(in_file: Path) -> float:
    cmd = [
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "json",
        str(in_file),
    ]
    out = subprocess.check_output(cmd, text=True)
    j = json.loads(out)
    return float(j["format"]["duration"])


def save_random_thumbnail(in_file: Path, movie_dir: Path):
    duration = probe_video_duration(in_file)

    if duration <= 2:
        t = 0.0
    else:
        t = random.uniform(1, max(1, duration - 1))

    out_image = movie_dir / "img.jpg"
    ensure_dir(out_image.parent)

    cmd = [
        "ffmpeg",
        "-y",
        "-ss", f"{t:.3f}",
        "-i", str(in_file),
        "-frames:v", "1",
        "-vf", "scale=480:-1",
        "-q:v", "2",
        str(out_image),
    ]

    run(cmd)
    print(f"[make_dash_webm] Thumbnail saved: {out_image} (time={t:.2f}s)")


def run_dash_with_progress(cmd: list[str], cwd: Path, total_duration: float):
    print("[make_dash_webm] Running:")
    print("  " + " ".join(f'"{c}"' if " " in c else c for c in cmd))

    proc = subprocess.Popen(
        cmd,
        cwd=str(cwd),
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        bufsize=1
    )

    last_percent = -1

    for raw_line in proc.stdout:
        line = raw_line.strip()
        if not line or "=" not in line:
            continue

        key, value = line.split("=", 1)

        if key == "out_time_ms":
            try:
                current_seconds = int(value) / 1_000_000
                if total_duration > 0:
                    percent = int(max(0, min((current_seconds / total_duration) * 100, 100)))
                    if percent != last_percent:
                        last_percent = percent
                        print(f"PROGRESS:{percent}", flush=True)
            except:
                pass

        elif key == "progress" and value == "end":
            print("PROGRESS:100", flush=True)

    rc = proc.wait()
    if rc != 0:
        raise subprocess.CalledProcessError(rc, cmd)


def main():
    ap = argparse.ArgumentParser(
        description="Create MPEG-DASH (WebM VP9+Opus) from an input video using ffmpeg."
    )
    ap.add_argument("-InFile", required=True, help="Input file path (mp4, etc.)")
    ap.add_argument("-OutDir", required=True, help="Output directory (where manifest.mpd will be written)")
    ap.add_argument("-SegDur", default="2", help="Segment duration in seconds (default: 2)")
    args = ap.parse_args()

    in_file = Path(args.InFile).resolve()
    out_dir = Path(args.OutDir).resolve()
    seg_dur = float(args.SegDur)

    if not in_file.exists():
        raise FileNotFoundError(f"Input file not found: {in_file}")

    total_duration = probe_video_duration(in_file)

    ensure_dir(out_dir)
    v_dir = out_dir / "v"
    ensure_dir(v_dir)

    manifest_path = out_dir / "manifest.mpd"
    if manifest_path.exists():
        manifest_path.unlink()

    for p in v_dir.glob("*.webm"):
        try:
            p.unlink()
        except OSError:
            pass

    src_h = probe_video_height(in_file)
    all_heights = [144, 240, 360, 480, 720, 1080, 1440, 2160]
    heights = [h for h in all_heights if h <= src_h]

    if not heights:
        heights = [src_h]

    print(f"[make_dash_webm] Source height = {src_h}. Creating reps: {heights}")

    bitrates = {
        144: "150k",
        240: "300k",
        360: "600k",
        480: "900k",
        720: "1800k",
        1080: "3500k",
        1440: "6000k",
        2160: "12000k",
    }

    split_labels = "".join(f"[v{h}]" for h in heights)
    filter_parts = [f"[0:v]split={len(heights)}{split_labels}"]
    for h in heights:
        filter_parts.append(f"[v{h}]scale=-2:{h}[v{h}out]")
    filter_complex = ";".join(filter_parts)

    cmd = [
        "ffmpeg",
        "-y",
        "-fflags", "+genpts",
        "-i", str(in_file),
        "-avoid_negative_ts", "make_zero",
        "-filter_complex", filter_complex,
    ]

    for h in heights:
        cmd += ["-map", f"[v{h}out]"]

    for i, h in enumerate(heights):
        b = bitrates.get(h, "2500k")
        b_num = int(b[:-1])
        maxrate = f"{int(b_num * 1.15)}k"
        bufsize = f"{int(b_num * 2.0)}k"

        cmd += [
            f"-c:v:{i}", "libvpx-vp9",
            f"-b:v:{i}", b,
            f"-maxrate:v:{i}", maxrate,
            f"-bufsize:v:{i}", bufsize,
        ]

    cmd += [
        "-g", "240",
        "-keyint_min", "240",
        "-force_key_frames", f"expr:gte(t,n_forced*{seg_dur})",
        "-map", "0:a?",
        "-c:a", "libopus",
        "-b:a", "128k",
        "-f", "dash",
        "-seg_duration", str(seg_dur),
        "-use_template", "1",
        "-use_timeline", "1",
        "-init_seg_name", "v/init-$RepresentationID$.webm",
        "-media_seg_name", "v/chunk-$RepresentationID$-$Number%05d$.webm",
        "-adaptation_sets", "id=0,streams=v id=1,streams=a",
        "-progress", "pipe:1",
        "manifest.mpd",
    ]

    run_dash_with_progress(cmd, cwd=out_dir, total_duration=total_duration)
    print(f"[make_dash_webm] Done. Manifest: {manifest_path}")

    save_random_thumbnail(in_file, out_dir)


if __name__ == "__main__":
    main()