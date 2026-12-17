# Compatibility shim: expose backend/app as top-level ``app`` package
import os
import sys
# Resolve the actual backend/app directory relative to this shim.
_pkg_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'backend', 'app'))
if _pkg_dir not in __path__:
    __path__.append(_pkg_dir)
# Ensure the repository root's backend folder is on sys.path for any imports that expect it.
_backend_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'backend'))
if _backend_root not in sys.path:
    sys.path.append(_backend_root)
