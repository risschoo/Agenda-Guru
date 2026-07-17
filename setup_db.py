import mysql.connector
import os

DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': '',
    'port': 3306
}

def setup():
    try:
        # 1. Connect to MySQL server
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
        
        # 2. Create database
        print("Creating database 'db_agenda_guru'...")
        cursor.execute("CREATE DATABASE IF NOT EXISTS db_agenda_guru")
        cursor.execute("USE db_agenda_guru")
        
        # 3. Read SQL file
        sql_file = 'db_agenda_guru (4).sql'
        if not os.path.exists(sql_file):
            print(f"Error: {sql_file} not found.")
            return

        print(f"Importing {sql_file}...")
        with open(sql_file, 'r', encoding='utf-8') as f:
            sql_content = f.read()

        # 4. Split by semicolon and execute (simple split, might be tricky with procedures/triggers but okay for standard dumps)
        # However, phpMyAdmin dumps can be large. Better to use a more robust way if possible.
        # But for now, let's try to execute it in blocks or just pass it through if possible.
        # Actually, mysql-connector-python's execute doesn't support multiple statements unless explicitly allowed.
        
        for result in cursor.execute(sql_content, multi=True):
            if result.with_rows:
                result.fetchall()
        
        conn.commit()
        print("Database setup successfully!")
        
        conn.close()
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    setup()
