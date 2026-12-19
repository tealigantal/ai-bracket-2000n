"""Build a static assembly and one-plate CalculiX inputs without a solver."""

from argparse import ArgumentParser
import json
from pathlib import Path

from cad import write_obj
from design import BASE, check, deck, mesh, parse, properties, unique
from fixture_obj import write_fixture


def read_design(raw):
    try:
        record = json.loads(raw, object_pairs_hook=unique)
    except json.JSONDecodeError:
        record = None  # parse() can also read a reply containing prose.
    if isinstance(record, dict) and not {"material", "t", "heights"} <= record.keys():
        if "content" in record:
            raw = record["content"]
        elif "choices" in record:
            raw = record["choices"][0]["message"]["content"]
    if not isinstance(raw, str):
        raise ValueError("Expected design text or a text response")
    d = parse(raw)
    check(d)
    return d


def make(raw, out):
    d = read_design(raw)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    write_obj(d, out / "shape.obj")
    write_fixture(out / "fixture.obj")
    for level in (1, 2, 3):
        model = mesh(d, level)
        text = deck(model, d["material"])
        (out / f"elastic-{level}.inp").write_bytes(text.encode("ascii"))
    (out / "plastic.inp").write_bytes(deck(model, d["material"], True).encode("ascii"))
    return properties(d)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("file", type=Path, nargs="?", help="Design or response record (default BASE)")
    cli.add_argument("--out", type=Path, default=Path("work/prototype"))
    args = cli.parse_args()
    text = args.file.read_text(encoding="utf-8-sig") if args.file else json.dumps(BASE)
    print(json.dumps(make(text, args.out), indent=2))
