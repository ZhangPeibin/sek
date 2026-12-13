def update(conn) -> None:
    conn.begin()
    try:
        conn.execute("UPDATE account SET balance = balance - 1")
        conn.commit()
    except Exception:
        return
