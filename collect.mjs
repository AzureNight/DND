#!/usr/bin/env bun
// Reads Freebuff's local project databases and writes agent-data.js for index.html.
import { Database } from "bun:sqlite";
import { existsSync, readdirSync, readFileSync, writeFileSync, renameSync } from "node:fs";
import { homedir } from "node:os";
import { basename, join } from "node:path";

const args = process.argv.slice(2);
const watch = args.includes("--watch");
const dirArg = args.find((a) => a.startsWith("--projects-dir="));
const configDir = process.env.FREEBUFF_CONFIG_DIR || join(homedir(), ".config", "freebuff-desktop");
const projectsDir = dirArg ? dirArg.slice("--projects-dir=".length) : join(configDir, "projects");
const statePath = join(configDir, "state.json");
const rootDir = import.meta.dir || process.cwd();
const outPath = join(rootDir, "agent-data.js");
const indexPath = join(rootDir, "index.html");
const DATA_START = "<!-- AGENT_DATA_START -->";
const DATA_END = "<!-- AGENT_DATA_END -->";

function writeAtomic(path, content) {
  const tmp = path + ".tmp";
  try { writeFileSync(tmp, content, "utf8"); renameSync(tmp, path); } catch { writeFileSync(path, content, "utf8"); }
}

function embedInlineData(json) {
  if (!existsSync(indexPath)) return;
  const html = readFileSync(indexPath, "utf8");
  const re = /<!-- AGENT_DATA_START -->[\s\S]*?<!-- AGENT_DATA_END -->/;
  if (!re.test(html)) { console.warn("index.html has no AGENT_DATA markers; skipped inline embed."); return; }
  const safeJson = json.replace(/</g, "\\u003c");
  const block = DATA_START + "\n<script id=\"agent-data-inline\">\nwindow.AGENT_DATA = " + safeJson + ";\n</script>\n" + DATA_END;
  const next = html.replace(re, block);
  if (next !== html) writeAtomic(indexPath, next);
}

function clip(s, n) {
  const t = String(s ?? "").replace(/\s+/g, " ").trim();
  return t.length > n ? t.slice(0, n - 1) + "…" : t;
}

function prettyModel(m) {
  if (!m) return "Default model";
  return String(m).replace(/^fbc\//, "").replace(/^deepseek\//, "").replace(/[-_]/g, " ").replace(/\b\w/g, (c) => c.toUpperCase()).trim();
}

function statusLabel(s) {
  const v = String(s || "").toLowerCase();
  const map = { running: "Working", waiting: "Waiting", stopping: "Stopping", starting: "Starting", pending: "Starting", queued: "Queued", thinking: "Thinking", done: "Done", completed: "Done", complete: "Done", success: "Done", succeeded: "Done", finished: "Done", failed: "Failed", error: "Failed", errored: "Failed", interrupted: "Stopped", stopped: "Stopped", cancelled: "Stopped", canceled: "Stopped", aborted: "Stopped" };
  return map[v] || v.charAt(0).toUpperCase() + v.slice(1);
}

function statusBucket(s) {
  const v = String(s || "").toLowerCase();
  if (["running", "waiting", "stopping", "starting", "pending", "queued", "thinking", "in_progress"].includes(v)) return "active";
  if (["done", "completed", "complete", "success", "succeeded", "finished"].includes(v)) return "done";
  if (["failed", "error", "errored"].includes(v)) return "failed";
  if (["interrupted", "stopped", "cancelled", "canceled", "aborted"].includes(v)) return "stopped";
  return "other";
}

function summarizeInput(toolName, input) {
  if (input == null) return "";
  if (typeof input === "string") return clip(input, 180);
  if (typeof input !== "object") return clip(String(input), 180);
  const order = ["command", "cmd", "file_path", "path", "paths", "pattern", "query", "url", "objective", "prompt", "description", "name", "task", "message", "text", "model", "skills"];
  for (const k of order) {
    if (input[k] == null) continue;
    const v = Array.isArray(input[k]) ? input[k].join(", ") : typeof input[k] === "object" ? JSON.stringify(input[k]) : String(input[k]);
    if (v.trim()) return clip(v, 180);
  }
  const keys = Object.keys(input);
  if (!keys.length) return "";
  return clip(keys.map((k) => k + "=" + JSON.stringify(input[k])).join(" "), 180);
}

function summarizePart(p) {
  if (!p || typeof p !== "object") return null;
  switch (p.kind) {
    case "text": { const t = clip(p.text, 320); return t ? { kind: "text", text: t } : null; }
    case "reasoning": { const t = clip(p.text, 280); return t ? { kind: "reasoning", text: t } : null; }
    case "tool": return { kind: "tool", toolName: p.toolName || "tool", status: p.status || (p.output !== undefined ? "done" : ""), detail: summarizeInput(p.toolName, p.input) };
    case "agent": case "subagent": return { kind: "agent", text: ("Started subagent " + (p.displayName || p.name || p.agentType || "")).trim() };
    case "changes": { const n = Array.isArray(p.files) ? p.files.length : 0; return n ? { kind: "changes", text: n + " file" + (n === 1 ? "" : "s") + " changed" } : null; }
    case "compaction": return { kind: "note", text: "Compacted the conversation" };
    case "notice": return p.text ? { kind: "note", text: clip(p.text, 200) } : null;
    case "user": return p.text ? { kind: "user", text: clip(p.text, 280) } : null;
    default: return null;
  }
}

function summarizeParts(parts) {
  const out = [];
  for (const p of parts || []) { const s = summarizePart(p); if (s) out.push(s); }
  return out;
}

let counter = 0;
function agentNode(p, ctx) {
  const id = String(p.id || p.agentId || "agent-" + (++counter));
  const steps = summarizeParts(p.blocks);
  const lastTool = [...steps].reverse().find((s) => s.kind === "tool");
  const lastStep = [...steps].reverse().find((s) => s.kind === "text" || s.kind === "tool") || steps[steps.length - 1] || null;
  const status = p.status || "unknown";
  const node = {
    id,
    parentId: null,
    depth: 0,
    displayName: p.displayName || p.name || p.agentType || "Subagent",
    name: p.name || "",
    agentType: p.agentType || "",
    prompt: clip(p.prompt, 360),
    status,
    statusLabel: statusLabel(status),
    bucket: statusBucket(status),
    statusDetail: clip(p.statusDetail, 160),
    stepCount: steps.length,
    steps: steps.slice(-28),
    lastTool: lastTool ? { toolName: lastTool.toolName, status: lastTool.status, detail: lastTool.detail } : null,
    lastAction: lastStep || (p.prompt ? { kind: "prompt", text: clip(p.prompt, 280) } : { kind: "status", text: statusLabel(status) }),
  };
  ctx.nodes.push(node);
  ctx.byId.set(id, node);
  for (const b of p.blocks || []) {
    if (b && (b.kind === "agent" || b.kind === "subagent")) {
      const child = agentNode(b, ctx);
      child.parentId = id;
      child.depth = Math.min(node.depth + 1, 4);
    }
  }
  return node;
}

function collectAgentsFromParts(parts, ctx) {
  for (const p of parts || []) {
    if (p && (p.kind === "agent" || p.kind === "subagent")) agentNode(p, ctx);
  }
}

function loadProjectNames() {
  const map = new Map();
  try {
    const st = JSON.parse(readFileSync(statePath, "utf8"));
    for (const [p, v] of Object.entries(st.projects || {})) if (v && v.name) map.set(p, v.name);
  } catch {}
  return map;
}

function mainLatestActivity(parts, userText) {
  const steps = summarizeParts(parts);
  let last = [...steps].reverse().find((s) => s.kind === "text" || s.kind === "tool" || s.kind === "agent" || s.kind === "reasoning" || s.kind === "user");
  if (!last && userText) last = { kind: "user", text: clip(userText, 280) };
  return { lastAction: last, steps, stepCount: steps.length };
}

function collect() {
  const names = loadProjectNames();
  const threads = [];
  const distinctProjects = new Set();
  let runningThreads = 0, totalSubagents = 0, activeSubagents = 0, doneSubagents = 0, failedSubagents = 0, stoppedSubagents = 0;

  if (!existsSync(projectsDir)) {
    return { generatedAt: Date.now(), generatedAtIso: new Date().toISOString(), projectsDir, stats: { threads: 0, runningThreads: 0, subagents: 0, activeSubagents: 0, doneSubagents: 0, failedSubagents: 0, stoppedSubagents: 0, projects: 0, withSubagents: 0 }, threads: [] };
  }

  for (const dir of readdirSync(projectsDir, { withFileTypes: true }).filter((d) => d.isDirectory())) {
    const dirPath = join(projectsDir, dir.name);
    const projectJsonPath = join(dirPath, "project.json");
    const dbPath = join(dirPath, "desktop-v2.db");
    if (!existsSync(projectJsonPath) || !existsSync(dbPath)) continue;
    let meta = {};
    try { meta = JSON.parse(readFileSync(projectJsonPath, "utf8")); } catch {}
    const projectPath = meta.projectPath || "";
    const projectName = names.get(projectPath) || (projectPath ? basename(projectPath) : dir.name);
    const location = names.size && projectPath && names.has(projectPath) ? (names.get(projectPath + "__x__") || "") : "";
    let db;
    try { db = new Database(dbPath, { readonly: true }); } catch { continue; }

    let projectLocation = "local";
    try {
      const st = JSON.parse(readFileSync(statePath, "utf8"));
      const info = (st.projects || {})[projectPath];
      if (info && info.location) projectLocation = info.location;
    } catch {}

    const threadRows = db.query("SELECT id,title,status,turn_state,last_prompt_at,last_turn_finished_at,last_turn_outcome,model,execution_mode,branch,created_at,updated_at,sidebar_archived_at,resolved_at FROM threads ORDER BY updated_at DESC").all();
    for (const tr of threadRows) {
      let lastAssistant = null, lastMessage = null;
      try { lastAssistant = db.query("SELECT seq, parts_json, ts FROM messages WHERE thread_id=? AND role='assistant' ORDER BY seq DESC LIMIT 1").get(tr.id); } catch {}
      try { lastMessage = db.query("SELECT role, parts_json, ts FROM messages WHERE thread_id=? ORDER BY seq DESC LIMIT 1").get(tr.id); } catch {}
      const agentRows = db.query("SELECT seq, parts_json, ts FROM messages WHERE thread_id=? AND (parts_json LIKE '%\"kind\":\"agent\"%' OR parts_json LIKE '%\"kind\":\"subagent\"%') ORDER BY seq").all(tr.id);

      const ctx = { nodes: [], byId: new Map() };
      for (const r of agentRows) {
        let parts = [];
        try { parts = JSON.parse(r.parts_json); } catch {}
        collectAgentsFromParts(parts, ctx);
      }
      const seen = new Set();
      const subagents = [];
      for (const n of ctx.nodes) {
        if (seen.has(n.id)) continue;
        seen.add(n.id);
        subagents.push(n);
      }
      // byId keeps latest properties; merge if duplicate id appeared later
      for (const n of subagents) {
        const latest = ctx.byId.get(n.id);
        if (latest && latest !== n) Object.assign(n, latest);
      }

      let userText = "";
      try {
        if (lastMessage && lastMessage.role === "user") {
          const p = JSON.parse(lastMessage.parts_json || "[]");
          const t = (p || []).find((x) => x && x.kind === "text");
          userText = t ? t.text : "";
        }
      } catch {}

      let lastAction = null, steps = [], stepCount = 0;
      if (lastAssistant) {
        try {
          const parts = JSON.parse(lastAssistant.parts_json || "[]");
          const info = mainLatestActivity(parts, "");
          lastAction = info.lastAction;
          steps = info.steps;
          stepCount = info.stepCount;
        } catch {}
      }
      if (!lastAction && userText) lastAction = { kind: "user", text: clip(userText, 280) };

      const running = tr.turn_state === "running";
      if (running) runningThreads++;
      for (const a of subagents) {
        totalSubagents++;
        if (a.bucket === "active") activeSubagents++;
        if (a.bucket === "done") doneSubagents++;
        if (a.bucket === "failed") failedSubagents++;
        if (a.bucket === "stopped") stoppedSubagents++;
      }

      const activityAt = Math.max(Number(lastMessage?.ts || 0), Number(tr.updated_at || 0), Number(tr.last_prompt_at || 0));
      const threadRecord = {
        id: tr.id,
        title: tr.title || "Untitled thread",
        project: projectName,
        projectPath,
        location: projectLocation,
        status: tr.status || "open",
        turnState: tr.turn_state || "idle",
        outcome: tr.last_turn_outcome || null,
        model: prettyModel(tr.model),
        modelRaw: tr.model || null,
        mode: tr.execution_mode || "local",
        branch: tr.branch || null,
        archived: Boolean(tr.sidebar_archived_at),
        createdAt: tr.created_at || null,
        updatedAt: tr.updated_at || null,
        lastPromptAt: tr.last_prompt_at || null,
        lastFinishedAt: tr.last_turn_finished_at || null,
        activityAt,
        running,
        main: {
          status: running ? "running" : "idle",
          statusLabel: running ? "Working" : "Idle",
          bucket: running ? "active" : "idle",
          lastAction,
          steps: steps.slice(-18),
          stepCount,
          lastMessageTs: lastAssistant ? lastAssistant.ts : null,
        },
        subagents,
        counts: {
          total: subagents.length,
          active: subagents.filter((a) => a.bucket === "active").length,
          done: subagents.filter((a) => a.bucket === "done").length,
          failed: subagents.filter((a) => a.bucket === "failed").length,
          stopped: subagents.filter((a) => a.bucket === "stopped").length,
          other: subagents.filter((a) => !["active", "done", "failed", "stopped"].includes(a.bucket)).length,
        },
      };
      threads.push(threadRecord);
      distinctProjects.add(projectPath || dir.name);
    }
    try { db.close(); } catch {}
  }

  threads.sort((a, b) => (Number(b.running) - Number(a.running)) || (b.activityAt - a.activityAt));
  const stats = {
    threads: threads.length,
    runningThreads,
    subagents: totalSubagents,
    activeSubagents,
    doneSubagents,
    failedSubagents,
    stoppedSubagents,
    projects: distinctProjects.size,
    withSubagents: threads.filter((t) => t.counts.total > 0).length,
  };

  const payload = { generatedAt: Date.now(), generatedAtIso: new Date().toISOString(), projectsDir, stats, threads };
  const json = JSON.stringify(payload);
  const js = "// Generated by collect.mjs. Do not edit by hand.\nwindow.AGENT_DATA = " + json + ";\n";
  writeAtomic(outPath, js);
  embedInlineData(json);
  console.log("Wrote " + outPath + " + inline data — " + stats.threads + " agents, " + stats.runningThreads + " working, " + stats.subagents + " subagents, " + stats.activeSubagents + " active.");
}

collect();
if (watch) {
  let last = "";
  setInterval(() => {
    const stamp = String(Date.now());
    try {
      collect();
      last = stamp;
    } catch (e) {
      console.error("collect failed:", e && e.message ? e.message : e);
    }
  }, 2000);
}