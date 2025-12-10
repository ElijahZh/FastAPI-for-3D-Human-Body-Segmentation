from threading import Lock


class JobTracker:
    # Singleton
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._store = {}
            cls._instance._lock = Lock()
        return cls._instance

    def create_job(self, job_id: str, file_list: list[str]):
        with self._lock:
            self._store[job_id] = {
                "status": "pending",
                "progress": 0.0,
                "files": {file: "pending" for file in file_list},
                "zip_res": {}
            }

    def update_file_status(self, job_id: str, file: str, status: str):
        with self._lock:
            if job_id not in self._store:
                return
            self._store[job_id]["files"][file] = status
            total = len(self._store[job_id]["files"])
            done = sum(1 for s in self._store[job_id]["files"].values() if s == "done")
            self._store[job_id]["progress"] = done / total
            self._store[job_id]["status"] = "completed" if done == total else "processing"

    def get_job_status(self, job_id: str) -> dict | None:
        with self._lock:
            return self._store.get(job_id)

    def set_zip_result(self, job_id: str, zip_info: dict):
        with self._lock:
            if job_id in self._store:
                self._store[job_id]["zip_res"] = zip_info

job_tracker = JobTracker()
