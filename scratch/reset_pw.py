from werkzeug.security import generate_password_hash
import mysql.connector

DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': '',
    'database': 'db_agenda_guru',
    'port': 3306
}

def reset_admin_password():
    password = "admin"
    hashed_password = generate_password_hash(password)
    
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor()
    
    cursor.execute("UPDATE guru SET password = %s WHERE username = 'admin'", (hashed_password,))
    conn.commit()
    conn.close()
    print(f"Admin password reset to: {password}")

if __name__ == "__main__":
    reset_admin_password()
