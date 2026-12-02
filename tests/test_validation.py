"""Unit tests for the deterministic SQL validation layer (no LLM needed)."""
from app.agent.validation import validate_sql_statement


def test_simple_select_passes(tables):
    assert validate_sql_statement("SELECT name FROM artists", tables) is None


def test_join_with_aliases_passes(tables):
    sql = """
        SELECT a.title, ar.name AS artist
        FROM albums a
        JOIN artists ar ON a.artist_id = ar.artist_id
        WHERE ar.name LIKE 'The%'
        ORDER BY a.title
    """
    assert validate_sql_statement(sql, tables) is None


def test_cte_passes(tables):
    sql = (
        "WITH top AS (SELECT album_id, COUNT(*) AS n FROM tracks GROUP BY album_id) "
        "SELECT * FROM top WHERE n > 5"
    )
    assert validate_sql_statement(sql, tables) is None


def test_aggregation_alias_in_order_by_passes(tables):
    sql = "SELECT genre_id, COUNT(*) AS n FROM tracks GROUP BY genre_id ORDER BY n DESC"
    assert validate_sql_statement(sql, tables) is None


def test_union_passes(tables):
    sql = "SELECT name FROM artists UNION SELECT title FROM albums"
    assert validate_sql_statement(sql, tables) is None


def test_parenthesized_select_passes(tables):
    assert validate_sql_statement("(SELECT name FROM artists)", tables) is None


def test_insert_rejected(tables):
    error = validate_sql_statement("INSERT INTO genres (name) VALUES ('Ska')", tables)
    assert error is not None and "SELECT" in error


def test_update_rejected(tables):
    error = validate_sql_statement("UPDATE tracks SET unit_price = 0", tables)
    assert error is not None


def test_delete_rejected(tables):
    error = validate_sql_statement("DELETE FROM invoices", tables)
    assert error is not None


def test_drop_rejected(tables):
    error = validate_sql_statement("DROP TABLE customers", tables)
    assert error is not None


def test_multiple_statements_rejected(tables):
    error = validate_sql_statement("SELECT 1; DROP TABLE artists", tables)
    assert error is not None


def test_parse_error_rejected(tables):
    assert validate_sql_statement("SELECT FROM WHERE", tables) is not None


def test_unknown_table_rejected(tables):
    error = validate_sql_statement("SELECT * FROM playlists", tables)
    assert error is not None and "playlists" in error


def test_unknown_qualified_column_rejected(tables):
    error = validate_sql_statement("SELECT artists.nonexistent FROM artists", tables)
    assert error is not None and "nonexistent" in error


def test_empty_sql_rejected(tables):
    assert validate_sql_statement("   ", tables) is not None
