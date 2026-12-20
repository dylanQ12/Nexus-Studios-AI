import re
from django.http import FileResponse, HttpResponse, StreamingHttpResponse


def chunks(file, remaining):
    while remaining:
        data=file.read(min(65536,remaining))
        if not data:
            break
        remaining-=len(data)
        yield data


def movie(request, file):
    size=file.size
    value=request.headers.get("Range","") if request.method=="GET" and "If-Range" not in request.headers else ""
    if not value:
        response=FileResponse(file.open("rb"),content_type="video/mp4")
    else:
        match=re.fullmatch(r"bytes=([0-9]{0,18})-([0-9]{0,18})",value)
        if not match or not any(match.groups()):
            return HttpResponse(status=416,headers={"Content-Range":f"bytes */{size}"})
        left,right=match.groups()
        start=int(left) if left else max(0,size-int(right))
        end=min(size-1,int(right)) if left and right else size-1
        if start>end:
            return HttpResponse(status=416,headers={"Content-Range":f"bytes */{size}"})
        handle=file.open("rb")
        handle.seek(start)
        response=StreamingHttpResponse(chunks(handle,end-start+1),status=206,content_type="video/mp4")
        response._resource_closers.append(handle.close)
        response["Content-Length"]=end-start+1
        response["Content-Range"]=f"bytes {start}-{end}/{size}"
    response["Accept-Ranges"]="bytes"
    return response
