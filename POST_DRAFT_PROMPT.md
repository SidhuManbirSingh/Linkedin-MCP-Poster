# LinkedIn Post-Drafting Prompt & Quick Start

## Step 1: Connect Your LinkedIn Session (One-Time Manual Login)

### Option A: Docker Compose (`streamable-http` + noVNC Login Viewer)
1. Start the background MCP server:
   ```powershell
   docker compose up -d
   ```
2. Sign in once using the built-in browser login viewer (`http://127.0.0.1:6080`):
   ```powershell
   .\docker_login.ps1
   ```
3. Verify the Streamable HTTP endpoint (`http://127.0.0.1:8000/mcp`):
   ```powershell
   python .\verify_mcp.py --mode http
   ```

### Option B: Local Windows `uvx` (`stdio`)
Run `.\login_linkedin.ps1` to open Patchright Chromium directly on Windows (`uvx mcp-server-linkedin@latest --login`) and save cookies under `%USERPROFILE%\.linkedin-mcp\profile\`.

*(Switch MCP client configs anytime with `python .\configure_mcp_json.py --mode docker` or `--mode stdio`, and verify with `python .\verify_mcp.py --mode http` or `--mode stdio`.)*

---

## Step 2: LinkedIn Post-Drafting Prompt (Fill In Your Details Later)

Once you've signed in with `.\login_linkedin.ps1`, paste this prompt into Antigravity or Gemini CLI whenever you want to draft a post using your live LinkedIn context:

```text
Use the local `mcp-server-linkedin` MCP tools to gather context and draft a LinkedIn post for me. Do NOT attempt to auto-publish—output the final draft here so I can review and post it manually.

### Context to Pull via MCP:
- Check my own LinkedIn profile/recent feed posts for voice and positioning.
- Optional reference profile or company page to inspect for inspiration/context: [PASTE_LINKEDIN_URL_OR_NONE]

### Post Details:
- **Core Topic / Announcement:** [FILL_IN_WHAT_YOU_BUILT_LEARNED_OR_WANT_TO_SHARE]
- **Key Technical or Business Takeaways (2-3 bullets):**
  - [TAKEAWAY_1]
  - [TAKEAWAY_2]
  - [TAKEAWAY_3]
- **Target Audience:** [E.G., HIRING_MANAGERS / NETWORK_ENGINEERS / TECH_RECRUITERS / FOUNDERS]
- **Tone & Style:** [E.G., PRACTICAL_AND_CONCISE / STORYTELLING / TECHNICAL_DEEP_DIVE]
- **Call to Action (CTA):** [E.G., ASK_A_QUESTION_FOR_COMMENTS / LINK_TO_GITHUB_REPO / NONE]

### Formatting Constraints:
- Strong 1-2 line hook before the "see more" fold.
- Short, scannable paragraphs with clear line breaks (no walls of text).
- Keep hashtags minimal (3-5 relevant tags at the bottom).
- Provide 2 variations: one concise punchy version (~120 words) and one slightly more detailed version (~200 words).
```
