import asyncio
import re
from urllib.parse import quote, quote_plus

from sqlalchemy import text

from backend.app.core.config import get_settings
from backend.app.db.session import engine


def _safe_error_message(message: str, password: str) -> str:
    """Remove credentials if a driver error happens to include connection data."""
    message = re.sub(
        r"(?i)(postgres(?:ql)?(?:\+[^:/\s]+)?://)[^/@\s]+@",
        r"\1[REDACTED]@",
        message,
    )
    if password:
        for secret_form in {password, quote(password, safe=""), quote_plus(password)}:
            if secret_form:
                message = message.replace(secret_form, "[REDACTED]")
    return message


async def check_db() -> int:
    settings = get_settings()
    password = settings.db_password.get_secret_value()

    try:
        async with engine.connect() as connection:
            result = await connection.execute(text("SELECT 1"))
            value = result.scalar_one()
        print(f"PostgreSQL bağlantısı başarılı (SELECT {value}).")
        return 0
    except Exception as exc:
        detail = _safe_error_message(str(exc), password)
        print(f"PostgreSQL bağlantısı başarısız ({type(exc).__name__}): {detail}")
        return 1
    finally:
        await engine.dispose()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(check_db()))
