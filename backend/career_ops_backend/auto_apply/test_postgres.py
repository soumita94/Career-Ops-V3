from sqlalchemy import text

from career_ops_backend.auto_apply.database.session import engine

with engine.connect() as conn:
    print("=" * 60)

    print("Current Database:")
    print(conn.execute(text("SELECT current_database();")).scalar())

    print("=" * 60)

    print("Current User:")
    print(conn.execute(text("SELECT current_user;")).scalar())

    print("=" * 60)

    print("Tables:")

    tables = conn.execute(text("""
        SELECT table_name
        FROM information_schema.tables
        WHERE table_schema='public'
        ORDER BY table_name;
    """))

    rows = tables.fetchall()

    if not rows:
        print("No tables found.")
    else:
        for row in rows:
            print("-", row[0])

    print("=" * 60)
