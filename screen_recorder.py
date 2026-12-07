"""Screen recording module for monitor capture and LSL synchronization."""

import logging
import os
import queue
import sys
import threading
import time
from datetime import datetime
from typing import Any, Dict, List, Optional

import cv2
import imageio
import mss
import numpy as np
import pylsl  # type: ignore[import-untyped]


class ScreenRecorder:
    """Capture a selected monitor and write it to an MP4 file."""

    def __init__(self, target_fps: int = 30) -> None:
        self.target_fps = target_fps
        self.recording = False
        self.video_filename: Optional[str] = None
        self.sct = mss.mss()
        self.frame_queue: queue.Queue = queue.Queue(maxsize=150)
        self.capture_thread: Optional[threading.Thread] = None
        self.writer_thread: Optional[threading.Thread] = None

        info = pylsl.StreamInfo(
            "ScreenRecordMarker",
            "Markers",
            1,
            0,
            "string",
            "screen_av_uid_999",
        )
        self.outlet = pylsl.StreamOutlet(info)

    def get_available_screens(self) -> List[Dict[str, Any]]:
        """Return the combined desktop and individual monitors."""
        screens = []
        for i, monitor in enumerate(self.sct.monitors):
            name = "All Screens Combined" if i == 0 else f"Monitor {i}"
            screens.append(
                {
                    "index": i,
                    "name": name,
                    "width": monitor["width"],
                    "height": monitor["height"],
                }
            )
        return screens

    def start_recording(
        self, subject_id: str, destination: str, monitor_index: int = 1
    ) -> bool:
        """Start recording the selected monitor."""
        if self.recording:
            logging.warning("Screen recording already in progress.")
            return False

        if monitor_index < 0 or monitor_index >= len(self.sct.monitors):
            logging.error(f"Monitor index {monitor_index} out of range.")
            return False

        try:
            os.makedirs(destination, exist_ok=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            self.video_filename = os.path.join(
                destination, f"{subject_id}_screen_{timestamp}.mp4"
            )
            monitor = self.sct.monitors[monitor_index]
            logging.info(
                f"Starting screen recording on monitor {monitor_index} "
                f"({monitor['width']}x{monitor['height']})"
            )

            self.recording = True
            self.writer_thread = threading.Thread(
                target=self._writer_thread,
                args=(self.video_filename, subject_id),
                daemon=True,
            )
            self.writer_thread.start()
            self.capture_thread = threading.Thread(
                target=self._capture_thread,
                args=(monitor,),
                daemon=True,
            )
            self.capture_thread.start()
            return True
        except Exception as exc:
            logging.error(f"Failed to start screen recording: {exc}")
            self.recording = False
            return False

    def _get_candidate_codecs(self) -> List[Dict[str, Any]]:
        """Return platform-specific encoders with a broadly supported fallback."""
        if sys.platform == "win32":
            return [
                {
                    "codec": "h264_nvenc",
                    "params": ["-preset", "p6", "-cq", "15", "-b:v", "0"],
                },
                {
                    "codec": "h264_qsv",
                    "params": ["-preset", "veryfast", "-global_quality", "15"],
                },
                {
                    "codec": "h264_amf",
                    "params": [
                        "-quality",
                        "quality",
                        "-rc",
                        "cqp",
                        "-qp_i",
                        "15",
                        "-qp_p",
                        "15",
                    ],
                },
                {
                    "codec": "libx264",
                    "params": ["-preset", "veryfast", "-crf", "15"],
                },
            ]
        if sys.platform == "darwin":
            return [
                {"codec": "h264_videotoolbox", "params": ["-b:v", "25M"]},
                {
                    "codec": "libx264",
                    "params": ["-preset", "veryfast", "-crf", "15"],
                },
            ]
        return [
            {"codec": "libx264", "params": ["-preset", "veryfast", "-crf", "15"]}
        ]

    def _writer_thread(self, filename: str, subject_id: str) -> None:
        writer = None
        for candidate in self._get_candidate_codecs():
            try:
                writer = imageio.get_writer(
                    filename,
                    fps=self.target_fps,
                    codec=candidate["codec"],
                    quality=None,
                    pixelformat="yuv420p",
                    macro_block_size=1,
                    output_params=candidate["params"],
                )
                logging.info(
                    f"Successfully initialized screen video writer with "
                    f"codec: {candidate['codec']}"
                )
                break
            except Exception as exc:
                logging.warning(
                    f"Screen codec '{candidate['codec']}' failed "
                    f"({exc}); trying fallback."
                )

        if writer is None:
            logging.error("All screen recording video codecs failed to initialize.")
            self.recording = False
            return

        first_written_frame = True
        last_frame_time: Optional[float] = None
        while self.recording or not self.frame_queue.empty():
            try:
                frame, captured_at = self.frame_queue.get(timeout=0.1)
                writer.append_data(frame)
                last_frame_time = captured_at
                if first_written_frame:
                    self.outlet.push_sample(
                        [f"SCREEN_RECORD_START:{subject_id}"], captured_at
                    )
                    first_written_frame = False
            except queue.Empty:
                continue
            except Exception as exc:
                logging.error(f"Error encoding screen frame: {exc}")

        writer.close()
        if last_frame_time is not None:
            self.outlet.push_sample(["SCREEN_RECORD_STOP"], last_frame_time)
        logging.info(f"Screen video saved to {filename}")

    def _capture_thread(self, monitor: Dict[str, Any]) -> None:
        frame_interval = 1.0 / self.target_fps
        while self.recording:
            start_time = time.perf_counter()
            try:
                raw_image = self.sct.grab(monitor)
                frame = np.array(raw_image)
                rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2RGB)
                self.frame_queue.put(
                    (rgb_frame, pylsl.local_clock()), block=False
                )
            except queue.Full:
                logging.warning("Screen encoding queue full; dropping frame.")
            except Exception as exc:
                logging.error(f"Screen capture failed: {exc}")
                self.recording = False
            elapsed = time.perf_counter() - start_time
            time.sleep(max(0.0, frame_interval - elapsed))

    def stop_recording(self) -> bool:
        """Stop capture and wait for queued frames to be written."""
        if not self.recording:
            logging.warning("No screen recording in progress.")
            return False

        self.recording = False
        logging.info("Stopping screen recording and flushing remaining frames.")
        if self.capture_thread:
            self.capture_thread.join()
        if self.writer_thread:
            self.writer_thread.join()
        return True

    def close(self) -> None:
        """Release the monitor capture handle."""
        if self.recording:
            self.stop_recording()
        self.sct.close()
