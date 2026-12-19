import os
import json
import httpx

BASE = {"router":"https://openrouter.ai/api/v1", "studio":"http://127.0.0.1:1234/v1",
        "ollama":"http://127.0.0.1:11434/v1"}


def headers(provider):
    key = os.getenv({"router":"OPENROUTER_API_KEY", "studio":"LM_STUDIO_KEY","ollama":"OLLAMA_KEY"}[provider])
    if provider=="router" and not key:
        raise ValueError("missing key")
    return {"Authorization":"Bearer "+key} if key else {}


def discover(provider):
    with httpx.Client(timeout=7, trust_env=False, follow_redirects=False) as client:
        result = client.get(BASE[provider]+"/models", headers=headers(provider))
        result.raise_for_status()
        models=[]
        for item in result.json()["data"]:
            inputs=item.get("architecture",{}).get("input_modalities",[])
            params=item.get("supported_parameters",[])
            caps=[label for value,label in [("image","visión"),("file","archivos"),("reasoning","razonamiento")]
                  if value in inputs or value in params]
            models.append({"id":item["id"],"capabilities":caps})
        return models


class StreamError(Exception):
    pass


def explanation(exc):
    if isinstance(exc, StreamError):
        return str(exc)
    if isinstance(exc, httpx.TimeoutException) or isinstance(exc, TimeoutError):
        return "Tiempo agotado. Prueba con una tarea más corta."
    if isinstance(exc, httpx.HTTPStatusError):
        return {400:"El modelo rechazó los parámetros o el tamaño del mensaje.",
                401:"Clave no válida. Revisa la configuración del servidor.",
                402:"Crédito insuficiente o límite de la clave alcanzado.",
                403:"Permiso denegado. Revisa las restricciones de tu cuenta.",
                404:"No hay una ruta compatible con el modelo y la política de datos.",
                429:"Límite de solicitudes. Espera antes de volver a intentar.",
                503:"El proveedor está temporalmente ocupado."}.get(exc.response.status_code, "Error del proveedor.")
    return "Se interrumpió la respuesta. Comprueba la conexión y el modelo."


async def stream(engine, messages, usage):
    payload = dict(model=engine.model,messages=messages,stream=True,max_tokens=engine.max_tokens,
                   temperature=engine.temperature,top_p=engine.top_p)
    if engine.provider=="router":
        # Only compatible routes within OpenRouter. Never resend local chats remotely.
        payload["provider"]={"allow_fallbacks":True,"data_collection":"deny"}
        if engine.premium:
            payload.pop("temperature")
            payload.pop("top_p")
            payload.update(reasoning={"effort":getattr(engine,"effort","low"),"exclude":True},
                           provider={**payload["provider"],"require_parameters":True})
        payload["stream_options"]={"include_usage":True}
    async with httpx.AsyncClient(timeout=httpx.Timeout(150 if engine.premium else 65,connect=7,write=12,pool=5),trust_env=False,follow_redirects=False) as client:
        async with client.stream("POST", BASE[engine.provider]+"/chat/completions",
                                 headers=headers(engine.provider),json=payload) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if not line.startswith("data:"):
                    continue
                raw = line[5:].strip()
                if raw=="[DONE]":
                    if usage.get("_limited"):
                        raise StreamError("Se alcanzó el límite de la respuesta. Divide el encargo en partes.")
                    return
                if not raw:
                    continue
                event=json.loads(raw)
                if event.get("error"):
                    raise ValueError("provider error")
                stats=event.get("usage")
                if isinstance(stats,dict):
                    usage.update({k:stats[k] for k in ("cost","prompt_tokens","completion_tokens") if k in stats})
                for choice in event.get("choices",[]):
                    reason = choice.get("finish_reason")
                    if reason in ("error", "content_filter"):
                        raise StreamError("El proveedor no pudo completar la generación.")
                    chunk=choice.get("delta",{}).get("content")
                    if isinstance(chunk,str) and chunk:
                        yield chunk
                    if reason == "length":
                        usage["_limited"] = True
    raise ValueError("interrupted stream")
