import mysql.connector

DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': '',
    'database': 'db_agenda_guru',
    'port': 3306
}

def check():
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor()
    
    for table in ['siswa', 'kelas']:
        cursor.execute(f"DESCRIBE {table}")
        print(f"Structure of {table}:")
        for row in cursor.fetchall():
            print(row)
            
    conn.close()

if __name__ == "__main__":
    check()
