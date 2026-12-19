"""Generación y contabilidad de turnos fuera de la transacción HTTP."""
import asyncio
import json
import time
from decimal import Decimal
from functools import wraps

from asgiref.sync import sync_to_async
from django.db import connections, transaction
from apps.ai import providers
from .models import Turn, Usage
from .rendering import render_answer


def event(kind, **data):
    return "data: "+json.dumps(dict(kind=kind,**data),ensure_ascii=False)+"\n\n"


def close_worker_db(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        finally:
            connections.close_all()
    return wrapped


@close_worker_db
@transaction.atomic
def finish(turn, text, state, meta, user_id, engine, prompt, started):
    if turn:
        Turn.objects.filter(pk=turn.pk).update(answer=text,status=state)
    if not engine:
        return "Información del estudio"
    measured=all(type(meta.get(k)) is int and 0<=meta[k]<10**8 for k in ("prompt_tokens","completion_tokens"))
    inp=meta["prompt_tokens"] if measured else (len(prompt)+3)//4
    out=meta["completion_tokens"] if measured else (len(text)+3)//4
    cost=None
    origin="Local" if engine.provider!="router" else "Sin dato"
    if engine.provider=="router":
        if type(meta.get("cost")) in (int,float) and 0<=meta["cost"]<10**7:
            cost=Decimal(str(meta["cost"]))
            origin="Reportado"
        elif engine.input_rate is not None and engine.output_rate is not None:
            cost=(engine.input_rate*inp+engine.output_rate*out)/1000000
            origin="Estimado"
    Usage.objects.create(user_id=user_id,provider=engine.provider,model=engine.model,status=state,
                         latency_ms=int((time.monotonic()-started)*1000),input_tokens=inp,
                         output_tokens=out,estimated=not measured,cost=cost,cost_source=origin)
    price=f" · USD {cost:.7f} ({origin.lower()})" if cost is not None else (" · Local" if origin=="Local" else " · Costo desconocido")
    return f"{'' if measured else '≈ '}{inp} entrada · {out} salida"+price


async def generate(thread_id, turn, user_id, question, engine, messages, result, show_usage=False):
    started=time.monotonic()
    text=""
    state="interrupted"
    meta={}
    notice=""
    try:
        yield event("start",id=thread_id,pk=turn.pk if turn else None,engine=engine.pk if engine else None,model=(engine.label if engine else "Datos del estudio") if show_usage else "")
        if engine:
            async with asyncio.timeout(300 if engine.premium else 150):
                async for delta in providers.stream(engine,messages,meta):
                    delta.encode("utf-8")
                    if "\x00" in delta:
                        raise ValueError("invalid content")
                    if len(text)+len(delta)>48000:
                        raise ValueError("output limit")
                    text+=delta
                    yield event("text",value=delta)
            if not text.strip():
                raise ValueError("no content")
        else:
            text=result
            yield event("text",value=text)
        state="done"
    except Exception as exc:
        notice=providers.explanation(exc) if show_usage else "No pude completar la respuesta. Inténtalo más tarde."
        state="failed"
    finally:
        metrics=await asyncio.shield(sync_to_async(finish,thread_sensitive=False)(
            turn,text,state,meta,user_id,engine,"".join(m["content"] for m in messages),started))
    yield event("end",status=state,notice=notice,html=render_answer(text,bool(engine)),**({"metrics":metrics} if show_usage else {}))


def sync_iter(iterator):
    with asyncio.Runner() as runner:
        try:
            while True:
                try:
                    yield runner.run(anext(iterator))
                except StopAsyncIteration:
                    break
        finally:
            runner.run(iterator.aclose())
