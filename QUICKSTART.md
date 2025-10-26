# LiveKit Vision Agent - Quick Start

Get your vision agent running in 5 minutes!

## What You'll Get

A multimodal AI agent that can:
- See through your camera 📹
- Listen to your voice 🎤
- Describe your environment 🗣️
- Answer questions about what it sees 💡

## Quick Setup

### 1. Run the Setup Script

```bash
./setup_vision_agent.sh
```

This will:
- Install all dependencies
- Create your `.env.local` file
- Download required model files
- Guide you through configuration

### 2. Get Your API Keys

You need credentials from:

#### LiveKit (Required)
1. Go to https://cloud.livekit.io/
2. Create an account (free tier available)
3. Create a new project
4. Go to Settings → Keys
5. Copy your:
   - URL: `wss://your-project.livekit.cloud`
   - API Key
   - API Secret

#### OpenAI (Option 1 - Recommended)
1. Go to https://platform.openai.com/
2. Create an API key
3. Copy the key (starts with `sk-`)

#### Anthropic Claude (Option 2)
1. Go to https://console.anthropic.com/
2. Create an API key
3. Copy the key (starts with `sk-ant-`)

#### Deepgram (Speech-to-Text)
1. Go to https://console.deepgram.com/
2. Create an API key
3. Free tier: 12,000 minutes/year

#### Cartesia (Text-to-Speech)
1. Go to https://cartesia.ai/
2. Create an API key
3. Free tier available

### 3. Add Your Keys to .env.local

Open `.env.local` and fill in your credentials:

```bash
nano .env.local
```

```env
LIVEKIT_URL=wss://your-project.livekit.cloud
LIVEKIT_API_KEY=your_api_key
LIVEKIT_API_SECRET=your_api_secret
OPENAI_API_KEY=sk-...
DEEPGRAM_API_KEY=...
CARTESIA_API_KEY=...
```

Save and exit (Ctrl+X, then Y, then Enter).

### 4. Run Your Agent

**Development Mode** (easiest):
```bash
python3 vision_agent.py dev
```

This will print a URL like:
```
Agent started. Visit: https://your-project.livekit.cloud/test?token=...
```

Open that URL in your browser, allow camera/microphone access, and start talking!

## Which Agent Should I Use?

You have **three options**:

### 1. `vision_agent.py` (Recommended for beginners)
- Uses OpenAI GPT-4o
- Best balance of speed and quality
- Excellent vision understanding
- Easy to set up

**Run it:**
```bash
python3 vision_agent.py dev
```

### 2. `vision_agent_claude.py` (For detailed analysis)
- Uses Anthropic Claude Sonnet
- More thoughtful, detailed descriptions
- Excellent for complex scenes
- Great privacy practices

**Run it:**
```bash
python3 vision_agent_claude.py dev
```

### 3. `vision_agent_enhanced.py` (For robotics integration)
- Combines GPT-4o + YOLO object detection
- Fastest object recognition
- Perfect for robotic applications
- Uses your existing `detector.py`

**Run it:**
```bash
python3 vision_agent_enhanced.py dev
```

## Testing

### Console Mode (No browser needed)

Test the agent using just your terminal:

```bash
python3 vision_agent.py console
```

Speak into your microphone and get responses!

### Development Mode (Best for debugging)

Creates a test room you can join from your browser:

```bash
python3 vision_agent.py dev
```

## Example Conversation

**You:** "What do you see in front of me?"

**Agent:** "I can see you're sitting at a desk in what appears to be a home office. There's a laptop in front of you, a coffee mug to your left, and I notice a bookshelf behind you with various books and a small plant."

**You:** "What color is the mug?"

**Agent:** "The mug appears to be white with some blue text or design on it."

**You:** "Describe the lighting."

**Agent:** "The room has natural daylight coming from your left side, likely from a window, creating soft, even illumination. There's also some warm artificial light from above."

## Troubleshooting

### "No video tracks found"
- Make sure you allowed camera access in your browser
- Try refreshing the page
- Check if another app is using your camera

### "API key not found"
- Verify your `.env.local` file has the correct keys
- Make sure there are no extra spaces or quotes
- Check the key names match exactly

### "Import error" or "Module not found"
- Run the setup script again: `./setup_vision_agent.sh`
- Or manually install: `pip3 install -r requirements.txt`

### Agent is slow
- Vision analysis takes 2-5 seconds per response
- Check your internet connection
- Consider using a faster LLM model

## Next Steps

Once it's working, you can:

1. **Customize the behavior**: Edit `AGENT_INSTRUCTIONS` in `.env.local`
2. **Change the voice**: Modify the `tts` parameter in the agent file
3. **Integrate with your robot**: Use `vision_agent_enhanced.py` with your servo control
4. **Deploy to production**: Run `python3 vision_agent.py start` on a server

## Need Help?

- Read the full docs: `VISION_AGENT_README.md`
- Check LiveKit docs: https://docs.livekit.io/agents/
- Your existing code: `detector.py`, `video_streamer.py` can be integrated!

## Files Created

- `vision_agent.py` - Main agent (OpenAI)
- `vision_agent_claude.py` - Claude variant
- `vision_agent_enhanced.py` - With YOLO integration
- `requirements.txt` - Python dependencies
- `.env.local` - Your API keys (keep this private!)
- `VISION_AGENT_README.md` - Full documentation
- `setup_vision_agent.sh` - Setup script

**Important:** Never commit `.env.local` to git! It contains your secrets.

---

Happy building! 🚀
