import mysql.connector

def update_db():
    conn = mysql.connector.connect(
        host="localhost",
        user="root",
        password="",
        database="db_agenda_guru"
    )
    cursor = conn.cursor()
    
    try:
        print("Adding id_mapel column to guru table...")
        cursor.execute("ALTER TABLE guru ADD COLUMN id_mapel INT DEFAULT NULL")
        cursor.execute("ALTER TABLE guru ADD CONSTRAINT fk_guru_mapel FOREIGN KEY (id_mapel) REFERENCES mapel(id_mapel)")
        conn.commit()
        print("Column added successfully!")
    except Exception as e:
        print(f"Error: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    update_db()
