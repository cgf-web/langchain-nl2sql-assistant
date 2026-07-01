import pytest

from src.sql_guard import extract_sql, validate_readonly_sql


def test_extracts_markdown_sql_block():
    raw = "```sql\nSELECT * FROM orders;\n```"
    assert extract_sql(raw) == "SELECT * FROM orders"


def test_allows_select():
    assert validate_readonly_sql("SELECT COUNT(*) FROM orders") == "SELECT COUNT(*) FROM orders"


def test_blocks_delete():
    with pytest.raises(ValueError):
        validate_readonly_sql("DELETE FROM orders")


def test_blocks_multiple_statements():
    with pytest.raises(ValueError):
        validate_readonly_sql("SELECT * FROM orders; SELECT * FROM customers")
