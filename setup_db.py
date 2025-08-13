import sqlite3

# Connect to SQLite database (or create it if it doesn't exist)
conn = sqlite3.connect('sample.db')
cursor = conn.cursor()

# Create the employees table
cursor.execute('''
CREATE TABLE IF NOT EXISTS employees (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    department TEXT NOT NULL,
    salary INTEGER
);
''')

# Clear existing data
cursor.execute('DELETE FROM employees;')

# Insert some sample data
employees = [
    (1, 'Alice', 'Engineering', 80000),
    (2, 'Bob', 'Engineering', 95000),
    (3, 'Charlie', 'HR', 65000),
    (4, 'David', 'Sales', 120000),
    (5, 'Eve', 'Sales', 110000)
]

cursor.executemany('INSERT INTO employees VALUES (?, ?, ?, ?)', employees)

# Commit the changes and close the connection
conn.commit()
conn.close()

print("Database 'sample.db' created and populated successfully.")
