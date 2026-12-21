"""Lifetime of a trusted loopback server. Never an authentication mechanism."""

import time
from typing import Literal

from pydantic import Field

from .actions import Input
from .store import ClosedAccount, now, require, stale, valid


class End(Input):
    current: int = Field(gt=0, strict=True)
    mode: Literal["here", "other", "elsewhere"]
    targets: list[int] = Field(default_factory=list, max_length=1000)
    confirm: str = Field(default="", max_length=320)


def start(db, actor, port):
    previous = db.execute("SELECT coalesce(max(id),0) FROM local_sessions "
                          "WHERE account=? AND port=? AND ended>0", (actor, port)).fetchone()[0]
    key = db.execute("INSERT INTO local_sessions(account,port,started) VALUES(?,?,?)",
                     (actor, port, now())).lastrowid
    return dict(id=key, port=port, epoch=previous)


def touch(store, client):
    """Coalesce frequent revision polls. Only advertise listeners that answered."""
    if store.next_contact > time.monotonic():
        return
    with store.connect(True) as db:
        if client["port"] and not store.next_contact:
            # A successful request proves this port is bound. A failed attempt
            # to launch another copy must never evict the actual listener.
            db.execute("DELETE FROM local_sessions WHERE account=? AND port=? AND id<? AND ended=0",
                       (store.identity[0], client["port"], client["id"]))
        db.execute("UPDATE local_sessions SET active=? WHERE id=?", (now(), client["id"]))
    store.next_contact = time.monotonic() + 15


def stop(store):
    try:
        with store.connect(True) as db:
            db.execute("DELETE FROM local_sessions WHERE id=? AND ended=0", (store.client_id,))
    except ClosedAccount:
        # A signed-out process no longer has database access.
        pass


def listing(db, actor, current):
    return [dict(row, here=row["id"] == current) for row in db.execute(
        "SELECT id,port,started,active FROM local_sessions WHERE account=? AND ended=0 "
        "AND (active>0 OR id=?) ORDER BY (id=?) DESC,active DESC,id DESC", (actor, current, current))]


def end(db, actor, current, request):
    if request.current != current:
        stale()
    ids = set(request.targets)
    if request.mode == "here":
        valid(not ids, "Sign out of this server separately.")
        ids = {current}
    else:
        require(actor == request.confirm, "Type your local account address to confirm.", 422)
        valid(ids and current not in ids and len(ids) == len(request.targets), "Choose other sessions.")
        peers = {item["id"] for item in listing(db, actor, current) if not item["here"]}
        if request.mode == "elsewhere":
            if ids != peers:
                stale()
        else:
            valid(len(ids) == 1, "Choose one other session.")
            if not ids <= peers:
                stale()
    for key in ids:
        row = db.execute("UPDATE local_sessions SET ended=? WHERE account=? AND id=? AND ended=0 RETURNING port",
                         (now(), actor, key)).fetchone()
        if not row:
            stale()
        db.execute("DELETE FROM local_sessions WHERE account=? AND port=? AND ended>0 AND id<?",
                   (actor, row["port"], key))
    return dict(here=current in ids, ended=len(ids))
