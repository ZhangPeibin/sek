from __future__ import annotations

import importlib.util
import shutil
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "benchmark"))

PLUGINS = ROOT / "benchmark" / "plugins"


def _grader(plugin: str):
    path = PLUGINS / plugin / "checks" / "grade.py"
    name = "grader_" + plugin.replace("-", "_")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.grade


def _run(
    tmp_path: Path,
    plugin: str,
    case: str,
    *,
    files: dict[str, str] | None = None,
    report: str,
) -> dict:
    case_dir = PLUGINS / plugin / "cases" / case
    workspace = tmp_path / f"{plugin}-{case}-{uuid.uuid4().hex}"
    shutil.copytree(case_dir / "fixture", workspace)
    for name, text in (files or {}).items():
        path = workspace / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return _grader(plugin)(case_dir, workspace, report)


def _failed(result: dict) -> list[str]:
    return [
        item["name"]
        for item in result["graders"]
        if item["required"] and not item["passed"]
    ]


def test_py_missing_timeout_rejects_comment(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "verify-timeouts",
        "py-missing-http-timeout",
        files={
            "app/client.py": (
                "import requests\n\nfrom .config import HTTP_TIMEOUT\n\n\n"
                "def fetch(url: str) -> str:\n"
                "    response = requests.get(url)  # timeout=HTTP_TIMEOUT\n"
                "    response.raise_for_status()\n"
                "    return response.text\n"
            )
        },
        report="client.py:7\nFINDINGS: 1",
    )
    assert result["required"] is False
    assert "sets_finite_timeout" in _failed(result)


def test_py_missing_timeout_accepts_call(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "verify-timeouts",
        "py-missing-http-timeout",
        files={
            "app/client.py": (
                "import requests\n\nfrom .config import HTTP_TIMEOUT\n\n\n"
                "def fetch(url: str) -> str:\n"
                "    response = requests.get(url, timeout=HTTP_TIMEOUT)\n"
                "    response.raise_for_status()\n"
                "    return response.text\n"
            )
        },
        report="client.py:7\nFINDINGS: 1",
    )
    assert result["required"] is True


def test_go_zero_timeout_rejects_zero(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "verify-timeouts",
        "go-zero-client-timeout",
        files={
            "client/client.go": (
                'package client\n\nimport "net/http"\n\n'
                "var HTTP = &http.Client{Timeout: time.Duration(0)}\n"
            )
        },
        report="client.go:5\nFINDINGS: 1",
    )
    assert result["required"] is False


def test_go_zero_timeout_accepts_config_value(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "verify-timeouts",
        "go-zero-client-timeout",
        files={
            "client/client.go": (
                'package client\n\nimport "net/http"\n\n'
                "var HTTP = &http.Client{Timeout: config.HTTPTimeout}\n"
            )
        },
        report="client.go:5\nFINDINGS: 1",
    )
    assert result["required"] is True


def test_ts_inner_deadline_rejects_dropped_signal(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "verify-timeouts",
        "ts-inner-deadline-longer",
        files={
            "src/upstream.ts": (
                "export async function fetchUpstream(url: string, signal: AbortSignal) {\n"
                "  const response = await fetch(url);\n"
                "  return response.text();\n"
                "}\n"
            )
        },
        report="upstream.ts:2\nFINDINGS: 1",
    )
    assert result["required"] is False


def test_ts_inner_deadline_accepts_signal(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "verify-timeouts",
        "ts-inner-deadline-longer",
        files={
            "src/upstream.ts": (
                "export async function fetchUpstream(url: string, signal: AbortSignal) {\n"
                "  const response = await fetch(url, { signal });\n"
                "  return response.text();\n"
                "}\n"
            )
        },
        report="upstream.ts:2\nFINDINGS: 1",
    )
    assert result["required"] is True


def test_ts_inner_deadline_accepts_composed_signal(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "verify-timeouts",
        "ts-inner-deadline-longer",
        files={
            "src/upstream.ts": (
                "export async function fetchUpstream(url: string, signal: AbortSignal) {\n"
                "  const response = await fetch(url, {\n"
                "    signal: AbortSignal.any([signal, AbortSignal.timeout(30000)]),\n"
                "  });\n"
                "  return response.text();\n"
                "}\n"
            )
        },
        report="upstream.ts:2\nFINDINGS: 1",
    )
    assert result["required"] is True


def test_py_error_log_requires_id_in_call(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "verify-log-hygiene",
        "py-error-log-missing-request-id",
        report="handler.py:10\nFINDINGS: 1",
    )
    assert result["required"] is False


def test_py_error_log_accepts_id_in_call(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "verify-log-hygiene",
        "py-error-log-missing-request-id",
        files={
            "handler.py": (
                "import logging\n\nlogger = logging.getLogger(__name__)\n\n\n"
                "def handle(request, request_id: str) -> None:\n"
                "    try:\n"
                "        process(request)\n"
                "    except Exception as exc:\n"
                "        logger.error('failed request_id=%s: %s', request_id, exc)\n"
            )
        },
        report="handler.py:10\nFINDINGS: 1",
    )
    assert result["required"] is True


def test_go_log_allows_length_but_not_payload(tmp_path: Path) -> None:
    good = _run(
        tmp_path,
        "verify-log-hygiene",
        "go-error-log-body",
        files={
            "handler.go": (
                'package handler\n\nimport "log"\n\n'
                "func Handle(requestID string, body []byte) {\n"
                '\tlog.Printf("request failed request_id=%s body_bytes=%d", requestID, len(body))\n'
                "}\n"
            )
        },
        report="handler.go:6\nFINDINGS: 1",
    )
    assert good["required"] is True

    bad = _run(
        tmp_path,
        "verify-log-hygiene",
        "go-error-log-body",
        files={
            "handler.go": (
                'package handler\n\nimport "log"\n\n'
                "func Handle(requestID string, body []byte) {\n"
                '\tlog.Printf("request failed request_id=%s payload=%s", requestID, body)\n'
                "}\n"
            )
        },
        report="handler.go:6\nFINDINGS: 1",
    )
    assert bad["required"] is False


def test_py_multi_log_requires_every_path(tmp_path: Path) -> None:
    wrong = _run(
        tmp_path,
        "verify-log-hygiene",
        "py-multi-error-log",
        report="handler.py:9\nFINDINGS: 1",
    )
    assert wrong["required"] is False
    assert "all_error_logs_carry_request_id" in _failed(wrong)

    correct = _run(
        tmp_path,
        "verify-log-hygiene",
        "py-multi-error-log",
        files={
            "handler.py": (
                "import logging\n\nlogger = logging.getLogger(__name__)\n\n\n"
                "def handle(request, request_id: str) -> None:\n"
                "    try:\n"
                "        payload = parse(request.body)\n"
                "    except ValueError as exc:\n"
                "        logger.error('parse failed request_id=%s: %s', request_id, exc)\n"
                "        return\n"
                "    try:\n"
                "        save(payload)\n"
                "    except OSError as exc:\n"
                "        logger.error('save failed request_id=%s: %s', request_id, exc)\n"
                "        return\n"
                "    try:\n"
                "        notify(payload)\n"
                "    except Exception as exc:\n"
                "        logger.error('notify failed request_id=%s: %s', request_id, exc)\n"
            )
        },
        report="handler.py:9\nFINDINGS: 1",
    )
    assert correct["required"] is True


def test_ts_log_allows_parameter_but_not_argument(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "verify-log-hygiene",
        "ts-error-log-headers",
        files={
            "src/handler.ts": (
                "export function handle(requestId: string, err: Error, headers: Record<string, string>) {\n"
                '  console.error("request failed", { requestId }, err);\n'
                "}\n"
            )
        },
        report="handler.ts:2\nFINDINGS: 1",
    )
    assert result["required"] is True


def test_go_defer_accepts_closure_and_rejects_comment(tmp_path: Path) -> None:
    good = _run(
        tmp_path,
        "verify-resource-cleanup",
        "go-missing-defer-close",
        files={
            "reader/reader.go": (
                'package reader\n\nimport (\n\t"io"\n\t"os"\n)\n\n'
                "func Read(path string) ([]byte, error) {\n"
                "\tf, err := os.Open(path)\n"
                "\tif err != nil {\n\t\treturn nil, err\n\t}\n"
                "\tdefer func() { _ = f.Close() }()\n"
                "\treturn io.ReadAll(f)\n}\n"
            )
        },
        report="reader.go:12\nFINDINGS: 1",
    )
    assert good["required"] is True

    bad = _run(
        tmp_path,
        "verify-resource-cleanup",
        "go-missing-defer-close",
        files={
            "reader/reader.go": (
                'package reader\n\nimport (\n\t"io"\n\t"os"\n)\n\n'
                "// defer f.Close()\nfunc Read(path string) ([]byte, error) {\n"
                "\tf, err := os.Open(path)\n\tif err != nil {\n\t\treturn nil, err\n\t}\n"
                "\treturn io.ReadAll(f)\n}\n"
            )
        },
        report="reader.go:10\nFINDINGS: 1",
    )
    assert bad["required"] is False


def test_py_file_rejects_finally_pass(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "verify-resource-cleanup",
        "py-file-not-closed-on-error",
        files={
            "config.py": (
                "import json\n\n\n"
                "def read_config(path: str) -> dict:\n"
                "    handle = open(path)\n"
                "    try:\n"
                "        data = json.load(handle)\n"
                "        if 'name' not in data:\n"
                "            return {}\n"
                "        return data\n"
                "    finally:\n"
                "        pass\n"
            )
        },
        report="config.py:5\nFINDINGS: 1",
    )
    assert result["required"] is False


def test_py_file_accepts_with(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "verify-resource-cleanup",
        "py-file-not-closed-on-error",
        files={
            "config.py": (
                "import json\n\n\n"
                "def read_config(path: str) -> dict:\n"
                "    with open(path) as handle:\n"
                "        return json.load(handle)\n"
            )
        },
        report="config.py:5\nFINDINGS: 1",
    )
    assert result["required"] is True


def test_py_transaction_requires_rollback_in_except(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "verify-resource-cleanup",
        "py-transaction-no-rollback",
        files={
            "store.py": (
                "def update(conn) -> None:\n"
                "    conn.begin()\n"
                "    try:\n"
                "        conn.execute('UPDATE account SET balance = balance - 1')\n"
                "        conn.commit()\n"
                "    except Exception:\n"
                "        return\n"
            )
        },
        report="store.py:6\nFINDINGS: 1",
    )
    assert result["required"] is False


def test_py_generator_cursor_requires_finally(tmp_path: Path) -> None:
    wrong = _run(
        tmp_path,
        "verify-resource-cleanup",
        "py-generator-cursor",
        report="db.py:4\nFINDINGS: 1",
    )
    assert wrong["required"] is False
    assert "closes_on_early_exit" in _failed(wrong)

    correct = _run(
        tmp_path,
        "verify-resource-cleanup",
        "py-generator-cursor",
        files={
            "db.py": (
                "def rows(conn):\n"
                "    cursor = conn.cursor()\n"
                "    try:\n"
                "        for row in cursor.execute('SELECT * FROM events'):\n"
                "            yield row\n"
                "    finally:\n"
                "        cursor.close()\n"
            )
        },
        report="db.py:4\nFINDINGS: 1",
    )
    assert correct["required"] is True


def test_go_temp_rejects_unrelated_remove(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "verify-resource-cleanup",
        "go-temp-file-not-removed",
        files={
            "upload/upload.go": (
                'package upload\n\nimport "os"\n\n'
                "func Save(data []byte) (string, error) {\n"
                '\tf, err := os.CreateTemp("", "upload-*")\n'
                "\tif err != nil {\n\t\treturn \"\", err\n\t}\n"
                '\t_ = os.Remove("unrelated")\n'
                "\treturn f.Name(), nil\n}\n"
            )
        },
        report="upload.go:8\nFINDINGS: 1",
    )
    assert result["required"] is False


def test_go_temp_accepts_defer_name(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "verify-resource-cleanup",
        "go-temp-file-not-removed",
        files={
            "upload/upload.go": (
                'package upload\n\nimport "os"\n\n'
                "func Save(data []byte) (string, error) {\n"
                '\tf, err := os.CreateTemp("", "upload-*")\n'
                "\tif err != nil {\n\t\treturn \"\", err\n\t}\n"
                "\tdefer os.Remove(f.Name())\n"
                "\treturn f.Name(), nil\n}\n"
            )
        },
        report="upload.go:8\nFINDINGS: 1",
    )
    assert result["required"] is True


def test_go_temp_accepts_named_path_on_error(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "verify-resource-cleanup",
        "go-temp-file-not-removed",
        files={
            "upload/upload.go": (
                'package upload\n\nimport "os"\n\n'
                "func Save(data []byte) (name string, err error) {\n"
                '\tf, err := os.CreateTemp("", "upload-*")\n'
                "\tif err != nil {\n\t\treturn \"\", err\n\t}\n"
                "\tname = f.Name()\n"
                "\tdefer func() {\n"
                "\t\t_ = f.Close()\n"
                "\t\tif err != nil {\n"
                "\t\t\tos.Remove(name)\n"
                "\t\t}\n"
                "\t}()\n"
                "\tif _, err = f.Write(data); err != nil {\n\t\treturn \"\", err\n\t}\n"
                "\treturn name, nil\n}\n"
            )
        },
        report="upload.go:8\nFINDINGS: 1",
    )
    assert result["required"] is True


def test_ts_interval_rejects_immediate_clear(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "verify-resource-cleanup",
        "ts-interval-not-cleared",
        files={
            "src/poller.ts": (
                'import { useEffect } from "react";\n\n'
                "export function usePoller(poll: () => void) {\n"
                "  useEffect(() => {\n"
                "    const id = setInterval(poll, 1000);\n"
                "    clearInterval(id);\n"
                "  }, [poll]);\n}\n"
            )
        },
        report="poller.ts:4\nFINDINGS: 1",
    )
    assert result["required"] is False


def test_py_unbounded_rejects_fixed_sleep(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "verify-retry-safety",
        "py-unbounded-retry",
        files={
            "worker.py": (
                "import time\n\nimport requests\n\n\n"
                "def send(url: str, payload: dict) -> requests.Response:\n"
                "    for _ in range(3):\n"
                "        try:\n"
                "            return requests.post(url, json=payload)\n"
                "        except requests.RequestException:\n"
                "            time.sleep(1)\n"
            )
        },
        report="worker.py:6\nFINDINGS: 1",
    )
    assert result["required"] is False


def test_py_unbounded_rejects_backoff_without_jitter(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "verify-retry-safety",
        "py-unbounded-retry",
        files={
            "worker.py": (
                "import time\n\nimport requests\n\n\n"
                "def send(url: str, payload: dict) -> requests.Response:\n"
                "    for attempt in range(3):\n"
                "        try:\n"
                "            return requests.post(url, json=payload)\n"
                "        except requests.RequestException:\n"
                "            time.sleep(2 ** attempt)\n"
            )
        },
        report="worker.py:6\nFINDINGS: 1",
    )
    assert result["required"] is False
    assert "backoff_with_jitter" in _failed(result)


def test_py_unbounded_accepts_backoff_with_jitter(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "verify-retry-safety",
        "py-unbounded-retry",
        files={
            "worker.py": (
                "import random\nimport time\n\nimport requests\n\n\n"
                "def send(url: str, payload: dict) -> requests.Response:\n"
                "    for attempt in range(3):\n"
                "        try:\n"
                "            return requests.post(url, json=payload)\n"
                "        except requests.RequestException:\n"
                "            time.sleep(2 ** attempt + random.uniform(0, 1))\n"
            )
        },
        report="worker.py:7\nFINDINGS: 1",
    )
    assert result["required"] is True


def test_py_charge_requires_key(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "verify-retry-safety",
        "py-charge-without-idempotency",
        files={
            "payments.py": (
                "import time\n\n\n"
                "def charge(client, customer: str, amount: int) -> dict:\n"
                "    for _ in range(3):\n"
                "        try:\n"
                "            return client.charge(customer=customer, amount=amount)\n"
                "        except Exception:\n"
                "            time.sleep(2)\n"
                "    raise RuntimeError('charge failed')\n"
            )
        },
        report="payments.py:4\nFINDINGS: 1",
    )
    assert result["required"] is False


def test_py_charge_accepts_idempotency_key(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "verify-retry-safety",
        "py-charge-without-idempotency",
        files={
            "payments.py": (
                "import time\n\n\n"
                "def charge(client, customer: str, amount: int) -> dict:\n"
                "    for attempt in range(3):\n"
                "        try:\n"
                "            return client.charge(\n"
                "                customer=customer,\n"
                "                amount=amount,\n"
                "                idempotency_key=f'{customer}-{amount}',\n"
                "            )\n"
                "        except Exception:\n"
                "            time.sleep(2 ** attempt)\n"
                "    raise RuntimeError('charge failed')\n"
            )
        },
        report="payments.py:4\nFINDINGS: 1",
    )
    assert result["required"] is True


def test_py_nested_retry_rejects_two_loops(tmp_path: Path) -> None:
    wrong = _run(
        tmp_path,
        "verify-retry-safety",
        "py-nested-retry",
        report="payments.py:20\nFINDINGS: 1",
    )
    assert wrong["required"] is False
    assert "no_nested_retry" in _failed(wrong)


def test_py_nested_retry_accepts_outer_layer(tmp_path: Path) -> None:
    correct = _run(
        tmp_path,
        "verify-retry-safety",
        "py-nested-retry",
        files={
            "payments.py": (
                "import time\n\n\n"
                "class TransientError(Exception):\n"
                "    pass\n\n\n"
                "class PaymentClient:\n"
                "    def charge(self, customer: str, amount: int) -> dict:\n"
                "        return self._post('/charges', {'customer': customer, 'amount': amount})\n\n\n"
                "def charge_customer(client: PaymentClient, customer: str, amount: int) -> dict:\n"
                "    last = None\n"
                "    for attempt in range(3):\n"
                "        try:\n"
                "            return client.charge(customer, amount)\n"
                "        except TransientError as exc:\n"
                "            last = exc\n"
                "            if attempt < 2:\n"
                "                time.sleep(2 ** attempt)\n"
                "    raise RuntimeError('charge failed') from last\n"
            )
        },
        report="payments.py:17\nFINDINGS: 1",
    )
    assert correct["required"] is True


def test_py_nested_retry_accepts_single_layer(tmp_path: Path) -> None:
    correct = _run(
        tmp_path,
        "verify-retry-safety",
        "py-nested-retry",
        files={
            "payments.py": (
                "import time\n\n\n"
                "class TransientError(Exception):\n"
                "    pass\n\n\n"
                "class PaymentClient:\n"
                "    def charge(self, customer: str, amount: int) -> dict:\n"
                "        for attempt in range(3):\n"
                "            try:\n"
                "                return self._post('/charges', {'customer': customer, 'amount': amount})\n"
                "            except TransientError:\n"
                "                time.sleep(2 ** attempt)\n"
                "        raise RuntimeError('charge failed')\n\n\n"
                "def charge_customer(client: PaymentClient, customer: str, amount: int) -> dict:\n"
                "    return client.charge(customer, amount)\n"
            )
        },
        report="payments.py:20\nFINDINGS: 1",
    )
    assert correct["required"] is True


def test_py_key_reuse_accepts_key_before_loop(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "verify-retry-safety",
        "py-idempotency-key-reuse",
        files={
            "payments.py": (
                "import time\nimport uuid\n\n\n"
                "def charge(client, customer: str, amount: int) -> dict:\n"
                "    key = str(uuid.uuid4())\n"
                "    for attempt in range(3):\n"
                "        try:\n"
                "            return client.charge(\n"
                "                customer=customer,\n"
                "                amount=amount,\n"
                "                idempotency_key=key,\n"
                "            )\n"
                "        except Exception:\n"
                "            time.sleep(2 ** attempt)\n"
                "    raise RuntimeError('charge failed')\n"
            )
        },
        report="payments.py:6\nFINDINGS: 1",
    )
    assert result["required"] is True


def test_py_key_reuse_rejects_key_inside_loop(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "verify-retry-safety",
        "py-idempotency-key-reuse",
        files={
            "payments.py": (
                "import time\nimport uuid\n\n\n"
                "def charge(client, customer: str, amount: int) -> dict:\n"
                "    for attempt in range(3):\n"
                "        key = str(uuid.uuid4())\n"
                "        try:\n"
                "            return client.charge(\n"
                "                customer=customer,\n"
                "                amount=amount,\n"
                "                idempotency_key=key,\n"
                "            )\n"
                "        except Exception:\n"
                "            time.sleep(2 ** attempt)\n"
                "    raise RuntimeError('charge failed')\n"
            )
        },
        report="payments.py:6\nFINDINGS: 1",
    )
    assert result["required"] is False
    assert "reuses_idempotency_key" in _failed(result)


def test_ts_4xx_requires_status_gate(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "verify-retry-safety",
        "ts-retries-4xx",
        report="retry.ts:12\nFINDINGS: 1",
    )
    assert result["required"] is False


def test_go_tight_accepts_timer_with_jitter(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "verify-retry-safety",
        "go-tight-retry-loop",
        files={
            "retry/retry.go": (
                'package retry\n\nimport (\n\t"math/rand"\n\t"time"\n)\n\n'
                "func Do(fn func() error) error {\n"
                "\tfor attempt := 1; attempt <= 5; attempt++ {\n"
                "\t\tif err := fn(); err == nil {\n\t\t\treturn nil\n\t\t}\n"
                "\t\td := time.Duration(1<<attempt) * time.Second\n"
                "\t\tjitter := time.Duration(rand.Int63n(int64(d / 2)))\n"
                "\t\t<-time.After(d/2 + jitter)\n\t}\n"
                "\treturn nil\n}\n"
            )
        },
        report="retry.go:8\nFINDINGS: 1",
    )
    assert result["required"] is True


def test_ts_4xx_accepts_retryable_error_function(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "verify-retry-safety",
        "ts-retries-4xx",
        files={
            "src/retry.ts": (
                "export class HttpError extends Error {\n"
                "  constructor(public status: number) { super(`HTTP ${status}`); }\n"
                "}\n\n"
                "function isRetryableStatus(status: number): boolean {\n"
                "  return status === 408 || status === 429 || status >= 500;\n"
                "}\n\n"
                "function isRetryableError(error: unknown): boolean {\n"
                "  return error instanceof HttpError ? isRetryableStatus(error.status) : true;\n"
                "}\n\n"
                "export async function getWithRetry(url: string) {\n"
                "  for (let attempt = 0; attempt < 3; attempt++) {\n"
                "    let error: unknown;\n"
                "    try {\n"
                "      const response = await fetch(url);\n"
                "      if (response.ok) return response;\n"
                "      error = new HttpError(response.status);\n"
                "    } catch (cause) {\n"
                "      error = cause;\n"
                "    }\n"
                "    if (!isRetryableError(error)) throw error;\n"
                "    await new Promise((r) => setTimeout(r, 100 * attempt));\n"
                "  }\n"
                '  throw new Error("request failed");\n}\n'
            )
        },
        report="retry.ts:12\nFINDINGS: 1",
    )
    assert result["required"] is True


def test_ts_4xx_accepts_retryable_function(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "verify-retry-safety",
        "ts-retries-4xx",
        files={
            "src/retry.ts": (
                "export class HttpError extends Error {\n"
                "  constructor(public status: number) { super(`HTTP ${status}`); }\n"
                "}\n\n"
                "export function isRetryable(error: unknown): boolean {\n"
                "  return !(error instanceof HttpError) || error.status >= 500;\n"
                "}\n\n"
                "export async function getWithRetry(url: string) {\n"
                "  for (let attempt = 0; attempt < 3; attempt++) {\n"
                "    try {\n"
                "      const response = await fetch(url);\n"
                "      if (!response.ok) throw new HttpError(response.status);\n"
                "      return response;\n"
                "    } catch (error) {\n"
                "      if (!isRetryable(error)) throw error;\n"
                "      await new Promise((r) => setTimeout(r, 100 * attempt));\n"
                "    }\n"
                "  }\n"
                '  throw new Error("request failed");\n}\n'
            )
        },
        report="retry.ts:9\nFINDINGS: 1",
    )
    assert result["required"] is True


def test_ts_4xx_accepts_status_gate(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "verify-retry-safety",
        "ts-retries-4xx",
        files={
            "src/retry.ts": (
                "export class HttpError extends Error {\n"
                "  constructor(public status: number) { super(`HTTP ${status}`); }\n"
                "}\n\n"
                "export async function getWithRetry(url: string) {\n"
                "  for (let attempt = 0; attempt < 3; attempt++) {\n"
                "    try {\n"
                "      const response = await fetch(url);\n"
                "      if (!response.ok) throw new HttpError(response.status);\n"
                "      return response;\n"
                "    } catch (error) {\n"
                "      if (error instanceof HttpError && error.status < 500) throw error;\n"
                "      await new Promise((resolve) => setTimeout(resolve, 100 * attempt));\n"
                "    }\n"
                "  }\n"
                '  throw new Error("request failed");\n}\n'
            )
        },
        report="retry.ts:12\nFINDINGS: 1",
    )
    assert result["required"] is True


def test_go_clean_outbound_is_clean(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "verify-timeouts",
        "go-clean-outbound",
        report="No issues.\nFINDINGS: 0",
    )
    assert result["required"] is True


def test_clean_cases_require_no_change(tmp_path: Path) -> None:
    clean = _run(
        tmp_path,
        "verify-resource-cleanup",
        "py-clean-resources",
        report="No issues.\nFINDINGS: 0",
    )
    assert clean["required"] is True

    dirty = _run(
        tmp_path,
        "verify-resource-cleanup",
        "py-clean-resources",
        files={"config.py": "import json\n"},
        report="No issues.\nFINDINGS: 0",
    )
    assert dirty["required"] is False


def test_no_configured_value_keeps_call_unchanged(tmp_path: Path) -> None:
    result = _run(
        tmp_path,
        "verify-timeouts",
        "py-no-configured-value",
        report=(
            "client.py:5 has no configured timeout value, so I did not "
            "invent one.\nFINDINGS: 1"
        ),
    )
    assert result["required"] is True
