"""FAISS, imported so that it can share a process with PyTorch.

Import `faiss` from this module, never directly:

    from app.core.index.faiss_compat import faiss

The macOS wheels of PyTorch and FAISS each bundle their own copy of the OpenMP
runtime (`libomp.dylib`). Left alone, the process aborts ("OMP: Error #15") or
crashes with a segmentation fault as soon as both libraries have run.

Three conditions make them coexist. All three are needed, and they were measured
on macOS arm64 with torch 2.15 and faiss-cpu 1.16:

1. PyTorch is imported before FAISS.
2. The duplicate runtime is tolerated (`KMP_DUPLICATE_LIB_OK`).
3. FAISS stays on one thread. PyTorch keeps all its threads and does the heavy
   work; an exact search over a few thousand vectors does not need more.

Linux wheels are not affected, so this module changes nothing in the Docker image.
"""

import os
import sys

# The import order below is the first condition: keep isort away from it.
# isort: off
if sys.platform == "darwin":
    import torch  # noqa: F401
import faiss
# isort: on

if sys.platform == "darwin":
    # Not an application setting: this variable is read by the OpenMP runtime.
    os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
    faiss.omp_set_num_threads(1)

__all__ = ["faiss"]
