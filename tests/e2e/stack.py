"""Start the local end-to-end stack for Playwright and keep it running until killed.

    cd services/api && uv run python ../../tests/e2e/stack.py

Starts, all on 127.0.0.1:
  - a throwaway PostgreSQL with the Supabase shim and every migration (NOT Supabase),
  - the fake Supabase Auth double (tests/e2e/fake_supabase_auth.py, port 54421),
  - the real UNTOLD API under uvicorn (port 8010), pointed at them,
  - a FAKE AI provider and an in-memory image store (tests/aiutil.py), steered through /_t/ai.
    Nothing here calls OpenAI or Supabase Storage. Pictures are generated gradients.
Prints READY when everything answers. Never uses real credentials.
"""

import os
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tests" / "e2e"), str(ROOT / "services" / "api")]

AUTH_PORT = int(os.environ.get("E2E_AUTH_PORT", "54421"))
API_PORT = int(os.environ.get("E2E_API_PORT", "8010"))


def main() -> None:
    import dbutil
    import httpx
    import psycopg
    import uvicorn
    from fake_supabase_auth import create_fake_auth

    bin_dir = dbutil.find_pg_bin()
    if bin_dir is None:
        sys.exit("PostgreSQL binaries not found (set PG_BIN)")
    pg = dbutil.TempPostgres(bin_dir)
    pg.start()
    try:
        name = pg.create_database()
        with pg.connect(name) as conn:
            dbutil.apply_shim(conn)
            for path in sorted(dbutil.MIGRATIONS.glob("*.sql")):
                dbutil.apply_migration(conn, path.name)
        admin_dsn = f"postgresql://postgres:{pg._password}@127.0.0.1:{pg.port}/{name}"  # noqa: SLF001
        auth_url = f"http://127.0.0.1:{AUTH_PORT}"

        os.environ.update(
            {
                "APP_ENV": "test",
                "SUPABASE_URL": auth_url,
                "SUPABASE_AUTH_MODE": "jwks",
                "DATABASE_URL": pg.app_url(name),
            }
        )
        from aiutil import FakeProvider, FakeStore, grounded, install
        from fastapi import APIRouter
        from PIL import Image, ImageDraw

        from app.errors import ApiError  # noqa: F401
        from app.imagegen.provider import ProviderError
        from app.main import create_app

        app = create_app()
        provider, store = FakeProvider(), FakeStore()

        def picture() -> bytes:
            import io

            img = Image.new("RGB", (512, 512), (20, 16, 40))
            draw = ImageDraw.Draw(img)
            for i in range(0, 512, 8):
                draw.ellipse(
                    (i // 2, i // 2, 512 - i // 2, 512 - i // 2), outline=(60 + i // 3, 40, 120)
                )
            draw.ellipse((196, 140, 316, 260), fill=(201, 164, 92))
            out = io.BytesIO()
            img.save(out, format="PNG")
            return out.getvalue()

        modes = {"text": "ok", "image": "ok"}

        def text_reply(payload):
            mode = modes["text"]
            if mode == "unsupported":
                good = grounded(payload, n=1)["proposals"][0]
                bad = good | {
                    "statements": [{"text": "Is a brave explorer of Paris.", "cites": ["c1"]}]
                }
                return {"proposals": [bad]}
            if mode != "ok":
                raise ProviderError(mode)
            return grounded(payload, n=2)

        def image_reply():
            if modes["image"] != "ok":
                raise ProviderError(modes["image"])
            return picture()

        provider.text_reply = text_reply
        provider.image_reply = image_reply
        install(app, provider, store)
        from fake_supabase_auth import SERVICE_KEY

        from app.account.admin import SupabaseAuthAdmin

        app.state.auth_admin = SupabaseAuthAdmin(auth_url, SERVICE_KEY)  # the real client
        control = APIRouter(prefix="/_t")

        @control.post("/ai")
        def steer(body: dict):
            """Test only. Sets how the FAKE provider answers: ok, unsupported or an error code."""
            modes["text"] = str(body.get("text", modes["text"]))
            modes["image"] = str(body.get("image", modes["image"]))
            provider.delay = float(body.get("delay", provider.delay))
            return {"ok": True, "calls": len(provider.text_calls) + len(provider.image_calls)}

        @control.post("/ai/reset-usage")
        def reset_usage():
            """Test only: clears the usage ledger as the database owner would."""
            with psycopg.connect(admin_dsn, autocommit=True) as c:
                c.execute("delete from public.ai_usage")
            return {"ok": True}

        app.include_router(control)
        servers = [
            uvicorn.Server(
                uvicorn.Config(
                    create_fake_auth(auth_url, admin_dsn),
                    host="127.0.0.1",
                    port=AUTH_PORT,
                    log_level="warning",
                )  # fmt: skip
            ),
            uvicorn.Server(
                uvicorn.Config(app, host="127.0.0.1", port=API_PORT, log_level="warning")
            ),
        ]
        for s in servers:
            threading.Thread(target=s.run, daemon=True).start()
        for url in (f"{auth_url}/_test/health", f"http://127.0.0.1:{API_PORT}/api/health"):
            for _ in range(100):
                try:
                    if httpx.get(url, timeout=1).status_code == 200:
                        break
                except httpx.HTTPError:
                    time.sleep(0.1)
            else:
                sys.exit(f"{url} did not come up")
        print("READY", flush=True)
        if os.environ.get("UNTOLD_DEMO_SEED"):
            import subprocess

            seed = ROOT / "tools" / "demo" / "seed.py"
            subprocess.run(
                [sys.executable, str(seed), "--local", "--avatar", "--auth-url", auth_url,
                 "--api-url", f"http://127.0.0.1:{API_PORT}"],
                check=False,
            )  # fmt: skip
            print("DEMO READY", flush=True)
        while True:
            time.sleep(3600)
    finally:
        pg.stop()


if __name__ == "__main__":
    main()
