"""Shared pytest fixtures for the test suite."""

import asyncio
import contextlib

import pycares
import pytest
from homeassistant.core import HomeAssistant


@pytest.fixture(scope="session", autouse=True)
def _prewarm_pycares_shutdown_thread() -> None:
    """
    Start pycares' background channel-shutdown thread before any test runs.

    pycares >=4.9 (the fix for CVE-2025-48945, a Channel use-after-free) destroys
    DNS resolver Channels on a lazily-started, process-wide daemon thread
    ("_run_safe_shutdown_loop"). If that thread first spins up mid-suite (e.g.
    when a real aiohttp.TCPConnector/aiodns resolver is created in
    tests/test_connection_pool.py), pytest-homeassistant-custom-component's
    per-test thread-leak check flags it as a lingering thread and fails an
    unrelated test. Starting it here, once, before the first per-test
    before/after thread snapshot is taken, makes it invisible to that diff.
    """
    pycares.Channel()


@pytest.fixture(autouse=True)
async def setup_comp(hass: HomeAssistant) -> None:
    """Set up things to be run when tests are started."""
    await hass.async_block_till_done()


@pytest.fixture(autouse=True)
async def cleanup_timers(hass: HomeAssistant) -> None:
    """Clean up coordinator timers after each test."""
    yield

    current_task = asyncio.current_task()
    for task in asyncio.all_tasks():
        if task is not current_task and not task.done():
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task

    # ruff: noqa: SLF001
    for handle in hass.loop._scheduled:
        handle.cancel()

    await asyncio.sleep(0)
