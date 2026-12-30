// Three ways to reach the same Python engine. The page never calculates a factor itself.
//   server   python scripts/serve.py on this computer
//   browser  the same package running in Pyodide, inside a worker
//   snapshot stored records made by the engine at build time (read only)

let mode = null;
let snapshot = null;
let worker = null;
let booting = null;
let onState = () => {};
const waiting = new Map();
let sequence = 0;

export const transport = {
  async connect(listener) {
    onState = listener;
    // scripts/build_site.py marks the static build. Everything else is served by scripts/serve.py.
    if (!document.documentElement.hasAttribute("data-static")) {
      mode = "server";
      return onState({ mode, text: "计算位置：本机 Python 后端" });
    }
    snapshot = await (await fetch("data/snapshot.json")).json();
    mode = "snapshot";
    onState({ mode, text: "当前显示预计算示例。开始检验时会在浏览器里启动 Python 引擎。" });
  },

  get mode() { return mode; },

  async call(method, params = {}) {
    if (mode === "server") {
      const reply = await fetch("api", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ method, params }) });
      return reply.json();
    }
    if (mode === "snapshot") {
      const stored = fromSnapshot(method, params);
      if (stored) return stored;
      try { await boot(); } catch (error) {
        return { error: `浏览器引擎没有启动成功（${error.message}）。预计算示例仍可查看；要重新计算，请按代码仓库的说明在本机运行。` };
      }
    }
    const reply = await ask(method, params);
    // Stored examples stay readable next to runs made in this browser.
    if (method === "history" && !reply.error) return { runs: [...reply.runs, ...snapshot.history.runs.map((r) => ({ ...r, stored: true }))] };
    if (reply.error && ["get", "report"].includes(method)) return fromSnapshot(method, params) || reply;
    return reply;
  },
};

function fromSnapshot(method, params) {
  if (method === "status") return snapshot.status;
  if (method === "history") return { runs: snapshot.history.runs.map((r) => ({ ...r, stored: true })) };
  if (method === "get" && snapshot.runs[params.run_id]) return { ...snapshot.runs[params.run_id], stored: true };
  if (method === "report" && snapshot.reports[params.run_id]) return snapshot.reports[params.run_id];
  return null;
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
