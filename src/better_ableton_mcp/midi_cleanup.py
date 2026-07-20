"""Conservative cleanup for Ableton audio-to-MIDI conversion output."""

from __future__ import annotations

from collections import Counter, defaultdict
from statistics import median
from typing import Any


def _cluster_by_onset(notes: list[dict[str, Any]], tolerance: float = 0.045) -> list[list[dict[str, Any]]]:
    clusters: list[list[dict[str, Any]]] = []
    for note in sorted(notes, key=lambda item: (float(item["start_time"]), int(item["pitch"]))):
        if not clusters or float(note["start_time"]) - float(clusters[-1][0]["start_time"]) > tolerance:
            clusters.append([note])
        else:
            clusters[-1].append(note)
    return clusters


def detect_conversion_mode(notes: list[dict[str, Any]]) -> str:
    """Infer whether a converted clip is primarily melodic or harmonic."""
    if len(notes) < 2:
        return "melody"
    clusters = _cluster_by_onset(notes)
    multi = sum(len(cluster) > 1 for cluster in clusters)
    large = sum(len(cluster) >= 3 for cluster in clusters)
    if multi / len(clusters) >= 0.25 or large / len(clusters) >= 0.1:
        return "harmony"
    return "melody"


def _merge_duplicate_fragments(
    notes: list[dict[str, Any]], merge_gap: float
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    by_pitch: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for note in notes:
        by_pitch[int(note["pitch"])].append(dict(note))

    merged_notes: list[dict[str, Any]] = []
    events: list[dict[str, Any]] = []
    for pitch_notes in by_pitch.values():
        pitch_notes.sort(key=lambda item: float(item["start_time"]))
        current = pitch_notes[0]
        for candidate in pitch_notes[1:]:
            current_end = float(current["start_time"]) + float(current["duration"])
            gap = float(candidate["start_time"]) - current_end
            overlapping = gap <= 0.0
            tiny_split = gap <= merge_gap and min(float(current["duration"]), float(candidate["duration"])) <= 0.35
            if overlapping or tiny_split:
                candidate_end = float(candidate["start_time"]) + float(candidate["duration"])
                current["duration"] = round(max(current_end, candidate_end) - float(current["start_time"]), 6)
                current["velocity"] = max(float(current.get("velocity", 100)), float(candidate.get("velocity", 100)))
                events.append({"pitch": int(current["pitch"]), "start_time": float(candidate["start_time"]), "reason": "overlap_or_fragment"})
            else:
                merged_notes.append(current)
                current = candidate
        merged_notes.append(current)
    return sorted(merged_notes, key=lambda item: (float(item["start_time"]), int(item["pitch"]))), events


def clean_converted_notes(
    notes: list[dict[str, Any]],
    *,
    mode: str = "auto",
    strength: float = 0.55,
) -> dict[str, Any]:
    """Return cleaned notes and an explainable removal report.

    The algorithm is deliberately conservative. A note is normally removed only
    when multiple signals agree that it is an artifact: unusually short duration,
    isolation, weak velocity, rare pitch-class support, implausible range, or an
    extra simultaneous pitch in melody mode.
    """
    if mode not in {"auto", "melody", "harmony"}:
        raise ValueError("mode must be 'auto', 'melody', or 'harmony'")
    if not 0.0 <= strength <= 1.0:
        raise ValueError("strength must be between 0.0 and 1.0")

    normalized = [
        {
            "pitch": max(0, min(127, int(note["pitch"]))),
            "start_time": float(note.get("start_time", 0.0)),
            "duration": max(0.001, float(note.get("duration", 0.25))),
            "velocity": max(1, min(127, int(round(float(note.get("velocity", 100)))))),
            "mute": bool(note.get("mute", False)),
        }
        for note in notes
    ]
    normalized.sort(key=lambda item: (item["start_time"], item["pitch"]))
    resolved_mode = detect_conversion_mode(normalized) if mode == "auto" else mode
    if not normalized:
        return {"mode": resolved_mode, "notes": [], "removed": [], "merged": [], "stats": {"before": 0, "after": 0}}

    durations = [note["duration"] for note in normalized]
    velocities = [note["velocity"] for note in normalized]
    pitches = [note["pitch"] for note in normalized]
    median_duration = median(durations)
    median_velocity = median(velocities)
    median_pitch = median(pitches)
    pitch_mad = median([abs(pitch - median_pitch) for pitch in pitches]) or 1.0
    min_duration = min(0.30, max(0.035, median_duration * (0.10 + 0.22 * strength)))
    weak_velocity = max(18.0, median_velocity * (0.28 + 0.22 * strength))
    range_limit = max(18.0, pitch_mad * (5.0 - 1.5 * strength))

    pitch_class_support: Counter[int] = Counter()
    for note in normalized:
        pitch_class_support[note["pitch"] % 12] += note["duration"]
    total_support = sum(pitch_class_support.values()) or 1.0
    pitch_counts = Counter(note["pitch"] for note in normalized)

    removed: list[dict[str, Any]] = []
    retained: list[dict[str, Any]] = []
    for index, note in enumerate(normalized):
        if note["mute"]:
            retained.append(note)
            continue
        short = note["duration"] < min_duration
        weak = note["velocity"] < weak_velocity
        rare_pc = pitch_class_support[note["pitch"] % 12] / total_support < (0.008 + 0.022 * strength)
        range_outlier = abs(note["pitch"] - median_pitch) > range_limit
        neighbors = [
            other
            for other_index, other in enumerate(normalized)
            if other_index != index
            and abs(other["start_time"] - note["start_time"]) <= 1.0
            and abs(other["pitch"] - note["pitch"]) <= 12
        ]
        isolated = not neighbors and pitch_counts[note["pitch"]] == 1

        reasons = []
        if short and (weak or isolated or rare_pc or range_outlier):
            reasons.append("short_artifact")
        if range_outlier and (short or weak):
            reasons.append("range_outlier")
        if rare_pc and weak and note["duration"] < median_duration * 0.65:
            reasons.append("weak_rare_pitch")
        if isolated and short:
            reasons.append("isolated_blip")
        if reasons:
            removed.append({**note, "reasons": sorted(set(reasons))})
        else:
            retained.append(note)

    # Converted melodies often contain octave/harmonic ghosts at the same onset.
    if resolved_mode == "melody" and retained:
        melodic: list[dict[str, Any]] = []
        previous_pitch: int | None = None
        for cluster in _cluster_by_onset(retained):
            if len(cluster) == 1:
                chosen = cluster[0]
            else:
                center = previous_pitch if previous_pitch is not None else median_pitch
                chosen = max(
                    cluster,
                    key=lambda note: (
                        note["duration"] * 2.0
                        + note["velocity"] / 127.0
                        - abs(note["pitch"] - center) * (0.025 + 0.035 * strength)
                    ),
                )
                for note in cluster:
                    if note is not chosen:
                        removed.append({**note, "reasons": ["simultaneous_melody_artifact"]})
            melodic.append(chosen)
            previous_pitch = chosen["pitch"]
        retained = melodic

    merged_notes, merge_events = _merge_duplicate_fragments(
        retained, merge_gap=0.015 + 0.055 * strength
    )
    reason_counts = Counter(reason for note in removed for reason in note["reasons"])
    return {
        "mode": resolved_mode,
        "notes": merged_notes,
        "removed": removed,
        "merged": merge_events,
        "stats": {
            "before": len(normalized),
            "after": len(merged_notes),
            "removed": len(removed),
            "merged_fragments": len(merge_events),
            "median_duration": round(median_duration, 4),
            "minimum_duration_used": round(min_duration, 4),
            "reasons": dict(reason_counts),
        },
    }


def clean_midi_context(
    context: dict[str, Any], *, mode: str = "auto", strength: float = 0.55
) -> dict[str, Any]:
    clips = []
    for track in context.get("tracks", []):
        for clip in track.get("clips", []):
            result = clean_converted_notes(clip.get("notes", []), mode=mode, strength=strength)
            clips.append(
                {
                    "track_index": int(track["index"]),
                    "track_name": track.get("name", ""),
                    "view": clip["view"],
                    "clip_index": int(clip["index"]),
                    "clip_name": clip.get("name", ""),
                    **result,
                }
            )
    return {
        "clips": clips,
        "stats": {
            "clips": len(clips),
            "before": sum(item["stats"]["before"] for item in clips),
            "after": sum(item["stats"]["after"] for item in clips),
            "removed": sum(item["stats"]["removed"] for item in clips),
            "merged_fragments": sum(item["stats"]["merged_fragments"] for item in clips),
        },
    }

