from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from django.http import FileResponse,Http404
from PIL import Image,ImageDraw,ImageFont


def proof(item,small=False):
    label=getattr(getattr(item.gallery,"presentation",None),"watermark","")
    if not label and not small:
        return FileResponse(item.preview.open("rb"),content_type="image/webp")
    source=Path(item.preview.path)
    stamp=sha256(label.encode()).hexdigest()[:24] if label else ""
    target=source.with_suffix(("."+stamp if stamp else "")+(".thumb" if small else ".proof")+".webp")
    try:
        if not source.is_file():
            raise Http404
        if not target.exists():
            with Image.open(source) as im:
                if small:
                    im.thumbnail((880,880),Image.Resampling.LANCZOS)
                image=im.convert("RGB")
                if label:
                    draw=ImageDraw.Draw(image,"RGBA")
                    font=ImageFont.load_default(size=max(10,int(min(image.size)*.048)))
                    while draw.textlength(label,font=font)>image.width*.9 and font.size>5:
                        font=ImageFont.load_default(size=font.size-1)
                    for y in (.26,.5,.74):
                        draw.text((image.width/2,image.height*y),label,font=font,anchor="mm",
                                  fill=(255,255,255,158),stroke_width=1,stroke_fill=(0,0,0,80))
                with NamedTemporaryFile(dir=source.parent,delete=False) as tmp:
                    path=Path(tmp.name)
                try:
                    image.save(path,"WEBP",quality=84 if small else 91)
                    if not target.exists():
                        path.replace(target)
                finally:
                    path.unlink(missing_ok=True)
        return FileResponse(target.open("rb"),content_type="image/webp")
    except FileNotFoundError:
        raise Http404
