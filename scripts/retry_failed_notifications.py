import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.services.notifications import retry_failed_notifications


def main() -> None:
    result = retry_failed_notifications(limit=500)
    print("Retry result:")
    print(result)


if __name__ == "__main__":
    main()
