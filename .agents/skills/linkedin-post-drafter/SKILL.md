---
name: linkedin-post-drafter
description: >-
  Draft high-converting LinkedIn posts using live context from the local
  mcp-server-linkedin MCP server without auto-publishing.
---

# LinkedIn Post-Drafting Skill

Use this skill when the user wants to research LinkedIn profiles/companies/jobs and draft a LinkedIn post via the local `mcp-server-linkedin` MCP server.

## Strict Guardrails

- **NEVER auto-publish** or submit any post directly on LinkedIn. Always output the drafts in chat for the user to review and post manually.
- Use only the local `mcp-server-linkedin` MCP tools configured in `mcp_config.json`.
- If the MCP tools report an unauthenticated/expired session, instruct the user to run `.\login_linkedin.ps1` in `e:\LinkedIn` (which runs `uvx mcp-server-linkedin@latest --login`) and wait for them to complete manual login.

## Workflow

1. **Gather Live Context via MCP:**
   - Fetch the user's own LinkedIn profile (and recent posts/positioning if available via MCP tools) to match their authentic voice.
   - If the user provided a reference LinkedIn profile, company page, or job URL, inspect it with the corresponding `mcp-server-linkedin` tool for relevant context.

2. **Confirm Post Inputs:**
   - Core Topic / Announcement
   - Key Technical or Business Takeaways (2-3 bullets)
   - Target Audience (e.g., hiring managers, network engineers, tech recruiters, founders)
   - Tone & Style (e.g., practical & concise, storytelling, technical deep dive)
   - Call to Action (CTA)

3. **Draft Two Variations:**
   - **Variation 1 (Concise & Punchy):** ~120 words.
   - **Variation 2 (Detailed):** ~200 words.

## Formatting Rules

- **Hook:** Strong 1-2 line opening hook that lands cleanly before the `"see more"` fold.
- **Readability:** Short, scannable paragraphs with clear line breaks—never produce walls of text.
- **Hashtags:** 3-5 relevant hashtags placed cleanly at the bottom.
- **Authenticity:** Avoid generic buzzword fluff; anchor takeaways in concrete specifics from the user's details and MCP context.
