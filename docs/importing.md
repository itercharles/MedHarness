# Importing requirements from a spreadsheet

For a team whose requirements live in a spreadsheet. Export it as CSV; a short script creates
one item per row with `medharness item create` and links each to its parent, in a project made by `init`.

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
reports no error. Expect those verification warnings, warnings for the starter items' placeholder
text (delete them or fill them in) and `coverage: 1 SYS has no SRS (SYS-003)`: *Print export* has no SRS yet. Gaps are advisory until `--strict`.

To write YAML files directly instead, see
[configuration.md](configuration.md#items-from-another-system).
