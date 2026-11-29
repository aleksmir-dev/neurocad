# neurocad/cli.py

"""CLI for NeuroCad."""

import argparse


# ============================================
# run — start the development server
# ============================================

def cmd_run(args):
    import sys
    import os
    import uvicorn
    from .config import settings
    from .utils.paths import ensure_workdirs

    # Ensure cwd is in sys.path (so uvicorn can find main:app)
    cwd = os.getcwd()
    if cwd not in sys.path:
        sys.path.insert(0, cwd)

    # Create working dirs and files (main.py, .env, app/, etc.)
    ensure_workdirs()

    host = args.host or settings.APP_HOST
    port = args.port or settings.APP_PORT
    reload = args.reload

    # Watch both the project dir (main.py, .env, app/) and the
    # installed neurocad package — otherwise edits to the framework
    # (agents, routes, websocket) never trigger a reload.
    reload_dirs = None
    if reload:
        import neurocad as _pkg

        reload_dirs = [cwd, os.path.dirname(os.path.abspath(_pkg.__file__))]

    print(f"neurocad run — http://{host}:{port}")
    uvicorn.run(
        "main:app",
        host=host,
        port=port,
        reload=reload,
        app_dir=cwd,
        reload_dirs=reload_dirs,
    )


# ============================================
# create-user — create a user (including short logins)
# ============================================

def cmd_create_user(args):
    """
    Create a user through the same code path as a normal signup.

    Why this exists: the registration form requires a login of at
    least 8 characters, so that short names (www, api, dev, admin,
    …) stay reserved for system subdomains. But an operator with
    shell access sometimes needs a technical account with a short
    login — for example "demo" for a demo site.

    This command calls CoreAuthRegisterService.register_user with
    skip_login_length_check=True. Every side-record (User, Nav,
    and — via ensure_user_balance — the trial Balance row) is set
    up exactly as it would be for a normal user. No direct INSERTs,
    no skipped bootstrap steps.
    """
    import asyncio

    async def _run() -> int:
        # Import heavy modules lazily: `neurocad --help` and
        # `neurocad run` must not pay for SQLAlchemy / models.
        from .core.auth.register.service import CoreAuthRegisterService
        from .utils.sqlite import (
            init_sqlite,
            close_sqlite,
            ensure_user_balance,
        )

        # Prepare the schema and bootstrap rows (superadmin, default
        # nav, admin balance). On an already-initialized DB this is
        # a no-op — apply_migrations() and ensure_* are idempotent.
        try:
            await init_sqlite(log=None)
        except Exception as e:
            print(f"Ошибка инициализации БД: {e}")
            return 1

        try:
            result = await CoreAuthRegisterService.register_user(
                login=args.login,
                password=args.password,
                password_confirm=args.password,
                name=args.name,
                email=args.email,
                skip_login_length_check=True,
                log=None,
            )

            if not result.get("success"):
                print(f"Ошибка: {result.get('message') or 'не удалось создать пользователя'}")
                return 1

            data = result.get("data") or {}
            user_id = data.get("id")
            if user_id is None:
                print("Ошибка: сервер не вернул id пользователя")
                return 1

            print(f"Пользователь создан: id={user_id}, login={data.get('login')}")

            # Guarantee a Balance row. register_user does not create
            # one (Balance is normally created lazily on the first
            # LLM / page request, or manually from the admin page).
            # For a technical account we want it right away, with
            # the same trial defaults the admin gets on first start.
            bal_id = await ensure_user_balance(user_id, log=None)
            if bal_id:
                print(f"Баланс создан: id={bal_id} (trial, 2 000 000 токенов)")
            else:
                print("Предупреждение: баланс не создан (проверьте логи)")

            return 0
        finally:
            try:
                await close_sqlite(log=None)
            except Exception:
                pass

    exit_code = asyncio.run(_run())
    raise SystemExit(exit_code)


# ============================================
# backup — run a backup (hourly / daily / …)
# ============================================

def cmd_backup(args):
    """
    Run one backup of the given level.

    Reads settings from the shared `settings` table (one row,
    domain="neurocad", subsys="backup", key="backup"). Writes the
    result to backup_runs (direct DB write — no HTTP, no token).

    Called by cron:

        0 * * * * nice -n 19 /path/venv/bin/neurocad backup hourly

    or manually:

        neurocad backup hourly

    Exit code: 0 on success, 1 on failure. Suitable for cron + logs.
    """
    import asyncio
    from .core.engine.lib.backup.core import run_backup
    from .core.engine.lib.backup.core import LEVELS

    if args.level not in LEVELS:
        print(
            f"Ошибка: неизвестный уровень {args.level!r}. "
            f"Допустимо: {', '.join(LEVELS)}"
        )
        raise SystemExit(1)

    async def _run() -> int:
        result = await run_backup(args.level)
        if result.success:
            size_mb = (result.size_bytes or 0) / (1024 * 1024)
            print(
                f"OK: {result.level} / success / "
                f"{result.archive_name} / {size_mb:.1f} MB"
            )
            return 0
        else:
            print(f"FAIL: {result.level} / {result.error}")
            return 1

    exit_code = asyncio.run(_run())
    raise SystemExit(exit_code)


# ============================================
# install — install systemd unit + nginx config
# ============================================

def cmd_install(args):
    """
    Install systemd unit and nginx config for this project.

    Reads templates from the installed package
    (neurocad/etc/system.conf, neurocad/etc/nginx.conf),
    substitutes placeholders, writes to /etc.

    The service name defaults to APP_DOMAIN, and the listen port
    to APP_PORT. Both can be overridden with --domain / --port.

    Requires root (writes to /etc/systemd/system and /etc/nginx).

    Existing files are NOT overwritten unless --force is passed —
    this preserves manual edits (custom nginx rules, custom unit
    tweaks) across reinstalls.

    After install:
        systemctl enable --now <name>.service
        certbot --nginx -d <name>       # if using Let's Encrypt

    Multi-instance: run this once per project directory. Each
    project gets its own unit, nginx site, cron file, and port —
    no collisions between instances on the same host.
    """
    import sys
    from .utils.paths import install_service_files

    if sys.platform != "linux":
        print("install: only supported on Linux (systemd + nginx)")
        raise SystemExit(1)

    try:
        install_service_files(
            name=args.domain,
            port=args.port,
            force=args.force,
            install_systemd=not args.no_systemd,
            install_nginx=not args.no_nginx,
        )
    except PermissionError as e:
        print(f"Ошибка прав: {e}")
        print("Запустите с sudo: sudo neurocad install")
        raise SystemExit(1)
    except FileNotFoundError as e:
        print(f"Не найдено: {e}")
        print("Проверьте, что шаблоны есть в пакете: neurocad/etc/")
        raise SystemExit(1)
    except Exception as e:
        print(f"Ошибка установки: {type(e).__name__}: {e}")
        raise SystemExit(1)


# ============================================
# main
# ============================================

def main(argv=None):
    parser = argparse.ArgumentParser(prog="neurocad", description="NeuroCad CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    # ---- run ----
    p_run = sub.add_parser("run", help="Start uvicorn")
    p_run.add_argument("--host", default=None)
    p_run.add_argument("--port", type=int, default=None)
    p_run.add_argument("--reload", action="store_true")
    p_run.set_defaults(func=cmd_run)

    # ---- create-user ----
    p_cu = sub.add_parser(
        "create-user",
        help="Create a user (allows short logins via shell access)",
    )
    p_cu.add_argument(
        "--login", required=True,
        help='Login, e.g. "demo". May be shorter than 8 characters.',
    )
    p_cu.add_argument(
        "--password", required=True,
        help="Password (min 8 characters).",
    )
    p_cu.add_argument(
        "--name", default=None,
        help="Display name (default: same as login).",
    )
    p_cu.add_argument(
        "--email", default=None,
        help="Email (optional).",
    )
    p_cu.set_defaults(func=cmd_create_user)

    # ---- backup ----
    p_bk = sub.add_parser(
        "backup",
        help="Run a backup (hourly / daily / weekly / monthly / yearly)",
    )
    p_bk.add_argument(
        "level",
        choices=["hourly", "daily", "weekly", "monthly", "yearly"],
        help="Backup level",
    )
    p_bk.set_defaults(func=cmd_backup)

    # ---- install ----
    p_inst = sub.add_parser(
        "install",
        help="Install systemd unit + nginx config for this project",
    )
    p_inst.add_argument(
        "--domain", default=None,
        help="Service name / domain (default: APP_DOMAIN from .env)",
    )
    p_inst.add_argument(
        "--port", type=int, default=None,
        help="Listen port (default: APP_PORT from .env)",
    )
    p_inst.add_argument(
        "--force", action="store_true",
        help="Overwrite existing unit / nginx files",
    )
    p_inst.add_argument(
        "--no-systemd", action="store_true",
        help="Skip systemd unit installation",
    )
    p_inst.add_argument(
        "--no-nginx", action="store_true",
        help="Skip nginx config installation",
    )
    p_inst.set_defaults(func=cmd_install)

    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()