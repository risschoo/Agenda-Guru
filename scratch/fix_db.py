import mysql.connector

def fix_table():
    conn = mysql.connector.connect(
        host="localhost",
        user="root",
        password="",
        database="db_agenda_guru"
    )
    cursor = conn.cursor()
    
    try:
        print("Checking agenda table...")
        cursor.execute("ALTER TABLE agenda MODIFY COLUMN id_agenda INT AUTO_INCREMENT")
        conn.commit()
        print("Fixed! id_agenda is now AUTO_INCREMENT.")
        
    except Exception as e:
        print(f"Error: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    fix_table()
