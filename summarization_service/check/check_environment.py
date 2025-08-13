import sys
import os
import subprocess

def check_and_fix_environment():
    """Check and fix common environment issues that cause Celery worker errors"""
    
    print("Checking environment for Celery compatibility...")
    
    # Check Python version
    python_version = sys.version_info
    print(f"Python version: {python_version.major}.{python_version.minor}.{python_version.micro}")
    
    if python_version.major != 3 or python_version.minor < 8:
        print("WARNING: Python version should be 3.8 or higher for Celery compatibility")
    
    # Check if we're in the correct conda environment
    conda_env = os.environ.get('CONDA_DEFAULT_ENV')
    print(f"Conda environment: {conda_env}")
    
    if conda_env != 'ai':
        print("WARNING: Not in the 'ai' conda environment")
    
    # Check for mixed package installations
    site_packages_paths = [p for p in sys.path if 'site-packages' in p]
    user_site_packages = [p for p in site_packages_paths if 'AppData\\Roaming' in p]
    
    if user_site_packages:
        print("WARNING: Found user site-packages which might cause conflicts:")
        for path in user_site_packages:
            print(f"  - {path}")
        print("\nConsider running: pip uninstall pydantic")
        print("Then reinstall in the conda environment: conda install pydantic=1.10.12")
    
    # Check pydantic version
    try:
        import pydantic
        print(f"Pydantic version: {pydantic.VERSION}")
        
        # Convert first part of version to int for comparison
        major_version = int(pydantic.VERSION.split('.')[0])
        if major_version > 1:
            print("WARNING: Pydantic v2 might cause compatibility issues with some packages")
            print("Consider downgrading to pydantic v1.x")
    except ImportError:
        print("ERROR: Pydantic not found")
    except ValueError:
        print(f"WARNING: Could not parse pydantic version: {getattr(pydantic, 'VERSION', 'Unknown')}")
    
    # Check langchain versions
    try:
        import langchain
        print(f"Langchain version: {langchain.__version__}")
    except ImportError:
        print("ERROR: Langchain not found")
    except AttributeError:
        print("WARNING: Could not determine langchain version")
    
    try:
        import langchain_openai
        # Try different ways to get the version
        version = getattr(langchain_openai, '__version__', 'Unknown')
        if version == 'Unknown':
            try:
                # Try to get version from the module
                import pkg_resources
                version = pkg_resources.get_distribution('langchain_openai').version
            except:
                version = 'Unknown'
        print(f"Langchain-openai version: {version}")
    except ImportError:
        print("ERROR: Langchain-openai not found")
    except Exception as e:
        print(f"WARNING: Could not determine langchain-openai version: {e}")
    
    print("\nSuggested fixes if you encounter issues:")
    print("1. Clean Python bytecode cache: del /s /q *.pyc *.pyo __pycache__")
    print("2. Reinstall packages in the correct environment:")
    print("   conda activate ai")
    print("   pip uninstall pydantic langchain langchain-openai")
    print("   conda install pydantic=1.10.12")
    print("   pip install langchain==0.2.0 langchain-openai==0.1.1")
    print("3. If issues persist, create a new conda environment:")
    print("   conda create -n ai_new python=3.9")
    print("   conda activate ai_new")
    print("   conda install pydantic=1.10.12")
    print("   pip install langchain==0.2.0 langchain-openai==0.1.1 celery==5.3.6 fastapi==0.108.0 uvicorn[standard]==0.25.0")

if __name__ == "__main__":
    check_and_fix_environment()