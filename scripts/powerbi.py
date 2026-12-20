"""Build a portable Power BI Project archive from one successful export."""

import base64
import csv
import json
import zlib
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

OUT = Path("exports")
BI = Path("powerbi")
FABRIC = "https://developer.microsoft.com/json-schemas/fabric/"
REPORT = "item/report/definition/"
TABLES = ("calendar", "products", "customers", "sales", "inventory", "current_stock")
LINKS = [
    ("sales", "sku", "products", "sku"),
    ("sales", "customer_id", "customers", "customer_id"),
    ("sales", "sold_on", "calendar", "day"),
    ("inventory", "snapshot", "calendar", "day"),
    ("inventory", "sku", "products", "sku"),
    ("current_stock", "sku", "products", "sku"),
]


def column_type(col):
    if col in ("day", "snapshot", "sold_on"):
        return "dateTime", "type date"
    if col == "amount_usd":
        return "decimal", "Currency.Type"
    if col in ("quantity", "units", "unit_cents", "list_cents", "year"):
        return "int64", "Int64.Type"
    return "string", "type text"


def table(name):
    source = OUT / f"{name}.csv"
    with source.open() as f:
        fields = next(csv.reader(f))
    # Raw deflate stream for Power Query Binary.Decompress, without zlib framing.
    data = base64.b64encode(zlib.compress(source.read_bytes())[2:-4]).decode()
    columns = []
    conversions = []
    for col in fields:
        typ, m = column_type(col)
        column = dict(name=col, dataType=typ, sourceColumn=col, summarizeBy="none")
        if typ == "dateTime":
            column["formatString"] = "yyyy-MM-dd"
        if name == "calendar" and col == "day":
            column["isKey"] = True
        columns.append(column)
        conversions.append('{"' + col + '", ' + m + "}")
    expression = [
        "let",
        f'    Bytes = Binary.Decompress(Binary.FromText("{data}", BinaryEncoding.Base64), Compression.Deflate),',
        '    Rows = Csv.Document(Bytes, [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
        "    Headers = Table.PromoteHeaders(Rows, [PromoteAllScalars=true])",
        "in",
        "    Table.TransformColumnTypes(Headers, {"
        + ", ".join(conversions)
        + '}, "en-US")',
    ]
    result = dict(
        name=name,
        columns=columns,
        partitions=[
            dict(name=name, mode="import", source=dict(type="m", expression=expression))
        ],
    )
    if name == "calendar":
        result["dataCategory"] = "Time"
    return result


def model():
    tables = {name: table(name) for name in TABLES}
    for formula in (BI / "measures.dax").read_text().strip().split("\n\n"):
        name, dax = formula.split(" = ", 1)
        owner = "sales"
        if name == "Snapshot Units":
            owner = "inventory"
        elif "current_stock" in dax:
            owner = "current_stock"
        fmt = "#,0"
        if name in (
            "Paid Revenue",
            "Average Order Value",
            "Refunded Value",
            "Previous Month Revenue",
            "Stock at List Price",
        ):
            fmt = "$#,0.00"
        if name in ("Revenue Growth", "Refund Rate"):
            fmt = "0.0%"
        tables[owner].setdefault("measures", []).append(
            dict(name=name, expression=dax, formatString=fmt)
        )
    links = [
        dict(
            name=f"{a}_{b}_{c}",
            fromTable=a,
            fromColumn=b,
            toTable=c,
            toColumn=d,
            fromCardinality="many",
            toCardinality="one",
            crossFilteringBehavior="oneDirection",
        )
        for a, b, c, d in LINKS
    ]
    return dict(
        name="Store",
        compatibilityLevel=1567,
        model=dict(
            culture="en-US",
            defaultPowerBIDataSourceVersion="powerBI_V3",
            tables=list(tables.values()),
            relationships=links,
        ),
    )


# name, cards, slicer, left chart, right chart
PAGES = [
    (
        "Revenue",
        ["Paid Revenue", "Paid Orders", "Average Order Value", "Revenue Growth"],
        "calendar.month",
        ("lineChart", "calendar.day", "Paid Revenue"),
        ("barChart", "products.product", "Paid Revenue"),
    ),
    (
        "Returns",
        ["Refunded Value", "Refund Rate", "Paid Orders", "Paid Revenue"],
        "customers.segment",
        ("clusteredColumnChart", "customers.region", "Refunded Value"),
        ("lineChart", "calendar.month", "Refund Rate"),
    ),
    (
        "Inventory",
        [
            "Stock Units",
            "Low Stock Sites and SKUs",
            "Out of Stock Sites and SKUs",
            "Stock at List Price",
        ],
        "products.product",
        ("clusteredColumnChart", "current_stock.location", "Stock Units"),
        ("lineChart", "calendar.day", "Snapshot Units"),
    ),
]


def visual(kind, category, measure, owners, rect, index):
    state = {}

    def bind(role, entity, prop, field_type):
        field = {
            field_type: dict(
                Expression={"SourceRef": {"Entity": entity}}, Property=prop
            )
        }
        state[role] = {"projections": [dict(field=field, queryRef=f"{entity}.{prop}")]}

    if category:
        bind(
            "Values" if kind == "slicer" else "Category", *category.split("."), "Column"
        )
    if measure:
        bind("Values" if kind == "card" else "Y", owners[measure], measure, "Measure")
    x, y, w, h = rect
    return dict(
        position=dict(x=x, y=y, width=w, height=h, z=index, tabOrder=index),
        visual=dict(
            visualType=kind, query=dict(queryState=state), drillFilterOtherVisuals=True
        ),
    )


def build():
    data = model()
    owners = {
        m["name"]: t["name"]
        for t in data["model"]["tables"]
        for m in t.get("measures", [])
    }
    target = OUT / "Store.zip"
    temp = target.with_suffix(".tmp")
    with ZipFile(temp, "w", ZIP_DEFLATED) as archive:

        def put(path, schema, **obj):
            if schema:
                obj["$schema"] = FABRIC + schema + "/schema.json"
            archive.writestr(path, json.dumps(obj, indent=2))

        put(
            "Store.pbip",
            "pbip/pbipProperties/1.0.0",
            version="1.0",
            artifacts=[{"report": {"path": "Store.Report"}}],
        )
        put(
            "Store.SemanticModel/definition.pbism",
            "item/semanticModel/definitionProperties/1.0.0",
            version="1.0",
            settings={},
        )
        put("Store.SemanticModel/model.bim", None, **data)
        put(
            "Store.Report/definition.pbir",
            "item/report/definitionProperties/2.0.0",
            version="4.0",
            datasetReference={"byPath": {"path": "../Store.SemanticModel"}},
        )
        root = "Store.Report/definition/"
        put(root + "version.json", REPORT + "versionMetadata/1.0.0", version="2.0.0")
        put(root + "report.json", REPORT + "report/2.0.0", themeCollection={})
        pages = []
        for i, (name, cards, slicer, left, right) in enumerate(PAGES, 1):
            page = f"{i:020x}"
            pages.append(page)
            path = root + f"pages/{page}/"
            put(
                path + "page.json",
                REPORT + "page/2.0.0",
                name=page,
                displayName=name,
                displayOption="FitToPage",
                width=1280,
                height=720,
            )
            visuals = [("slicer", slicer, None, (24, 12, 1232, 110))]
            visuals.extend(
                ("card", None, m, (24 + 310 * k, 136, 300, 130))
                for k, m in enumerate(cards)
            )
            visuals.extend(
                [(*left, (24, 290, 606, 402)), (*right, (650, 290, 606, 402))]
            )
            for j, (kind, category, metric, rect) in enumerate(visuals):
                vid = f"{100 * i + j:020x}"
                put(
                    path + f"visuals/{vid}/visual.json",
                    REPORT + "visualContainer/2.1.0",
                    name=vid,
                    **visual(kind, category, metric, owners, rect, j),
                )
        put(
            root + "pages/pages.json",
            REPORT + "pagesMetadata/1.0.0",
            pageOrder=pages,
            activePageName=pages[0],
        )
        for path in [
            *(OUT / f"{name}.csv" for name in (*TABLES, "daily_revenue")),
            OUT / "summary.html",
            BI / "theme.json",
            BI / "README.md",
            BI / "measures.dax",
        ]:
            archive.write(path)
    temp.replace(target)
    print(f"Download {target} and extract before opening Store.pbip.")


if __name__ == "__main__":
    build()
