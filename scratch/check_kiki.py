import mysql.connector

DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': '',
    'database': 'db_agenda_guru',
    'port': 3306
}

def check_kiki_jadwal():
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor(dictionary=True)
    
    # Check Kiki's schedule
    cursor.execute("""
        SELECT j.*, m.nama_mapel, k.nama_kelas
        FROM jadwal j
        JOIN kelas k ON j.id_kelas = k.id_kelas
        LEFT JOIN mapel m ON j.id_mapel = m.id_mapel
        WHERE j.id_guru = 3
    """)
    rows = cursor.fetchall()
    print("Kiki's Schedule:")
    for r in rows:
        print(f"Day: {r['hari']}, Class: {r['nama_kelas']}, Subject: {r['nama_mapel']} (ID: {r['id_mapel']})")
        
    conn.close()

if __name__ == '__main__':
    check_kiki_jadwal()
