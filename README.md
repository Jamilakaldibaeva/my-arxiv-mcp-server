# AI Research Assistant (MCP + ArXiv)

A tool-based AI system that automates literature review by connecting Claude to ArXiv via MCP (Model Context Protocol).

---

## 🚀 Overview

Manual literature review is slow, fragmented, and cognitively demanding.

This project transforms Claude from a chatbot into a **workflow executor** by giving it structured tools to:

* search academic papers
* retrieve full metadata
* analyze research content

Instead of asking questions, users can **delegate research tasks**.

---

## 🧠 Key Concept

This system is built on **tool-augmented AI**:

Claude does not generate answers blindly.
It uses external tools to gather and process real data.

Pipeline:

```
search → select → read → analyze
```

---

## ⚙️ Architecture

```
Claude Desktop
      ↓
MCP Server (FastMCP)
      ↓
ArXiv API + Claude API
```

### Tools

#### 1. `search_papers`

Searches ArXiv and returns:

* title
* authors
* abstract preview
* arXiv ID

---

#### 2. `get_paper`

Fetches full paper details:

* full abstract
* authors
* publication date
* PDF link

---

#### 3. `analyze_paper`

Performs structured analysis:

* Summary
* Research goal
* Methodology
* Relevance to a given topic

---

## 💡 UX Insight

Users don’t need more AI chat.

They need:

* less manual scanning
* less context switching
* less cognitive load

This system enables **delegation instead of interaction**.

---

## ⚠️ Design Trade-offs

| Decision                     | Benefit           | Cost             |
| ---------------------------- | ----------------- | ---------------- |
| Structured analysis via tool | Consistent output | Extra API call   |
| MCP pipeline                 | Reliable workflow | Setup complexity |
| ArXiv API (no auth)          | Easy integration  | Limited metadata |

---

## 🛠️ Tech Stack

* Python 3.12
* FastMCP
* ArXiv API
* Anthropic Claude API
* uv (dependency management)

---

## 📦 Installation

Clone the repository:

```bash
git clone https://github.com/YOUR_USERNAME/YOUR_REPO.git
cd YOUR_REPO
```

Install dependencies:

```bash
uv sync
```

---

## 🔐 API Key Configuration (IMPORTANT)

This project requires an Anthropic API key for `analyze_paper`.

### ❗ Do NOT hardcode your key in the codebase

---

### ✅ Option 1 — Claude Desktop (recommended)

Edit your Claude Desktop config:

**Mac:**

```
~/Library/Application Support/Claude/claude_desktop_config.json
```

Add:

```json
{
  "mcpServers": {
    "arxiv-mcp-server": {
      "command": "uv",
      "args": ["--directory", "/path/to/project", "run", "server.py"],
      "env": {
        "ANTHROPIC_API_KEY": "your_api_key_here"
      }
    }
  }
}
```

---

### ✅ Option 2 — Local environment

```bash
export ANTHROPIC_API_KEY=your_api_key_here
```

---

### 🔒 Security Notes

* Never commit API keys
* Do not share your config file
* Use environment variables only

---

## ▶️ Running the Server

```bash
uv run server.py
```

---

## 🔗 Connecting to Claude Desktop

After updating config:

1. Restart Claude Desktop
2. Open tools panel
3. Confirm `arxiv-mcp-server` is running

---

## 🧪 Example Usage

In Claude:

```
Find papers about human-AI interaction and analyze one
```

Claude will:

1. call `search_papers`
2. select a paper
3. call `get_paper`
4. call `analyze_paper`

---

## 📈 Future Improvements

* Zotero integration
* Semantic Scholar / OpenAlex support
* better relevance ranking
* caching to reduce token usage
* UI layer for non-technical users

---

## ⚠️ Limitations

* Relies on ArXiv abstracts (not full PDFs)
* Requires Anthropic API key
* Additional cost for analysis step
* No offline mode

---

## 👩‍💻 Kaldybayeva Zhamila

UX/UI Designer exploring:

* AI systems
* human-AI interaction
* workflow automation

---

## ✨ Why This Project Matters

AI is shifting from answering questions to **executing workflows**.

This project demonstrates how UX can design:

* not just interfaces
* but **intelligent systems that do work**
