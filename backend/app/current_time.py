from datetime import datetime
from zoneinfo import ZoneInfo


def get_current_time():
    return datetime.now(ZoneInfo('America/New_York'))