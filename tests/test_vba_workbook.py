"""Checks for the macro workbook: the committed VBA results must equal the Python pipeline results.

reports/MRP_Planner_Macro.xlsm is saved after Excel has run the macro, so these tests read the numbers
that VBA actually produced. They need no Excel and also run in CI.
"""
from __future__ import annotations

from pathlib import Path
import sys
import zipfile

from openpyxl import load_workbook
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from build_vba_workbook import build, sap_table  # noqa: E402
from vba_project import compress, decompress, module_source  # noqa: E402

BOOK = ROOT / "reports" / "MRP_Planner_Macro.xlsm"
TABLES = ROOT / "reports" / "tables"
SOURCE = (ROOT / "vba" / "modMRP.bas").read_text(encoding="ascii")


@pytest.fixture(scope="module")
def book():
    return load_workbook(BOOK, data_only=True)


def _rows(ws, width: int) -> pd.DataFrame:
    rows = [r for r in ws.iter_rows(min_row=5, max_col=width, values_only=True) if r[0] is not None]
    return pd.DataFrame(rows, columns=range(1, width + 1))


def test_compression_round_trip():
    for data in (b"", b"a", b"abc" * 5000, SOURCE.encode()):
        assert decompress(compress(data)) == data


def test_workbook_contains_the_macro_in_git(tmp_path):
    fresh = build(tmp_path / "fresh.xlsm")
    for path in (BOOK, fresh):
        with zipfile.ZipFile(path) as z:
            embedded = module_source(z.read("xl/vbaProject.bin"), "modMRP")
        # Excel re-cases names and re-spaces lines when it saves; VBA ignores case
        assert embedded.lower().split() == SOURCE.lower().split(), f"{path.name} holds an old macro; rebuild with --run"


def test_no_local_path_in_workbook():
    with zipfile.ZipFile(BOOK) as z:
        for name in z.namelist():
            assert b"Users\\" not in z.read(name), name


def test_po_actions_match_python(book):
    got = _rows(book["PO_Actions"], 13)
    want = pd.read_csv(TABLES / "06_po_action_messages.csv")
    assert len(got) == len(want)
    names = {1: "urgency", 2: "action_type", 4: "item_id", 7: "supplier_id", 8: "po_id", 9: "qty",
             10: "value_ntd", 11: "current_week", 12: "recommended_week"}
    key = ["item_id", "po_id", "action_type", "current_week", "recommended_week"]
    got = got.rename(columns=names)[list(names.values())]
    for col in ("qty", "value_ntd", "current_week", "recommended_week"):
        got[col] = got[col].astype(float)
        want[col] = want[col].astype(float)
    pd.testing.assert_frame_equal(got.sort_values(key).reset_index(drop=True),
                                  want[list(names.values())].sort_values(key).reset_index(drop=True),
                                  check_column_type=False, atol=0.01)


def test_shortage_list_matches_python(book):
    got = _rows(book["Shortage"], 28).set_index(1)
    summary = pd.read_csv(TABLES / "05_mrp_item_summary.csv").set_index("item_id")
    want = summary[summary["first_shortage_week"].notna()]
    assert set(got.index) == set(want.index)
    for col, name in {6: "on_hand_qty", 7: "open_po_qty", 8: "gross_req_16w", 9: "safety_stock_qty",
                      10: "first_shortage_week"}.items():
        assert (got[col].astype(float) - want[name].reindex(got.index)).abs().max() < 0.02, name

    grid = pd.read_csv(TABLES / "04_mrp_weekly_grid.csv")
    grid["change"] = grid["scheduled_receipts"] - grid["gross_req"]
    balance = grid.pivot(index="item_id", columns="week", values="change").cumsum(axis=1)
    balance = balance.add(summary["on_hand_qty"], axis=0).reindex(got.index)
    for week in range(1, 17):
        assert (got[12 + week].astype(float) - balance[week]).abs().max() < 0.06, week


def test_slow_moving_matches_python(book):
    got = _rows(book["Slow_Moving"], 14).set_index(1)
    want = pd.read_csv(TABLES / "15_eo_item_detail.csv").set_index("item_id")
    want = want[want["max_age_days"] > 90]
    assert set(got.index) == set(want.index)
    for col, name in {5: "on_hand_qty", 6: "on_hand_value_ntd", 7: "max_age_days", 8: "slob_180d_value_ntd",
                      9: "obsolete_365d_value_ntd", 10: "eo_reserve_ntd", 11: "fwd_16w_req_qty"}.items():
        assert (got[col].astype(float) - want[name].reindex(got.index)).abs().max() < 0.51, name


def test_control_checks_all_match(book):
    checks = [book["Control"].cell(r, 5).value for r in range(22, 31)]
    assert checks == ["Match"] * 9


def test_sap_sheet_matches_page(book):
    ws = book["SAP_Map"]
    page = sap_table()
    sheet = [[ws.cell(4 + r, 1 + c).value for c in range(len(page[0]))] for r in range(len(page))]
    assert sheet == page
