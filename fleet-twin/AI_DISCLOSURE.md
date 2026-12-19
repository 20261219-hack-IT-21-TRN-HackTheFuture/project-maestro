# AI disclosure

| Tool | Used for |
|---|---|
| **Claude Code** (Anthropic, model Claude Opus 5.5) | Writing the code of the fleet twin: the MuJoCo scene, simulation and controllers, server, browser console, night-shift simulation and tests. Also this documentation and the 30-second pitch video (motion graphics rendered with Pillow and ffmpeg). |
| **Microsoft Edge neural text-to-speech** (`edge-tts`, voice `en-US-AndrewNeural`) | The voice-over of the pitch video. |
| **ElevenLabs** (`eleven_flash_v2_5`) | Maestro's spoken replies in the twin console, when a key is set. |
| **Google MediaPipe** `HandLandmarker` | Hand detection in `cobot-vision-safety/`, on the laptop CPU. |
| **Gemini (Antigravity), Claude, Codex** | Architecture, regulatory research and code scaffolding of `cobot-vision-safety/`, as listed in its README. |

What the team did:
- Defined the concept, the Track 6 problem framing and the business case.
- Wrote the MuJoCo simulation guidelines that this implementation follows.
- Chose the scope.
- Ran and checked the demo.

The numbers in the README come from running this code. The event rates in `night.py` are our stated assumptions,
not field data.

No AI-generated image, video or 3D asset is used. The warehouse is built from MuJoCo primitives; the KUKA LBR iiwa 14 and Skydio X2 meshes come from MuJoCo Menagerie (BSD-3 / Apache-2.0); the browser view uses three.js (MIT).
