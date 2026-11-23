# OpenAI Developer Docs MCP setup

## How MCP works

Model Context Protocol (MCP) lets Codex connect to servers that expose tools and
information. Codex discovers the available tools and sends a request when it
uses one. The server runs the tool and returns a result that Codex can use in
its answer. Codex supports local servers over STDIO and remote servers over
Streamable HTTP. [Model Context Protocol](https://developers.openai.com/codex/mcp)

## OpenAI Developer Docs server

`openaiDeveloperDocs` is the name used in Codex for OpenAI's public,
read-only documentation server. It can search and retrieve official pages
about OpenAI APIs, Codex, and related features. It requires no API key and
does not make OpenAI API calls on your behalf.
[Docs MCP](https://developers.openai.com/learn/docs-mcp)

## Configure Codex CLI

For a new local setup, register the server using its official HTTPS endpoint.

```sh
codex mcp add openaiDeveloperDocs --url https://developers.openai.com/mcp
```

Alternatively, add this entry to your local `~/.codex/config.toml`. Use one
setup method and keep personal configuration outside the repository.

```toml
[mcp_servers.openaiDeveloperDocs]
url = "https://developers.openai.com/mcp"
```

[Docs MCP quickstart](https://developers.openai.com/learn/docs-mcp#quickstart)

## Verify the configuration

```sh
codex mcp list
```

Check that `openaiDeveloperDocs` appears as enabled with the URL
`https://developers.openai.com/mcp`. This confirms registration. A successful
tool call verifies that Codex can reach and use the server.

## Test a tool call

Start a fresh `codex` session and enter `/mcp` to check that the server's tools
are available. Then submit this prompt.

> Use `openaiDeveloperDocs` to call `search_openai_docs` for Codex project
> instructions in `AGENTS.md`. Call `fetch_openai_doc` on the official guide
> returned by the search. Summarize the instruction loading order and include
> the guide URL. Report any MCP error.

Check the session's tool activity for the search and fetch calls and their
successful results. A citation by itself does not verify an MCP call.
[Codex CLI commands](https://developers.openai.com/codex/cli/reference#list-mcp-tools-with-mcp)

## Security considerations

- Use the official HTTPS URL. Review who operates a server and what its tools
  can access before enabling any additional MCP server.
- Send only the details needed for a documentation lookup. Tool inputs go to
  the remote server, so keep credentials, private code, and customer data out
  of queries.
- Keep personal Codex configuration and credentials out of Git. This public
  server needs only the URL in the configuration above.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| `codex mcp list` has no `openaiDeveloperDocs` entry | Check that the CLI is using the Codex home directory you configured. Fix any reported TOML syntax errors or register the server if the entry is missing. |
| The server is listed but tools are unavailable in the session | Check that the entry is enabled, restart Codex, and run `/mcp` again. If you used a project-scoped config, check that Codex trusts the project. |
| Startup or a tool call times out | Confirm the URL and check DNS, outbound HTTPS, and any proxy or firewall restrictions. Use `/mcp verbose` for server diagnostics if your CLI supports it. |
| TLS or authentication errors | Confirm that the URL matches the official endpoint. Check whether a proxy is intercepting or gating the connection. Keep TLS verification enabled and leave API credentials out of the server config. |
| Codex answers without calling MCP | Explicitly name `openaiDeveloperDocs` and the tools in the test prompt, then verify the calls in session activity. |

[Codex MCP configuration](https://developers.openai.com/codex/mcp)

## MCP, Skills, and Subagents

| Feature | Role |
| --- | --- |
| MCP | Connects Codex to external tools and data. The Docs MCP server supplies official documentation. |
| Skills | Package reusable workflows in `SKILL.md` with optional scripts and reference files. A skill can tell Codex when to look up documentation. [Build skills](https://developers.openai.com/codex/skills) |
| Subagents | Carry out delegated work in their own agent context. A documentation subagent can handle a research task and return its findings to the parent agent. [Subagents](https://learn.chatgpt.com/docs/agent-configuration/subagents) |
