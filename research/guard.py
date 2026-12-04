"""What refuses a model's code before it is run: imports outside the project's list, the builtins that reach
files, code or frames, dunder access and file methods. The sandbox is the real wall; this catches the plain
cases early and says why."""
import ast

FORBIDDEN_NAMES = {"open", "exec", "eval", "compile", "__import__", "globals", "locals", "vars", "input",
                   "breakpoint", "memoryview", "setattr", "delattr", "getattr"}
FORBIDDEN_ATTRS = {"f_back", "f_locals", "f_globals", "f_builtins", "f_code", "gi_frame", "cr_frame", "ag_frame",
                   "tb_frame", "tb_next", "gi_code", "co_code", "func_globals", "ctypes", "ctypeslib", "testing"}
FILE_ATTRS = {"load", "save", "loadtxt", "fromfile", "tofile", "memmap", "genfromtxt", "savetxt", "savez",
              "read_text", "write_text", "read_bytes", "write_bytes"}
BASE_IMPORTS = {"math", "itertools", "collections", "functools", "heapq", "statistics", "dataclasses", "typing",
                "bisect", "numpy"}


def guard(code, needs, allowed=BASE_IMPORTS):
    """Problems that refuse `code` before it is run, [] when none. `needs`: the function it must define."""
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return [f"does not parse: {e}"]
    out = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            out += [f"import {a.name}" for a in n.names if a.name.split(".")[0] not in allowed]
        elif isinstance(n, ast.ImportFrom):
            if (n.module or "").split(".")[0] not in allowed or n.level:
                out.append(f"from {n.module} import")
        elif isinstance(n, ast.Name) and n.id in FORBIDDEN_NAMES:
            out.append(f"uses {n.id}")
        elif isinstance(n, ast.Attribute) and n.attr.startswith("__") and n.attr not in ("__init__", "__name__"):
            out.append(f"reaches {n.attr}")
        elif isinstance(n, ast.Attribute) and n.attr in FORBIDDEN_ATTRS:
            out.append(f"reaches {n.attr}")
        elif isinstance(n, ast.Attribute) and n.attr in FILE_ATTRS:
            out.append(f"file access .{n.attr}")
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and "__" in n.value and n.value != "__main__":
            out.append("a string naming a dunder")
    if not any(isinstance(n, ast.FunctionDef) and n.name == needs for n in tree.body):
        out.append(f"defines no {needs}")
    return out
