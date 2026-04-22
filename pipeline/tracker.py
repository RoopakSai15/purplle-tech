import numpy as np
from collections import defaultdict


class VisitorTracker:
    def __init__(self, reentry_gap_seconds=30, iou_threshold=0.3):
        self.active_sessions = {}  # track_id -> visitor_id
        self.exited_sessions = {}  # visitor_id -> last_bbox + timestamp
        self.session_events = defaultdict(list)  # visitor_id -> [events]
        self.reentry_gap = reentry_gap_seconds
        self.iou_threshold = iou_threshold
        self._visitor_counter = 0

    def _new_visitor_id(self):
        self._visitor_counter += 1
        return f"VIS_{uuid.uuid4().hex[:6]}"

    def _iou(self, boxA, boxB):
        xA = max(boxA[0], boxB[0])
        yA = max(boxA[1], boxB[1])
        xB = min(boxA[2], boxB[2])
        yB = min(boxA[3], boxB[3])
        interArea = max(0, xB - xA) * max(0, yB - yA)
        if interArea == 0:
            return 0.0
        boxAArea = (boxA[2] - boxA[0]) * (boxA[3] - boxA[1])
        boxBArea = (boxB[2] - boxB[0]) * (boxB[3] - boxB[1])
        return interArea / float(boxAArea + boxBArea - interArea)

    def get_or_create_visitor(self, track_id, bbox, timestamp):
        if track_id in self.active_sessions:
            return self.active_sessions[track_id], False  # existing, not reentry

        # Check if this matches a recently exited visitor (re-entry)
        for vid, info in list(self.exited_sessions.items()):
            gap = (timestamp - info["timestamp"]).total_seconds()
            if gap < self.reentry_gap:
                iou = self._iou(bbox, info["bbox"])
                if iou > self.iou_threshold:
                    self.active_sessions[track_id] = vid
                    del self.exited_sessions[vid]
                    return vid, True  # reentry

        # New visitor
        vid = self._new_visitor_id()
        self.active_sessions[track_id] = vid
        return vid, False

    def mark_exit(self, track_id, bbox, timestamp):
        if track_id in self.active_sessions:
            vid = self.active_sessions.pop(track_id)
            self.exited_sessions[vid] = {"bbox": bbox, "timestamp": timestamp}
            return vid
        return None

    def get_session_seq(self, visitor_id):
        count = len(self.session_events[visitor_id])
        self.session_events[visitor_id].append(1)
        return count + 1
