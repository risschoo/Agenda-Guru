import mysql.connector
from werkzeug.security import generate_password_hash

def migrate_passwords():
    conn = mysql.connector.connect(
        host="localhost",
        user="root",
        password="",
        database="db_agenda_guru"
    )
    cursor = conn.cursor(dictionary=True)
    
    try:
        print("Migrating passwords to hashes...")
        cursor.execute("SELECT id_guru, password FROM guru")
        users = cursor.fetchall()
        
        for user in users:
            original_password = user['password']
            # Only hash if it's not already hashed (hashes usually start with 'pbkdf2:sha256:' or similar)
            if not original_password.startswith('scrypt:') and not original_password.startswith('pbkdf2:sha256:'):
                hashed_password = generate_password_hash(original_password)
                print(f"Hashing password for user ID {user['id_guru']}...")
                cursor.execute("UPDATE guru SET password = %s WHERE id_guru = %s", (hashed_password, user['id_guru']))
        
        conn.commit()
        print("Migration complete!")
        
    except Exception as e:
        print(f"Error: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    migrate_passwords()
