# Importing requirements from a spreadsheet

For a team whose requirements live in a spreadsheet. Export it as CSV; a short script creates
one item per row with `medharness item create` and links each to its parent, in a project made by `init`.
If the requirements already have IDs, or you have a risk table too, go to [Keeping the IDs you have](#keeping-the-ids-you-have).

## The table

Save as `requirements.csv`. `parent` is the title of the row to link to, so parents come first.

```csv
type,title,content,parent
CRS,Report export,Clinicians need to hand a dose report to the referring physician.,
SYS,PDF export,The system shall export a dose report as PDF.,Report export
SYS,Print export,The system shall print a dose report on the default printer.,Report export
SRS,PDF layout,The PDF export shall place the patient ID in the page header.,PDF export
SRS,PDF failure,The PDF export shall report an error when the target file is not writable.,PDF export
```

## The script

Save as `import_requirements.py`. The link field depends on the type: a SYS `satisfies` a CRS,
an SRS `derives_from` a SYS (`DHF/README.md` lists the types and links).

```python
import csv, json, subprocess

LINK = {"SYS": "satisfies", "SRS": "derives_from"}
ids = {}
for row in csv.DictReader(open("requirements.csv", newline="")):
    data = {"title": row["title"], "content": row["content"]}
    if row["type"] == "SYS":
        data["category"] = "Functional"
    if row["parent"]:
        data[LINK[row["type"]]] = [ids[row["parent"]]]
    cmd = "medharness --dhf DHF item create --type".split() + [row["type"], "--data", json.dumps(data)]
    done = subprocess.run(cmd, capture_output=True, text=True, check=True)
    ids[row["title"]] = json.loads(done.stdout)["id"]
print(ids)
```

`item create` answers with the new item as JSON; the script keeps each `id` for the children.
A SYS must have a `category`, set here to `Functional` for all; read it from a column if yours differ.
How each requirement is verified is not in this table: `verify dhf` warns that the items have no
`verification_criteria`, and `verify tests` will ask for a `verification_method`. Add columns for them, or fill them in.

## Check it

```bash
python import_requirements.py
medharness --dhf DHF verify dhf
```

The script prints `{'Report export': 'CRS-002', 'PDF export': 'SYS-002', ...}`, and `verify dhf`
reports no error. Expect warnings: those about verification, one for the starter items' placeholder text
(delete them or fill them in), one that code is not checked yet, and three coverage gaps, which are advisory until `--strict`:

- `coverage: 1 SYS has no SRS (SYS-003)`: *Print export* has no software requirement yet.
- `coverage: 2 SRS have no SWDD (SRS-002, SRS-003)` and `coverage: 2 SYS have no SYSARCH (SYS-002, SYS-003)`: the table holds no design.

Run the script once: a second run creates every item again, under new IDs. To start over, delete the items it made.

## Keeping the IDs you have

The script above numbers every item afresh. If your requirements already have IDs that other documents cite, keep them: write
the YAML files yourself and tell each type its prefix. This also takes a risk table. Copy the
tables into one sheet, from Word or from a Markdown page as it is displayed, and export it as "CSV UTF-8". A Word cell with several
paragraphs can arrive as several rows: join them again, or the script names the rows that have no ID.

Save as `trace.csv`. `links` holds the IDs a row points at, separated by spaces, commas or semicolons. A RISK row points at nothing; its control is an RCM
row that names the risk and the requirements that carry it out, at least one of them a SYS. Any other column whose name is
[a field of the type](configuration.md), such as `verification_criteria` or `severity_pre`, is copied when it is filled.

```csv
id,type,title,content,links
UR-7,CRS,Fever warning,The nurse is warned when the patient has a fever.,
SYS-REQ-12,SYS,Fever alarm,The system shall raise an alarm at 38.0 C or more.,UR-7
SW-REQ-95,SRS,Compare with the limit,The software shall report a fever from 38.0 C upward.,SYS-REQ-12
HAZ-3,RISK,Missed fever,No alarm for a patient with a fever.,
CTRL-4,RCM,Alarm at the limit,The alarm is raised at the fever limit.,HAZ-3 SYS-REQ-12 SW-REQ-95
```

Save as `import_with_ids.py`, and run it in a project where `init` was run and the sample items were removed (`rm DHF/items/*/*.yaml`):

```python
import csv, io, re
from pathlib import Path
import dhfkit, yaml

LINK = {"SYS": {"CRS": "satisfies"}, "SRS": {"SYS": "derives_from"},
        "RCM": {"RISK": "mitigates", "SYS": "implements", "SRS": "implements"}}
text = Path("trace.csv").read_text(encoding="utf-8-sig")
rows = list(csv.DictReader(io.StringIO(text, newline=""), delimiter=";" if ";" in text.split("\n")[0] else ","))
type_of, prefix_of, problems = {}, {}, []
for line, row in enumerate(rows, 2):
    row.update({name: (value or "").strip() for name, value in row.items() if name})
    uid, code = row["id"], row["type"]
    prefix = re.fullmatch(r"(.*\D)\d+", uid)
    if not prefix:
        problems.append(f"row {line}: the ID {uid!r} does not end in a number after a prefix")
    elif uid in type_of:
        problems.append(f"row {line}: {uid} is there twice")
    elif prefix[1] != prefix_of.setdefault(code, prefix[1]):
        problems.append(f"row {line}: {uid} does not start with {prefix_of[code]}, as the {code} rows above do")
    type_of[uid] = code
if problems:
    raise SystemExit("Nothing was imported. Correct trace.csv:\n" + "\n".join(problems))
folder = {}
defaults = Path(dhfkit.__file__).parent / "templates" / "config" / "doc_types"
for code, prefix in prefix_of.items():
    text = (defaults / f"{code.lower()}.yaml").read_text(encoding="utf-8")
    folder[code] = Path("DHF/items", yaml.safe_load(text)["directory"])
    target = Path("DHF/config/doc_types", f"{code.lower()}.yaml")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(re.sub(r"(?m)^prefix: .*$", f"prefix: {prefix}", text), encoding="utf-8")
for row in rows:
    code = row["type"]
    item = {"id": row["id"], "title": row["title"], "hazard" if code == "RISK" else "content": row["content"]}
    if code == "SYS":
        item["category"] = "Functional"
    item.update({name: value for name, value in row.items() if value and name not in ("id", "type", "title", "content", "links")})
    for uid in filter(None, re.split(r"[\s,;]+", row["links"])):
        if uid not in type_of:
            print(f"{row['id']} links to {uid}, which is not in the table")
        field = LINK[code].get(type_of.get(uid), next(iter(LINK[code].values())))
        item.setdefault(field, []).append(uid)
    folder[code].mkdir(parents=True, exist_ok=True)
    (folder[code] / f"{row['id']}.yaml").write_text(yaml.safe_dump(item, sort_keys=False, allow_unicode=True), encoding="utf-8")
```

All IDs of one type must share a prefix and end in a number. The next item you create continues the numbering (`SW-REQ-096`).
The type files it writes to `DHF/config/doc_types/` are yours from then on
([what an override means](configuration.md#changing-the-defaults)).

Then run `medharness verify dhf`. Expect it to find faults that were in the table all along: a link to a requirement that was removed,
a requirement with no parent. Correct each, or take the link out. It also names the severity and probability each risk still
needs; if your scales are not `S1` to `S5` and `P1` to `P5`, change the `options` in `DHF/config/doc_types/risk.yaml`.

To write YAML files directly instead, see
[configuration.md](configuration.md#items-from-another-system).
