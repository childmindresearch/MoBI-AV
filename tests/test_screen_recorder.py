"""Tests for monitor selection and independent screen recorder startup."""

from contextlib import ExitStack
from pathlib import Path
from unittest.mock import Mock, patch

from screen_recorder import ScreenRecorder


def test_screens_are_listed_and_selected_monitor_is_started(
    tmp_path: Path,
) -> None:
    monitors = [
        {"width": 3840, "height": 1080},
        {"width": 1920, "height": 1080},
        {"width": 1920, "height": 1080},
    ]
    capture = Mock(monitors=monitors)
    thread = Mock()
    with ExitStack() as stack:
        stack.enter_context(patch("screen_recorder.mss.mss", return_value=capture))
        stack.enter_context(patch("screen_recorder.pylsl.StreamOutlet"))
        thread_cls = stack.enter_context(
            patch("screen_recorder.threading.Thread", return_value=thread)
        )
        recorder = ScreenRecorder()

        assert recorder.get_available_screens() == [
            {
                "index": 0,
                "name": "All Screens Combined",
                "width": 3840,
                "height": 1080,
            },
            {"index": 1, "name": "Monitor 1", "width": 1920, "height": 1080},
            {"index": 2, "name": "Monitor 2", "width": 1920, "height": 1080},
        ]
        assert recorder.start_recording("subject001", str(tmp_path), 2)

        assert recorder.recording
        assert thread_cls.call_count == 2
        capture_thread = thread_cls.call_args_list[1]
        assert capture_thread.kwargs["args"] == (monitors[2],)
        assert recorder.stop_recording()
        assert thread.join.call_count == 2


def test_invalid_monitor_index_does_not_start_recording(tmp_path: Path) -> None:
    capture = Mock(monitors=[{"width": 1920, "height": 1080}])
    with ExitStack() as stack:
        stack.enter_context(patch("screen_recorder.mss.mss", return_value=capture))
        stack.enter_context(patch("screen_recorder.pylsl.StreamOutlet"))
        thread_cls = stack.enter_context(patch("screen_recorder.threading.Thread"))
        recorder = ScreenRecorder()

        assert not recorder.start_recording("subject001", str(tmp_path), -1)

        thread_cls.assert_not_called()
        assert not recorder.recording
