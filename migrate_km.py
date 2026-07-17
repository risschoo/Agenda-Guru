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
    
    print("Migrating database...")
    
    # 1. Add columns to siswa table
    try:
        cursor.execute("ALTER TABLE siswa ADD COLUMN username VARCHAR(50) DEFAULT NULL")
        cursor.execute("ALTER TABLE siswa ADD COLUMN password VARCHAR(255) DEFAULT NULL")
        cursor.execute("ALTER TABLE siswa ADD COLUMN is_km TINYINT(1) DEFAULT 0")
        print("Columns added to 'siswa' table.")
    except Exception as e:
        print(f"Siswa table already updated or error: {e}")

    # 2. Create agenda_km table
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
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (id_siswa) REFERENCES siswa(id_siswa) ON DELETE CASCADE,
                FOREIGN KEY (id_kelas) REFERENCES kelas(id_kelas) ON DELETE CASCADE
            )
        """)
        print("Table 'agenda_km' created.")
    except Exception as e:
        print(f"Error creating agenda_km table: {e}")

    conn.commit()
    conn.close()
    print("Migration finished.")

if __name__ == "__main__":
    migrate()
