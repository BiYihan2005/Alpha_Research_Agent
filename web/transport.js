// Three ways to reach the same Python engine. The page never calculates a factor itself.
//   server   python scripts/serve.py on this computer
//   browser  the same package running in Pyodide, inside a worker
//   snapshot stored records made by the engine at build time (read only)

let mode = null;
let snapshot = { history: { runs: [] }, runs: {}, reports: {}, quotes: [] };
let restoreHistory = false;
let worker = null;
let booting = null;
let onState = () => {};
const waiting = new Map();
let sequence = 0;

export const transport = {
  async connect(listener) {
    onState = listener;
    mode = document.documentElement.hasAttribute("data-static") ? "snapshot" : "server";
    try {
      const response = await fetch("data/snapshot.json");
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const data = await response.json();
      if (!data.status || !data.runs || !data.reports || !Array.isArray(data.history?.runs)) throw new Error("示例格式错误");
      snapshot = data;
    } catch (error) {
      // A failed example build must not stop the local workbench.
      console.warn("预计算示例不可用", error);
      snapshot = { history: { runs: [] }, runs: {}, reports: {}, quotes: [] };
    }
    if (mode === "server") {
      return onState({ mode, text: "计算位置：本机 Python 后端" });
    }
    restoreHistory = await hasSavedMemory();
    onState({ mode, text: snapshot.status ? "当前显示预计算示例。开始检验时会在浏览器里启动 Python 引擎。" : "预计算示例不可用，正在启动浏览器引擎。" });
  },

  get mode() { return mode; },
  get catalog() { return snapshot; },

  async call(method, params = {}) {
    // The catalogue is read-only. Never insert its runs into the user's trial history.
    const id = params.run_id;
    if (method === "get" && Object.hasOwn(snapshot.runs, id)) return { ...snapshot.runs[id], stored: true };
    if (method === "report" && Object.hasOwn(snapshot.reports, id)) return { ...snapshot.reports[id], stored: true };
    let reply;
    if (mode === "server") {
      const response = await fetch("api", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ method, params }) });
      reply = await response.json();
    } else {
      if (mode === "snapshot") {
        if (method === "status" && snapshot.status) return snapshot.status;
        if (method === "history" && !restoreHistory) return historyWithExamples([]);
        try { await boot(); } catch (error) {
          if (method === "history") return historyWithExamples([]);
          return { error: `浏览器引擎没有启动成功（${error.message}）。请检查网络，或按仓库说明使用本机版。` };
        }
      }
      reply = await ask(method, params);
    }
    return method === "history" && !reply.error ? historyWithExamples(reply.runs) : reply;
  },
};

function historyWithExamples(personal) {
  return { runs: [...personal, ...snapshot.history.runs.map((row) => ({ ...row, stored: true }))] };
}

// Only launch the worker to read history when a previous visit saved a database.
// Check the key, without loading the SQLite bytes into the main browser thread.
async function hasSavedMemory() {
  try {
    if (indexedDB.databases && !(await indexedDB.databases()).some(db => db.name === "alpha-lens")) return false;
    return await new Promise((resolve) => {
      const request = indexedDB.open("alpha-lens");
      request.onupgradeneeded = () => request.transaction.abort(); // Do not create an empty database.
      request.onerror = request.onblocked = () => resolve(false);
      request.onsuccess = () => {
        const db = request.result;
        try {
          const key = db.transaction("files").objectStore("files").getKey("memory");
          key.onsuccess = () => resolve(key.result !== undefined);
          key.onerror = () => resolve(false);
        } catch { resolve(false); }
        finally { db.close(); }
      };
    });
  } catch { return false; } // Storage may be disabled in private browsing.
}

function ask(method, params) {
  return new Promise((resolve, reject) => {
    waiting.set(++sequence, { resolve, reject });
    worker.postMessage({ id: sequence, method, params: JSON.stringify(params) });
  });
}

function boot() {
  booting ??= new Promise((resolve, reject) => {
    onState({ mode, text: "正在启动浏览器里的 Python 引擎，首次约需下载 20 MB…" });
    worker = new Worker("worker.js");
    worker.onmessage = ({ data }) => {
      if (data.ready) {
        mode = "browser";
        onState({ mode, text: "计算位置：你的浏览器（Python 引擎）" });
        resolve();
      } else if (data.fatal) {
        fail(new Error(data.fatal));
      } else if (data.stage) {
        onState({ mode, text: data.stage });
      } else {
        const job = waiting.get(data.id);
        waiting.delete(data.id);
        job?.resolve(JSON.parse(data.reply));
      }
    };
    worker.onerror = () => fail(new Error("无法加载运行文件"));
    function fail(error) {
      worker.terminate();
      booting = null;
      onState({ mode: "snapshot", text: "浏览器引擎不可用，仅显示预计算示例" });
      reject(error);
    }
  });
  return booting;
}
