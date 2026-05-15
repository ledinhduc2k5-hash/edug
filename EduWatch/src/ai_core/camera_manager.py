from dataclasses import dataclass
from typing import Iterator


@dataclass
class CameraSource:
    source_type: str
    value: str
    room_code: str = ""
    camera_position: str = ""


class CameraManager:
    """Placeholder stream manager for RTSP, webcam, and video-file sources."""

    def __init__(self, source: CameraSource) -> None:
        self.source = source
        self.running = False

    def start(self) -> None:
        self.running = True

    def stop(self) -> None:
        self.running = False

    def frames(self) -> Iterator[bytes]:
        while self.running:
            yield b""
