"""HTTP boundary. The grader and browser share the same durable conversation service."""

import secrets
from datetime import timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import delete, select

from . import desk, dialogue, operations, policy, tms
from .config import digest, reveal, settings
from .db import Case, Contact, Grant, Operation, audit, now, transaction
from .language import LANGS, say

api = APIRouter(prefix="/api")


class Form(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Start(Form):
    awb: str = Field(min_length=1, max_length=80)
    tms_api_key: SecretStr = Field(min_length=1, max_length=512)


class Text(Form):
    text: str = Field(min_length=1, max_length=1500)


class Demo(Form):
    reason: str
    locale: str = "auto"


class BrowserAction(Form):
    request_id: UUID
    version: int = Field(ge=1)


class Message(BrowserAction, Text):
    pass


class Selection(BrowserAction):
    date: str
    slot: str
    policy_version: str


class Decision(BrowserAction):
    revision: int
    decision: Literal["confirm", "revise"]


class Language(BrowserAction):
    locale: str


class Stop(Form):
    request_id: UUID


class Login(Form):
    password: SecretStr


class Manage(Form):
    version: int
    reply: str | None = None


def grant(tenant, purpose, cid=None, response=None):
    token = secrets.token_urlsafe(32)
    hours = 24 if purpose == "eval" else 8
    with transaction() as s:
        s.add(
            Grant(
                tenant=tenant,
                case_id=cid,
                purpose=purpose,
                token_ref=digest("grant", token),
                expires=now() + timedelta(hours=hours),
            )
        )
    if response is not None:
        response.set_cookie(
            "ndr_" + purpose,
            token,
            secure=settings.secure_cookies,
            httponly=True,
            samesite="strict",
            max_age=3600 * hours,
        )
    return token


def access(purpose, token):
    with transaction() as s:
        g = s.scalar(
            select(Grant).where(
                Grant.purpose == purpose, Grant.token_ref == digest("grant", token), Grant.expires > now()
            )
        )
        if not g:
            raise tms.Problem("SESSION_REQUIRED", 404 if purpose == "eval" else 401)
        return g


def user(req, purpose="chat"):
    g = access(purpose, req.cookies.get("ndr_" + purpose, ""))
    if purpose == "chat" and req.method != "GET" and req.headers.get("x-case") != g.case_id:
        raise tms.Problem("CASE_CHANGED", 409)
    return g


def output(lines):
    return {"messages": [{"text": line} for line in lines]}


@api.post("/eval/conversations")
def evaluate(data: Start):
    if not settings.eval_enabled:
        raise tms.Problem("DISABLED", 404)
    t = tms.tenant_for(data.tms_api_key.get_secret_value(), "eval")
    cid, lines = dialogue.start(t, data.awb)
    return {"conversation_id": grant(t, "eval", cid), **output(lines)}


@api.post("/eval/conversations/{id}/messages")
def deliver(id: str, data: Text):
    if not settings.eval_enabled:
        raise tms.Problem("DISABLED", 404)
    g = access("eval", id)
    return output(dialogue.turn(g.tenant, g.case_id, data.text))


def view(g, after=0):
    with transaction() as s:
        c = desk.load_case(s, g.tenant, g.case_id, True)
        if not c.viewed:
            c.viewed = now()
        obj = desk.card(c, now(), bool(s.get(Contact, c.contact).suppressed))
        obj.update(
            messages=dialogue.messages(s, c, after), manual=c.manual, revision=c.revision, server_now=now()
        )
        if obj["state"] == "confirm" and c.draft:
            d = reveal(c.draft)
            obj["proposal"] = dialogue.summary(c.language, d["action"], d["payload"])
        return obj


@api.post("/demo/session")
def launch(data: Demo, response: Response):
    if data.reason not in tms.REASONS or data.locale not in (*LANGS, "auto"):
        raise tms.Problem("UNKNOWN_SCENARIO", 422)
    t = desk.demo()
    # Only a server-selected synthetic case can be claimed by a browser.
    for attempt in range(2):
        with transaction() as s:
            c = s.scalar(
                select(Case)
                .join(Contact, Contact.id == Case.contact)
                .where(
                    Case.tenant == t,
                    Case.reason == data.reason,
                    Case.state == "collect",
                    Case.viewed.is_(None),
                    Case.replied.is_(None),
                    Case.owner.is_(None),
                    Contact.suppressed.is_(None),
                )
                .order_by(Case.attempted.desc())
                .limit(1)
                .with_for_update(skip_locked=True, of=Case)
            )
            if c:
                c.viewed = now()
                if data.locale != "auto":
                    c.language = data.locale
                    c.manual = True
                    if c.posted:
                        # Keep the original opener in the audit stream.
                        translated = say(c.language, dialogue.OPENERS[c.reason])
                        if dialogue.messages(s, c)[0]["text"] != translated:
                            dialogue.publish(s, c, translated, "translation")
                dialogue.open_chat(s, c)
                cid = c.id
                break
        if not attempt:
            desk.sweep(t)
    else:
        raise tms.Problem("NO_FRESH_CASE", 409)
    token = grant(t, "chat", cid, response)
    return view(access("chat", token))


@api.get("/chat")
def chat(request: Request, after_seq: int = Query(0, ge=0)):
    return view(user(request), after_seq)


@api.get("/chat/slots")
def slots(request: Request):
    user(request)
    today = policy.today()
    return {"server_now": now(), "policy_version": today.isoformat(), "days": policy.slots(today)}


@api.post("/chat/messages")
def message(request: Request, data: Message):
    g = user(request)
    dialogue.turn(g.tenant, g.case_id, data.text, version=data.version, request_id=str(data.request_id))
    return view(g)


@api.post("/chat/selection")
def select_slot(request: Request, data: Selection):
    g = user(request)
    payload = {"date": data.date, "slot": data.slot}
    if data.policy_version != policy.today().isoformat() or not policy.valid_target("reattempt", payload):
        raise tms.Problem("INVALID_SLOT", 422)
    dialogue.turn(
        g.tenant,
        g.case_id,
        data.date + " " + data.slot,
        version=data.version,
        request_id=str(data.request_id),
        selection=payload,
    )
    return view(g)


@api.post("/chat/decision")
def decide(request: Request, data: Decision):
    g = user(request)
    dialogue.turn(
        g.tenant,
        g.case_id,
        data.decision,
        version=data.version,
        revision=data.revision,
        request_id=str(data.request_id),
    )
    return view(g)


@api.post("/chat/help")
def help_desk(request: Request, data: BrowserAction):
    g = user(request)
    dialogue.turn(g.tenant, g.case_id, "human", version=data.version, request_id=str(data.request_id))
    return view(g)


@api.post("/chat/stop")
def stop(request: Request, data: Stop):
    g = user(request)
    dialogue.turn(g.tenant, g.case_id, "STOP", request_id=str(data.request_id))
    return view(g)


@api.post("/chat/language")
def language(request: Request, data: Language):
    g = user(request)
    if data.locale not in ("auto", *LANGS):
        raise tms.Problem("UNKNOWN_LOCALE", 422)
    with transaction() as s:
        c = desk.load_case(s, g.tenant, g.case_id, True)
        if c.version != data.version:
            raise tms.Problem("STALE_VIEW", 409)
        c.manual = data.locale != "auto"
        if c.manual:
            c.language = data.locale
        audit(s, c, "language_selected", data.locale)
    return view(g)


@api.post("/ops/session")
def login(data: Login, response: Response):
    if not secrets.compare_digest(
        data.password.get_secret_value().encode(), settings.ops_password.get_secret_value().encode()
    ):
        raise tms.Problem("LOGIN_FAILED", 401)
    grant(desk.demo(), "ops", response=response)
    return {"role": "demo_operator"}


@api.delete("/ops/session")
def logout(request: Request, response: Response):
    g = user(request, "ops")
    with transaction() as s:
        s.execute(delete(Grant).where(Grant.id == g.id))
    response.delete_cookie("ndr_ops")
    return {"signed_out": True}


@api.get("/ops/cases")
def cases(
    request: Request,
    reason: str | None = None,
    state: str | None = None,
    urgency: str | None = None,
    locale: str | None = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(25, ge=1, le=100),
    suffix: str | None = Query(None, max_length=4),
):
    return desk.queue(user(request, "ops").tenant, reason, state, urgency, locale, offset, limit, suffix)


@api.get("/ops/metrics")
def metrics(request: Request):
    return desk.metrics(user(request, "ops").tenant)


@api.get("/ops/cases/{cid}")
def detail(request: Request, cid: str):
    g = user(request, "ops")
    return desk.detail(g.tenant, cid, g.id)


@api.post("/ops/cases/{cid}/{action}")
def manage(request: Request, cid: str, action: Literal["claim", "release", "reply"], data: Manage):
    g = user(request, "ops")
    return desk.manage(g.tenant, cid, g.id, action, data.version, data.reply)


@api.post("/ops/operations/{oid}/verify")
def verify(request: Request, oid: str):
    g = user(request, "ops")
    with transaction() as s:
        op = s.scalar(select(Operation).filter_by(tenant=g.tenant, id=oid))
        if not op or op.state not in ("UNKNOWN", "REVIEW"):
            raise tms.Problem("NOT_REVIEWABLE", 409)
    return {"state": operations.execute(oid, verify_only=True)}
