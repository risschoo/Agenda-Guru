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
        sql_file = 'db_agenda_guru_updated.sql'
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
        
        current_stmt = []
        for line in sql_content.split('\n'):
            # skip comments
            trimmed = line.strip()
            if not trimmed or trimmed.startswith('--') or trimmed.startswith('/*') or trimmed.startswith('#'):
                continue
            current_stmt.append(line)
            if trimmed.endswith(';'):
                stmt = '\n'.join(current_stmt).strip()
                if stmt:
                    try:
                        cursor.execute(stmt)
                    except Exception as ex:
                        print(f"Error executing statement: {ex}\nStatement: {stmt[:100]}...")
                        raise ex
                current_stmt = []
        
        conn.commit()
        print("Database setup successfully!")
        
        conn.close()
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    setup()
