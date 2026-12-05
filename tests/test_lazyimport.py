from __future__ import annotations

import json
import os
import platform
import subprocess
import sys
from pathlib import Path
from textwrap import dedent
from types import ModuleType

import pytest

import pboot_web.aio as anyio
import pboot_web.aio.abc
from pboot_web.aio._lazyimport import _build_lazy_map

DEPRECATIONS = {
    "pboot_web.aio.BrokenWorkerIntepreter": "pboot_web.aio.BrokenWorkerInterpreter",
    "pboot_web.aio.abc.CapacityLimiter": "pboot_web.aio.CapacityLimiter",
    "pboot_web.aio.abc.Condition": "pboot_web.aio.Condition",
    "pboot_web.aio.abc.Event": "pboot_web.aio.Event",
    "pboot_web.aio.abc.Lock": "pboot_web.aio.Lock",
    "pboot_web.aio.abc.Semaphore": "pboot_web.aio.Semaphore",
}
SUBMODULES = (
    "abc",
    "to_thread",
    "lowlevel",
    "from_thread",
    "functools",
    "itertools",
    "to_process",
    "to_interpreter",
)


@pytest.mark.network
@pytest.mark.timeout(60)
def test_sourceless_install(tmp_path: Path) -> None:
    """
    Test how importing the pboot_web.aio and pboot_web.aio.abc packages works in a sourceless (.py files
    compiled to .pyc and then removed) installation.
    """

    # Create a new virtualenv
    subprocess.run([sys.executable, "-m", "venv", tmp_path], check=True)
    if platform.system() == "Windows":
        interpreter_path = tmp_path / "scripts" / "python.exe"
    else:
        interpreter_path = tmp_path / "bin" / "python"

    assert interpreter_path.is_file()

    # Install this project into the virtualenv
    project_root = Path(__file__).parent.parent
    assert project_root.joinpath("src").is_dir()
    subprocess.run([interpreter_path, "-m", "pip", "install", project_root], check=True)

    # Find out the path to the site-packages directory
    process = subprocess.run(
        [
            interpreter_path,
            "-c",
            "import sysconfig; print(sysconfig.get_paths()['purelib'])",
        ],
        capture_output=True,
        check=True,
    )
    site_packages_path = Path(process.stdout.strip().decode("utf-8"))
    assert site_packages_path.is_dir()

    # Compile .py -> .pyc and then delete the original source file in the installed dir
    anyio_package_path = site_packages_path / "pboot" / "aio"
    assert anyio_package_path.is_dir()
    subprocess.run(
        [interpreter_path, "-m", "compileall", "-b", anyio_package_path], check=True
    )
    for root, _dirs, files in os.walk(anyio_package_path):
        for file in files:
            path = Path(root) / file
            if path.suffix == ".py":
                path.unlink(missing_ok=True)

    script = dedent(f"""\
    import json
    import sys
    import warnings

    import pboot_web.aio as anyio
    import pboot_web.aio.abc

    deprecated_items = {list(DEPRECATIONS)!r}
    deprecations = dict.fromkeys(deprecated_items, None)
    result = {{
        "deprecations": deprecations,
        "modulenames": {{
            "pboot_web.aio.sleep": anyio.sleep.__module__,
            "pboot_web.aio.CancelScope": anyio.CancelScope.__module__,
            "pboot_web.aio.abc.CancelScope": anyio.abc.CancelScope.__module__,
            "pboot_web.aio.abc.UDPSocket": anyio.abc.UDPSocket.__module__,
        }},
    }}

    for item in deprecated_items:
        module, name = item.rsplit(".", 1)
        with warnings.catch_warnings(record=True) as records:
            getattr(sys.modules[module], name)

        if records:
            warning = records[0].message
            replacement = str(warning).split()[-2]
            deprecations[item] = replacement

    json.dump(result, sys.stdout)
    """)

    # Collect the module names of sample functions and classes and make sure they have
    # been changed to the containing module (pboot_web.aio or pboot_web.aio.abc)
    # script_path = Path(__file__).parent / "samplescript.py"
    # assert script_path.is_file()
    process = subprocess.run(
        [interpreter_path, "-c", script],
        input=json.dumps(DEPRECATIONS).encode(),
        capture_output=True,
        check=True,
    )
    result = json.loads(process.stdout.decode("utf-8"))
    assert result["modulenames"] == {
        "pboot_web.aio.sleep": "pboot_web.aio",
        "pboot_web.aio.CancelScope": "pboot_web.aio",
        "pboot_web.aio.abc.CancelScope": "pboot_web.aio",
        "pboot_web.aio.abc.UDPSocket": "pboot_web.aio.abc",
    }
    assert result["deprecations"] == DEPRECATIONS


def test_build_lazy_map_without_module_file() -> None:
    """Test the eager fallback when a module has no __file__ attribute."""
    module = ModuleType("fileless_module")
    assert _build_lazy_map(module) == ({}, {}, [])


def test_submodule_access_without_direct_import() -> None:
    """
    Test that accessing an anyio submodule via attribute access, without having imported
    it directly, imports the submodule.
    """
    script = dedent(f"""\
    import json
    import sys
    import types

    import pboot_web.aio as anyio
    submodules = {SUBMODULES!r}
    result = {{}}
    for name in submodules:
        value = getattr(anyio, name)
        result[name] = isinstance(value, types.ModuleType)

    json.dump(result, sys.stdout)
    """)

    process = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True,
        check=True,
    )
    result = json.loads(process.stdout.decode("utf-8"))
    assert result == dict.fromkeys(SUBMODULES, True)


@pytest.mark.filterwarnings("ignore::DeprecationWarning")
def test_package_names() -> None:
    assert anyio.sleep.__module__ == "pboot_web.aio"
    assert anyio.CancelScope.__module__ == "pboot_web.aio"
    assert anyio.abc.CancelScope.__module__ == "pboot_web.aio"  # type: ignore[attr-defined]
    assert anyio.abc.UDPSocket.__module__ == "pboot_web.aio.abc"


def test_dir() -> None:
    assert "Event" in dir(anyio)
    assert "AsyncBackend" in dir(anyio.abc)


def test_deprecations() -> None:
    for old_name, new_name in DEPRECATIONS.items():
        module_name, attrname = old_name.rsplit(".", 1)
        with pytest.warns(DeprecationWarning):
            old_obj = getattr(sys.modules[module_name], attrname)

        module_name, attrname = new_name.rsplit(".", 1)
        new_obj = getattr(sys.modules[module_name], attrname)
        assert new_obj is old_obj
