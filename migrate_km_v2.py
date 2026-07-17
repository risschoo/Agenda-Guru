import mysql.connector

DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': '',
    'database': 'db_agenda_guru',
    'port': 3306
}

def migrate():
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor()
    
    print("Retrying migration without strict constraints if needed...")
    
    # 1. Add columns to siswa table (if not exist)
    try:
        cursor.execute("ALTER TABLE siswa ADD COLUMN username VARCHAR(50) DEFAULT NULL")
    except: pass
    try:
        cursor.execute("ALTER TABLE siswa ADD COLUMN password VARCHAR(255) DEFAULT NULL")
    except: pass
    try:
        cursor.execute("ALTER TABLE siswa ADD COLUMN is_km TINYINT(1) DEFAULT 0")
    except: pass

    # 2. Create agenda_km table (no strict foreign keys to avoid errno 150)
    try:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS agenda_km (
                id_agenda_km INT AUTO_INCREMENT PRIMARY KEY,
                id_siswa INT NOT NULL,
                id_kelas INT NOT NULL,
                id_mapel INT,
                tanggal DATE NOT NULL,
                jam_mulai TIME NOT NULL,
                jam_selesai TIME NOT NULL,
                kehadiran_guru ENUM('hadir', 'tidak_hadir', 'terlambat') DEFAULT 'hadir',
                materi TEXT,
                keterangan TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        print("Table 'agenda_km' created.")
    except Exception as e:
        print(f"Error: {e}")

    conn.commit()
    conn.close()

if __name__ == "__main__":
    migrate()
