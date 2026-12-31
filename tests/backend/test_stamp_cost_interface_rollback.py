# SPDX-License-Identifier: 0BSD

"""References for settings stamp restore and interface enable rollback."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import LXMF
import pytest

from meshchatx.meshchat import ReticulumMeshChat
from meshchatx.src.backend.meshchat_utils import (
    highest_stamp_cost,
    stamp_cost_is_usable,
)


@pytest.mark.parametrize("cost", [0, 8])
@pytest.mark.asyncio
async def test_blocking_strangers_leaves_the_stamp_cost_alone(cost):
    """LXMF refuses the old cost of 254, and then nobody at all could be received."""
    app = MagicMock(spec=ReticulumMeshChat)
    app.config = MagicMock()
    app.config.lxmf_inbound_stamp_cost.get.return_value = cost
    app._parse_bool = staticmethod(ReticulumMeshChat._parse_bool)
    app.sync_telephone_call_policy = MagicMock()
    app.send_config_to_websocket_clients = AsyncMock()
    app.send_active_sessions_to_websocket_clients = AsyncMock()

    await ReticulumMeshChat.update_config(app, {"block_all_from_strangers": True})

    app.config.block_all_from_strangers.set.assert_called_once_with(True)
    app.config.lxmf_inbound_stamp_cost.set.assert_not_called()


def test_only_costs_that_lxmf_accepts_are_usable():
    router = LXMF.LXMRouter.__new__(LXMF.LXMRouter)
    destination = MagicMock()
    router.delivery_destinations = {b"x": destination}
    for cost in (0, 8, highest_stamp_cost(), highest_stamp_cost() + 1, 254):
        accepted = router.set_inbound_stamp_cost(b"x", cost)
        assert stamp_cost_is_usable(cost) is accepted


def test_enable_disable_pass_rollback_interfaces():
    src = Path("meshchatx/src/backend/http/routes/interfaces.py").read_text(
        encoding="utf-8",
    )
    enable_idx = src.index("async def reticulum_interfaces_enable")
    disable_idx = src.index("async def reticulum_interfaces_disable")
    delete_idx = src.index("async def reticulum_interfaces_delete")
    enable_body = src[enable_idx:disable_idx]
    disable_body = src[disable_idx:delete_idx]
    assert "rollback_interfaces=interfaces_before_write" in enable_body
    assert "rollback_interfaces=interfaces_before_write" in disable_body
    assert "_get_interfaces_snapshot()" in enable_body
    assert "_get_interfaces_snapshot()" in disable_body


def test_discovery_patch_reports_reload_failure():
    src = Path(
        "meshchatx/src/backend/http/routes/reticulum_instance.py",
    ).read_text(encoding="utf-8")
    patch_idx = src.index("async def reticulum_discovery_patch")
    next_idx = src.index("async def reticulum_discovered_interfaces")
    body = src[patch_idx:next_idx]
    assert "RNS reload failed" in body
    # http_unexpected is the centralized 500 helper. The route reports the
    # reload failure through it rather than an inline status=500.
    assert "http_unexpected" in body


def test_interface_stats_replace_map():
    src = Path(
        "meshchatx/src/frontend/components/interfaces/useInterfacesPage.js",
    ).read_text(encoding="utf-8")
    assert "interfaceStats.value = nextStats" in src
    assert "const nextStats = {}" in src
