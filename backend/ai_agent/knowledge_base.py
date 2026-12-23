"""Curated VS Code knowledge base for AI grounding and offline fallback."""
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class KBArticle:
    topic: str
    keywords: tuple[str, ...]
    title: str
    answer: str


VSCODE_KNOWLEDGE_BASE: list[KBArticle] = [
    KBArticle(
        topic="install_update",
        keywords=("install", "download", "update", "upgrade", "version", "setup", "vscode", "vs code", "code command", "path"),
        title="Installing & Updating VS Code",
        answer=(
            "To install or update VS Code:\n"
            "1. Download the installer for your OS from https://code.visualstudio.com/download.\n"
            "2. On Windows, check 'Add to PATH' during setup so the `code` command works in terminals.\n"
            "3. On macOS, open Command Palette (`Cmd+Shift+P`) and run **Shell Command: Install 'code' command in PATH**.\n"
            "4. To check for updates inside VS Code, go to **Help → Check for Updates** (or **Code → Check for Updates** on macOS)."
        ),
    ),
    KBArticle(
        topic="extensions",
        keywords=("extension", "extensions", "plugin", "plugins", "marketplace", "install extension", "disable", "uninstall", "conflict", "bisect"),
        title="Managing VS Code Extensions",
        answer=(
            "To manage extensions in VS Code:\n"
            "1. Open the Extensions view with `Ctrl+Shift+X` (`Cmd+Shift+X` on macOS).\n"
            "2. Search by name or publisher, then click **Install**, **Disable**, or **Uninstall**.\n"
            "3. You can also install from CLI: `code --install-extension <publisher.extension-id>`.\n"
            "4. If an extension causes issues, run **Help → Start Extension Bisect** from the Command Palette, or launch with `code --disable-extensions` to isolate the problem."
        ),
    ),
    KBArticle(
        topic="debugging",
        keywords=("debug", "debugger", "breakpoint", "breakpoints", "launch.json", "step", "f5", "watch", "call stack", "attach"),
        title="Debugging in VS Code",
        answer=(
            "To debug your project in VS Code:\n"
            "1. Open the Run and Debug view (`Ctrl+Shift+D` / `Cmd+Shift+D`).\n"
            "2. Click **create a launch.json file** and choose your runtime (Python, Node.js, etc.).\n"
            "3. Click the gutter next to a line number (or press `F9`) to set a breakpoint.\n"
            "4. Press `F5` to start debugging. Use `F10` (Step Over), `F11` (Step Into), `Shift+F11` (Step Out), and inspect variables in the left sidebar or Debug Console."
        ),
    ),
    KBArticle(
        topic="settings",
        keywords=("setting", "settings", "settings.json", "config", "configure", "font", "theme", "tab size", "autosave", "auto save", "workspace"),
        title="Configuring Settings & settings.json",
        answer=(
            "To configure VS Code settings:\n"
            "1. Press `Ctrl+,` (`Cmd+,` on macOS) to open Settings.\n"
            "2. Choose **User** for global preferences or **Workspace** to save inside `.vscode/settings.json` for the current project.\n"
            "3. Click the **Open Settings (JSON)** icon in the top-right corner to edit `settings.json` directly.\n"
            "4. Useful defaults: `\"files.autoSave\": \"afterDelay\"`, `\"editor.formatOnSave\": true`, `\"editor.tabSize\": 2`."
        ),
    ),
    KBArticle(
        topic="shortcuts",
        keywords=("shortcut", "shortcuts", "keybinding", "keybindings", "hotkey", "keyboard", "command palette", "keymap", "remapping"),
        title="Keyboard Shortcuts & Command Palette",
        answer=(
            "Essential VS Code shortcuts (Windows/Linux; replace `Ctrl` with `Cmd` on macOS):\n"
            "- Command Palette: `Ctrl+Shift+P`\n"
            "- Quick Open file: `Ctrl+P`\n"
            "- Search across workspace: `Ctrl+Shift+F`\n"
            "- Toggle Integrated Terminal: ``Ctrl+` ``\n"
            "- Multi-cursor select next match: `Ctrl+D`\n"
            "To customize bindings, press `Ctrl+K Ctrl+S` or run **Preferences: Open Keyboard Shortcuts (JSON)**."
        ),
    ),
    KBArticle(
        topic="terminal",
        keywords=("terminal", "shell", "powershell", "bash", "zsh", "cmd", "integrated terminal", "profile", "conda", "venv"),
        title="Integrated Terminal Configuration",
        answer=(
            "To use and configure the Integrated Terminal:\n"
            "1. Toggle it with ``Ctrl+` `` (or **View → Terminal**).\n"
            "2. Click the dropdown arrow next to `+` in the terminal panel and select **Select Default Profile** (PowerShell, Bash, Zsh, Git Bash, etc.).\n"
            "3. If your shell fails to launch or PATH changes aren't picked up, restart VS Code completely after updating system environment variables.\n"
            "4. For Python virtualenvs, select the interpreter (`Ctrl+Shift+P` → **Python: Select Interpreter**) so new terminals auto-activate it."
        ),
    ),
    KBArticle(
        topic="git",
        keywords=("git", "github", "commit", "push", "pull", "branch", "merge", "conflict", "source control", "diff", "clone", "auth", "credentials"),
        title="Git & Source Control Integration",
        answer=(
            "To use Git in VS Code:\n"
            "1. Open Source Control with `Ctrl+Shift+G` (`Cmd+Shift+G` on macOS).\n"
            "2. Stage files with `+`, write a commit message, and click **Commit** (then **Sync Changes** / **Push**).\n"
            "3. For merge conflicts, open the conflicted file and use inline actions (**Accept Current**, **Accept Incoming**, or **Resolve in Merge Editor**).\n"
            "4. If Git isn't detected, ensure Git is installed and in your PATH, or set `\"git.path\"` in `settings.json`."
        ),
    ),
    KBArticle(
        topic="python",
        keywords=("python", "pip", "pytest", "venv", "virtualenv", "interpreter", "pylance", "jupyter", "notebook", "django", "flask"),
        title="Python Development in VS Code",
        answer=(
            "To set up Python in VS Code:\n"
            "1. Install the official **Python** extension (`ms-python.python`) — it includes **Pylance** for IntelliSense.\n"
            "2. Press `Ctrl+Shift+P` and run **Python: Select Interpreter** to choose your project's `.venv` or conda environment.\n"
            "3. If imports show yellow squiggles, verify the selected interpreter matches the environment where packages were installed.\n"
            "4. For debugging Django/Flask/scripts, create a `launch.json` via Run and Debug (`Ctrl+Shift+D`)."
        ),
    ),
    KBArticle(
        topic="javascript_typescript",
        keywords=("javascript", "typescript", "node", "nodejs", "react", "eslint", "prettier", "format", "formatter", "npm", "intellisense", "ts"),
        title="JavaScript / TypeScript & Formatting",
        answer=(
            "For JavaScript/TypeScript in VS Code:\n"
            "1. TS/JS IntelliSense is built in. To switch between bundled and workspace TypeScript versions, run **TypeScript: Select TypeScript Version**.\n"
            "2. Install **Prettier - Code formatter** (`esbenp.prettier-vscode`) and **ESLint** (`dbaeumer.vscode-eslint`).\n"
            "3. Set Prettier as default formatter in `settings.json`: `\"editor.defaultFormatter\": \"esbenp.prettier-vscode\"` and `\"editor.formatOnSave\": true`.\n"
            "4. If types seem stale, run **TypeScript: Restart TS Server** from the Command Palette."
        ),
    ),
    KBArticle(
        topic="remote",
        keywords=("remote", "ssh", "wsl", "docker", "container", "devcontainer", "dev container", "linux", "server", "connect"),
        title="Remote Development (SSH, WSL, Dev Containers)",
        answer=(
            "To develop remotely in VS Code:\n"
            "1. Install the **Remote Development** extension pack (includes **Remote - SSH**, **WSL**, and **Dev Containers**).\n"
            "2. Click the blue **><** icon in the bottom-left corner of VS Code.\n"
            "3. Choose **Connect to Host...** (SSH), **Connect to WSL**, or **Reopen in Container**.\n"
            "4. For SSH failures, check the **Remote-SSH** output channel (**View → Output**), verify your `~/.ssh/config`, and test `ssh user@host` in a regular terminal."
        ),
    ),
    KBArticle(
        topic="performance",
        keywords=("slow", "lag", "freeze", "freezing", "crash", "crashing", "cpu", "memory", "ram", "high", "hang", "performance", "unresponsive"),
        title="Troubleshooting Performance, Lag & Crashes",
        answer=(
            "If VS Code is slow, freezing, or using high CPU/RAM:\n"
            "1. Open Command Palette → **Developer: Open Process Explorer** to see which extension or process is consuming resources.\n"
            "2. Launch without extensions (`code --disable-extensions`) to verify if an extension is the culprit.\n"
            "3. Exclude heavy folders (`node_modules`, `.venv`, `dist`, `build`) via `files.watcherExclude` and `search.exclude` in `settings.json`.\n"
            "4. If GPU rendering glitches occur, try launching with `code --disable-gpu`."
        ),
    ),
    KBArticle(
        topic="sync",
        keywords=("sync", "settings sync", "backup", "account", "sign in", "microsoft", "profile", "profiles", "devices", "restore"),
        title="Settings Sync & Profiles",
        answer=(
            "To sync VS Code settings across machines:\n"
            "1. Click the Accounts icon (bottom-left) and select **Backup and Sync Settings...**.\n"
            "2. Sign in with a GitHub or Microsoft account.\n"
            "3. Choose what to sync: Settings, Keyboard Shortcuts, User Snippets, Extensions, and UI State.\n"
            "4. You can also create separate **Profiles** (e.g., Web, Python, Data Science) from the gear icon → **Profiles**."
        ),
    ),
    KBArticle(
        topic="tasks",
        keywords=("task", "tasks", "tasks.json", "build", "compile", "run", "automate", "script"),
        title="Build Tasks & tasks.json",
        answer=(
            "To automate build or test commands with Tasks:\n"
            "1. Open Command Palette (`Ctrl+Shift+P`) → **Tasks: Configure Task**.\n"
            "2. Select a detected task (e.g., npm, tsc) or **Create tasks.json file from template**.\n"
            "3. Run your default build task anytime with `Ctrl+Shift+B` (`Cmd+Shift+B` on macOS)."
        ),
    ),
    KBArticle(
        topic="search",
        keywords=("search", "find", "replace", "regex", "exclude", "files", "ripgrep", "workspace search"),
        title="Search & Replace Across Files",
        answer=(
            "To search across your workspace:\n"
            "1. Press `Ctrl+Shift+F` (`Cmd+Shift+F` on macOS) for global search, or `Ctrl+Shift+H` for global find & replace.\n"
            "2. Toggle `Aa` (Match Case), `ab` (Whole Word), and `.*` (Regular Expressions).\n"
            "3. Expand the `...` toggle to specify **files to include** or **files to exclude** (e.g., `*.py`, `!node_modules`)."
        ),
    ),
    KBArticle(
        topic="copilot",
        keywords=("copilot", "ai", "autocomplete", "inline", "suggestion", "suggestions", "chat", "github copilot"),
        title="GitHub Copilot & AI Features in VS Code",
        answer=(
            "To set up or troubleshoot GitHub Copilot in VS Code:\n"
            "1. Install **GitHub Copilot** and **GitHub Copilot Chat** from the Extensions view.\n"
            "2. Sign in via the Accounts icon using a GitHub account with an active Copilot subscription/free tier.\n"
            "3. Press `Tab` to accept inline suggestions, `Alt+]` / `Alt+[` to cycle suggestions, or `Ctrl+I` for inline chat.\n"
            "4. If suggestions stop appearing, check the Copilot icon in the bottom-right status bar and inspect **View → Output → GitHub Copilot**."
        ),
    ),
    KBArticle(
        topic="errors_diagnostics",
        keywords=("error", "squiggly", "squiggle", "lint", "warning", "problem", "problems", "red line", "cannot find module", "import error"),
        title="Understanding Problems & Diagnostics",
        answer=(
            "To inspect errors and warnings in VS Code:\n"
            "1. Open the Problems panel with `Ctrl+Shift+M` (`Cmd+Shift+M` on macOS).\n"
            "2. Click any diagnostic to jump directly to the file and line, then press `Ctrl+.` (`Cmd+.`) for Quick Fixes.\n"
            "3. For 'cannot find module' / missing import warnings, verify your active Python interpreter or run `npm install` and restart the TS/language server."
        ),
    ),
]


def _tokenize(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9_.+#-]+", text.lower()))


def search_knowledge_base(query: str, top_k: int = 3) -> list[tuple[KBArticle, float]]:
    """Return top matching KB articles paired with normalized relevance scores (0.0 to 1.0)."""
    normalized_query = query.lower().strip()
    if not normalized_query:
        return []

    query_tokens = _tokenize(normalized_query)
    scored: list[tuple[KBArticle, float]] = []

    for article in VSCODE_KNOWLEDGE_BASE:
        score = 0.0
        for kw in article.keywords:
            if " " in kw:
                if kw in normalized_query:
                    score += 2.2
            else:
                if kw in query_tokens:
                    score += 1.5
                elif len(kw) >= 4 and kw in normalized_query:
                    score += 0.9

        title_tokens = _tokenize(article.title)
        title_overlap = len(query_tokens & title_tokens)
        score += title_overlap * 0.4

        if score > 0:
            # Smooth saturation into (0, 0.95]
            confidence = min(0.95, score / (score + 1.8))
            scored.append((article, round(confidence, 3)))

    scored.sort(key=lambda item: item[1], reverse=True)
    return scored[:top_k]


def build_kb_context(query: str, top_k: int = 3) -> str:
    """Build a compact knowledge base context block for prompting an LLM."""
    matches = search_knowledge_base(query, top_k=top_k)
    if not matches:
        return ""
    sections = [f"### {article.title}\n{article.answer}" for article, _ in matches]
    return "\n\n".join(sections)
