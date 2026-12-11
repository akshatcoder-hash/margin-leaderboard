#!/usr/bin/env python3
"""Discover Mintlify documentation repositories and score them with margin-audit.

The generated dataset is committed to the project. Rebuilding requires a `gh`
login with access to GitHub code search and a local checkout of margin-audit.
"""

from __future__ import annotations

import argparse
import csv
import functools
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".cache"
DATA = ROOT / "src" / "data"
AUDIT_ROOT_DEFAULT = Path.home() / "repos" / "margin-audit-cli"
AUDIT_BIN = AUDIT_ROOT_DEFAULT / "bin" / ("margin.js" if (AUDIT_ROOT_DEFAULT / "bin" / "margin.js").exists() else "margin.ts")

BAD_WORDS = {
    "archive",
    "archived",
    "backup",
    "deprecated",
    "demo",
    "example",
    "fake",
    "mintlify-test",
    "old",
    "sample",
    "template",
    "test",
    "tmp",
    "tutorial",
}
DENYLIST = {
    "Fused-Gaming/FUCKIN-DANS-ASS",
    "aws-cloud-clubs/infra-camp-docs",
    "coulton-dev/caldotcom-submodule",
    "gpt4free/gpt4free-docs",
    "lab-biotek-bio-ugm/pandemic_prep_idn",
    "loyaltylion/mintlify-test",
    "mintlify-atlas/docs-atlas-1b1336c0",
    "mintlify-atlas/docs-atlas-3ffc3848",
    "mintlify-atlas/docs-atlas-eef38e0b",
    "mintlify-atlas/docs-atlas-fe7c14dc",
    "shivanshsethi-os/Mintlify-docs",
    "shivanshsethi-os/shivansh-os",
    "thedesignproject/cal-com-dianne",
    "triggerdotdev/v2-docs-deprecated",
    "viablesys/claude-mem",
    "wavetermdev/waveterm-docs-old",
    "SalesforceAIResearch/SRD",
    "TianGzlab/OmicsClaw",
    "CORE-Lab-Research/primerlab-genomic",
    "waifufun/waifu.fun",
    "WerewolfGaming/docs",
    "playzero-id/docs",
    "retrogamecloud/docs",
    "TownOfGrimlocke/Covenant",
    "L2URectify/documentation",
    "crm-123-sold-cash/crm-first-mode",
    "La-Vivenzia/LA-VIVENZIA-CRM",
    "tabtabtabai/opencomputer",
    "coulton-dev/caldotcom-submodule",
    "thedesignproject/cal-com-dianne",
    "Desync-ai/twenty-desync",
    "syntax-syndicate/coollabsio-docs",
    "mf-apiary/trident-archive",
    "agentic-labs/demo-docs",
    "artifactchat/mintlify-docs",
    "DeadantCo/answerLoopsdev",
    "LGJ-Jonathan/Jonathan_Global_Claude_Skills",
    "viablesys/claude-mem",
    "HoagieClub/docs",
    "aws-cloud-clubs/infra-camp-docs",
    "gpt4free/gpt4free-docs",
    "bundu-labs/zimbabwe-information",
    "SparkAIUR/opennebula-cli",
    "runloopai/typedoc-mintlify",
    "paraselling/paraselling-docs",
    "buchungapp/nationaal-watersportdiploma",
    "bettermusic/chordpro",
    "hud-evals/sdlc-tasks-data",
    "CopilotKit/vnext_experimental",
    "ChatGPTNextWeb/docs",
    "open-voice/docs",
    "SlothFi/mintlify-docs",
    "bettervim/docs",
    "NyxVim/docs",
    "Smart-Innovations-Ghana/MineralMonitor",
    "MagnaVisioTechnlogies/docs",
    "SamparkaServicesVPS/docs",
    "Team-SPIGEN/stair-doc",
    "BreezeLearn/breezeflow-docs",
    "BookmarkerBot/docs",
    "BenRover-24/docs",
    "blendduck/docs",
    "FromNora/docs",
    "thetekcircle/TxCloud-Docs",
    "Epistemic-Me/Docs",
    "haas-labs/ext-mintlify",
    "MasterpieceLabs/docs",
    "qaml-ai/docsflare",
    "mintlify/docs",
    "mintlify/guides",
    "mintlify/templates",
    "continuedev/continue",
    "BloomLabsInc/nango",
    "anilifecommunity/android-and-tv",
    "BetterStacks/halycron",
    "CatOps-Studio/docs",
    "Miransas/binboi-docs",
    "CratorAI/picrust",
    "Resnovas/smartcloud",
    "Every-AI-Inc/docs",
    "Open-Gates-Tech/Ola-Code",
    "evalkit/evalkit",
    "Fallomai/spinai",
    "zeroagentio/zeroagent-docs",
    "LetrazApp/letraz-internal-docs",
    "olane-labs/olane",
    "Zero-True/zero-true",
    "Cyfrin/docs",
    "specstoryai/docs",
    "triggerdotdev/docs",
    "triggerdotdev/trigger.dev",
    "zenml-io/zenml-docs",
    "mintlify/documentation",
    "discord/discord-api-docs",
    "mintlify/mintlify-docs",
}

EXCLUDED_OWNER_PREFIXES = {"mintlify-atlas", "actions-marketplace-validations"}
EXCLUDED_PATH_MARKERS = ("testdata/", "tests/golden/", "external-lib/", "/fixtures/", "/fixture/")

CURATED_REPOS = [
    # Public documentation repositories for established developer platforms whose
    # live docs were checked for Mintlify runtime markers during curation.
    {"repo": "browserbase/docs", "configPath": "mint.json", "docsUrl": "https://docs.browserbase.com"},
    {"repo": "dubinc/docs", "configPath": "docs.json", "docsUrl": "https://dub.co/docs"},
    {"repo": "OpenRouterTeam/docs", "configPath": "docs.json", "docsUrl": "https://openrouter.ai/docs"},
    {"repo": "elizaOS/docs", "configPath": "docs.json", "docsUrl": "https://docs.elizaos.ai"},
    {"repo": "pipecat-ai/docs", "configPath": "docs.json", "docsUrl": "https://docs.pipecat.ai"},
    {"repo": "hoppscotch/docs", "configPath": "docs.json", "docsUrl": "https://docs.hoppscotch.io"},
    {"repo": "novuhq/mintlify-docs", "configPath": "docs.json", "docsUrl": "https://docs.novu.co"},
    {"repo": "usebruno/mintlify-docs", "configPath": "docs.json", "docsUrl": "https://docs.usebruno.com"},
    {"repo": "Endgame-Labs/mintlify-docs", "configPath": "mintlify/docs.json", "docsUrl": "https://docs.endgame.io"},
    {"repo": "upstash/docs", "configPath": "docs.json", "docsUrl": "https://upstash.com/docs"},
    {"repo": "infisical/infisical", "configPath": "docs/docs.json", "docsUrl": "https://infisical.com/docs"},
    {"repo": "activepieces/activepieces", "configPath": "docs/docs.json", "docsUrl": "https://www.activepieces.com/docs"},
    {"repo": "formbricks/formbricks", "configPath": "docs/docs.json", "docsUrl": "https://formbricks.com/docs"},
    {"repo": "growthbook/growthbook", "configPath": "docs/docs.json", "docsUrl": "https://docs.growthbook.io"},
    {"repo": "novuhq/novu", "configPath": "docs/docs.json", "docsUrl": "https://docs.novu.co"},
    {"repo": "twentyhq/twenty", "configPath": "packages/twenty-docs/docs.json", "docsUrl": "https://docs.twenty.com"},
    {"repo": "mcp-use/mcp-use", "configPath": "docs/docs.json", "docsUrl": "https://docs.mcp-use.com"},
    {"repo": "supermemoryai/supermemory", "configPath": "apps/docs/docs.json", "docsUrl": "https://supermemory.ai/docs"},
    {"repo": "Chainlit/docs", "configPath": "docs.json", "docsUrl": "https://docs.chainlit.io"},
    {"repo": "PinataCloud/docs", "configPath": "docs.json", "docsUrl": "https://docs.pinata.cloud"},
    {"repo": "braintrustdata/docs", "configPath": "docs.json", "docsUrl": "https://docs.braintrust.dev"},
    {"repo": "lmnr-ai/docs", "configPath": "docs.json", "docsUrl": "https://lmnr.ai/docs"},
    {"repo": "tkhq/docs", "configPath": "docs.json", "docsUrl": "https://docs.turnkey.com"},
    {"repo": "MagnivOrg/prompt-layer-docs", "configPath": "docs.json", "docsUrl": "https://docs.promptlayer.com"},
    {"repo": "NangoHQ/nango", "configPath": "docs/docs.json", "docsUrl": "https://nango.dev/docs"},
    {"repo": "ConductorOne/docs", "configPath": "docs.json", "docsUrl": "https://docs.conductorone.com"},
    {"repo": "Thunder-Compute/thunder-compute-enterprise-docs", "configPath": "docs.json", "docsUrl": "https://www.thundercompute.com/docs"},
    {"repo": "voucherifyio/voucherify-openapi", "configPath": "documentation/docs.json", "docsUrl": "https://docs.voucherify.io"},
    {"repo": "magicblock-labs/docs", "configPath": "docs.json", "docsUrl": "https://docs.magicblock.gg"},
    {"repo": "focaldata/mintlify-docs", "configPath": "docs.json", "docsUrl": "https://docs.focaldata.com"},
    {"repo": "harbor-framework/harbor", "configPath": "docs-mintlify/docs.json", "docsUrl": "https://docs.harborframework.com"},
    {"repo": "firecrawl/firecrawl-docs", "configPath": "docs.json", "docsUrl": "https://docs.firecrawl.dev"},
    {"repo": "resend/react-email", "configPath": "apps/docs/docs.json", "docsUrl": "https://react.email/docs"},
    {"repo": "Portkey-AI/docs-core", "configPath": "docs.json", "docsUrl": "https://portkey.ai/docs"},
    {"repo": "mem0ai/mem0", "configPath": "docs/docs.json", "docsUrl": "https://docs.mem0.ai"},
    {"repo": "crewAIInc/crewAI", "configPath": "docs/docs.json", "docsUrl": "https://docs.crewai.com"},
    {"repo": "AgentOps-AI/agentops", "configPath": "docs/mint.json", "docsUrl": "https://docs.agentops.ai/v2/introduction"},
    {"repo": "Skyvern-AI/skyvern", "configPath": "docs/docs.json", "docsUrl": "https://www.skyvern.com/docs/"},
    {"repo": "chroma-core/chroma", "configPath": "docs/mintlify/docs.json", "docsUrl": "https://docs.trychroma.com"},
]


DOCS_URL_OVERRIDES = {
    "Team-Commonly/commonly": "https://docs.commonly.me/introduction",
    "hyperterse/hyperterse": "https://docs.hyperterse.com/introduction",
    "Scrumsdotcom/scrums": "https://www.scrums.com/docs",
    "hud-evals/hud-python": "https://docs.hud.ai/platform/introduction",
    "latitude-dev/latitude-llm": "https://docs.latitude.so/getting-started/introduction",
    "multivon-ai/multivon-eval": "https://docs.multivon.ai/introduction",
    "runtm-ai/runtm": "https://docs.runtm.com/introduction",
    "RealPact/Documentation": "https://docs.signpact.ai",
    "commonalityco/commonality": "https://docs.commonality.co/overview",
    "key0ai/key0": "https://docs.key0.ai/introduction/overview",
    "agentarea/agentarea": "https://docs.agentarea.ai",
    "AgenticResourceRegistry/AgenticResourceRegistry": "https://docs.observal.io/",
    "yoopta-editor/Yoopta-Editor": "https://docs.yoopta.dev/introduction",
    "glincker/levelrail": "https://docs.levelrail.com",
    "Steward-Fi/steward": "https://docs.steward.fi/introduction",
    "snapshot-labs/sx-monorepo": "https://docs.snapshot.box",
    "uptrain-ai/uptrain": "https://docs.uptrain.ai/getting-started/introduction",
    "maximhq/bifrost": "https://www.getmaxim.ai/docs/introduction/overview",
    "Permify/permify": "https://fusionauth.io/permify-docs/permify-overview/intro",
    "updates-page/docs": "https://docs.updates.page/introduction",
    "deploystackio/documentation": "https://docs.deploystack.io",
}

COMPANY_NAME_OVERRIDES = {
    "activepieces/activepieces": "Activepieces",
    "browserbase/docs": "Browserbase",
    "harbor-framework/harbor": "Harbor",
    "firecrawl/firecrawl-docs": "Firecrawl",
    "resend/react-email": "Resend React Email",
    "Portkey-AI/docs-core": "Portkey",
    "mem0ai/mem0": "Mem0",
    "crewAIInc/crewAI": "CrewAI",
    "AgentOps-AI/agentops": "AgentOps",
    "Skyvern-AI/skyvern": "Skyvern",
    "chroma-core/chroma": "Chroma",
    "focaldata/mintlify-docs": "Focaldata",
    "magicblock-labs/docs": "MagicBlock",
    "voucherifyio/voucherify-openapi": "Voucherify",
    "Thunder-Compute/thunder-compute-enterprise-docs": "Thunder Compute",
    "NangoHQ/nango": "Nango",
    "ConductorOne/docs": "ConductorOne",
    "MagnivOrg/prompt-layer-docs": "PromptLayer",
    "braintrustdata/docs": "Braintrust",
    "Chainlit/docs": "Chainlit",
    "CopilotKit/CopilotKit": "CopilotKit",
    "dubinc/docs": "Dub",
    "elizaOS/docs": "ElizaOS",
    "formbricks/formbricks": "Formbricks",
    "growthbook/growthbook": "GrowthBook",
    "hoppscotch/docs": "Hoppscotch",
    "infisical/infisical": "Infisical",
    "lmnr-ai/docs": "Laminar",
    "mcp-use/mcp-use": "mcp-use",
    "novuhq/novu": "Novu",
    "OpenDive/Sui-Unity-SDK-Docs": "OpenDive",
    "OpenRouterTeam/docs": "OpenRouter",
    "Permify/permify": "Permify",
    "PinataCloud/docs": "Pinata",
    "pipecat-ai/docs": "Pipecat",
    "runtm-ai/runtm": "Runtm",
    "supermemoryai/supermemory": "Supermemory",
    "tkhq/docs": "Turnkey",
    "twentyhq/twenty": "Twenty",
    "upstash/docs": "Upstash",
    "usebruno/mintlify-docs": "Bruno",
}


def run(cmd: list[str], timeout: int = 120, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    return subprocess.run(
        cmd,
        cwd=cwd,
        env=env,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout,
    )


def gh_api(args: list[str], cache_key: str) -> dict[str, Any]:
    CACHE.mkdir(exist_ok=True)
    digest = hashlib.sha256(cache_key.encode()).hexdigest()[:16]
    path = CACHE / f"gh-{digest}.json"
    if path.exists():
        return json.loads(path.read_text())
    cp = run(["gh", "api", *args], timeout=120)
    if cp.returncode != 0 and "gh calls in the current minute" in (cp.stderr + cp.stdout):
        time.sleep(70)
        cp = run(["gh", "api", *args], timeout=120)
    if cp.returncode != 0 and "used all 50 of its gh calls for the current hour" in (cp.stderr + cp.stdout):
        wait_match = re.search(r"retry in (\d+)s", cp.stderr + cp.stdout)
        time.sleep(int(wait_match.group(1)) + 10 if wait_match else 240)
        cp = run(["gh", "api", *args], timeout=120)
    if cp.returncode != 0:
        raise RuntimeError(cp.stderr.strip() or cp.stdout.strip())
    data = json.loads(cp.stdout)
    path.write_text(json.dumps(data))
    time.sleep(1.0)  # stay well below code-search rate limits
    return data


def search_candidates() -> dict[str, dict[str, Any]]:
    queries = [
        ("mintlify filename:mint.json", 5),
        ('"mintlify.com/schema" filename:docs.json', 3),
        ('"mintlify.com/docs.json" filename:docs.json', 4),
    ]
    repos: dict[str, dict[str, Any]] = {}
    for query, pages in queries:
        for page in range(1, pages + 1):
            key = f"search:{query}:{page}"
            try:
                data = gh_api(
                    [
                        "-X",
                        "GET",
                        "search/code",
                        "-f",
                        f"q={query}",
                        "-f",
                        "per_page=100",
                        "-f",
                        f"page={page}",
                    ],
                    key,
                )
            except Exception as exc:
                print(f"search failed for {query} page {page}: {exc}", file=sys.stderr)
                continue
            for item in data.get("items", []):
                path = item.get("path", "")
                lower = path.lower()
                if not (lower.endswith("mint.json") or lower.endswith("docs.json")):
                    continue
                repo = item["repository"]
                if repo["owner"]["type"] != "Organization":
                    continue
                full = repo["full_name"]
                repos.setdefault(
                    full,
                    {
                        "repo": full,
                        "owner": repo["owner"]["login"],
                        "configPath": path,
                        "source": "github-code-search",
                    },
                )
    for seed in CURATED_REPOS:
        owner = seed["repo"].split("/", 1)[0]
        seed = {**seed, "owner": owner, "source": "curated"}
        repos[seed["repo"]] = seed
    return repos


def repo_metadata(repos: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for start in range(0, len(repos), 40):
        batch = repos[start : start + 40]
        aliases = []
        for i, repo in enumerate(batch):
            owner, name = repo["repo"].split("/", 1)
            aliases.append(
                'r%d: repository(owner: %s, name: %s) { nameWithOwner description stargazerCount forkCount isArchived isFork pushedAt homepageUrl createdAt owner { login __typename ... on Organization { description websiteUrl twitterUsername createdAt } } }'
                % (i, json.dumps(owner), json.dumps(name))
            )
        query = "query { " + " ".join(aliases) + " }"
        key = "graphql:" + hashlib.sha256(query.encode()).hexdigest()
        try:
            response = gh_api(["graphql", "-f", f"query={query}"], key)
        except Exception as exc:
            print(f"metadata batch failed: {exc}", file=sys.stderr)
            continue
        for alias, data in (response.get("data") or {}).items():
            if data:
                result[data["nameWithOwner"]] = data
    return result


def has_bad_word(text: str) -> bool:
    words = set(re.split(r"[^a-z0-9]+", text.lower()))
    return bool(words & BAD_WORDS)


def clean_company(owner: str) -> str:
    value = re.sub(r"(?i)(-?ai|-?inc|-?labs|-?hq|-?dev|-?io|-?technologies|-?team)$", "", owner)
    value = re.sub(r"[-_]+", " ", value).strip()
    return value.title() if value else owner


def candidate_priority(candidate: dict[str, Any], meta: dict[str, Any] | None) -> int:
    text = f"{candidate['repo']} {candidate['configPath']}"
    owner = candidate["repo"].split("/", 1)[0].lower()
    path_lower = candidate["configPath"].lower()
    if (
        candidate["repo"] in DENYLIST
        or owner in EXCLUDED_OWNER_PREFIXES
        or any(marker in path_lower for marker in EXCLUDED_PATH_MARKERS)
        or has_bad_word(text)
    ):
        return -1000
    score = 0
    if meta:
        if meta.get("isArchived") or meta.get("isFork"):
            return -1000
        stars = int(meta.get("stargazerCount") or 0)
        if stars >= 1000:
            score += 8
        elif stars >= 100:
            score += 5
        elif stars >= 20:
            score += 3
        elif stars >= 5:
            score += 1
        pushed = str(meta.get("pushedAt") or "")
        if pushed >= "2025":
            score += 5
        elif pushed >= "2024":
            score += 3
        elif pushed < "2023":
            score -= 5
        if meta.get("homepageUrl"):
            score += 2
        owner_meta = meta.get("owner") or {}
        if owner_meta.get("websiteUrl"):
            score += 2
        if owner_meta.get("twitterUsername"):
            score += 1
        desc = ((meta.get("description") or "") + " " + (owner_meta.get("description") or "")).lower()
        if re.search(r"\b(ai|agent|api|developer|devtool|sdk|cloud|data|llm|infrastructure|platform)\b", desc):
            score += 3
    if candidate.get("source") == "curated":
        score += 20
    if candidate["configPath"].lower().startswith("docs/"):
        score += 1
    return score


def audit_cmd(docs_dir: Path, report_path: Path) -> list[str]:
    return [
        "bun",
        str(AUDIT_BIN),
        "audit",
        str(docs_dir),
        "--format",
        "json",
        "--output",
        str(report_path),
    ]


def legitimacy_score(candidate: dict[str, Any], meta: dict[str, Any] | None, description: str, homepage: str) -> int:
    """Inclusion heuristic for org-owned product documentation, not an audit-score input."""
    score = 0
    stars = int((meta or {}).get("stargazerCount") or 0)
    if stars >= 1000:
        score += 8
    elif stars >= 100:
        score += 6
    elif stars >= 20:
        score += 4
    elif stars >= 5:
        score += 2
    owner_meta = (meta or {}).get("owner") or {}
    if homepage:
        score += 2
    if owner_meta.get("websiteUrl"):
        score += 3
    if owner_meta.get("twitterUsername"):
        score += 2
    if owner_meta.get("description"):
        score += 2
    if description:
        score += 2
    text = f"{description} {owner_meta.get('description') or ''}".lower()
    if re.search(r"\b(ai|agent|api|developer|devtool|sdk|cloud|data|llm|infrastructure|platform|mcp)\b", text):
        score += 3
    if not (description or owner_meta.get("description") or owner_meta.get("websiteUrl") or homepage or stars >= 5):
        score -= 4
    if candidate.get("source") == "curated":
        score += 18
    return score


@functools.lru_cache(maxsize=1)
def audit_revision() -> str:
    cp = run(["git", "-C", str(AUDIT_ROOT_DEFAULT), "rev-parse", "HEAD"], timeout=20)
    return cp.stdout.strip() if cp.returncode == 0 else "unknown"


def audit_cache_path(repo: str, config_path: str) -> Path:
    key = f"{audit_revision()}:{repo}:{config_path}"
    return CACHE / "audit-results" / f"{hashlib.sha256(key.encode()).hexdigest()}.json"


def clone_and_audit(candidate: dict[str, Any], meta: dict[str, Any] | None, work_root: Path) -> dict[str, Any]:
    repo = candidate["repo"]
    cache_path = audit_cache_path(repo, candidate["configPath"])
    if cache_path.exists():
        return json.loads(cache_path.read_text())
    full = work_root / re.sub(r"[^A-Za-z0-9_.-]", "_", repo)
    shutil.rmtree(full, ignore_errors=True)
    full.mkdir(parents=True, exist_ok=True)
    clone_dir = full / "repo"
    config_path = candidate["configPath"]
    config_dir = str(Path(config_path).parent)
    if config_dir == ".":
        config_dir = ""

    cp = run(
        [
            "git",
            "clone",
            "--depth",
            "1",
            "--filter=blob:none",
            "--sparse",
            f"https://github.com/{repo}",
            str(clone_dir),
        ],
        timeout=100,
    )
    if cp.returncode != 0:
        return {"repo": repo, "status": "clone-failed", "error": cp.stderr[-300:]}
    if config_dir:
        sparse_cmd = ["git", "sparse-checkout", "set", config_dir]
    else:
        # Root-level Mintlify configs normally belong to docs-only repositories. A full
        # sparse-checkout is still cheap with blob filtering and avoids cone-mode root edge cases.
        sparse_cmd = ["git", "sparse-checkout", "disable"]
    cp = run(sparse_cmd, timeout=100, cwd=clone_dir)
    if cp.returncode != 0:
        return {"repo": repo, "status": "sparse-failed", "error": cp.stderr[-300:]}

    config_file = clone_dir / config_path
    if not config_file.exists():
        # Sparse cone mode cannot address arbitrary file-only paths reliably. Retry with parent cone.
        parent = str(Path(config_path).parent)
        if parent != ".":
            run(["git", "sparse-checkout", "set", parent], timeout=100, cwd=clone_dir)
    if not config_file.exists():
        return {"repo": repo, "status": "config-missing"}

    try:
        config = json.loads(config_file.read_text())
    except Exception:
        return {"repo": repo, "status": "config-invalid"}
    if not isinstance(config, dict) or not (config.get("navigation") or config.get("tabs") or config.get("pages") or config.get("anchors")):
        return {"repo": repo, "status": "config-not-mintlify"}

    docs_dir = clone_dir / (config_dir or ".")
    report_file = full / "audit.json"
    cp = run(audit_cmd(docs_dir, report_file), timeout=180)
    if not report_file.exists():
        return {"repo": repo, "status": "audit-failed", "error": (cp.stderr or cp.stdout)[-400:]}
    try:
        audit = json.loads(report_file.read_text())
    except Exception:
        return {"repo": repo, "status": "audit-invalid"}

    summary = audit.get("summary") or {}
    if int(summary.get("filesAudited") or 0) < 3 or int(summary.get("words") or 0) < 100:
        return {"repo": repo, "status": "docs-too-small", "files": summary.get("filesAudited")}

    findings = audit.get("findings") or []
    severity_rank = {"error": 3, "warning": 2, "info": 1}
    findings = sorted(
        findings,
        key=lambda f: (severity_rank.get(str(f.get("severity")), 0), float(f.get("deduction") or 0)),
        reverse=True,
    )
    issues: list[str] = []
    seen_rules: set[str] = set()
    for finding in findings:
        rule = str(finding.get("rule") or "").strip()
        message = str(finding.get("message") or rule or "").strip()
        path = str(finding.get("path") or "").strip()
        if path and message:
            message = f"{path}: {message}"
        if message and rule not in seen_rules:
            issues.append(message)
            seen_rules.add(rule)
        if len(issues) == 3:
            break

    dimensions = audit.get("dimensions") or {}
    token_efficiency = float(dimensions.get("token-efficiency") or 0)
    score = float(audit.get("score") or 0)
    grade = "A" if score >= 90 else "B" if score >= 80 else "C" if score >= 70 else "D" if score >= 60 else "F"
    homepage = (meta or {}).get("homepageUrl") or candidate.get("docsUrl") or ""
    if homepage and not str(homepage).startswith("http"):
        homepage = "https://" + str(homepage)
    docs_url = DOCS_URL_OVERRIDES.get(repo) or candidate.get("docsUrl") or homepage or f"https://github.com/{repo}"

    raw_display_name = str(config.get("name") or "").strip()
    raw_display_name = re.sub(r"(?i)^documentation\s*[-–—]\s*", "", raw_display_name)
    raw_display_name = re.sub(r"\s*\|\s*(documentation|docs).*$", "", raw_display_name, flags=re.IGNORECASE).strip()
    raw_display_name = raw_display_name.strip("| ").strip()
    generic_names = {"", "docs", "documentation", "get started", "starter kit", "sdk", "sdks", "mintlify starter kit"}
    display_name = COMPANY_NAME_OVERRIDES.get(repo) or raw_display_name
    if repo not in COMPANY_NAME_OVERRIDES and raw_display_name.lower() in generic_names:
        display_name = clean_company(candidate["owner"])
    display_name = re.sub(r"(?i)\s+(documentation|docs)$", "", display_name).strip() or clean_company(candidate["owner"])

    result = {
        "rank": 0,
        "company": display_name,
        "owner": candidate["owner"],
        "repo": repo,
        "githubRepo": f"https://github.com/{repo}",
        "docsUrl": docs_url,
        "configPath": config_path,
        "score": round(score, 1),
        "grade": grade,
        "tokenWastePct": round(max(0.0, min(95.0, 100.0 - token_efficiency)), 1),
        "dimensions": {
            "tokenEfficiency": round(float(dimensions.get("token-efficiency") or 0), 1),
            "agentReadability": round(float(dimensions.get("agent-readability") or 0), 1),
            "metadata": round(float(dimensions.get("metadata") or 0), 1),
        },
        "estimatedTokens": int(summary.get("estimatedTokens") or 0),
        "words": int(summary.get("words") or 0),
        "filesAudited": int(summary.get("filesAudited") or 0),
        "findings": int(summary.get("findings") or 0),
        "topIssues": issues,
        "migrateUrl": f"/migrate?repo={repo}",
        "stars": int((meta or {}).get("stargazerCount") or 0),
        "description": (meta or {}).get("description") or "",
        "homepageUrl": homepage,
        "founderName": "",
        "contactName": "",
        "xHandle": str((((meta or {}).get("owner") or {}).get("twitterUsername")) or ""),
        "legitimacyScore": legitimacy_score(candidate, meta, (meta or {}).get("description") or "", homepage),
        "status": "scored",
    }
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(result))
    return result


def write_outputs(rows: list[dict[str, Any]], failures: list[dict[str, Any]], limit: int) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    rows = [row for row in rows if row["repo"] not in DENYLIST]
    best_by_owner: dict[str, dict[str, Any]] = {}
    for row in sorted(rows, key=lambda item: (-float(item["score"]), -int(item.get("stars") or 0), item["repo"].lower())):
        best_by_owner.setdefault(str(row["owner"]).lower(), row)
    rows = list(best_by_owner.values())
    rows.sort(key=lambda row: (-int(row.get("legitimacyScore") or 0), -int(row.get("stars") or 0), row["repo"].lower()))
    rows = rows[:limit]
    rows.sort(key=lambda row: (-float(row["score"]), row["company"].lower()))
    for index, row in enumerate(rows, 1):
        row["rank"] = index
    generated = datetime.now(timezone.utc).isoformat()
    payload = {
        "generatedAt": generated,
        "methodology": {
            "source": "Public org-owned GitHub repositories containing Mintlify mint.json/docs.json configuration; obvious forks, templates, demos, archived docs, student projects, and toy repositories were excluded on a best-effort basis",
            "scoring": "Margin audit CLI deterministic lint deductions; no Vercel is-agentic metric",
            "marginAuditRevision": audit_revision(),
            "overallScore": "0.35 × token-efficiency + 0.40 × agent-readability + 0.25 × metadata",
            "tokenWastePct": "Estimated as 100 - token-efficiency score; directional, not tokenizer-exact",
        },
        "companies": rows,
    }
    (DATA / "leaderboard.json").write_text(json.dumps(payload, indent=2) + "\n")
    (ROOT / "public" / "leaderboard.json").write_text(json.dumps(payload, indent=2) + "\n")

    csv_path = ROOT / "leaderboard-outreach.csv"
    with csv_path.open("w", newline="") as fh:
        writer = csv.DictWriter(
            fh,
            lineterminator="\n",
            fieldnames=[
                "rank",
                "company",
                "docs_url",
                "github_repo",
                "grade",
                "score",
                "token_waste_pct",
                "top_issue",
                "founder_or_eng_lead_name",
                "x_handle",
            ],
        )
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    "rank": row["rank"],
                    "company": row["company"],
                    "docs_url": row["docsUrl"],
                    "github_repo": row["githubRepo"],
                    "grade": row["grade"],
                    "score": row["score"],
                    "token_waste_pct": row["tokenWastePct"],
                    "top_issue": row["topIssues"][0] if row["topIssues"] else "",
                    "founder_or_eng_lead_name": row.get("founderName") or row.get("contactName") or "",
                    "x_handle": row.get("xHandle") or "",
                }
            )
    (DATA / "audit-failures.json").write_text(json.dumps(failures, indent=2) + "\n")
    (ROOT / "public" / "leaderboard-outreach.csv").write_text(csv_path.read_text())
    print(f"wrote {len(rows)} rows; {len(failures)} candidates failed validation")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--max-attempts", type=int, default=190)
    parser.add_argument("--keep-work", action="store_true")
    args = parser.parse_args()

    if not AUDIT_BIN.exists():
        raise SystemExit(f"margin audit checkout not found at {AUDIT_BIN}")

    candidates = search_candidates()
    print(f"discovered {len(candidates)} org-owned candidates")
    metas = repo_metadata(list(candidates.values()))
    print(f"loaded metadata for {len(metas)} repositories")

    enriched = []
    for candidate in candidates.values():
        meta = metas.get(candidate["repo"])
        priority = candidate_priority(candidate, meta)
        if priority > -100:
            enriched.append((priority, candidate, meta))
    enriched.sort(key=lambda item: (-item[0], item[1]["repo"].lower()))
    enriched = enriched[: args.max_attempts]
    print(f"attempting {len(enriched)} plausible startup candidates")

    rows: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []
    work_root = Path(tempfile.mkdtemp(prefix="mintlify-leaderboard-", dir="/tmp"))
    try:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            pending = {}
            iterator = iter(enriched)

            def submit_more() -> None:
                while len(pending) < args.workers * 2:
                    try:
                        priority, candidate, meta = next(iterator)
                    except StopIteration:
                        return
                    future = pool.submit(clone_and_audit, candidate, meta, work_root)
                    pending[future] = candidate

            submit_more()
            while pending:
                for future in as_completed(list(pending), timeout=None):
                    candidate = pending.pop(future)
                    try:
                        result = future.result()
                    except Exception as exc:
                        result = {"repo": candidate["repo"], "status": "exception", "error": str(exc)}
                    if result.get("status") == "scored":
                        rows.append(result)
                        print(f"[{len(rows)}/{args.limit}] {result['repo']} score={result['score']}")
                    else:
                        failures.append(result)
                    submit_more()
                    break
    finally:
        if args.keep_work:
            print(f"kept work directory {work_root}")
        else:
            shutil.rmtree(work_root, ignore_errors=True)

    write_outputs(rows, failures, args.limit)
    return 0 if len(rows) >= args.limit else 2


if __name__ == "__main__":
    raise SystemExit(main())
