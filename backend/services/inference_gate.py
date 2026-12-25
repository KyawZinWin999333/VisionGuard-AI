"""One shared inference reservation per backend process."""
from threading import BoundedSemaphore

INFERENCE_SLOT = BoundedSemaphore(1)
