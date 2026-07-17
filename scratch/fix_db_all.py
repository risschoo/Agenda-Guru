import mysql.connector

def fix_all_tables():
    conn = mysql.connector.connect(
        host="localhost",
        user="root",
        password="",
        database="db_agenda_guru"
    )
    cursor = conn.cursor()
    
    tables = ['guru', 'kelas', 'mapel', 'siswa', 'agenda', 'absensi']
    
    for table in tables:
        try:
            print(f"Checking {table} table...")
            cursor.execute(f"DESCRIBE {table}")
            columns = cursor.fetchall()
            pk_col = columns[0][0] # Assuming first col is ID
            if 'auto_increment' not in columns[0][5]:
                print(f"Fixing {pk_col} in {table} to AUTO_INCREMENT...")
                cursor.execute(f"ALTER TABLE {table} MODIFY COLUMN {pk_col} INT AUTO_INCREMENT")
                conn.commit()
            else:
                print(f"{pk_col} is already AUTO_INCREMENT.")
        except Exception as e:
            print(f"Error on {table}: {e}")
            
    conn.close()

if __name__ == "__main__":
    fix_all_tables()
