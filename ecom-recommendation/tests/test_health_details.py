from app.infrastructure.metadata_db import MetadataDatabase
from app.infrastructure.metadata_stores import TrainingMetadataStore


class _MemoryObjects:
    def put_json(self, key, value):
        pass

    def get_json(self, key):
        return None

    def delete(self, key):
        pass


def test_metadata_database_ping_and_worker_heartbeat():
    db = MetadataDatabase("sqlite+pysqlite:///:memory:")
    latency = db.ping()
    assert isinstance(latency, float)
    assert latency >= 0.0

    store = TrainingMetadataStore(db, _MemoryObjects())
    assert store.get_latest_worker_heartbeat() is None

    store.record_worker_heartbeat("worker-1", status="idle")
    hb = store.get_latest_worker_heartbeat()
    assert hb is not None
    assert hb["worker_id"] == "worker-1"
    assert hb["status"] == "idle"
    assert hb["active_job_id"] is None

    store.record_worker_heartbeat("worker-1", status="running", active_job_id="job-123")
    hb2 = store.get_latest_worker_heartbeat()
    assert hb2 is not None
    assert hb2["status"] == "running"
    assert hb2["active_job_id"] == "job-123"
