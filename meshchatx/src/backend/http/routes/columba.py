# SPDX-License-Identifier: MPL-2.0
"""HTTP routes for group chats and team roles."""

from __future__ import annotations

import asyncio
import base64
import binascii
import functools
import re

from aiohttp import web

from meshchatx.src.backend.columba.group_service import (
    MAX_ATTACHMENT_BYTES,
    GroupError,
)
from meshchatx.src.backend.constants import API_V1_PREFIX
from meshchatx.src.backend.http.errors import (
    http_bad_request,
    http_not_found,
    http_payload_too_large,
)
from meshchatx.src.backend.http.uploads import (
    PayloadTooLargeError,
    read_json_limited,
)

# A recording arrives as uncompressed audio and is made smaller here.
MAX_RECORDING_BYTES = 64 * 1024 * 1024

# Only plain picture types are shown in the page. Anything else is a download.
PICTURES = {"png", "jpg", "jpeg", "gif", "webp", "bmp", "avif"}


def _handler(max_bytes=64 * 1024):
    """Turn a body reading function into a route that explains what went wrong."""

    def wrap(work):
        @functools.wraps(work)
        async def route(request):
            data = {}
            if request.can_read_body:
                try:
                    data = await read_json_limited(request, max_bytes)
                except PayloadTooLargeError:
                    return http_payload_too_large()
                except ValueError:
                    return http_bad_request("That request could not be read")
            try:
                # Database and radio work, so not on the web server's own loop.
                result = await asyncio.to_thread(work, request, data)
            except GroupError as exc:
                return http_bad_request(str(exc))
            if isinstance(result, web.StreamResponse):
                return result
            return web.json_response(result or {"message": "ok"})

        return route

    return wrap


def _attachment(data):
    raw = data.get("attachment")
    if not raw:
        return None
    try:
        body = base64.b64decode(raw["data"], validate=True)
        kind, meta = str(raw["kind"]), str(raw.get("meta") or "")
    except (KeyError, TypeError, binascii.Error) as exc:
        raise GroupError("That attachment could not be read") from exc
    return kind, meta, body


def register_columba_routes(routes, app):
    def groups():
        ctx = app.current_context
        service = getattr(ctx, "columba_groups", None)
        if service is None:
            raise GroupError("Still starting. Try again in a moment")
        return service

    @routes.get(API_V1_PREFIX + "/columba/groups")
    @_handler()
    def groups_list(request, data):
        return {"groups": groups().summaries()}

    @routes.get(API_V1_PREFIX + "/columba/people")
    @_handler()
    def people(request, data):
        config = app.current_context.config
        return {
            "people": groups().people(),
            "current_relay": (
                config.lxmf_preferred_propagation_node_destination_hash.get() or ""
            ),
        }

    @routes.get(API_V1_PREFIX + "/columba/location")
    @_handler()
    def location(request, data):
        return groups().location.status()

    @routes.post(API_V1_PREFIX + "/columba/groups")
    @_handler()
    def groups_create(request, data):
        members = data.get("members")
        if not isinstance(members, list):
            raise GroupError("Pick at least one person")
        return {
            "id": groups().create(
                str(data.get("name") or ""),
                members,
                str(data.get("relay_mode") or ""),
                str(data.get("relay_server") or ""),
            )
        }

    @routes.get(API_V1_PREFIX + "/columba/groups/{group_id}")
    @_handler()
    def group_detail(request, data):
        return groups().detail(request.match_info["group_id"])

    @routes.delete(API_V1_PREFIX + "/columba/groups/{group_id}")
    @_handler()
    def group_delete(request, data):
        groups().delete(request.match_info["group_id"])

    @routes.post(API_V1_PREFIX + "/columba/groups/{group_id}/messages")
    @_handler(MAX_RECORDING_BYTES)
    def group_send(request, data):
        attachment = _attachment(data)
        if (
            attachment
            and attachment[0] != "audio"
            and len(attachment[2]) > MAX_ATTACHMENT_BYTES
        ):
            raise GroupError("That attachment is too large. The most is 1 MB")
        return {
            "id": groups().send(
                request.match_info["group_id"],
                str(data.get("text") or ""),
                attachment,
            )
        }

    @routes.post(
        API_V1_PREFIX + "/columba/groups/{group_id}/messages/{message_id}/react"
    )
    @_handler()
    def group_react(request, data):
        groups().react(
            request.match_info["group_id"],
            request.match_info["message_id"],
            str(data.get("emoji") or ""),
        )

    @routes.post(
        API_V1_PREFIX + "/columba/groups/{group_id}/messages/{message_id}/resend"
    )
    @_handler()
    def group_resend(request, data):
        groups().resend(request.match_info["message_id"])

    @routes.get(API_V1_PREFIX + "/columba/groups/files/{message_id}/{position}")
    @_handler()
    def group_file(request, data):
        position = request.match_info["position"]
        found = (
            groups().file(request.match_info["message_id"], int(position))
            if position.isdigit()
            else None
        )
        if found is None:
            return http_not_found("That file is not here")
        kind, meta = found["kind"], found["meta"]
        headers = {"X-Content-Type-Options": "nosniff"}
        if kind == "image" and meta.lower() in PICTURES:
            subtype = {"jpg": "jpeg"}.get(meta.lower(), meta.lower())
            content_type = f"image/{subtype}"
        elif kind == "audio" and found["data"][:4] == b"OggS":
            content_type = "audio/ogg"
        else:
            content_type = "application/octet-stream"
            name = re.sub(r"[^\w. -]", "_", meta)[:120] or "file"
            headers["Content-Disposition"] = "attachment; filename*=UTF-8''" + _percent(
                name
            )
        return web.Response(
            body=found["data"], content_type=content_type, headers=headers
        )

    @routes.post(API_V1_PREFIX + "/columba/groups/{group_id}/{action}")
    @_handler()
    def group_action(request, data):
        service = groups()
        group_id = request.match_info["group_id"]
        action = request.match_info["action"]
        if action == "share-location":
            service.location.share(group_id, str(data.get("duration") or ""))
        elif action == "stop-location":
            service.location.stop(group_id)
        elif action == "accept":
            service.accept(group_id)
        elif action == "leave":
            service.leave(group_id)
        elif action == "read":
            service.mark_read(group_id)
        elif action == "follow-relay":
            service.follow_relay(group_id)
        elif action == "relay":
            service.set_relay(
                group_id, str(data.get("mode") or ""), str(data.get("server") or "")
            )
        elif action == "customise":
            icon = data.get("icon")
            service.customise(
                group_id,
                str(data.get("name") or ""),
                icon if isinstance(icon, dict) else None,
            )
        elif action == "add-member":
            service.add_member(group_id, str(data.get("hash") or ""))
        elif action == "remove-member":
            service.remove_member(group_id, str(data.get("hash") or ""))
        else:
            return http_not_found("Unknown action")
        return None

    def team():
        groups()
        return app.current_context.columba_team

    @routes.get(API_V1_PREFIX + "/columba/team")
    @_handler()
    def team_overview(request, data):
        return team().overview()

    @routes.post(API_V1_PREFIX + "/columba/team/{action}")
    @_handler()
    def team_action(request, data):
        service = team()
        action = request.match_info["action"]
        member = str(data.get("hash") or "")
        if action == "mode":
            service.set_mode(str(data.get("mode") or ""))
        elif action == "enrol":
            service.enrol(member)
        elif action == "leave":
            service.leave(str(data.get("pin") or ""))
        elif action == "connect-radio":
            service.connect_radio(str(data.get("port") or ""))
        elif action == "confirm":
            service.confirm(member)
        elif action == "ask":
            service.ask(member)
        elif action == "remove":
            service.remove(member)
        elif action == "control":
            service.control(member, data.get("ops", []), data.get("settings", {}))
        elif action == "push":
            typed = data.get("config")
            return {"sent": service.push(typed if isinstance(typed, dict) else None)}
        else:
            return http_not_found("Unknown action")
        return None


def _percent(name: str) -> str:
    from urllib.parse import quote

    return quote(name, safe="")


__all__ = ["register_columba_routes"]
