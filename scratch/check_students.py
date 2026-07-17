import mysql.connector

DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': '',
    'database': 'db_agenda_guru',
    'port': 3306
}

def check_students():
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor(dictionary=True)
    
    # Check class X TEKNIK MEKATRONIKA - A
    cursor.execute("SELECT id_kelas FROM kelas WHERE nama_kelas = 'X TEKNIK MEKATRONIKA - A'")
    res = cursor.fetchone()
    if res:
        id_kelas = res['id_kelas']
        print(f"Class 'X TEKNIK MEKATRONIKA - A' has ID: {id_kelas}")
        
        cursor.execute("SELECT COUNT(*) as count FROM siswa WHERE id_kelas = %s", (id_kelas,))
        count = cursor.fetchone()['count']
        print(f"Number of students in this class: {count}")
    else:
        print("Class 'X TEKNIK MEKATRONIKA - A' not found.")
        
    conn.close()

if __name__ == '__main__':
    check_students()
