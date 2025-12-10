from threading import Semaphore

gpu_lock = Semaphore(1)