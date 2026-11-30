"""Запити до локальної моделі Ollama з кешем відповідей — спільне для завдань з LLM.

Відповідь зберігається в <тека>/runs/<назва>.json разом із запитом і параметрами. Якщо файл уже є,
модель не викликається, тож оцінювання відтворюється без Ollama.
"""
import json
import re
import time
import urllib.request
from pathlib import Path

MODEL, URL = "qwen3:14b", "http://localhost:11434/api/chat"


def ask(folder, name, prompt, seed=1, temperature=0.4, num_predict=6000, num_ctx=16384, system=None):
    f = Path(folder) / "runs" / f"{name}.json"
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
    options = {"temperature": temperature, "seed": seed, "num_predict": num_predict, "num_ctx": num_ctx}
    body = json.dumps({"model": MODEL, "think": False, "stream": False, "messages": messages,
                       "options": options}).encode()
    t0 = time.time()
    req = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=3600) as r:
        answer = json.load(r)
    record = {"model": MODEL, "options": options, "messages": messages, "content": answer["message"]["content"],
              "done_reason": answer.get("done_reason"), "eval_count": answer.get("eval_count"),
              "seconds": round(time.time() - t0, 1)}
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print(f"[llm] {name}: {record['eval_count']} токенів, {record['seconds']} с", flush=True)
    return record


def code_block(text):
    """Перший блок ```…``` відповіді, а якщо блоків немає — уся відповідь."""
    m = re.search(r"```[A-Za-z]*[ \t]*\r?\n(.*?)```", text, re.S)
    return (m.group(1) if m else text).strip() + "\n"
