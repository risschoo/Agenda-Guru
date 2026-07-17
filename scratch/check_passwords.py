import mysql.connector
from werkzeug.security import check_password_hash

def main():
    conn = mysql.connector.connect(host='localhost', user='root', password='', database='db_agenda_guru')
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("SELECT username, password, nip FROM guru")
    gurus = cursor.fetchall()
    
    cursor.execute("SELECT username, password, nis FROM siswa WHERE is_km = 1")
    kms = cursor.fetchall()
    
    conn.close()
    
    all_users = gurus + kms
    print(f"Checking {len(all_users)} users...")
    
    for u in all_users:
        candidates = [
            u['username'],
            u['username'].lower(),
            u['username'].upper(),
            u.get('nip'),
            u.get('nis'),
            '12345678',
            '123456',
            '12345',
            'admin',
            u['username'] + '123',
            u['username'].lower() + '123',
            'agenda',
            'smk',
            'smk123'
        ]
        
        # Remove None values
        candidates = [c for c in candidates if c is not None and c != '']
        
        found = False
        for c in candidates:
            if check_password_hash(u['password'], c):
                print(f"Match found for {u['username']} (role/KM: {u.get('nip', 'KM')}): '{c}'")
                found = True
                break
        if not found:
            # Let's check some common student patterns
            # e.g., if username is Rizqy, maybe password is 'Rizqy' or lowercase
            pass

if __name__ == '__main__':
    main()
