// =====================================================================
// Power Query (M) — Weekly Sales Report transform
// Portfolio 4 · Reporting Automation
//
// HOW TO USE
//   Excel:    Data > Get Data > Launch Power Query Editor > Home >
//             Advanced Editor > paste this script.
//   Power BI: Home > Transform data > Advanced Editor > paste this script.
//   Then point the `Source` step at your weekly CSV extract and click
//   Close & Apply. Scheduled refresh re-runs every step automatically —
//   no manual copy-paste.
// =====================================================================
let
    // 1. IMPORT --------------------------------------------------------
    Source = Csv.Document(
        File.Contents("C:\reports\superstore_raw.csv"),   // <-- change path
        [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
    ),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),

    // 2. TRANSFORM / CLEAN --------------------------------------------
    // Drop junk rows (no Order Date) and exact duplicates
    RemovedDupes = Table.Distinct(Promoted),
    Filtered = Table.SelectRows(RemovedDupes, each [Order Date] <> null and [Order Date] <> ""),

    // Correct data types
    Typed = Table.TransformColumnTypes(Filtered, {
        {"Order Date", type date},
        {"Ship Date", type date},
        {"Sales", type number},
        {"Quantity", Int64.Type},
        {"Discount", type number},
        {"Profit", type number}
    }),

    // Round currency, trim text
    Rounded = Table.TransformColumns(Typed, {
        {"Sales",  each Number.Round(_, 2), type number},
        {"Profit", each Number.Round(_, 2), type number}
    }),
    Trimmed = Table.TransformColumns(Rounded, {
        {"Category", Text.Trim, type text},
        {"Sub-Category", Text.Trim, type text},
        {"Region", Text.Trim, type text},
        {"Product Name", Text.Trim, type text}
    }),

    // 3. FEATURE BUILD -------------------------------------------------
    // Week-start (Sunday) and Month keys for the weekly report
    WithWeek = Table.AddColumn(Trimmed, "Week",
        each Date.StartOfWeek([Order Date], Day.Sunday), type date),
    WithMonth = Table.AddColumn(WithWeek, "Month",
        each Date.ToText([Order Date], "yyyy-MM"), type text),
    WithRevenueCheck = Table.SelectRows(WithMonth, each [Sales] <> null and [Profit] <> null)
in
    WithRevenueCheck


// =====================================================================
// Optional companion query — WEEKLY KPI SUMMARY (group by Week)
// Create a new blank query and paste the body below, referencing the
// query above (rename it `SalesClean` first).
// =====================================================================
// let
//     Source = SalesClean,
//     Grouped = Table.Group(Source, {"Week"}, {
//         {"Sales",  each List.Sum([Sales]),  type number},
//         {"Profit", each List.Sum([Profit]), type number},
//         {"Orders", each List.Count(List.Distinct([Order ID])), Int64.Type},
//         {"Units",  each List.Sum([Quantity]), Int64.Type}
//     }),
//     Sorted = Table.Sort(Grouped, {{"Week", Order.Ascending}})
// in
//     Sorted
