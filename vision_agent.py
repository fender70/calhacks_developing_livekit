"""
LiveKit Vision Agent

A multimodal AI agent that:
- Accepts video input from user's camera
- Listens to voice queries via microphone
- Captures snapshots of the video stream
- Analyzes images using GPT-4V
- Returns descriptions via text-to-speech

Usage:
    # Development mode (creates test room)
    python vision_agent.py dev

    # Console mode (CLI testing)
    python vision_agent.py console

    # Download required model files
    python vision_agent.py download-files
"""

import asyncio
import logging
import os
from typing import Optional

from dotenv import load_dotenv
from livekit import agents, rtc
from livekit.agents import (
    Agent,
    AgentSession,
    JobContext,
    RoomInputOptions,
    get_job_context,
)
from livekit.agents.llm import ChatContext, ChatMessage, ImageContent
from livekit.plugins import noise_cancellation, openai, silero
from livekit.plugins.turn_detector.multilingual import MultilingualModel

# Load environment variables
load_dotenv(".env.local")

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class VisionAssistant(Agent):
    """
    Vision-enabled AI assistant that can see the user's environment
    and respond to queries about what it sees.
    """

    def __init__(self):
        """Initialize the vision assistant with instructions and state."""
        instructions = os.getenv(
            "AGENT_INSTRUCTIONS",
            "You are a helpful AI assistant with vision capabilities. "
            "You can see the user's environment through their camera. "
            "When asked about what you see, provide detailed, accurate "
            "descriptions of the environment, objects, people, and activities.",
        )

        super().__init__(instructions=instructions)

        # Video state
        self._latest_frame: Optional[rtc.VideoFrame] = None
        self._video_stream: Optional[rtc.VideoStream] = None
        self._tasks: list[asyncio.Task] = []

        logger.info("VisionAssistant initialized")

    async def on_enter(self):
        """
        Called when the agent enters the room.
        Sets up video stream capture from remote participant.
        """
        logger.info("Agent entered room")

        room = get_job_context().room

        # Wait for remote participant to join
        if not room.remote_participants:
            logger.info("Waiting for participant to join...")
            # Wait for first participant
            await asyncio.sleep(2)

        # Get the first remote participant
        if room.remote_participants:
            participant = list(room.remote_participants.values())[0]
            logger.info(f"Found participant: {participant.identity}")

            # Find video tracks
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

                # Listen for new tracks
                @room.on("track_subscribed")
                def on_track_subscribed(
                    track: rtc.Track,
                    publication: rtc.TrackPublication,
                    participant: rtc.RemoteParticipant,
                ):
                    if track.kind == rtc.TrackKind.KIND_VIDEO:
                        logger.info(f"New video track subscribed: {track.sid}")
                        self._create_video_stream(track)
        else:
            logger.warning("No remote participants found")

    def _create_video_stream(self, track: rtc.Track):
        """
        Create a video stream from a track and start capturing frames.

        Args:
            track: The video track to stream from
        """
        # Close existing stream if any
        if self._video_stream:
            logger.info("Closing existing video stream")
            # Note: VideoStream doesn't have an explicit close method
            # The old stream will be garbage collected

        logger.info(f"Creating video stream for track: {track.sid}")
        self._video_stream = rtc.VideoStream(track)

        async def read_stream():
            """Read frames from the video stream continuously."""
            frame_count = 0
            try:
                async for event in self._video_stream:
                    self._latest_frame = event.frame
                    frame_count += 1
                    if frame_count % 30 == 0:  # Log every 30 frames (~1 sec at 30fps)
                        logger.debug(f"Captured {frame_count} frames")
            except Exception as e:
                logger.error(f"Error reading video stream: {e}")

        # Start the stream reading task
        task = asyncio.create_task(read_stream())
        self._tasks.append(task)
        logger.info("Video stream task started")

    async def on_user_turn_completed(self, turn_ctx, new_message: ChatMessage):
        """
        Called when the user completes their turn (finishes speaking).
        This is where we add the latest video frame to provide visual context.

        Args:
            turn_ctx: The turn context
            new_message: The message from the user
        """
        logger.info("User turn completed, checking for video frame")

        # Add the latest video frame to the message for visual context
        if self._latest_frame:
            logger.info(
                f"Adding video frame to context "
                f"(size: {self._latest_frame.width}x{self._latest_frame.height})"
            )

            # Add the frame as image content
            new_message.content.append(ImageContent(image=self._latest_frame))

            # Clear the frame so we don't reuse it
            # (agent will capture a new one on next turn)
            self._latest_frame = None
        else:
            logger.warning("No video frame available to add to context")

    async def on_exit(self):
        """Clean up tasks when agent exits."""
        logger.info("Agent exiting, cleaning up tasks")

        for task in self._tasks:
            if not task.done():
                task.cancel()

        await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks.clear()


async def entrypoint(ctx: JobContext):
    """
    Main entry point for the LiveKit agent.

    This function is called when the agent worker receives a job to join a room.

    Args:
        ctx: The job context containing room information and lifecycle hooks
    """
    logger.info(f"Starting agent for room: {ctx.room.name}")

    # Create an agent session with STT, LLM, and TTS
    session = AgentSession(
        # Speech-to-Text: Deepgram for transcription
        stt="deepgram/nova-2-general",
        # Large Language Model: GPT-4o for vision + conversation
        llm=openai.LLM(model="gpt-4o"),
        # Text-to-Speech: Cartesia for natural voice
        tts="cartesia/sonic-2:9626c31c-bec5-4cca-baa8-f8ba9e84c8bc",
        # Voice Activity Detection: Silero for detecting when user speaks
        vad=silero.VAD.load(),
        # Turn detection: Multilingual model for conversation flow
        turn_detection=MultilingualModel(),
    )

    # Start the session with video enabled
    await session.start(
        room=ctx.room,
        agent=VisionAssistant(),
        room_input_options=RoomInputOptions(
            # Enable video input from user
            video_enabled=True,
            # Enable noise cancellation for better audio
            noise_cancellation=noise_cancellation.BVC(),
        ),
    )

    # Generate initial greeting
    await session.generate_reply(
        instructions=(
            "Greet the user warmly and let them know you can see them through "
            "their camera. Offer to describe what you see in their environment "
            "or answer any questions they have about their surroundings."
        )
    )

    logger.info("Agent session started successfully")


if __name__ == "__main__":
    # Run the agent using the CLI
    # This enables commands like: dev, console, download-files
    agents.cli.run_app(
        agents.WorkerOptions(
            entrypoint_fnc=entrypoint,
        )
    )
