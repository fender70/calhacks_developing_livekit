# LiveKit Vision Agent

A multimodal AI agent that can see your environment through video and respond to voice queries with intelligent descriptions.

## Features

- **Video Input**: Captures real-time video from your camera
- **Voice Interaction**: Listens to your questions via microphone
- **Vision Analysis**: Sends video snapshots to multimodal LLMs for analysis
- **Voice Output**: Responds with natural speech describing what it sees
- **Two LLM Options**:
  - `vision_agent.py` - Uses OpenAI GPT-4o
  - `vision_agent_claude.py` - Uses Anthropic Claude Sonnet

## Prerequisites

1. **Python 3.9+** installed on your system
2. **LiveKit Account** - Sign up at [https://cloud.livekit.io/](https://cloud.livekit.io/)
3. **API Keys** for your chosen providers:
   - LiveKit (required)
   - OpenAI or Anthropic (for LLM)
   - Deepgram (for speech-to-text)
   - Cartesia (for text-to-speech)

## Installation

### 1. Install Dependencies

Using `pip`:
```bash
pip install -r requirements.txt
```

Using `uv` (recommended for faster installation):
```bash
uv pip install -r requirements.txt
```

### 2. Download Model Files

Some models need to be downloaded before first use:

```bash
# For OpenAI version
python vision_agent.py download-files

# For Claude version
python vision_agent_claude.py download-files
```

### 3. Configure Environment Variables

Copy the example environment file and fill in your API keys:

```bash
cp .env.example .env.local
```

Then edit `.env.local` with your credentials:

```bash
# LiveKit Configuration (from https://cloud.livekit.io/)
LIVEKIT_URL=wss://your-project.livekit.cloud
LIVEKIT_API_KEY=your_api_key
LIVEKIT_API_SECRET=your_api_secret

# OpenAI (for vision_agent.py)
OPENAI_API_KEY=sk-...

# Anthropic (for vision_agent_claude.py)
ANTHROPIC_API_KEY=sk-ant-...

# Deepgram (for speech-to-text)
DEEPGRAM_API_KEY=your_deepgram_key

# Cartesia (for text-to-speech)
CARTESIA_API_KEY=your_cartesia_key
```

### 4. Get Your LiveKit Credentials

1. Go to [https://cloud.livekit.io/](https://cloud.livekit.io/)
2. Create a new project or select an existing one
3. Navigate to **Settings** → **Keys**
4. Copy your:
   - WebSocket URL (e.g., `wss://your-project.livekit.cloud`)
   - API Key
   - API Secret

Alternatively, use the LiveKit CLI to save credentials:

```bash
lk app env -w
```

This will create a `.env.local` file with your LiveKit credentials.

## Usage

### Development Mode (Recommended for Testing)

Development mode creates a test room and provides a URL you can open in your browser:

```bash
# Using OpenAI GPT-4o
python vision_agent.py dev

# Using Claude Sonnet
python vision_agent_claude.py dev
```

You'll see output like:
```
Agent started. Join the test room: https://your-project.livekit.cloud/test-room?token=...
```

Open this URL in your browser, allow camera and microphone access, and start talking to the agent!

### Console Mode (Voice Testing in Terminal)

Test the agent directly from your terminal:

```bash
# Using OpenAI
python vision_agent.py console

# Using Claude
python vision_agent_claude.py console
```

This mode allows you to interact with the agent using your microphone without needing a browser.

### Production Mode

To run the agent as a worker that connects to LiveKit Cloud:

```bash
# Using OpenAI
python vision_agent.py start

# Using Claude
python vision_agent_claude.py start
```

The agent will register as a worker and wait for dispatch requests.

## How It Works

1. **User joins room** with camera and microphone enabled
2. **Agent subscribes** to the user's video track
3. **Continuous frame capture**: Agent captures video frames in real-time
4. **Voice activation**: When you speak, the agent:
   - Transcribes your speech using Deepgram STT
   - Captures the latest video frame
   - Sends both the transcript and image to the LLM
   - Gets a response describing what it sees
   - Converts the response to speech using Cartesia TTS
   - Plays the audio response back to you

## Architecture

```
User (Browser/Client)
    ├── Video Track → LiveKit Cloud → Agent
    ├── Audio Track → LiveKit Cloud → Agent
    └── Receives  ← LiveKit Cloud ← Agent

Agent Pipeline:
    1. Video Stream → Frame Capture → Latest Frame Buffer
    2. Audio Input → STT (Deepgram) → Text Transcript
    3. [Text + Image] → LLM (GPT-4o/Claude) → Response
    4. Response → TTS (Cartesia) → Audio Output
```

## Example Interactions

**User:** "What do you see in front of me?"
**Agent:** "I can see you're sitting at a desk in what appears to be a home office. There's a laptop in front of you, and I notice a coffee mug on the left side of your desk. Behind you, there's a bookshelf with various books and a small plant."

**User:** "Describe the lighting in the room."
**Agent:** "The room has natural lighting coming from what appears to be a window on your left side, creating soft, diffused illumination. There's also some warm artificial lighting from above, likely from ceiling fixtures."

## Customization

### Changing the Agent's Behavior

Edit the `AGENT_INSTRUCTIONS` in `.env.local`:

```bash
AGENT_INSTRUCTIONS=You are a helpful AI assistant specialized in interior design. When describing environments, focus on furniture, colors, and spatial arrangement.
```

Or modify the instructions directly in the code:

```python
# vision_agent.py or vision_agent_claude.py
instructions = "Your custom instructions here..."
```

### Using Different LLMs

The agent supports multiple LLM providers. Edit the `session` configuration:

```python
# For OpenAI GPT-4o (vision_agent.py)
llm=openai.LLM(model="gpt-4o")

# For Claude Sonnet (vision_agent_claude.py)
llm=anthropic.LLM(model="claude-sonnet-4-20250514")

# For Google Gemini with realtime video
from livekit.plugins import google
llm=google.realtime.RealtimeModel(voice="Puck")
```

### Changing Voice Settings

To use a different voice, modify the TTS configuration:

```python
# Cartesia voices
tts="cartesia/sonic-2:9626c31c-bec5-4cca-baa8-f8ba9e84c8bc"  # Default
tts="cartesia/sonic-2:248be419-c632-4f23-adf1-5324ed7dbf1d"  # Alternative

# Or use ElevenLabs
from livekit.plugins import elevenlabs
tts=elevenlabs.TTS(voice="Rachel")
```

## Troubleshooting

### "No video tracks found"

- Make sure you've allowed camera access in your browser
- Check that your camera is not being used by another application
- Try refreshing the browser page

### "API key not found"

- Verify your `.env.local` file exists and has the correct keys
- Make sure you've copied the file from `.env.example`
- Check for typos in environment variable names

### Audio quality issues

- The agent uses noise cancellation by default (BVC)
- For better audio, use a headset or good quality microphone
- Check your microphone permissions in browser settings

### Slow responses

- Vision analysis takes time (typically 2-5 seconds)
- Check your internet connection
- Consider using a faster LLM model or reducing image resolution

## Integration with Existing Project

This vision agent can complement your existing robotics project:

1. **Object Detection Enhancement**: Use the agent's descriptions alongside your YOLO detections for richer context
2. **Remote Monitoring**: Have the agent describe what your robot's camera sees
3. **Voice Control**: Extend the agent to control your servo motors based on voice commands

Example integration:
```python
# In vision_agent.py, add to VisionAssistant class
from detector import detect_objects  # Your existing code

async def on_user_turn_completed(self, turn_ctx, new_message):
    if self._latest_frame:
        # Run YOLO detection
        detections = detect_objects(self._latest_frame)

        # Add detection results to context
        detection_summary = f"YOLO detected: {', '.join(detections)}"
        new_message.content.append(detection_summary)

        # Add frame for LLM analysis
        new_message.content.append(ImageContent(image=self._latest_frame))
```

## Resources

- [LiveKit Agents Documentation](https://docs.livekit.io/agents/)
- [LiveKit Cloud Dashboard](https://cloud.livekit.io/)
- [OpenAI Vision API](https://platform.openai.com/docs/guides/vision)
- [Anthropic Claude Vision](https://docs.anthropic.com/en/docs/vision)
- [Example Applications](https://github.com/livekit/agents)

## License

This implementation uses the LiveKit Agents SDK and follows your project's licensing terms.
