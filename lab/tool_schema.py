def parameters(fields, optional=()):
    return {
        "type": "object",
        "properties": fields,
        "required": sorted(fields.keys() - set(optional)),
        "additionalProperties": False,
    }


def tool(name, description, fields=None, optional=()):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": parameters(fields or {}, optional),
        },
    }


TEXT = {"type": "string"}
LINE = {"type": "integer", "minimum": 1}
CONTENT = {"oneOf": [TEXT, parameters({"base64": TEXT})]}
HUNK = parameters({"line": LINE, "old": TEXT, "new": TEXT})
ARGUMENTS = {"args": {"type": "array", "items": TEXT}}

TOOLS = [
    tool("list", "List the files available in the current Blood project."),
    tool(
        "read",
        "Read an inclusive range of one-based lines.",
        {"path": TEXT, "start": LINE, "end": LINE},
    ),
    tool(
        "find",
        "Find a literal string in the project and return up to 40 matching lines.",
        {"query": TEXT},
    ),
    tool(
        "create", "Create a new source or input file.", {"path": TEXT, "text": CONTENT}
    ),
    tool(
        "remove",
        "Remove a file if its current contents match old.",
        {"path": TEXT, "old": CONTENT},
    ),
    tool(
        "edit",
        "Apply ordered nonoverlapping replacements using one-based original line numbers. Match old text exactly, including newlines.",
        {"path": TEXT, "hunks": {"type": "array", "items": HUNK, "minItems": 1}},
    ),
    tool("check", "Check definitions with Transfusion.", ARGUMENTS, ("args",)),
    tool("test", "Run the Blood test suite with Transfusion.", ARGUMENTS, ("args",)),
    tool(
        "run",
        "Run the project with Transfusion. Begin program arguments with --.",
        ARGUMENTS,
    ),
]
