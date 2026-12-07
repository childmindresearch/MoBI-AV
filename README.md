# MoBI Lab Audio & Video Recorder

A simple application for recording audio and video simultaneously with device selection and synchronization capabilities.

## Installation

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then clone
the repository and install the dependencies:

```bash
git clone https://github.com/childmindresearch/MoBI-AV.git
cd MoBI-AV
uv sync
```

## Usage

Launch the GUI from the repository directory:

```bash
uv run mobi-av
```

uv automatically creates a virtual environment, installs the dependencies, and
launches the GUI.

Then:

1. Select your audio and video devices, and choose a screen if you plan to record
   one.
2. Enter or confirm the subject ID and destination folder.
3. Use the Audio, Video, or Both controls to start those recordings.
4. Use the separate Screen controls to start and stop screen capture independently
   of audio, video, or synchronized Audio+Video recording.

### Optional launch arguments

An external launcher, such as the MSM protocol GUI, can prefill the subject ID
and destination folder:

```bash
uv run mobi-av --subject-id "ID001" --output-path "recordings/ID001"
```

Both arguments are optional and independent. An omitted argument uses the
existing configuration default: `default_subject_id` for the ID and
`default_destination` for the folder. With the shipped configuration, the ID is
`subject001` and the empty destination setting resolves to the user's Documents
folder. Launching without arguments continues to use these defaults.

These arguments only prefill the editable GUI fields for the current session.
They do not modify `config.json` or start recording automatically. Quote paths
containing spaces; relative paths are relative to the launcher's working
directory. Blank argument values are rejected with a command-line error.

Use `uv run mobi-av --help` to see the available arguments.

## Features

- Record audio and video separately or together
- Select from available audio and video input devices
- Record a selected screen independently, using the shared subject and destination
- Configurable recording parameters
- Visual status indicators

## LSL Integration

This application features Lab Streaming Layer (LSL) integration for synchronizing recordings with other data streams:

- Automatically creates audio and video marker streams plus a separate `ScreenRecordMarker` stream when the application launches
- Streams event markers for recording start/stop events with detailed metadata
- Audio markers include: subject ID, filename, timestamp, channels, and sample rate
- Video markers include: subject ID, filename, timestamp, precise ISO timestamp, and camera-adjusted writer FPS
- Screen markers include `SCREEN_RECORD_START:<subject_id>` and `SCREEN_RECORD_STOP`, timestamped to the first and final captured frames
- Audio/video marker stream names and marker sampling rates are configurable in [config.json](config.json)
- Video stream metadata includes the intended recording FPS from `video_settings.fps`
- Useful for time-synchronizing recordings with other experimental data sources

### LSL Configuration

In the `config.json` file, you can adjust the LSL settings:

```json
"lsl_settings": {
  "audio_stream_name": "AudioMarkers",  
  "video_stream_name": "VideoMarkers",
  "marker_sampling_rate": 0
}
```

`marker_sampling_rate: 0` indicates irregular sampling for pylsl. These streams
carry start/stop events, not audio samples or video frames, so this rate should
remain `0` rather than match the recording rate.

### Video frame rate metadata

The video marker stream stores the configured `video_settings.fps` in its
extended metadata at `desc/nominal_fps`. With the shipped configuration, this is:

```xml
<desc>
  <nominal_fps>24</nominal_fps>
</desc>
```

This metadata is included in the LSL stream header when the stream is recorded,
so the intended video rate can be read without estimating it from timestamps.
For a video marker stream loaded with pyxdf, it is available as
`video_stream["info"]["desc"][0]["nominal_fps"][0]`.

The existing FPS field in `VIDEO_START` remains the camera-adjusted frame rate
used by the MP4 writer. It may differ from the configured nominal FPS and is not
a measurement of achieved capture throughput; measured recording FPS continues
to be reported in the application logs.

## Configuration

Edit [config.json](config.json) in the repository directory to customize:

- Default subject ID
- Recording destination
- Preferred default Audio device
- Video resolution and frame rate

Note: The `device_name` and `preferred_sample_rate` in the config will be used to pre-select the matching audio device in the dropdown menu.

## Troubleshooting

If your configured audio device isn't selected automatically, check that:

1. The device name in config.json matches part of the actual device name
2. The device is properly connected to your computer
3. Click "Refresh Devices" to update available devices
