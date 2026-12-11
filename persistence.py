from decimal import Decimal
from database_manager import DatabaseManager

def get_or_create_budget_id(db_manager, month_year: str, net_income: Decimal | None = None) -> int:
    row = db_manager.fetch_one(query="SELECT id, net_income FROM monthly_budgets WHERE month_year = ?", params=(month_year,),)

    if row is not None:
        if net_income is not None and row["net_income"] != str(net_income):
            db_manager.execute_query(query="UPDATE monthly_budgets SET net_income = ? WHERE id = ?", params=(str(net_income), row["id"]),)
        return row["id"]

    income_str = str(net_income if net_income is not None else Decimal("0.00"))

    db_manager.execute_query(query="INSERT INTO monthly_budgets (month_year, net_income) VALUES (?, ?)", params=(month_year, income_str),)

    created = db_manager.fetch_one(query="SELECT id FROM monthly_budgets WHERE month_year = ?", params=(month_year,),)

    return created["id"]


def load_monthly_state(db_manager, month_year: str) -> tuple[int | None, Decimal | None, dict]:
    budget_row = db_manager.fetch_one(query="SELECT id, net_income FROM monthly_budgets WHERE month_year = ?", params=(month_year,),)

    if budget_row is None:
        return None, None, {}

    budget_id = budget_row["id"]
    
    net_income = (Decimal(str(budget_row["net_income"]))
                  if budget_row["net_income"] is not None
                  else None)

    expenses_rows = db_manager.fetch_all(query="SELECT category, item_name, amount, quantity FROM expenses WHERE budget_id = ?", params=(budget_id,),)

    expenses = {
        (row["category"], row["item_name"]): (Decimal(str(row["amount"])), int(row["quantity"])) for row in expenses_rows
        }
    return budget_id, net_income, expenses


def save_monthly_state(db_manager, month_year: str, net_income: Decimal, expenses: dict[tuple[str, str], tuple[Decimal, int]]) -> int:

    budget_id = get_or_create_budget_id(db_manager, month_year, net_income=net_income)     #so net_income needs the assignment because I have set it to default to None otherwise -- don't forget


    #rows_to_insert = [] --> no need as a list comprehension (below) already defaults to '[]' in our list case here

    rows_to_insert = [
        (budget_id, category, item_name, str(amount), int(quantity)) for (category, item_name), (amount, quantity) in expenses.items()
        ]

    db_manager.replace_budget_expenses(budget_id, rows_to_insert)

    return budget_id



