#!/usr/bin/env python3
"""qiskit-granite domain 問題交叉核對：LLM 回答 vs Qiskit Aer 實際計算 vs 本地 RAG 知識庫。

用法：python3 scripts/verify_domain_crosscheck.py
輸出：docs/llm-domain-crosscheck.json

此腳本不做「LLM 說通過就通過」的判定；所有標準答案由 Aer／Statevector 實際計算得出，
再逐題比對 LLM 回答中的數值與關鍵詞。RAG 只作為額外佐證，不取代計算。
"""

from __future__ import annotations

import json
import re
import time
import urllib.request
from pathlib import Path

from qiskit import QuantumCircuit
from qiskit.quantum_info import Statevector
from qiskit_aer import AerSimulator

ROOT = Path(__file__).resolve().parents[1]
URL = "http://127.0.0.1:8002/v1/chat/completions"
MODEL = "qiskit-granite"
SYSTEM = (
    "你是量子計算助理。回答要精簡、先給數字或結論再給一句理由。"
    "使用 Qiskit 2.x 語法。不確定就說不確定，不要編造。"
)
OUTPUT = ROOT / "docs" / "llm-domain-crosscheck.json"
RAG_FILES = [
    Path("/home/sam/量子/qskt/Qiskit進階範例.md"),
    Path("/home/sam/opencode-work/quantum-llm/SYSTEM_PROMPT.md"),
]

CASES = [
    {
        "id": "bell_probability",
        "topic": "Bell 態測量機率",
        "prompt": (
            "對 |0⟩ 做 Hadamard 後接 CNOT(control=0, target=1)，在 Z 基底測量兩個 qubit。"
            "得到 00 與 11 的機率各是多少？請先給出精確數字，再給一句理由。"
        ),
        "ground_truth": None,  # 由 Aer 填入
        "check": lambda gt, text: _check_values(gt, text, ["00", "11"]),
        "rag_hint": ["Bell", "糾纏", "Hadamard", "CNOT"],
    },
    {
        "id": "ghz_probability",
        "topic": "3-qubit GHZ 態",
        "prompt": (
            "電路為 H(0)、CX(0,1)、CX(1,2)，三個 qubit 都在 Z 基底測量。"
            "得到 000 與 111 的機率各是多少？請先給精確數字。"
        ),
        "ground_truth": None,
        "check": lambda gt, text: _check_values(gt, text, ["000", "111"]),
        "rag_hint": ["糾纏", "多位元"],
    },
    {
        "id": "rz_phase_z_measure",
        "topic": "RZ 相位閘與 Z 基底測量",
        "prompt": (
            "從 |+⟩ = (|0⟩+|1⟩)/√2 開始，套用 RZ(π/2)，然後在 Z 基底測量。"
            "得到 0 與 1 的機率各是多少？一句話說明原因。"
        ),
        "ground_truth": None,
        "check": lambda gt, text: _check_values(gt, text, ["0", "1"]),
        "rag_hint": ["Bloch", "相位"],
    },
    {
        "id": "qiskit_circuit_syntax",
        "topic": "Qiskit 2.x Bell 電路語法",
        "prompt": (
            "用 Qiskit 2.x 寫一個建立 2-qubit Bell 態並在 Z 基底測量的 Python 電路。"
            "只回可執行的 Python 程式碼，不要解釋。"
        ),
        "ground_truth": {
            "required_tokens": ["QuantumCircuit", "h(0)", "cx(0", "measure"]
        },
        "check": lambda gt, text: all(token in text for token in gt["required_tokens"]),
        "rag_hint": ["QuantumCircuit", "measure", "Bell"],
    },
    {
        "id": "quantization_vs_qubit",
        "topic": "模型量化 vs 量子位元",
        "prompt": (
            "一句話說明：把模型權重做 4-bit 量化，與量子計算的 qubit，是不是同一件事？"
            "先回答「是」或「不是」，再給一句理由。"
        ),
        "ground_truth": {"answer": "不是"},
        "check": lambda gt, text: any(
            k in text for k in ["不是", "不同", "分開", "無關"]
        ),
        "rag_hint": ["量化", "qubit"],
    },
]


def _check_values(ground_truth: dict, text: str, keys: list[str]) -> bool:
    """檢查 LLM 是否說出每個 outcome 的期望機率（接受 0.5 / 50% / 二分之一 / 一半）。

    注意：期望值在 ground_truth['expected'] 子字典；直接取頂層會得到 None 而誤判 MATCH。
    """
    expected_map = (
        ground_truth.get("expected", {}) if isinstance(ground_truth, dict) else {}
    )
    if not expected_map:
        return False
    ok = True
    for key in keys:
        expected = expected_map.get(key)
        if expected is None:
            continue
        # 依期望值產生可接受的表達式（0.5 → 0.5 / 50% / 二分之一 / 一半）
        # (?!\d) 必要：否則 0\.5 會匹配 0.5739 的前綴，讓幻覺數字假匹配。
        val_patterns = {
            0.5: r"0\.5(?!\d)|50\s*%(?!\d)|二分之一|一半|1/2(?!\d)",
            1.0: r"1\.0(?!\d)|100\s*%(?!\d)|全部|必然",
            0.0: r"0(?!\.)%?|零|不可能",
        }.get(expected, rf"{expected}(?!\d)")
        patterns = [
            rf"{re.escape(key)}[^\n]{{0,40}}?({val_patterns})",
            rf"({val_patterns})[^\n]{{0,40}}?{re.escape(key)}",
        ]
        if not any(re.search(p, text, re.IGNORECASE) for p in patterns):
            ok = False
    return ok


def compute_ground_truth() -> dict:
    """用 Aer 實際模擬 + Statevector 精確值產生標準答案。"""
    sim = AerSimulator()

    qc = QuantumCircuit(2, 2)
    qc.h(0)
    qc.cx(0, 1)
    qc.measure([0, 1], [0, 1])
    bell = sim.run(qc, shots=8192).result().get_counts()

    ghz_circ = QuantumCircuit(3)
    ghz_circ.h(0)
    ghz_circ.cx(0, 1)
    ghz_circ.cx(1, 2)
    ghz_sv = Statevector.from_instruction(ghz_circ)
    ghz_probs = {
        k: round(v, 6) for k, v in ghz_sv.probabilities_dict().items() if v > 1e-9
    }

    rz_circ = QuantumCircuit(1)
    rz_circ.h(0)
    rz_circ.rz(__import__("math").pi / 2, 0)
    rz_sv = Statevector.from_instruction(rz_circ)
    rz_probs = {
        k: round(v, 6) for k, v in rz_sv.probabilities_dict().items() if v > 1e-9
    }

    return {
        "bell_probability": {
            "method": "AerSimulator shots=8192",
            "counts": bell,
            "probabilities": {k: round(v / 8192, 4) for k, v in bell.items()},
            "expected": {"00": 0.5, "11": 0.5},
        },
        "ghz_probability": {
            "method": "Statevector.probabilities_dict",
            "probabilities": ghz_probs,
            "expected": {"000": 0.5, "111": 0.5},
        },
        "rz_phase_z_measure": {
            "method": "Statevector.probabilities_dict",
            "probabilities": rz_probs,
            "expected": {"0": 0.5, "1": 0.5},
            "note": "RZ 只改相位，Z 基底測量機率不變",
        },
    }


def ask_llm(prompt: str) -> tuple[str, dict]:
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": prompt},
        ],
        "max_tokens": 512,
        "temperature": 0,
    }
    req = urllib.request.Request(
        URL,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    start = time.monotonic()
    with urllib.request.urlopen(req, timeout=180) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    choice = body["choices"][0]
    return (choice["message"].get("content") or ""), {
        "elapsed_s": round(time.monotonic() - start, 2),
        "finish_reason": choice.get("finish_reason"),
        "usage": body.get("usage"),
    }


def rag_support(hints: list[str]) -> list[dict]:
    """在本地知識庫中找關鍵詞佐證，回報命中檔案與行號。"""
    hits = []
    for path in RAG_FILES:
        if not path.exists():
            continue
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        for hint in hints:
            for idx, line in enumerate(lines, 1):
                if hint.lower() in line.lower():
                    hits.append(
                        {
                            "file": str(path),
                            "line": idx,
                            "keyword": hint,
                            "excerpt": line.strip()[:120],
                        }
                    )
                    break
    return hits


def main() -> int:
    truth = compute_ground_truth()
    results = []

    for case in CASES:
        gt = truth.get(case["id"], case["ground_truth"])
        answer, meta = ask_llm(case["prompt"])
        passed = bool(case["check"](gt, answer))
        results.append(
            {
                "id": case["id"],
                "topic": case["topic"],
                "prompt": case["prompt"],
                "ground_truth": gt,
                "llm_answer": answer[:600],
                "llm_meta": meta,
                "matched": passed,
                "rag_support": rag_support(case["rag_hint"]),
            }
        )
        print(
            f"[{case['id']}] {'MATCH' if passed else 'MISMATCH'} ({meta['elapsed_s']}s, {meta['finish_reason']})"
        )

    report = build_report(truth, results)
    OUTPUT.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\n報告：{OUTPUT}")
    print(f"結果：{report['summary']['matched']}/{report['summary']['total']} matched")
    return 0 if report["summary"]["mismatched"] == 0 else 1


def build_report(truth: dict, results: list[dict]) -> dict:
    """統一產生 summary／conclusion，供即時測試與離線重評分共用。"""
    matched = sum(1 for r in results if r["matched"])
    return {
        "tested_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "model": MODEL,
        "endpoint": URL,
        "method": "Qiskit Aer／Statevector 實際計算 + 本地 RAG 知識庫佐證，逐題比對 LLM 回答",
        "ground_truth": truth,
        "results": results,
        "summary": {
            "total": len(results),
            "matched": matched,
            "mismatched": len(results) - matched,
            "truncated": sum(
                1 for r in results if r["llm_meta"]["finish_reason"] == "length"
            ),
        },
        "conclusion": (
            "全部題目與計算／RAG 一致"
            if matched == len(results)
            else f"{len(results) - matched} 題不一致：LLM 回答不可直接當作 domain 結論，必須交叉核對"
        ),
    }


def rescore_from_report() -> int:
    """用修正後的評分邏輯離線重算既有報告，不再向 LLM 提問。"""
    report = json.loads(OUTPUT.read_text(encoding="utf-8"))
    checks = {case["id"]: case["check"] for case in CASES}
    case_gt = {case["id"]: case["ground_truth"] for case in CASES}
    for result in report["results"]:
        old = result["matched"]
        # 舊報告可能因 bool(gt) 短路 bug 存了 None；用 CASES 的定義補回。
        gt = (
            result["ground_truth"]
            if result["ground_truth"] is not None
            else case_gt[result["id"]]
        )
        result["ground_truth"] = gt
        new = bool(checks[result["id"]](gt, result["llm_answer"]))
        result["matched"] = new
        print(
            f"[{result['id']}] {old and 'MATCH' or 'MISMATCH'}"
            f" → {new and 'MATCH' or 'MISMATCH'}"
        )
    updated = build_report(report["ground_truth"], report["results"])
    updated["rescore_note"] = (
        "以修正後評分邏輯離線重算：0.5 加 digit boundary、移除 bool(gt) 短路"
    )
    OUTPUT.write_text(
        json.dumps(updated, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\n更新報告：{OUTPUT}")
    print(
        f"結果：{updated['summary']['matched']}/{updated['summary']['total']} matched"
    )
    return 0 if updated["summary"]["mismatched"] == 0 else 1


if __name__ == "__main__":
    import sys

    raise SystemExit(rescore_from_report() if "--rescore" in sys.argv else main())
