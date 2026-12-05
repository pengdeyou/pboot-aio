## 5.0.0

- Import package renamed to ``pboot_web.aio``.

## 4.16.1

-   The pytest plugin's command line option is now ``--pboot-aio-mode`` and the
    ini key ``pboot_aio_mode``, instead of upstream's ``--anyio-mode`` /
    ``anyio_mode``. AnyIO's own pytest plugin registers the old names, and any
    project that merely depends on ``httpx`` ships ``anyio`` as well, so keeping
    them made ``pytest`` abort at startup with ``ValueError: option names
    {'--anyio-mode'} already added``. Fixture and marker names
    (``anyio_backend``, ``anyio_backend_name``, ``mark.anyio``) are unchanged,
    so no test needs editing.

## 4.16.0

-   Fork of AnyIO 4.16.0. The module lives at ``pboot_web.aio``; every public and
    internal absolute reference was rewritten, including the backend import in
    `_core/_eventloop.py` and the selector-thread imports in
    `_backends/_asyncio.py`.
-   ``typing_extensions`` is replaced by ``pboot_web.typing`` (the ``pboot-typing``
    distribution), which is byte-identical to typing_extensions 4.16.0.
-   ``exceptiongroup`` is gone: this fork requires Python 3.11 or newer, where
    exception groups are built in.
-   ``idna`` is now an extra (``pboot-aio[idna]``). It is only imported when a
    host name is not pure ASCII, so plain sockets need nothing extra.
-   The pytest plugin registers as ``pboot_aio`` and keeps the upstream fixture
    and marker names (``anyio_backend``, ``anyio_backend_name``, ...).

### Test status

The upstream suite runs unchanged against this fork: 4342 passed, 409 skipped
(5 xfailed). Eight tests fail on this machine and fail identically against
upstream AnyIO here — they all depend on signal delivery
(`open_signal_receiver`, a child process receiving `SIGTERM`, a child pytest
receiving `SIGINT`), verified with a side-by-side probe against `anyio` 4.16.0.
