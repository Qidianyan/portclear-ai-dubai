"""Bundle the pinned WebAssembly interpreter and the shared Python modules."""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

here = Path(__file__).resolve().parent
src = here.parents[1] / "backend"
sys.path.insert(0, str(src))
from catalog import A, B

target = here / "dist/runtime"
target.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
    if os.getenv("PYODIDE_TGZ"):
        archive = Path(os.environ["PYODIDE_TGZ"])
    else:
        subprocess.run(
            ["npm", "pack", "pyodide@0.29.3", "--silent", "--ignore-scripts"],
            check=True,
            cwd=tmp,
        )
        archive = Path(tmp) / "pyodide-0.29.3.tgz"
    if (
        hashlib.sha256(archive.read_bytes()).hexdigest()
        != "924f3167d6bf5e553bda392615eaa82edd82a9cffc32a1cc49853a926b148c5c"
    ):
        raise ValueError("Unexpected runtime archive")
    with tarfile.open(archive) as tar:
        for f in [
            "pyodide.js",
            "pyodide.asm.js",
            "pyodide.asm.wasm",
            "python_stdlib.zip",
            "pyodide-lock.json",
        ]:
            if "package/" + f in tar.getnames():
                content = tar.extractfile("package/" + f).read()
                if f.endswith(".js"):
                    # Dedicated virtual filesystem root for the browser runtime.
                    content = content.replace(b'"/home"', b'"/workspace"').replace(
                        b'"/home/', b'"/workspace/'
                    )
                    content = content.split(b"//# sourceMappingURL=")[0]
                (target / f).write_bytes(content)
bundle = {
    "backend/" + f: (src / f).read_text()
    for f in (
        "catalog.py",
        "documents.py",
        "engine.py",
        "watch.py",
        "rules.json",
        "un.json",
    )
}
# Canonical Unicode escapes match the English source archive byte for byte.
for key in ("backend/catalog.py", "backend/documents.py"):
    bundle[key] = re.sub(
        r"[\u0600-\u06ff\u3400-\u9fff]",
        lambda m: chr(92) + "u" + format(ord(m[0]), "04x"),
        bundle[key],
    )
bundle.update(
    {
        "backend/weights.json": json.dumps([A.tolist(), B.tolist()]),
        "verify_receipt.py": (src.parent / "verify_receipt.py").read_text(),
        "bridge.py": (here / "bridge.py").read_text(),
    }
)
(target / "desk.json").write_text(json.dumps(bundle, separators=(",", ":")))
for f in ["worker.js", "RUNTIME_NOTICES.txt"]:
    shutil.copyfile(here / f, target / f)
