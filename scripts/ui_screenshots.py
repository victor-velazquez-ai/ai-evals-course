"""Captura las UIs reales de Langfuse y LangSmith con el Edge instalado vía CDP.

No dibuja una interfaz propia ni descarga navegador. Edge corre `--headless=new`
con el perfil persistente ya autenticado; cada página se abre por Chrome DevTools
Protocol, se espera ~15 s de reloj real y se guarda `Page.captureScreenshot`.
`--screenshot` de Edge dejaba en blanco las páginas compare de LangSmith.

Langfuse fija la comparación con `&c=<run>` contra el run canónico de la otra
versión; sin ese parámetro la UI autoselecciona un run parcial anterior.

Captura (fuera del sandbox; websockets solo para este script):
  uv run --no-project --with websockets python scripts/ui_screenshots.py
Solo registrar los comandos (lo usa capture_all.py):
  python scripts/ui_screenshots.py --print-only
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import os
import subprocess
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Edge instalado y un perfil ya autenticado en Langfuse y LangSmith (solo Windows).
# COURSE_EDGE y COURSE_EDGE_PROFILE los cambian; el perfil por defecto vive en .cache/.
EDGE = Path(
    os.getenv("COURSE_EDGE")
    or r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
)
PROFILE = Path(os.getenv("COURSE_EDGE_PROFILE") or ROOT / ".cache" / "edge-profile")
PORT = 9334
WAIT_SECONDS = 15


def jobs_from_export(report: dict) -> list[dict]:
    jobs = []
    langfuse = {run["version"]: run for run in report.get("langfuse", {}).get("runs", [])}
    for version, other in (("v1", "v2"), ("v2", "v1")):
        if version in langfuse:
            url = langfuse[version].get("experiment_url") or langfuse[version]["dataset_run_url"]
            if other in langfuse:
                url += "&c=" + langfuse[other]["dataset_run_id"]
            jobs.append({"name": f"langfuse-{version}", "url": url})
    for run in report.get("langsmith", {}).get("runs", []):
        jobs.append({"name": f"langsmith-{run['version']}", "url": run["experiment_url"]})
    return jobs


def edge_argv() -> list[str]:
    return [
        str(EDGE),
        "--headless=new",
        f"--remote-debugging-port={PORT}",
        f"--user-data-dir={PROFILE}",
        "--window-size=1920,1080",
        "--no-first-run",
        "--no-default-browser-check",
        "about:blank",
    ]


def _http(path: str, method: str = "GET") -> bytes:
    request = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", method=method)
    with urllib.request.urlopen(request, timeout=5) as response:
        return response.read()


async def _capture(job: dict, output: Path) -> dict:
    import websockets

    target = json.loads(_http("/json/new?" + urllib.parse.quote("about:blank", safe=""), "PUT"))
    async with websockets.connect(target["webSocketDebuggerUrl"], max_size=64 * 1024 * 1024) as ws:
        counter = 0

        async def send(method: str, params: dict | None = None) -> dict:
            nonlocal counter
            counter += 1
            await ws.send(json.dumps({"id": counter, "method": method, "params": params or {}}))
            while True:
                reply = json.loads(await ws.recv())
                if reply.get("id") == counter:
                    if "error" in reply:
                        raise RuntimeError(f"{method}: {reply['error']}")
                    return reply.get("result", {})

        async def evaluate(expression: str):
            result = await send(
                "Runtime.evaluate", {"expression": expression, "returnByValue": True}
            )
            return result.get("result", {}).get("value")

        await send("Page.enable")
        await send(
            "Emulation.setDeviceMetricsOverride",
            {"width": 1920, "height": 1080, "deviceScaleFactor": 1, "mobile": False},
        )
        await send("Page.navigate", {"url": job["url"]})
        await asyncio.sleep(WAIT_SECONDS)
        meta = {
            "name": job["name"],
            "requested_url": job["url"],
            "final_url": await evaluate("location.href"),
            "title": await evaluate("document.title"),
            "visible_text_head": await evaluate(
                "document.body ? document.body.innerText.slice(0, 1500) : ''"
            ),
            "wait_seconds": WAIT_SECONDS,
            "captured_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "method": "Edge --headless=new + CDP Page.captureScreenshot",
        }
        shot = await send("Page.captureScreenshot", {"format": "png"})
        (output / f"{job['name']}.png").write_bytes(base64.b64decode(shot["data"]))
        (output / f"{job['name']}.cdp.json").write_text(
            json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
        )
    try:
        _http(f"/json/close/{target['id']}")
    except Exception:
        pass
    return meta


async def _run(jobs: list[dict], output: Path) -> None:
    edge = subprocess.Popen(edge_argv())
    try:
        for _ in range(60):
            try:
                _http("/json/version")
                break
            except Exception:
                time.sleep(0.5)
        else:
            raise RuntimeError("Edge no abrió el puerto de depuración")
        for job in jobs:
            meta = await _capture(job, output)
            print(f"{meta['name']}: {meta['title']} · {meta['final_url']}")
    finally:
        edge.terminate()
        try:
            edge.wait(timeout=15)
        except subprocess.TimeoutExpired:
            edge.kill()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--export", type=Path, default=ROOT / "artifacts/vendors/vendor-export.json"
    )
    parser.add_argument("--output-dir", type=Path, default=ROOT / "artifacts/captures/ev-7-1")
    parser.add_argument("--print-only", action="store_true")
    args = parser.parse_args()
    report = json.loads(args.export.read_text(encoding="utf-8"))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    jobs = jobs_from_export(report)
    commands = {
        "method": "Edge --headless=new + Chrome DevTools Protocol Page.captureScreenshot",
        "edge_argv": edge_argv(),
        "wait_seconds_per_page": WAIT_SECONDS,
        "viewport": "1920x1080",
        "capture_command": "uv run --no-project --with websockets python scripts/ui_screenshots.py",
        "jobs": jobs,
    }
    (args.output_dir / "ui-screenshot-commands.json").write_text(
        json.dumps(commands, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    if not args.print_only:
        asyncio.run(_run(jobs, args.output_dir))
    for job in jobs:
        print(f"{job['name']}: {job['url']}")


if __name__ == "__main__":
    main()
