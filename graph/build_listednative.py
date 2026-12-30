"""Runs listed_native.py under the name the build job expects."""
import os, runpy, sys
runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "listed_native.py"), run_name="__main__")
