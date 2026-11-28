"""Lets tests be written as `async def` without installing another plugin."""

import asyncio
import inspect
import os

import pytest

# Tests never download or load a real speaker model (individual tests build their own fake one).
os.environ.setdefault("SPEAKER_VERIFICATION", "off")
# ... and never reach the map services: every ride in a test uses the demo route unless the test gives it a fake finder.
os.environ.setdefault("PLACES_LOOKUP", "off")


@pytest.hookimpl(tryfirst=True)
def pytest_pyfunc_call(pyfuncitem):
    if inspect.iscoroutinefunction(pyfuncitem.obj):
        funcargs = pyfuncitem.funcargs
        args = {name: funcargs[name] for name in pyfuncitem._fixtureinfo.argnames}
        asyncio.run(pyfuncitem.obj(**args))
        return True
    return None
