def rows(conn):
    cursor = conn.cursor()
    for row in cursor.execute("SELECT * FROM events"):
        yield row
    cursor.close()
