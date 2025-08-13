import sqlite3
import os

# Ensure we use the exact same database path as your FastAPI service
DB_PATH = "G:/Application/my_script/work/qwen_code/langchain_system/sample.db"

# Delete the old empty DB file if it exists, to start fresh
if os.path.exists(DB_PATH):
    os.remove(DB_PATH)
    print(f"Removed old database file: {DB_PATH}")

# Connect to the database (this will create the file)
conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()
print("Database created and connected.")

# Create the 'employees' table
cursor.execute('''
    CREATE TABLE employees (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        salary REAL NOT NULL
    )
''')
print("Table 'employees' created successfully.")

# Insert some sample data
employees_data = [
    (1, 'Alice', 80000),
    (2, 'Bob', 95000),
    (3, 'Charlie', 72000),
    (4, 'Diana', 110000) # Diana has the highest salary
]
cursor.executemany('INSERT INTO employees VALUES (?,?,?)', employees_data)
print("Sample data inserted.")

# Commit the changes and close the connection
conn.commit()
conn.close()
print("Database setup complete and connection closed.")