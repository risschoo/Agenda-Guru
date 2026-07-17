import mysql.connector

def update_absensi_schema():
    conn = mysql.connector.connect(
        host="localhost",
        user="root",
        password="",
        database="db_agenda_guru"
    )
    cursor = conn.cursor()
    
    try:
        print("Updating absensi table schema...")
        # Add new columns if they don't exist
        cursor.execute("DESCRIBE absensi")
        cols = [c[0] for c in cursor.fetchall()]
        
        if 'id_guru' not in cols:
            print("Adding id_guru...")
            cursor.execute("ALTER TABLE absensi ADD COLUMN id_guru INT")
        if 'id_kelas' not in cols:
            print("Adding id_kelas...")
            cursor.execute("ALTER TABLE absensi ADD COLUMN id_kelas INT")
        if 'tanggal' not in cols:
            print("Adding tanggal...")
            cursor.execute("ALTER TABLE absensi ADD COLUMN tanggal DATE")
        if 'id_mapel' not in cols:
            print("Adding id_mapel...")
            cursor.execute("ALTER TABLE absensi ADD COLUMN id_mapel INT")
        if 'jam_ke' not in cols:
            print("Adding jam_ke...")
            cursor.execute("ALTER TABLE absensi ADD COLUMN jam_ke INT")
            
        # Make id_agenda optional
        cursor.execute("ALTER TABLE absensi MODIFY COLUMN id_agenda INT NULL")
        
        conn.commit()
        print("Schema updated successfully!")
        
    except Exception as e:
        print(f"Error: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    update_absensi_schema()
