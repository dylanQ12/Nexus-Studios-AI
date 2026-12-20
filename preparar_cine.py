"""Preparación local de copias privadas. Ejecutar desde la raíz del proyecto."""
import os
import re
import subprocess
import tempfile
from pathlib import Path

import django
import imageio_ffmpeg

os.environ.setdefault("DJANGO_SETTINGS_MODULE","config.settings")
django.setup()

from django.core.files import File
from apps.portal.cinema import initial
from apps.portal.models import Asset


def prepare(cut):
    args=[imageio_ffmpeg.get_ffmpeg_exe(),"-nostdin","-hide_banner","-protocol_whitelist","file",
          "-f","mov","-i",cut.source.path]
    with tempfile.TemporaryDirectory() as folder:
        poster=Path(folder)/"frame.webp"
        run=subprocess.run(args+["-frames:v","1","-vf","scale='min(iw,1200)':-2",str(poster)],
            capture_output=True,timeout=60,check=True)
        info=run.stderr.decode(errors="replace").split("Stream mapping:")[0]
        spec=re.search(r"Video: [^\n]*? ([1-9]\d{0,4})x([1-9]\d{0,4})\b",info)
        duration=re.search(r"Duration: (\d+):(\d+):([\d.]+)",info)
        if not spec or not duration or not poster.exists():
            raise ValueError
        cut.duration=int(duration[1])*3600+int(duration[2])*60+float(duration[3])
        width,height=map(int,spec.groups())
        cut.quality=f"{width} × {height}"
        cut.save(update_fields=["duration","quality"])
        if not cut.poster:
            with poster.open("rb") as f:
                cut.poster.save("poster.webp",File(f),save=False)
            type(cut).objects.filter(pk=cut.pk,poster="").update(poster=cut.poster.name)
        for size in (720,1080):
            key=f"p{size}"
            if min(width,height)<=size or key in cut.variants:
                continue
            target=Path(folder)/(key+".mp4")
            scale=f"scale={size}:-2" if width<height else f"scale=-2:{size}"
            subprocess.run(args+["-map","0:v:0","-map","0:a:0?","-map_metadata","-1",
                "-vf",scale,"-c:v","libx264","-pix_fmt","yuv420p","-threads","2","-preset","veryfast",
                "-crf","24","-c:a","aac","-movflags","+faststart",str(target)],
                capture_output=True,check=True,timeout=1800)
            with target.open("rb") as f:
                cut.variants[key]=cut.source.storage.save(cut.source.field.generate_filename(cut,target.name),File(f))
            cut.save(update_fields=["variants"])


if __name__=="__main__":
    failed=0
    for item in Asset.objects.filter(video=True).iterator():
        cut=item.cuts.order_by("-number").first() or initial(item)
        try:
            prepare(cut)
            print(item.pk,cut.quality,sorted(cut.variants))
        except (OSError,ValueError,subprocess.SubprocessError):
            failed+=1
            print("No se pudo procesar el video",item.pk)
    raise SystemExit(1 if failed else 0)
