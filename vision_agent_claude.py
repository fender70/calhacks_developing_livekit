"""
LiveKit Vision Agent (Claude/Anthropic Version)

A multimodal AI agent using Anthropic's Claude for vision analysis.
Claude Sonnet has excellent vision capabilities and provides detailed,
accurate descriptions of images.

Usage:
    # Development mode (creates test room)
    python vision_agent_claude.py dev

    # Console mode (CLI testing)
    python vision_agent_claude.py console

    # Download required model files
    python vision_agent_claude.py download-files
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
from livekit.agents.llm import ChatMessage, ImageContent
from livekit.plugins import anthropic, noise_cancellation, silero
from livekit.plugins.turn_detector.multilingual import MultilingualModel

# Load environment variables
load_dotenv(".env.local")

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ClaudeVisionAssistant(Agent):
    """
    Vision-enabled AI assistant powered by Claude Sonnet.
    Provides detailed, accurate descriptions of the user's environment.
    """

    def __init__(self):
        """Initialize the Claude vision assistant."""
        instructions = os.getenv(
            "AGENT_INSTRUCTIONS",
            "You are Claude, an AI assistant with vision capabilities. "
            "You can see the user's environment through their camera. "
            "When asked about what you see, provide detailed, thoughtful "
            "descriptions of the environment, objects, people, and activities. "
            "Be specific and helpful in your observations.",
        )

        super().__init__(instructions=instructions)

        # Video state
        self._latest_frame: Optional[rtc.VideoFrame] = None
        self._video_stream: Optional[rtc.VideoStream] = None
        self._tasks: list[asyncio.Task] = []

        logger.info("ClaudeVisionAssistant initialized")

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
                logger.warning("No video tracks found, listening for new tracks")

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
        if self._video_stream:
            logger.info("Closing existing video stream")

        logger.info(f"Creating video stream for track: {track.sid}")
        self._video_stream = rtc.VideoStream(track)

        async def read_stream():
            """Read frames from the video stream continuously."""
            frame_count = 0
            try:
                async for event in self._video_stream:
                    self._latest_frame = event.frame
                    frame_count += 1
                    if frame_count % 30 == 0:
                        logger.debug(f"Captured {frame_count} frames")
            except Exception as e:
                logger.error(f"Error reading video stream: {e}")

        task = asyncio.create_task(read_stream())
        self._tasks.append(task)
        logger.info("Video stream task started")

    async def on_user_turn_completed(self, turn_ctx, new_message: ChatMessage):
        """
        Called when the user completes their turn.
        Adds the latest video frame to provide visual context to Claude.

        Args:
            turn_ctx: The turn context
            new_message: The message from the user
        """
        logger.info("User turn completed, checking for video frame")

        if self._latest_frame:
            logger.info(
                f"Adding video frame to Claude's context "
                f"(size: {self._latest_frame.width}x{self._latest_frame.height})"
            )

            # Add the frame as image content for Claude to analyze
            new_message.content.append(ImageContent(image=self._latest_frame))

            # Clear the frame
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
    Main entry point for the LiveKit agent with Claude.

    Args:
        ctx: The job context containing room information
    """
    logger.info(f"Starting Claude agent for room: {ctx.room.name}")

    # Create an agent session with Claude Sonnet
    session = AgentSession(
        # Speech-to-Text: Deepgram for transcription
        stt="deepgram/nova-2-general",
        # Large Language Model: Claude Sonnet for vision + conversation
        llm=anthropic.LLM(
            model="claude-sonnet-4-20250514",
            # Claude-specific settings
            temperature=0.7,
            max_tokens=1024,
        ),
        # Text-to-Speech: Cartesia for natural voice
        tts="cartesia/sonic-2:9626c31c-bec5-4cca-baa8-f8ba9e84c8bc",
        # Voice Activity Detection
        vad=silero.VAD.load(),
        # Turn detection for conversation flow
        turn_detection=MultilingualModel(),
    )

    # Start the session with video enabled
    await session.start(
        room=ctx.room,
        agent=ClaudeVisionAssistant(),
        room_input_options=RoomInputOptions(
            # Enable video input from user
            video_enabled=True,
            # Enable noise cancellation
            noise_cancellation=noise_cancellation.BVC(),
        ),
    )

    # Generate initial greeting
    await session.generate_reply(
        instructions=(
            "Greet the user warmly and introduce yourself as Claude. "
            "Let them know you can see them through their camera and offer to "
            "describe what you see in their environment or answer questions "
            "about their surroundings."
        )
    )

    logger.info("Claude agent session started successfully")


if __name__ == "__main__":
    agents.cli.run_app(
        agents.WorkerOptions(
            entrypoint_fnc=entrypoint,
        )
    )
