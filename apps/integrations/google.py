import base64
import hashlib
import os
import re
import secrets
import time
from datetime import timedelta
from urllib.parse import quote, urlencode

import httpx
from cryptography.fernet import Fernet
from django.core.exceptions import ImproperlyConfigured

API = "https://www.googleapis.com"
CAL = API + "/calendar/v3/calendars"
FILES = API + "/drive/v3/files"
TOKEN = "https://oauth2.googleapis.com/token"
DRIVE = API + "/auth/drive.file"
AGENDA = API + "/auth/calendar.app.created"


def config():
    client = os.getenv("NEXUS_GOOGLE_ID")
    secret = os.getenv("NEXUS_GOOGLE_SECRET")
    key = os.getenv("NEXUS_GOOGLE_KEY")
    if not (client and secret and key):
        raise ImproperlyConfigured
    return dict(client_id=client,client_secret=secret), Fernet(key)


def callback():
    return os.getenv("NEXUS_GOOGLE_CALLBACK","http://127.0.0.1:8000/google/retorno/")


def start(request, scopes):
    credentials,_ = config()
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    request.session["google_flow"] = dict(state=state,verifier=verifier,scopes=scopes,
                                           user=request.user.pk,expires=time.time()+600)
    return "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(dict(
        client_id=credentials["client_id"],redirect_uri=callback(),response_type="code",
        scope=" ".join(scopes),state=state,access_type="offline",prompt="consent select_account",
        code_challenge=challenge,code_challenge_method="S256"))


def call(method,url,token=None,**kwargs):
    headers = {"Authorization":"Bearer "+token} if token else {}
    response = httpx.request(method,url,headers=headers,timeout=12,trust_env=False,
                             follow_redirects=False,**kwargs)
    response.raise_for_status()
    return response.json() if response.content else {}


def exchange(code, flow):
    auth,cipher = config()
    data = call("POST",TOKEN,data=dict(auth,code=code,code_verifier=flow["verifier"],
                grant_type="authorization_code",redirect_uri=callback()))
    scopes = set(data["scope"].split()).intersection(flow["scopes"])
    if not scopes or not data.get("refresh_token"):
        raise ValueError
    return dict(secret=cipher.encrypt(data["refresh_token"].encode()),
                drive=DRIVE in scopes,agenda=AGENDA in scopes)


def refresh(conn):
    auth,cipher = config()
    data = call("POST",TOKEN,data=dict(auth,grant_type="refresh_token",
                refresh_token=cipher.decrypt(bytes(conn.secret)).decode()))
    if data.get("refresh_token"):
        conn.secret = cipher.encrypt(data["refresh_token"].encode())
        conn.save(update_fields=["secret"])
    return data["access_token"]


def revoke(conn):
    _,cipher = config()
    call("POST","https://oauth2.googleapis.com/revoke",
         data={"token":cipher.decrypt(bytes(conn.secret)).decode()})


def folder(token, link):
    if not link.folder:
        link.folder = call("GET",FILES+"/generateIds",token,params={"count":1,"space":"drive"})["ids"][0]
        if not re.fullmatch("[a-zA-Z0-9_-]{1,256}",link.folder):
            raise ValueError
        link.save(update_fields=["folder"])
    payload = {"id":link.folder,"name":"Nexus · "+link.project.title,
               "mimeType":"application/vnd.google-apps.folder"}
    try:
        call("POST",FILES,token,json=payload)
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code != 409:
            raise
        existing = call("GET",FILES+"/"+link.folder,token,params={"fields":"mimeType,trashed"})
        if existing.get("trashed") or existing["mimeType"] != payload["mimeType"]:
            raise ValueError
    link.ready = True
    link.save(update_fields=["ready"])


def schedule(token, conn, link, kind, date):
    if not conn.calendar:
        conn.calendar = call("POST",CAL,token,json={"summary":"Nexus Studios",
                             "timeZone":"America/Guayaquil"})["id"]
        conn.save(update_fields=["calendar"])
    endpoint = CAL+"/"+quote(conn.calendar,safe="")+"/events"
    event_id = hashlib.sha256(f"{link.project_id}:{kind}".encode()).hexdigest()
    title = "Evento" if kind=="event" else "Entrega prevista"
    data = {"summary":title+" · "+link.project.title,"visibility":"private",
            "start":{"date":date.isoformat()},"end":{"date":(date+timedelta(days=1)).isoformat()}}
    try:
        call("POST",endpoint,token,json=dict(data,id=event_id))
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code != 409:
            raise
        call("PATCH",endpoint+"/"+event_id,token,json=data)
    setattr(link,kind,date)
    link.save(update_fields=[kind])
