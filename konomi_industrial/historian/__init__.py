"""
Historian Module (η) - Timeseries data storage.

STORAGE:
  timeseries: tag_path → [(ts, value, quality)]
  compression: swinging door, deadband
  retention: raw(7d) → 1min(30d) → 1hr(1yr) → 1day(10yr)
  partitions: by time, by area

QUERY:
  raw(tag, start, end) → [(ts, v, q)]
  sampled(tag, start, end, interval) → [(ts, v)]
  agg(tag, start, end, fn) → {min, max, avg, sum, count}
  interpolate(tag, ts) → v
  multi_tag(tags[], start, end) → {tag: [(ts, v)]}

EVENTS:
  batch_events: {batch_id, phase, event, ts, user, params}
  alarm_events: {alarm_id, state_change, ts, user}
  audit_events: {user, action, target, ts, before, after}
"""

from konomi_industrial.historian.store import TimeseriesStore, DataPoint
from konomi_industrial.historian.compress import SwingingDoorCompressor
from konomi_industrial.historian.retention import RetentionPolicy

__all__ = [
    "TimeseriesStore",
    "DataPoint",
    "SwingingDoorCompressor",
    "RetentionPolicy",
]
