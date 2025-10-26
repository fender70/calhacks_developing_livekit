"""
Enhanced LiveKit Vision Agent with YOLO Integration

Combines:
1. LiveKit multimodal agent (vision + voice)
2. YOLO object detection from your existing detector.py
3. Provides both structured detection data AND natural language descriptions

This gives the best of both worlds:
- Fast, accurate object detection from YOLO
- Rich, contextual descriptions from the LLM
- Voice interaction for queries

Usage:
    python vision_agent_enhanced.py dev
"""

import asyncio
import logging
import os
from typing import Optional, List, Tuple

import cv2
import numpy as np
from dotenv import load_dotenv
from livekit import agents, rtc
from livekit.agents import (
    Agent,
    AgentSession,
    JobContext,
    RoomInputOptions,
    get_job_context,
)
from livekit.agents.llm import ChatMessage, ImageContent
from livekit.plugins import noise_cancellation, openai, silero
from livekit.plugins.turn_detector.multilingual import MultilingualModel

# Import your existing YOLO detector
from detector import Detector

# Load environment variables
load_dotenv(".env.local")

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class EnhancedVisionAssistant(Agent):
    """
    Enhanced vision assistant that combines YOLO detection with LLM analysis.

    Features:
    - Real-time YOLO object detection
    - Frame-by-frame tracking
    - LLM-powered natural language descriptions
    - Voice interaction
    """

    # YOLO class names (COCO dataset)
    CLASS_NAMES = {
        0: "person",
        1: "bicycle",
        2: "car",
        3: "motorcycle",
        5: "bus",
        7: "truck",
        48: "apple",
        56: "chair",
        60: "table",
        63: "laptop",
        67: "cell phone",
    }

    def __init__(self):
        """Initialize the enhanced vision assistant."""
        instructions = os.getenv(
            "AGENT_INSTRUCTIONS",
            "You are an AI assistant with advanced vision capabilities. "
            "You have access to both object detection data (from YOLO) and can see "
            "the full image context. When describing scenes, incorporate the detected "
            "objects naturally while also noting other important details like lighting, "
            "spatial arrangement, colors, and activities.",
        )

        super().__init__(instructions=instructions)

        # Video state
        self._latest_frame: Optional[rtc.VideoFrame] = None
        self._video_stream: Optional[rtc.VideoStream] = None
        self._tasks: list[asyncio.Task] = []

        # Initialize YOLO detector
        try:
            self._detector = Detector(
                model_path="yolo11x-seg.pt",
                isTracked=True,
                isAnnotate=False,  # We'll handle annotation separately
            )
            logger.info("YOLO detector initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize YOLO detector: {e}")
            self._detector = None

        # Detection results cache
        self._latest_detections: List[Tuple[int, str, Tuple[int, int]]] = []

        logger.info("EnhancedVisionAssistant initialized")

    async def on_enter(self):
        """Called when the agent enters the room."""
        logger.info("Agent entered room")

        room = get_job_context().room

        if not room.remote_participants:
            logger.info("Waiting for participant to join...")
            await asyncio.sleep(2)

        if room.remote_participants:
            participant = list(room.remote_participants.values())[0]
            logger.info(f"Found participant: {participant.identity}")

            video_tracks = [
                publication.track
                for publication in participant.track_publications.values()
                if publication.track
                and publication.track.kind == rtc.TrackKind.KIND_VIDEO
            ]

            if video_tracks:
                logger.info(f"Found {len(video_tracks)} video track(s)")
                self._create_video_stream(video_tracks[0])
            else:
                logger.warning("No video tracks found")

                @room.on("track_subscribed")
                def on_track_subscribed(
                    track: rtc.Track,
                    publication: rtc.TrackPublication,
                    participant: rtc.RemoteParticipant,
                ):
                    if track.kind == rtc.TrackKind.KIND_VIDEO:
                        logger.info(f"New video track subscribed: {track.sid}")
                        self._create_video_stream(track)

    def _create_video_stream(self, track: rtc.Track):
        """Create a video stream and start frame processing."""
        if self._video_stream:
            logger.info("Closing existing video stream")

        logger.info(f"Creating video stream for track: {track.sid}")
        self._video_stream = rtc.VideoStream(track)

        async def read_and_process_stream():
            """Read frames and run YOLO detection."""
            frame_count = 0
            try:
                async for event in self._video_stream:
                    self._latest_frame = event.frame
                    frame_count += 1

                    # Run YOLO detection every 10 frames (reduce CPU load)
                    if frame_count % 10 == 0 and self._detector:
                        await self._run_detection(event.frame)

                    if frame_count % 30 == 0:
                        logger.debug(f"Processed {frame_count} frames")
            except Exception as e:
                logger.error(f"Error reading video stream: {e}")

        task = asyncio.create_task(read_and_process_stream())
        self._tasks.append(task)
        logger.info("Video stream processing task started")

    async def _run_detection(self, frame: rtc.VideoFrame):
        """
        Run YOLO detection on a video frame.

        Args:
            frame: The video frame to analyze
        """
        try:
            # Convert LiveKit VideoFrame to OpenCV format
            # VideoFrame provides frame data in different formats
            buffer = frame.data

            # Convert to numpy array (assuming RGBA format)
            img_array = np.frombuffer(buffer, dtype=np.uint8)
            img_array = img_array.reshape((frame.height, frame.width, 4))

            # Convert RGBA to BGR for OpenCV
            img_bgr = cv2.cvtColor(img_array, cv2.COLOR_RGBA2BGR)

            # Run YOLO detection (in thread pool to avoid blocking)
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, self._detector.detect, img_bgr)

            # Extract detection results
            detections = []
            if self._detector.result and self._detector.result.boxes:
                class_ids = self._detector.get_class_id()
                centroids = self._detector.calculate_centroid()

                for class_id, centroid in zip(class_ids, centroids):
                    if centroid[0] is not None:
                        class_name = self.CLASS_NAMES.get(class_id, f"object_{class_id}")
                        detections.append((class_id, class_name, centroid))

            self._latest_detections = detections

            if detections:
                logger.debug(
                    f"Detected {len(detections)} objects: "
                    f"{', '.join([d[1] for d in detections])}"
                )

        except Exception as e:
            logger.error(f"Error in YOLO detection: {e}")

    def _format_detections(self) -> str:
        """
        Format detection results into a natural language summary.

        Returns:
            A formatted string describing detected objects
        """
        if not self._latest_detections:
            return "No objects detected in the current frame."

        # Count objects by type
        from collections import Counter

        object_counts = Counter([d[1] for d in self._latest_detections])

        # Format as natural language
        parts = []
        for obj_name, count in object_counts.items():
            if count == 1:
                parts.append(f"1 {obj_name}")
            else:
                parts.append(f"{count} {obj_name}s")

        if len(parts) == 1:
            return f"Object detection found: {parts[0]}"
        elif len(parts) == 2:
            return f"Object detection found: {parts[0]} and {parts[1]}"
        else:
            return f"Object detection found: {', '.join(parts[:-1])}, and {parts[-1]}"

    async def on_user_turn_completed(self, turn_ctx, new_message: ChatMessage):
        """
        Called when user completes their turn.
        Adds both the video frame AND detection results to the context.
        """
        logger.info("User turn completed, preparing context")

        if self._latest_frame:
            logger.info(
                f"Adding frame ({self._latest_frame.width}x{self._latest_frame.height}) "
                f"and detection results to context"
            )

            # Add detection summary first (structured data)
            detection_summary = self._format_detections()
            new_message.content.append(
                f"\n[Detection System]: {detection_summary}\n"
                "Use this detection data to inform your visual analysis, "
                "but also describe other aspects the detector might miss."
            )

            # Then add the full image for LLM analysis
            new_message.content.append(ImageContent(image=self._latest_frame))

            # Clear frame
            self._latest_frame = None
        else:
            logger.warning("No video frame available")

    async def on_exit(self):
        """Clean up tasks when agent exits."""
        logger.info("Agent exiting, cleaning up")

        for task in self._tasks:
            if not task.done():
                task.cancel()

        await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks.clear()


async def entrypoint(ctx: JobContext):
    """
    Main entry point for the enhanced LiveKit agent.

    Args:
        ctx: The job context containing room information
    """
    logger.info(f"Starting enhanced agent for room: {ctx.room.name}")

    # Create agent session
    session = AgentSession(
        stt="deepgram/nova-2-general",
        llm=openai.LLM(model="gpt-4o"),
        tts="cartesia/sonic-2:9626c31c-bec5-4cca-baa8-f8ba9e84c8bc",
        vad=silero.VAD.load(),
        turn_detection=MultilingualModel(),
    )

    await session.start(
        room=ctx.room,
        agent=EnhancedVisionAssistant(),
        room_input_options=RoomInputOptions(
            video_enabled=True,
            noise_cancellation=noise_cancellation.BVC(),
        ),
    )

    # Initial greeting
    await session.generate_reply(
        instructions=(
            "Greet the user and explain that you have both computer vision detection "
            "capabilities (YOLO) AND natural language understanding. Let them know "
            "you can describe their environment in detail."
        )
    )

    logger.info("Enhanced agent session started successfully")


if __name__ == "__main__":
    agents.cli.run_app(
        agents.WorkerOptions(
            entrypoint_fnc=entrypoint,
        )
    )
