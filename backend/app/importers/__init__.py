"""Statement import building blocks: plain Python, no database, no LLM.

    file bytes --(parser: csv/xlsx/xls/pdf)--> grid of cells
               --(layout)--> header row found, column mapping suggested
               --(normalise)--> dated, signed rows in paise
               --(masking, dedupe)--> safe descriptions + duplicate fingerprints

The import *service* (app/services/imports.py) strings these together.
"""
