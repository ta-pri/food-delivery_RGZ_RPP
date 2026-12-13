from app.db import engine
from app.models import Base


def main():
    with engine.begin() as connection:
        Base.metadata.create_all(connection)
        # История допускает только добавление записей.
        connection.exec_driver_sql("""
            CREATE OR REPLACE FUNCTION prevent_history_changes()
            RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
                RAISE EXCEPTION 'Order history is append-only';
            END;
            $$;
        """)
        connection.exec_driver_sql("""
            CREATE OR REPLACE TRIGGER protect_order_history
            BEFORE UPDATE OR DELETE OR TRUNCATE ON order_history
            FOR EACH STATEMENT EXECUTE FUNCTION prevent_history_changes();
        """)
    print("Schema ready: orders, order_history")


if __name__ == "__main__":
    main()
