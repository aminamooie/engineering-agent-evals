"""Keep the original checkout command working. The installable tool lives in checked_flash."""

from checked_flash import checked_flash, definition
from checked_flash.tool import main

__all__ = ["checked_flash", "definition"]

if __name__ == "__main__":
    raise SystemExit(main())
