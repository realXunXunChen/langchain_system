import redis
import sys

try:
    # Use the connection details from your main.py
    r = redis.Redis(host='101.132.123.161', port=6379, password='Cxx159144031', db=0)
    r.ping()
    print("--- Redis Connection SUCCESS ---")
except redis.exceptions.ConnectionError as e:
    print(f"--- Redis Connection FAILED: {e} ---")
except Exception as e:
    print(f"--- An unexpected error occurred: {e} ---")
