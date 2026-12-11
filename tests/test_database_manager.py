import pytest
import sqlite3

from database_manager import DatabaseManager


@pytest.fixture
def db_manager(tmp_path):

    #creating a temp file for the test
    db_file = tmp_path / "test_fin.db"

    manager = DatabaseManager(db_path=db_file) #I am using the real-life path here

    manager.create_tables()

    yield manager


def test_create_tables(db_manager):

    budget_table = db_manager.fetch_one(query="SELECT name FROM sqlite_master WHERE type='table' AND name='monthly_budgets'", params=())

    assert budget_table is not None
    assert budget_table["name"] == "monthly_budgets"

    expenses_table = db_manager.fetch_one(query="SELECT name FROM sqlite_master WHERE type='table' AND name='expenses'", params=())
    
    assert expenses_table is not None
    assert expenses_table["name"] == "expenses"


def test_execute_query(db_manager):
    db_manager.execute_query(query="INSERT INTO monthly_budgets (month_year, net_income) VALUES (?, ?)", params=("11-2026", "25000.00"),)

    row = db_manager.fetch_one(query="SELECT month_year, net_income FROM monthly_budgets WHERE month_year = ?", params=("11-2026",),)

    assert row is not None
    assert row["month_year"] == "11-2026"
    assert row["net_income"] == "25000.00"


def test_executemany_query(db_manager):
    db_manager.executemany_query(query="INSERT INTO monthly_budgets (month_year, net_income) VALUES (?, ?)", params_list=[("11-2026","12400.00"), ("08-2027","50000.00"), ("05-2028","1200000.00")])

    rows = db_manager.fetch_all(query="SELECT month_year, net_income FROM monthly_budgets ORDER BY id", params=(),)  #parenthesis of params tuple empty if selecting all rows

    assert len(rows) == 3
    assert[row["month_year"] for row in rows] == ["11-2026", "08-2027", "05-2028"]
    assert[row["net_income"] for row in rows] == ["12400.00", "50000.00", "1200000.00"]


def test_fetch_one(db_manager):
    db_manager.execute_query(query="INSERT INTO monthly_budgets (month_year, net_income) VALUES (?, ?)", params=(["12-2028", "2419000.86"]))

    row = db_manager.fetch_one(query="SELECT month_year, net_income FROM monthly_budgets WHERE month_year = ?", params=("12-2028",),)

    assert row is not None
    assert row["month_year"] == "12-2028"
    assert row["net_income"] == "2419000.86"

    missing_row = db_manager.execute_query(query="SELECT month_year, net_income FROM monthly_budgets WHERE month_year = ?", params=("01-2092",),)

    assert missing_row is None


def test_fetch_all(db_manager):
    empty_rows = db_manager.fetch_all(query="SELECT month_year, net_income FROM monthly_budgets ORDER BY id", params=(),)

    assert empty_rows == []

    params_list = [
        ("11-2026", "12400.00"),
        ("08-2027", "50000.00"),
        ("05-2028", "1200000.00"),
    ]
    db_manager.executemany_query(query="INSERT INTO monthly_budgets (month_year, net_income) VALUES (?, ?)", params_list=params_list)

    rows = db_manager.fetch_all(query="SELECT month_year, net_income FROM monthly_budgets ORDER BY id", params=(),)

    assert len(rows) == 3
    assert[row["month_year"] for row in rows] == ["11-2026", "08-2027", "05-2028"] 


def test_foreign_key_contstraint_violation(db_manager):
    with pytest.raises(sqlite3.IntegrityError):
        db_manager.execute_query(query="INSERT INTO expenses (budget_id, category, item_name, amount, quantity) VALUES (?,?,?,?,?)", params=(9999, "Groceries", "Sugar", "30.50", 2),)

    rows = db_manager.fetch_all(query="SELECT * FROM expenses", params=(),)

    assert rows == []


def test_transaction_rollback_on_integrity_error(db_manager):
    db_manager.execute_query(query="INSERT INTO monthly_budgets (month_year, net_income) VALUES (?,?)", params=("11-2026", "25000.00"),)

    with pytest.raises(sqlite3.IntegrityError):
        db_manager.execute_query(query="INSERT INTO expenses (budget_id, category, item_name, amount, quantity) VALUES (?,?,?,?,?)", params=(9999, "Utilities", "Some Utility", "999.00", 2),)

    rows = db_manager.fetch_all(query="SELECT * FROM expenses", params=(),)

    assert rows == []

def test_empty_required_not_null_error(db_manager):
    db_manager.execute_query(query="INSERT INTO monthly_budgets (month_year, net_income) VALUES (?,?)", params=("11-2026", "12400"),)

    first_budget_row = db_manager.fetch_one(query="SELECT id FROM monthly_budgets WHERE month_year = ?", params=("11-2026",),)

    first_budget_id = first_budget_row["id"]

    with pytest.raises(sqlite3.IntegrityError):
        db_manager.execute_query(query="INSERT INTO expenses (budget_id, category, item_name, amount, quantity) VALUES (?,?,?,?,?)", params=(first_budget_id, "Groceries", None, "24.99", 2))

    present_rows = db_manager.fetch_all(query="SELECT * FROM expenses", params=(),)

    assert present_rows == []


def test_replace_budget_expenses(db_manager):
    db_manager.execute_query(query="INSERT INTO monthly_budgets (month_year, net_income) VALUES (?,?)", params=("12-2026", "89000.00"),)

    gotten_row = db_manager.fetch_one(query="SELECT id FROM monthly_budgets WHERE month_year = ?", params=("12-2026",),)

    gotten_row_id = gotten_row["id"]

    db_manager.executemany_query(query="INSERT INTO expenses (budget_id, category, item_name, amount, quantity) VALUES (?,?,?,?,?)", params_list=[(gotten_row_id, "Utilities", "Electricity", "400", 1), (gotten_row_id, "Utilities", "Drill", "450", 2)]) #original (all-valid) rows

    replacement_rows = [
        (gotten_row_id, "Utilities", "Replacement Test Drill", "450", 1),
        (gotten_row_id, None, "Replacement None Test", "450", 2),
        (gotten_row_id, "Groceries", "Toothbrush", "35.65", 3),
        ]

    with pytest.raises(sqlite3.IntegrityError):
        db_manager.replace_budget_expenses(gotten_row_id, replacement_rows)

    resulting_rows = db_manager.fetch_all(query="SELECT * FROM expenses WHERE budget_id = ? ORDER BY id ASC", params=(gotten_row_id,),)

    assert len(resulting_rows) == 2
    assert resulting_rows[0]["item_name"] == "Electricity"
    assert resulting_rows[1]["item_name"] == "Drill"
