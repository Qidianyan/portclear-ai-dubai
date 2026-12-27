importScripts("./pyodide.js");
async function start() {
  const py = await loadPyodide({ indexURL: new URL("./", location.href).href });
  const bundle = await (await fetch("./desk.json")).json();
  py.FS.mkdirTree("/desk/backend");
  for (const [name, value] of Object.entries(bundle))
    py.FS.writeFile("/desk/" + name, value);
  py.runPython(
    "import sys\nsys.path[:0]=['/desk','/desk/backend']\nfrom bridge import dispatch",
  );
  const call = py.globals.get("dispatch");
  self.onmessage = ({ data: { id, input } }) => {
    try {
      self.postMessage({ id, result: JSON.parse(call(JSON.stringify(input))) });
    } catch {
      self.postMessage({
        id,
        error: input.check
          ? "File failed integrity or replay checks."
          : "Check text, decimal places and input ranges.",
      });
    }
  };
  postMessage({ ready: true });
}
start().catch((e) => {
  postMessage({ failed: true, reason: String(e) });
});
