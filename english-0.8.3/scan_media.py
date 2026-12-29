"""Screen the original Unity textures and sampled video frames for readable text."""

import argparse
from collections import Counter
from hashlib import file_digest, sha256
import json
from pathlib import Path, PurePosixPath
import select
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from PIL import Image, ImageDraw, ImageFont
import UnityPy

from extract import dump, unpack_inputs


SUPPORTED_ARCHIVE = "ab1765ff7468e8e2079cd7d466de8d58f6cb82ab891809ddbe36a8ca1bbe36e1"
MAX_IMAGE_SIZE = (1600, 1600)
VIDEO_FPS = 2


def copy_media_streams(archive, destination):
    with ZipFile(archive) as package:
        for entry in package.infolist():
            _, separator, name = entry.filename.partition("_Data/")
            relative = PurePosixPath(name)
            if separator and len(relative.parts) == 1 and relative.suffix in {".resS", ".resource"}:
                with package.open(entry) as source, (destination / relative.name).open("xb") as target:
                    shutil.copyfileobj(source, target)


def recognize(worker, path):
    worker.stdin.write(f"{path}\n")
    worker.stdin.flush()
    if not select.select([worker.stdout], [], [], 20)[0]:
        worker.terminate()
        raise RuntimeError(f"The OCR reader did not respond for {path.name}")
    response = worker.stdout.readline()
    if not response:
        raise RuntimeError(f"The OCR reader stopped while processing {path.name}")
    return json.loads(response)


def check_ocr(worker, path):
    with Image.new("RGB", (800, 250), "white") as image:
        image.save(path)
        blank = recognize(worker, path)
        font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 62)
        ImageDraw.Draw(image).text((25, 65), "TEXT CHECK 123", font=font, fill="black")
        image.save(path)
        sample = recognize(worker, path)
    if blank.get("error") or blank["observations"] or sample.get("error") or not any(
        "TEXT CHECK 123" in result["text"] for result in sample["observations"]
    ):
        raise ValueError("OCR did not distinguish the known string from the blank image")


def texture_result(worker, obj, path, prior):
    texture = obj.read()
    stream = texture.m_StreamData
    if not texture.image_data and (not stream or (not stream.path and not stream.size)):
        return {"technical_exclusion": "no pixel payload"}
    if texture.m_Width <= 2 and texture.m_Height <= 2:
        return {"technical_exclusion": "at most 2×2 pixels"}
    raw = texture.get_image_data()
    if not raw:
        return {"error": "no_image_data"}
    signature = (texture.m_Width, texture.m_Height, texture.m_TextureFormat, sha256(raw).hexdigest())
    if signature in prior:
        return {"same_pixel_input_as": prior[signature]}
    with texture.image as image:
        image.thumbnail(MAX_IMAGE_SIZE, Image.Resampling.LANCZOS)
        image.save(path, format="PNG")
    result = recognize(worker, path)
    if not result.get("error"):
        prior[signature] = [obj.assets_file.name, obj.path_id]
    return result


def video_result(worker, obj, media, scratch):
    data = obj.read_typetree()
    resource = data["m_ExternalResources"]
    source = PurePosixPath(resource["m_Source"]).name
    if not source or not resource["m_Size"]:
        return {"error": "no_video_data"}
    with TemporaryDirectory(prefix="frames-", dir=scratch) as name:
        directory = Path(name)
        clip = directory / "video.bin"
        with (media / source).open("rb") as stream, clip.open("xb") as output:
            stream.seek(resource["m_Offset"])
            size = resource["m_Size"]
            payload = stream.read(size)
            if len(payload) != size:
                raise ValueError("Truncated video data")
            output.write(payload)
        streams = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "json", str(clip)],
            check=True, capture_output=True, text=True,
        )
        subprocess.run(
            ["ffmpeg", "-v", "error", "-nostdin", "-i", str(clip), "-an", "-sn", "-vf",
             f"fps={VIDEO_FPS}:start_time=0:round=up", str(directory / "%05d.png")],
            check=True, capture_output=True, text=True,
        )
        frames = [
            {"sample_seconds": index / VIDEO_FPS, **recognize(worker, frame)}
            for index, frame in enumerate(sorted(directory.glob("*.png")))
        ]
        if not frames:
            return {"error": "no_sampled_frames"}
        return {"streams": json.loads(streams.stdout)["streams"], "frames": frames,
                "source_frame_count": data["m_FrameCount"], "source_frame_rate": data["m_FrameRate"]}


def scan(archive, output, worker_executable):
    if output.exists() or output.is_symlink():
        raise ValueError(f"Output already exists: {output}")
    with archive.open("rb") as stream:
        digest = file_digest(stream, "sha256").hexdigest()
    if digest != SUPPORTED_ARCHIVE:
        raise ValueError("Expected the original Windows Private 0.8.3 ZIP")

    with TemporaryDirectory(prefix=".media-screening-", dir=output.parent) as name:
        scratch = Path(name)
        media = scratch / "assets"
        media.mkdir()
        staging = scratch / "output"
        staging.mkdir()
        unpack_inputs(archive, media)
        copy_media_streams(archive, media)
        environment = UnityPy.load(str(media))
        assets = sorted(
            (obj for obj in environment.objects if obj.type.name in {"Texture2D", "VideoClip"}),
            key=lambda obj: (obj.type.name, obj.assets_file.name, obj.path_id),
        )
        totals, prior = Counter(), {}
        image = scratch / "texture.png"
        with subprocess.Popen(
            [str(worker_executable.resolve())], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
        ) as worker, (staging / "observations.jsonl").open("x", encoding="utf-8", newline="\n") as stream:
            try:
                check_ocr(worker, image)
                for index, obj in enumerate(assets, start=1):
                    kind = obj.type.name
                    try:
                        result = (
                            texture_result(worker, obj, image, prior) if kind == "Texture2D"
                            else video_result(worker, obj, media, scratch)
                        )
                    except (OSError, ValueError, subprocess.CalledProcessError, NotImplementedError) as error:
                        result = {"error": str(error)}
                    row = {"kind": kind, "asset": obj.assets_file.name, "path_id": obj.path_id,
                           "name": obj.peek_name(), **result}
                    stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n")
                    totals[kind] += 1
                    totals["object_errors"] += bool(row.get("error"))
                    totals["technical_exclusions"] += "technical_exclusion" in row
                    totals["identical_textures"] += "same_pixel_input_as" in row
                    totals["sampled_frames"] += len(row.get("frames", []))
                    totals["frame_errors"] += sum(bool(frame.get("error")) for frame in row.get("frames", []))
                    if index % 100 == 0 or index == len(assets):
                        print(f"Screened {index}/{len(assets)} objects", file=sys.stderr, flush=True)
            finally:
                worker.stdin.close()
        if worker.returncode:
            raise RuntimeError(f"The OCR reader exited {worker.returncode}")
        with (staging / "observations.jsonl").open("rb") as stream:
            observations_hash = file_digest(stream, "sha256").hexdigest()
        summary = {"source_sha256": digest, "observations_sha256": observations_hash,
                   "max_texture_edge": MAX_IMAGE_SIZE[0], "video_samples_per_second": VIDEO_FPS,
                   "counts": totals, "interpretation": "OCR candidates only; absent detections do not establish absence of text"}
        dump(staging / "summary.json", summary)
        staging.rename(output)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("worker", type=Path, help="Executable built from media_ocr.swift")
    parser.add_argument("output", type=Path, help="New directory for the screening results")
    args = parser.parse_args()
    scan(args.archive, args.output, args.worker)
