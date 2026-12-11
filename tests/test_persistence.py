# Checklist per test:
# 1. Spec & Setup: one-line behavior, list happy paths & edge cases, seed valid prerequisites first, fresh db_manager fixture per test
# 2. Execution & Assertions: call target function, tight pytest.raises scope, check values/types, re-query DB
# 3. Hygiene: single-item tuple commas (x,), exact SQL columns/tables, focused one-behavior test name


import pytest
import sqlite3
from decimal import Decimal

from database_manager import DatabaseManager
from persistence import get_or_create_budget_id, load_monthly_state, save_monthly_state


@pytest.fixture
def db_manager(tmp_path):

    #temp file for the test
    db_file = tmp_path / "test_fin.db"

    manager = DatabaseManager(db_path=db_file) #real-life path

    manager.create_tables()

    yield manager


def test_get_or_create_new_budget_with_default_income(db_manager):
    budget_id = get_or_create_budget_id(db_manager, "12-2026", None)

    inserted_row = db_manager.fetch_one(query="SELECT id, month_year, net_income FROM monthly_budgets WHERE id = ?", params=(budget_id,),)

    assert isinstance(budget_id, int)
    #a default income must store as '0.00'
    assert inserted_row["net_income"] == "0.00"
    assert inserted_row["id"] == budget_id
    assert inserted_row["month_year"] == "12-2026"
    
    
def test_get_or_create_new_budget_with_explicit_income(db_manager):
    budget_id = get_or_create_budget_id(db_manager, "12-2026", Decimal("24800.00"))
    
    inserted_row = db_manager.fetch_one(query="SELECT id, month_year, net_income FROM monthly_budgets WHERE id = ?", params=(budget_id,),)

    assert isinstance(budget_id, int)
    assert inserted_row["net_income"] == "24800.00" #'net_income' inserted in db as string
    assert inserted_row["month_year"] == "12-2026"
    assert inserted_row["id"] == budget_id


def test_get_or_create_existing_budget_with_new_or_different_income(db_manager):
    db_manager.execute_query(query="INSERT INTO monthly_budgets (month_year, net_income) VALUES (?,?)", params=("12-2026", "24800.00"),)
    
    existing_budget_id = get_or_create_budget_id(db_manager, "12-2026", Decimal("39750.95"))
        
    fetched_rows = db_manager.fetch_all(query="SELECT id, month_year, net_income FROM monthly_budgets WHERE id = ?", params=(existing_budget_id,),)

    assert fetched_rows[0]["id"] == existing_budget_id
    assert isinstance(existing_budget_id, int)
    assert len(fetched_rows) == 1
    assert fetched_rows[0]["net_income"] == "39750.95"
    assert fetched_rows[0]["month_year"] == "12-2026"


def test_get_or_create_existing_budget_with_same_income(db_manager):
    db_manager.execute_query(query="INSERT INTO monthly_budgets (month_year, net_income) VALUES (?,?)", params=("12-2026", "24800.00"),)

    seeded_row = db_manager.fetch_one(query="SELECT id FROM monthly_budgets WHERE month_year = ?", params=("12-2026",),)
    seeded_id = seeded_row["id"]

    existing_budget_id = get_or_create_budget_id(db_manager, "12-2026", Decimal("24800.00"))
        
    fetched_rows = db_manager.fetch_all(query="SELECT id, month_year, net_income FROM monthly_budgets WHERE month_year = ?", params=("12-2026",),)

    assert isinstance(existing_budget_id, int)
    assert existing_budget_id == seeded_id
    assert len(fetched_rows) == 1
    assert fetched_rows[0]["id"] == seeded_id
    assert fetched_rows[0]["net_income"] == "24800.00"
    assert fetched_rows[0]["month_year"] == "12-2026"


def test_get_or_create_existing_budget_with_none_income(db_manager):
    db_manager.execute_query(query="INSERT INTO monthly_budgets (month_year, net_income) VALUES (?,?)", params=("12-2026", "24800.00"),)

    seeded_row = db_manager.fetch_one(query="SELECT id FROM monthly_budgets WHERE month_year = ?", params=("12-2026",),)
    seeded_id = seeded_row["id"]

    existing_budget_id = get_or_create_budget_id(db_manager, "12-2026", None)

    fetched_rows = db_manager.fetch_all(query="SELECT id, month_year, net_income FROM monthly_budgets WHERE month_year = ?", params=("12-2026",),)

    assert isinstance(existing_budget_id, int)
    assert existing_budget_id == seeded_id
    assert len(fetched_rows) == 1
    assert fetched_rows[0]["id"] == seeded_id
    assert fetched_rows[0]["net_income"] == "24800.00"
    assert fetched_rows[0]["month_year"] == "12-2026"


def test_load_monthly_state_with_no_existing_row(db_manager):

    budget_id, net_income, expenses = load_monthly_state(db_manager, "12-2026")

    assert budget_id is None
    assert net_income is None
    assert expenses == {}    


def test_load_monthly_state_with_existing_row_income_not_none(db_manager):
    db_manager.execute_query(query="INSERT INTO monthly_budgets (month_year, net_income) VALUES (?,?)", params=("12-2026","24800.00"),)
     
    seeded_row = db_manager.fetch_one(query="SELECT id, net_income FROM monthly_budgets WHERE month_year = ?", params=("12-2026",),)
        
    budget_id, net_income, expenses = load_monthly_state(db_manager, "12-2026")

    assert isinstance(budget_id, int)
    assert seeded_row["id"] == budget_id
    assert isinstance(net_income, Decimal)
    assert seeded_row["net_income"] == str(net_income)
    assert net_income == Decimal("24800.00")
    assert expenses == {}


def test_monthly_budgets_rejects_null_net_income(db_manager):
    with pytest.raises(sqlite3.IntegrityError):
        db_manager.execute_query(query="INSERT INTO monthly_budgets (month_year, net_income) VALUES (?,?)", params=("10-2026", None),)

    initial_rows = db_manager.fetch_all(query="SELECT * FROM monthly_budgets WHERE month_year = ?", params=("10-2026",),)

    budget_id, net_income, expenses = load_monthly_state(db_manager, "10-2026")

    assert initial_rows == []
    assert budget_id is None
    assert net_income is None
    assert expenses == {}


def test_load_monthly_state_with_existing_row_and_none_expenses(db_manager):
    db_manager.execute_query(query="INSERT INTO monthly_budgets (month_year, net_income) VALUES (?,?)", params=("12-2026","24800.00"),)
         
    seeded_row = db_manager.fetch_one(query="SELECT id, net_income FROM monthly_budgets WHERE month_year = ?", params=("12-2026",),)
            
    budget_id, net_income, empty_expenses = load_monthly_state(db_manager, "12-2026")

    assert isinstance(budget_id, int)
    assert seeded_row["id"] == budget_id 
    assert isinstance(net_income, Decimal)
    assert seeded_row["net_income"] == str(net_income)
    assert net_income == Decimal("24800.00")
    assert empty_expenses == {}


def test_load_monthly_state_with_existing_row_and_valid_expenses(db_manager):
    db_manager.execute_query(query="INSERT INTO monthly_budgets (month_year, net_income) VALUES (?,?)", params=("12-2026", "24800.00"),)
    
    fetched_row = db_manager.fetch_one(query="SELECT id, net_income FROM monthly_budgets WHERE month_year = ?", params=("12-2026",),)
     
    db_manager.executemany_query(query="INSERT INTO expenses (budget_id, category, item_name, amount, quantity) VALUES (?,?,?,?,?)", params_list=[(fetched_row["id"], "Utilities", "Full Expenses Test", "95.90", 2), (fetched_row["id"], "Groceries", "Full Expenses Test Two", "78.50", 4)])
    
    budget_id, net_income, expenses = load_monthly_state(db_manager, "12-2026")

    first_dict_key = ("Utilities", "Full Expenses Test")
    second_dict_key = ("Groceries", "Full Expenses Test Two")

    assert isinstance(budget_id, int)
    assert budget_id == fetched_row["id"]
    assert isinstance(net_income, Decimal)
    assert fetched_row["net_income"] == str(net_income)
    assert len(expenses) == 2
    assert expenses[first_dict_key] == (Decimal("95.90"), 2)
    assert isinstance(expenses[first_dict_key][0], Decimal)
    assert isinstance(expenses[first_dict_key][1], int)
    assert expenses[second_dict_key] == (Decimal("78.50"), 4)


def test_load_monthly_state_no_mixed_budgets(db_manager):
    db_manager.executemany_query(query="INSERT INTO monthly_budgets (month_year, net_income) VALUES (?,?)", params_list=[("11-2026", "12400.00"),("12-2026", "24800.00")])

    month_eleven_row = db_manager.fetch_one(query="SELECT id FROM monthly_budgets WHERE month_year = ?", params=("11-2026",),)

    month_twelve_row = db_manager.fetch_one(query="SELECT id FROM monthly_budgets WHERE month_year = ?", params=("12-2026",),)

    db_manager.executemany_query(query="INSERT INTO expenses (budget_id, category, item_name, amount, quantity) VALUES (?,?,?,?,?)", params_list=[
        (month_twelve_row["id"], "Groceries", "Mixed Budgets Test", "12.24", 4),(month_twelve_row["id"], "Subscriptions", "Mixed Budgets Test Two", "39.90", 3),
        (month_eleven_row["id"], "Housing/Rent", "Mixed Budgets Test Three", "79.90", 2),
        (month_eleven_row["id"], "Utilities", "Mixed Budgets Test Four", "53.00", 1)])

    budget_id, net_income, expenses = load_monthly_state(db_manager, "12-2026")
    
    first_dict_key = ("Groceries", "Mixed Budgets Test")
    second_dict_key = ("Subscriptions", "Mixed Budgets Test Two")

    assert isinstance(budget_id, int)
    assert budget_id == month_twelve_row["id"]
    assert isinstance(net_income, Decimal)
    assert net_income == Decimal("24800.00")
    assert len(expenses) == 2
    assert expenses[first_dict_key] == (Decimal("12.24"), 4)
    assert isinstance(expenses[first_dict_key][0], Decimal)
    assert isinstance(expenses[first_dict_key][1], int)
    assert expenses[second_dict_key] == (Decimal("39.90"), 3) 


                # UNIQUE (budgdet_id, category, item_name)

#def test_load_monthly_state_duplicate_expenses(db_manager):

#seed one monthly_budget

#seed one expense with its own (category, item_name) tuple

#within 'pytest raises', insert a second row into expenses - exact same tuple as above