import sqlite3
from werkzeug.security import generate_password_hash

conn = sqlite3.connect("users.db")
cursor = conn.cursor()

cursor.execute("""
INSERT INTO users (name, email, phone, password_hash)
VALUES (?, ?, ?, ?)
""", (
    "Priyanka",
    "priya@test.com",
    "9876543210",
    generate_password_hash("password123")
))

conn.commit()
conn.close()

print("✅ Test user inserted")
