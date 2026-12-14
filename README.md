# Wikipedia Book Sales Analysis

This coursework project extracts book and series records from Wikipedia tables, exports the parsed data as CSV and JSON, and generates six charts covering sales, publication years, authors, languages, and a summary dashboard.

## View the original results

- [Six charts](charts/)
- [CSV and JSON exports](data/)
- [Project report](Project_Report.pdf)

The archived export contains 335 rows from January 22, 2026. In 205 rows, the value in `sales_millions` equals the publication year, indicating that the original extraction mixed up those fields. The archived figures show the output of the coursework run. The reported sales totals and rankings should be checked against the source before reuse.

## Reproduce the charts

From the repository folder, install the dependencies and run the chart generation code on the archived CSV.

```bash
python -m pip install requests beautifulsoup4 pandas numpy matplotlib
python -X utf8 -c "import pandas as pd; from book_sales_analysis import create_visualizations; create_visualizations(pd.read_csv('data/REAL_wikipedia_books_20260122_222837.csv'))"
```

The generated PNGs are written to `REAL_Book_Charts/`.

## Data source

The CSV and JSON reformat and normalize data from Wikipedia contributors' [List of best-selling books](https://en.wikipedia.org/wiki/List_of_best-selling_books). Wikipedia text reused in those exports is attributed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
