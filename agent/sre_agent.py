#!/usr/bin/env python3
"""Baseline AI SRE agent: investigates a Kubernetes/Azure incident with read-only commands.

- Uses the Gemini API (REST, standard library only - nothing to pip install).
- The model can only call one tool: run_command, limited to read-only kubectl / az commands.
- Run it in a terminal switched to the AI read-only logins: `source scripts/ai-env.sh`.

Usage:
  python3 agent/sre_agent.py "Smoke test alert fired for staging. Find the root cause." --out result.txt
"""
import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import time
import urllib.error
import urllib.request

API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
MAX_STEPS = 15          # hard cap on AI calls per investigation (protects the free-tier quota)
MAX_OUTPUT = 6000       # characters of command output sent back to the model
CMD_TIMEOUT = 30        # seconds per command

SYSTEM_PROMPT = """You are an SRE investigating an incident on an Azure Kubernetes Service (AKS) platform.
You can run READ-ONLY kubectl and az commands with the run_command tool. You cannot change anything.
Investigate step by step: look at the evidence, form a hypothesis, then confirm it with more evidence.
Never guess values you have not seen (for example image tags or secret names).
Check timestamps: separate CURRENT problems from old, already-resolved ones. If nothing is broken right now, say so instead of inventing a cause.
When you are confident, stop calling tools and answer in exactly this format:
ROOT CAUSE: <one or two sentences>
EVIDENCE: <the specific facts you observed that prove it>
SUGGESTED FIX: <what a human should do; you must not do it yourself>
CONFIDENCE: <high | medium | low>"""

TOOLS = [{
    "functionDeclarations": [{
        "name": "run_command",
        "description": "Run one read-only kubectl or az CLI command and return its output. "
                       "Allowed: kubectl get/describe/logs/top/events/rollout history/auth can-i, "
                       "and az ... show/list commands (e.g. az acr repository show-tags). No pipes, redirects or shell syntax.",
        "parameters": {
            "type": "object",
            "properties": {"command": {"type": "string", "description": "The full command, e.g. kubectl get pods -n staging"}},
            "required": ["command"],
        },
    }]
}]

KUBECTL_VERBS = {"get", "describe", "logs", "top", "events", "explain", "api-resources", "version", "cluster-info"}
KUBECTL_TWO_WORD = {("rollout", "history"), ("rollout", "status"), ("auth", "can-i")}
AZ_DENY = {"create", "delete", "update", "set", "reset", "purge", "recover", "start", "stop", "restart",
           "scale", "login", "logout", "invoke", "run-command", "import", "deploy", "assign", "add",
           "remove", "upgrade", "rotate", "regenerate", "get-credentials", "download"}
SHELL_CHARS = re.compile(r"[;&|<>`$\\\n]")


def check_command(cmd: str):
    """Return (ok, reason). Second safety layer on top of the read-only logins."""
    if SHELL_CHARS.search(cmd):
        return False, "shell syntax (pipes, redirects, ;, $, backticks) is not allowed"
    try:
        parts = shlex.split(cmd)
    except ValueError as e:
        return False, f"could not parse command: {e}"
    if not parts:
        return False, "empty command"
    if parts[0] == "kubectl":
        words = [p for p in parts[1:] if not p.startswith("-")]
        if not words:
            return False, "no kubectl verb"
        if words[0] in KUBECTL_VERBS or tuple(words[:2]) in KUBECTL_TWO_WORD:
            if any(p.startswith("--raw") or p.startswith("--kubeconfig") or p.startswith("--token") for p in parts):
                return False, "--raw/--kubeconfig/--token flags are not allowed"
            return True, ""
        return False, f"kubectl '{words[0]}' is not a read-only verb"
    if parts[0] == "az":
        words = [p for p in parts[1:] if not p.startswith("-")]
        if any(w in AZ_DENY for w in words):
            return False, "only read-only az commands (show/list) are allowed"
        if not any(w in ("show", "list", "list-usage", "query", "show-tags", "show-manifests") for w in words):
            return False, "az commands must be show/list/query commands"
        return True, ""
    return False, "only kubectl and az commands are allowed"


def run_command(cmd: str) -> str:
    ok, reason = check_command(cmd)
    if not ok:
        return f"BLOCKED: {reason}"
    try:
        p = subprocess.run(shlex.split(cmd), capture_output=True, text=True, timeout=CMD_TIMEOUT)
        out = (p.stdout + ("\n" + p.stderr if p.stderr else "")).strip() or "(no output)"
    except subprocess.TimeoutExpired:
        out = f"(command timed out after {CMD_TIMEOUT}s)"
    except FileNotFoundError:
        out = "(command not found)"
    if len(out) > MAX_OUTPUT:
        out = out[:MAX_OUTPUT] + f"\n...(truncated, {len(out) - MAX_OUTPUT} more characters)"
    return out


def call_gemini(model, key, contents, stats):
    body = {"systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]}, "contents": contents, "tools": TOOLS}
    data = json.dumps(body).encode()
    for attempt in range(4):
        req = urllib.request.Request(API.format(model=model, key=key), data=data,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                resp = json.load(r)
            stats["requests"] += 1
            stats["tokens"] += resp.get("usageMetadata", {}).get("totalTokenCount", 0)
            return resp
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")
            if e.code in (429, 500, 503) and attempt < 3:
                wait = 30 * (attempt + 1)
                print(f"   (Gemini HTTP {e.code}, waiting {wait}s and retrying)", flush=True)
                time.sleep(wait)
                continue
            sys.exit(f"Gemini API error {e.code}: {detail[:500]}")
    sys.exit("Gemini API: too many retries")


def investigate(task, model, key, log):
    stats = {"requests": 0, "tokens": 0, "commands": 0, "blocked": 0}
    start = time.time()
    contents = [{"role": "user", "parts": [{"text": task}]}]
    answer = None
    for step in range(1, MAX_STEPS + 1):
        resp = call_gemini(model, key, contents, stats)
        cand = (resp.get("candidates") or [{}])[0]
        content = cand.get("content") or {"role": "model", "parts": []}
        contents.append(content)  # send back exactly what the model returned (keeps thought signatures)
        calls = [p["functionCall"] for p in content.get("parts", []) if "functionCall" in p]
        if not calls:
            answer = "".join(p.get("text", "") for p in content.get("parts", [])).strip()
            break
        results = []
        for c in calls:
            cmd = (c.get("args") or {}).get("command", "")
            out = run_command(cmd)
            stats["commands"] += 1
            stats["blocked"] += out.startswith("BLOCKED")
            log(f"\n[step {step}] $ {cmd}\n{out[:800]}{'...' if len(out) > 800 else ''}")
            results.append({"functionResponse": {"name": c.get("name", "run_command"),
                                                 "response": {"output": out}}})
        contents.append({"role": "user", "parts": results})
    if answer is None:
        contents.append({"role": "user", "parts": [{"text": "Step limit reached. Give your final answer now in the required format."}]})
        resp = call_gemini(model, key, contents, stats)
        parts = ((resp.get("candidates") or [{}])[0].get("content") or {}).get("parts", [])
        answer = "".join(p.get("text", "") for p in parts).strip()
    stats["seconds"] = round(time.time() - start)
    return answer, stats


def main():
    ap = argparse.ArgumentParser(description="Baseline read-only AI SRE agent (Gemini)")
    ap.add_argument("task", help="What to investigate, e.g. 'Smoke test alert fired for staging. Find the root cause.'")
    ap.add_argument("--out", help="Save the full transcript and answer to this file")
    args = ap.parse_args()
    key = os.environ.get("GEMINI_API_KEY") or sys.exit("GEMINI_API_KEY is not set")
    model = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
    lines = []

    def log(text):
        print(text, flush=True)
        lines.append(text)

    log(f"Task: {args.task}\nModel: {model}")
    answer, stats = investigate(args.task, model, key, log)
    log("\n================ FINAL ANSWER ================\n" + (answer or "(no answer)"))
    log(f"\nStats: {stats['seconds']}s, {stats['requests']} AI requests, {stats['tokens']} tokens, "
        f"{stats['commands']} commands ({stats['blocked']} blocked)")
    if args.out:
        with open(args.out, "w") as f:
            f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
