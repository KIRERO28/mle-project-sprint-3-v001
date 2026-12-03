import argparse
import json
import math
import time
from collections import Counter
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


EXAMPLE_PATH = Path(__file__).resolve().parent / "services/ml_service/predict_example.json"


def main() -> int:
    parser = argparse.ArgumentParser(description="Симуляция запросов к сервису оценки квартир")
    parser.add_argument("--url", default="http://127.0.0.1:8000/predict", help="URL обработчика /predict")
    parser.add_argument("--requests", type=int, default=120, help="Количество запросов")
    parser.add_argument("--interval", type=float, default=0.25, help="Пауза между запросами в секундах")
    args = parser.parse_args()
    if args.requests < 1:
        parser.error("--requests должен быть положительным")
    if not math.isfinite(args.interval) or args.interval < 0:
        parser.error("--interval должен быть конечным неотрицательным числом")

    features = json.loads(EXAMPLE_PATH.read_text(encoding="utf-8"))["features"]
    invalid_features = {name: value for name, value in features.items() if name != "total_area"}
    statuses = Counter()
    unexpected = 0
    started_at = time.perf_counter()
    for user_id in range(1, args.requests + 1):
        invalid = user_id % 5 == 0
        payload = {"user_id": user_id, "features": invalid_features if invalid else features}
        request = Request(args.url, json.dumps(payload).encode(), {"Content-Type": "application/json"})
        try:
            with urlopen(request, timeout=10) as response:
                status = response.status
        except HTTPError as error:
            status = error.code
            error.close()
        except (URLError, TimeoutError) as error:
            print(f"Запрос {user_id}: {error}")
            return 1
        statuses[status] += 1
        unexpected += status != (422 if invalid else 200)
        if user_id < args.requests:
            time.sleep(args.interval)

    elapsed = time.perf_counter() - started_at
    print(f"Запросов: {args.requests}; время: {elapsed:.2f} с; статусы: {dict(sorted(statuses.items()))}")
    if unexpected:
        print(f"Ответов с неожиданным HTTP-статусом: {unexpected}")
    return int(unexpected > 0)


if __name__ == "__main__":
    raise SystemExit(main())
