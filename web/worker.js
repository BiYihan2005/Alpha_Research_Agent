// Runs the Python package from engine.zip unchanged. Records are kept in this browser only.
const PYODIDE = "https://cdn.jsdelivr.net/pyodide/v0.29.3/full/";
const DB_FILE = "/home/pyodide/alpha_agent.db";
let service;
let py;

function store(mode, run) {
  return new Promise((resolve, reject) => {
    const open = indexedDB.open("alpha-lens", 1);
    open.onupgradeneeded = () => open.result.createObjectStore("files");
    open.onerror = () => reject(open.error);
    open.onsuccess = () => {
      const request = run(open.result.transaction("files", mode).objectStore("files"));
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error);
    };
  });
}

async function start() {
  importScripts(`${PYODIDE}pyodide.js`);
  py = await loadPyodide({ indexURL: PYODIDE });
  postMessage({ stage: "正在加载 numpy 与 pandas…" });
  await py.loadPackage(["numpy", "pandas", "sqlite3"]);
  postMessage({ stage: "正在加载研究引擎…" });
  const archive = await fetch("engine.zip");
  if (!archive.ok) throw new Error("缺少 engine.zip");
  py.unpackArchive(await archive.arrayBuffer(), "zip");
  try {
    const saved = await store("readonly", (files) => files.get("memory"));
    if (saved) py.FS.writeFile(DB_FILE, saved);
  } catch { /* Private windows may refuse storage. Records then last until the page closes. */ }
  py.runPython(`
from alpha_agent.memory.store import ExperimentStore
from alpha_agent.service import ResearchService
service = ResearchService(ExperimentStore("${DB_FILE}"), runtime="浏览器内 Python")
`);
  service = py.globals.get("service");
}

const ready = start().then(() => postMessage({ ready: true }), (error) => postMessage({ fatal: String(error.message || error).slice(0, 200) }));

onmessage = async ({ data }) => {
  await ready;
  let reply;
  try {
    reply = service.call_json(data.method, data.params);
  } catch (error) {
    console.error(error);
    reply = JSON.stringify({ error: "计算过程出错，请换一个公式或刷新页面重试。" });
  }
  postMessage({ id: data.id, reply });
  if (data.method === "step" && JSON.parse(reply).status === "done") {
    try { await store("readwrite", (files) => files.put(py.FS.readFile(DB_FILE), "memory")); } catch { /* See above. */ }
  }
};
