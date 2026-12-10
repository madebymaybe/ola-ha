from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Signal:
    name: str
    start: int
    length: int
    endian: str
    scale: float
    offset: float
    signed: bool
    units: str


class CanDecoder:
    def __init__(self, database: Path | None = None) -> None:
        database = database or Path(__file__).with_name("can_database.json")
        raw = json.loads(database.read_text(encoding="utf-8"))
        self.messages: dict[int, tuple[str, list[Signal]]] = {}
        for message in raw.get("messages", []):
            signals = [
                Signal(
                    s.get("name", ""),
                    int(s.get("startbit", 0)),
                    int(s.get("bitlength", 0)),
                    s.get("endianess", "intel").lower(),
                    float(s.get("scaling", 1)),
                    float(s.get("offset", 0)),
                    bool(s.get("signed", False)),
                    s.get("units", ""),
                )
                for s in message.get("signals", [])
            ]
            self.messages[int(message["id"])] = (message.get("name", ""), signals)

    def decode(self, frame: bytes) -> tuple[int, str, dict[str, float]] | None:
        if len(frame) < 16:
            return None
        can_id = int.from_bytes(frame[:4], "big") & 0x1FFFFFFF
        payload = frame[8:16]
        name, specs = self.messages.get(can_id, ("Unknown_0x%x" % can_id, []))
        return can_id, name, {s.name: self._signal(payload, s) for s in specs}

    @staticmethod
    def _signal(data: bytes, spec: Signal) -> float:
        raw = 0
        if spec.endian == "intel":
            for i in range(spec.length):
                pos = spec.start + i
                if pos // 8 < len(data):
                    raw |= ((data[pos // 8] >> (pos % 8)) & 1) << i
        else:
            pos = spec.start
            for _ in range(spec.length):
                if pos // 8 < len(data):
                    raw = (raw << 1) | ((data[pos // 8] >> (7 - pos % 8)) & 1)
                pos += 15 if pos % 8 == 0 else -1
        if spec.signed and spec.length < 64 and raw & (1 << (spec.length - 1)):
            raw -= 1 << spec.length
        return raw * spec.scale + spec.offset
