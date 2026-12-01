# StoryVault Alexa skill (Phase 2)

Flask + ASK SDK in Docker. Streams MP3s from `output/` (made by `build.py`) via AudioPlayer.

## Deploy on Synology
1. Copy repo + `output/` to the NAS. `cp .env.example .env`, set `BASE_URL` and `ALEXA_SKILL_ID`.
2. `docker compose up -d --build` (listens on 127.0.0.1:5000 only, not on the LAN).
3. Funnel (needs HTTPS + `funnel` nodeAttr enabled in the tailnet ACL):
   `tailscale funnel --bg 5000` -> public URL `https://<nas>.<tailnet>.ts.net`. Put that in `BASE_URL`.
   Only `/alexa` (signature-verified) and `/audio/...mp3` are served.

## Alexa console
- Create a Custom skill, paste `interaction_model.json` into the JSON editor, build.
- Endpoint: HTTPS `<BASE_URL>/alexa`, certificate type "trusted certificate authority".
- Enable **Audio Player** under Interfaces. Copy the skill ID into `.env`.
- Add a category folder under `output/` => also add it to the `CATEGORY` slot values in the model.

## Behaviour
"Open Epic Bedtime" / "play a story" / "surprise me": random story, no repeats until all heard (per user).
"Ganesha stories": random from that category. Pause/resume (resumes at offset), next.
