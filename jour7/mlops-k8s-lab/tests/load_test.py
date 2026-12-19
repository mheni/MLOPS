"""Small load generator (standard library only) to watch the autoscaler (HPA) react.

Usage:  python tests/load_test.py                    # 120 s, 8 threads, on http://localhost:30080
        python tests/load_test.py --seconds 300 --threads 16
"""
import argparse
import json
import os
import threading
import time
import urllib.error
import urllib.request

PAYLOAD = json.dumps({"sepal_length": 6.0, "sepal_width": 2.9,
                      "petal_length": 4.5, "petal_width": 1.5}).encode()


def worker(url, deadline, counters, lock):
    while time.time() < deadline:
        req = urllib.request.Request(url, data=PAYLOAD, method="POST",
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                key = "ok" if resp.status == 201 else "error"
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            key = "error"
        with lock:
            counters[key] += 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default=os.getenv("BASE_URL", "http://localhost:30080").rstrip("/") + "/api/predict")
    parser.add_argument("--seconds", type=int, default=120)
    parser.add_argument("--threads", type=int, default=8)
    args = parser.parse_args()

    counters, lock = {"ok": 0, "error": 0}, threading.Lock()
    deadline = time.time() + args.seconds
    threads = [threading.Thread(target=worker, args=(args.url, deadline, counters, lock), daemon=True)
               for _ in range(args.threads)]
    print(f"Load test: {args.threads} threads for {args.seconds} s on {args.url}  (Ctrl+C to stop)")
    for t in threads:
        t.start()
    try:
        while any(t.is_alive() for t in threads):
            time.sleep(10)
            with lock:
                print(f"  {time.strftime('%H:%M:%S')}  ok={counters['ok']}  errors={counters['error']}", flush=True)
    except KeyboardInterrupt:
        print("Stopped by the user")
    print(f"TOTAL: ok={counters['ok']} errors={counters['error']}")


if __name__ == "__main__":
    main()
