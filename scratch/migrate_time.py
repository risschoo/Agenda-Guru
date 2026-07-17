import mysql.connector

def migrate_to_time_slots():
    conn = mysql.connector.connect(
        host="localhost",
        user="root",
        password="",
        database="db_agenda_guru"
    )
    cursor = conn.cursor()
    
    tables = ['jadwal', 'agenda', 'absensi']
    
    try:
        print("Migrating tables to use time slots (jam_mulai/jam_selesai)...")
        for table in tables:
            cursor.execute(f"DESCRIBE {table}")
            cols = [c[0] for c in cursor.fetchall()]
            
            if 'jam_mulai' not in cols:
                print(f"Adding jam_mulai to {table}...")
                cursor.execute(f"ALTER TABLE {table} ADD COLUMN jam_mulai TIME")
            if 'jam_selesai' not in cols:
                print(f"Adding jam_selesai to {table}...")
                cursor.execute(f"ALTER TABLE {table} ADD COLUMN jam_selesai TIME")
                
        conn.commit()
        print("Schema migration successful!")
        
    except Exception as e:
        print(f"Error: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    migrate_to_time_slots()
