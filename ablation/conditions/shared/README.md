# tabview-to-json

Extract rows from `.csv`, `.xlsx` and `.xlsm` files into a JSON array. Python 3.8+, standard library only. `.xlsm` files are read as zip/XML, so Excel is not needed and macros do not run.

```
python -m scripts data.xlsx --sheet ADSL --where "int(AGE or 0) > 50 and SEX == 'F'" --cols USUBJID AGE --out out.json
python -m scripts --help
python -m pytest tests -q
```
