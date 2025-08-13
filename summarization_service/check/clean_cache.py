import os
import sys
import subprocess

def clean_python_cache():
    """Clean Python bytecode cache files"""
    project_root = r'G:\Application\my_script\work\qwen_code'
    
    print("Cleaning Python bytecode cache files...")
    
    # Change to project directory
    os.chdir(project_root)
    
    # Clean cache files
    try:
        result = subprocess.run(
            ['cmd', '/c', 'del', '/s', '/q', '*.pyc', '*.pyo', '__pycache__'], 
            capture_output=True, 
            text=True,
            shell=True
        )
        if result.returncode == 0:
            print("Successfully cleaned Python bytecode cache files")
        else:
            print(f"Warning: {result.stderr}")
    except Exception as e:
        print(f"Error cleaning cache files: {e}")
    
    print("Cache cleaning complete")

if __name__ == "__main__":
    clean_python_cache()