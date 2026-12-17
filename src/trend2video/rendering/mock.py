import subprocess
from pathlib import Path


def render_mock_video(job: dict, output_dir: str = "outputs") -> str:
    job_id = job["job_id"]
    target_dir = Path(output_dir) / job_id
    target_dir.mkdir(parents=True, exist_ok=True)
    output_path = target_dir / "mock.mp4"
    hook = str(job.get("hook", "Affiliate product review"))[:100]
    product = str(job.get("product", "Product"))[:100]
    command = [
        "ffmpeg", "-y", "-f", "lavfi", "-i",
        "color=c=0x172554:s=1080x1920:r=30", "-t", "30",
        "-vf", "drawtext=text='trend2video':fontcolor=white:fontsize=64:x=(w-text_w)/2:y=500,"
        "drawtext=text='" + product.replace(":", "\\:").replace("'", "\\'") + "':fontcolor=white:fontsize=52:x=(w-text_w)/2:y=850,"
        "drawtext=text='" + hook.replace(":", "\\:").replace("'", "\\'") + "':fontcolor=white:fontsize=40:x=(w-text_w)/2:y=1050",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", str(output_path),
    ]
    subprocess.run(command, check=True, capture_output=True, text=True)
    return str(output_path)
