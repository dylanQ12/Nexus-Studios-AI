"""Procesador local de Nexus. Ejecutar en una segunda terminal."""
import os
import subprocess
import sys
import time
from datetime import timedelta
import django
import imageio_ffmpeg
os.environ.setdefault("DJANGO_SETTINGS_MODULE","config.settings")
django.setup()
from django.db import close_old_connections, transaction
from django.utils import timezone
from apps.portal.transfers import Transfer, fingerprint


def convert(job):
    root=job.folder
    src=root/"source.mp4"
    if src.stat().st_size!=job.size or fingerprint(src)!=job.fingerprint:
        raise ValueError("Archivo incompleto")
    args=[imageio_ffmpeg.get_ffmpeg_exe(),"-nostdin","-hide_banner","-y","-protocol_whitelist","file",
          "-f","mov","-i",str(src)]
    result=subprocess.run(args+["-map","0:v:0","-map","0:a:0?","-map_metadata","-1","-map_chapters","-1",
        "-c:v","copy","-c:a","aac","-movflags","+faststart",str(root/"web.mp4")],
        capture_output=True,check=True,timeout=5400)
    if b"Video: h264" not in result.stderr.split(b"Stream mapping:")[0]:
        raise ValueError("Se requiere MP4 H.264")
    subprocess.run(args+["-frames:v","1","-vf","scale='min(iw,1200)':-2",str(root/"poster.webp")],
                   capture_output=True,check=True,timeout=90)
    if not (root/"poster.webp").stat().st_size:
        raise ValueError("Sin fotograma")


def process():
    with transaction.atomic():
        Transfer.objects.filter(state="working",updated__lt=timezone.now()-timedelta(hours=3)).update(state="failed")
        job=Transfer.objects.select_for_update(skip_locked=True).filter(state="queued").order_by("updated").first()
        if not job:
            return False
        job.state="working"
        job.save()
    try:
        convert(job)
        job.state="ready"
    except (ValueError,RuntimeError,OSError,subprocess.SubprocessError) as exc:
        print(job.pk,type(exc).__name__,flush=True)
        job.state="failed"
    job.save()
    print(job.pk,job.state,flush=True)
    return True


if __name__=="__main__":
    while True:
        close_old_connections()
        if not process():
            if "--once" in sys.argv:
                break
            time.sleep(5)
