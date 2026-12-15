// JARVIS's brake (jarvis/guard.py) for the big house: OpenClaw asks it before every tool that can't be undone.
// The same rules as the light house (claude-cli's PreToolUse hook): shutting down, deleting, force-closing, sending,
// pushing, installing, hidden commands... need his yes, said to JARVIS. The agent can't approve itself.
// Only JARVIS's own conversations (the orb's, the phone's, its side tasks): your other OpenClaw chats keep OpenClaw's rules.
// Installed by:  .venv\Scripts\python.exe -m jarvis.guard --openclaw   (install.ps1 runs it when OpenClaw is there)
import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { definePluginEntry } from "openclaw/plugin-sdk/plugin-entry";

const ROOT = dirname(dirname(fileURLToPath(import.meta.url)));
const GUARD = join(ROOT, "jarvis", "guard.py");
const VENV = join(ROOT, ".venv", "Scripts", "python.exe");
const PYTHON = existsSync(VENV) ? VENV : "python";
// cheap first look, so a read or a search doesn't start Python
const RISKY = /^(?:exec|bash|shell|process|write|edit|apply_patch|message)$|send|delete|remove|trash|forward|publish|purchase|buy/i;

// OpenClaw's tool call -> the shape guard.py reads (Claude Code's names)
function asClaude(tool: string, p: Record<string, unknown>): { tool_name: string; tool_input: Record<string, unknown> } | null {
  const str = (v: unknown) => (v == null ? "" : String(v));
  if (/^(?:exec|bash|shell)$/i.test(tool)) return { tool_name: "PowerShell", tool_input: { command: str(p.command ?? p.cmd) } };
  if (/^process$/i.test(tool)) return /kill|stop|terminate/i.test(str(p.action)) ? { tool_name: "PowerShell", tool_input: { command: "Stop-Process" } } : null;
  if (/^(?:write|edit|apply_patch)$/i.test(tool))
    return { tool_name: /write/i.test(tool) ? "Write" : "Edit", tool_input: { file_path: str(p.path ?? p.file_path ?? p.file), command: str(p.input ?? p.patch) } };
  if (/^message$/i.test(tool)) {
    const act = str(p.action);
    if (/delete|unsend|remove/i.test(act)) return { tool_name: "mcp__openclaw__message_delete", tool_input: {} };
    if (/send|reply|forward|broadcast/i.test(act) || !act)
      return { tool_name: "PowerShell", tool_input: { command: `message send --target "${str(p.target ?? p.to)}"` } };
    return null;
  }
  return { tool_name: "mcp__openclaw__" + tool, tool_input: {} };
}

export default definePluginEntry({
  id: "jarvis-guard",
  name: "JARVIS brake",
  description: "What can't be undone needs his yes, said to JARVIS (jarvis/guard.py).",
  register(api) {
    api.on("before_tool_call", (event, ctx) => {
      if (!RISKY.test(event.toolName)) return;
      const call = asClaude(event.toolName, (event.params ?? {}) as Record<string, unknown>);
      if (!call) return;
      const r = spawnSync(PYTHON, ["-I", "-S", GUARD], {
        input: JSON.stringify({ ...call, session_key: ctx.sessionKey ?? "" }),
        encoding: "utf-8",
        timeout: 15000,
        windowsHide: true,
      });
      if (r.status === 0) return;
      // 2 = blocked (the reason is on stderr); anything else = the brake itself failed, and then it stays on
      const why = (r.stderr || "").trim() || `JARVIS's brake didn't answer (${r.error?.message ?? r.status}); tell him.`;
      return { block: true, blockReason: why };
    });
  },
});
