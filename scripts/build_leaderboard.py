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
import urllib.error
import urllib.parse
import urllib.request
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
    "ConductorOne/docs": "https://www.c1.ai/docs",
    "siderolabs/docs": "https://docs.siderolabs.com",
    "tiktool/docs": "https://tiktools.mintlify.app",
    "comply54/comply54": "https://comply54.io/docs",
    "pgxman/pgxman": "https://pgxman.com/docs",
    "CrewForm/crewform": "https://docs.crewform.tech",
    "agentstack-ai/AgentStack": "https://docs.agentstack.sh",
    "Scale3-Labs/docs": "https://docs.scale3labs.com",
    "sint-ai/docs": "https://docs.sint.gg",
    "Linkryse/linkryse-docs": "https://docs.linkryse.com",
    "duixcom/duix-doc": "https://docs.duix.com",
    "omnirexflora-labs/OmniDaemon": "https://docs-omnidaemon.omnirexfloralabs.com",
    "iotexproject/ai-gateway-docs": "https://docs.iotex.ai",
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
    key = f"signals-v1:{audit_revision()}:{repo}:{config_path}"
    return CACHE / "audit-results" / f"{hashlib.sha256(key.encode()).hexdigest()}.json"



def fetch_url(url: str, accept: str | None = None, max_bytes: int = 65536) -> dict[str, Any]:
    headers = {"User-Agent": "MarginLeaderboard/1.0"}
    if accept:
        headers["Accept"] = accept
    try:
        request = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(request, timeout=14) as response:
            body = response.read(max_bytes)
            return {
                "status": int(response.status),
                "contentType": response.headers.get("content-type", ""),
                "body": body,
                "finalUrl": response.url,
            }
    except urllib.error.HTTPError as exc:
        return {"status": int(exc.code), "contentType": "", "body": b"", "finalUrl": url}
    except Exception:
        return {"status": 0, "contentType": "", "body": b"", "finalUrl": url}


def clean_markdown_response(result: dict[str, Any]) -> bool:
    if int(result.get("status") or 0) != 200 or len(result.get("body") or b"") < 20:
        return False
    content_type = str(result.get("contentType") or "").lower()
    if "text/html" in content_type or "application/json" in content_type:
        return False
    sample = bytes(result.get("body") or b"")[:4096].decode("utf-8", "ignore").strip().lower()
    if sample.startswith("<!doctype") or sample.startswith("<html"):
        return False
    # Embedded HTML/MDX tags are still markdown when the response is not an HTML
    # document. Full HTML/JavaScript shells are rejected by document markers.
    return not re.search(r"<(?:!doctype|html|head|body|script)\b", sample)


def endpoint_bases(docs_url: str) -> list[str]:
    parsed = urllib.parse.urlparse(docs_url)
    if not parsed.scheme or not parsed.netloc:
        return []
    origin = f"{parsed.scheme}://{parsed.netloc}/"
    bases: list[str] = []

    def add(value: str) -> None:
        if value not in bases:
            bases.append(value)

    add(origin)
    path = parsed.path.strip("/")
    if path:
        add(urllib.parse.urljoin(docs_url if docs_url.endswith("/") else docs_url + "/", ""))
        parent = "/".join(path.split("/")[:-1])
        add(origin + (parent + "/" if parent else ""))
    return bases


def probe_endpoint(docs_url: str, endpoint: str) -> dict[str, Any]:
    endpoint = endpoint.lstrip("/")
    best: dict[str, Any] = {"available": False, "status": 0, "url": "", "contentType": ""}
    for base in endpoint_bases(docs_url):
        url = urllib.parse.urljoin(base, endpoint)
        result = fetch_url(url)
        if not best["url"]:
            best = {"available": False, "status": result["status"], "url": url, "contentType": result["contentType"]}
        if clean_markdown_response(result):
            return {
                "available": True,
                "status": result["status"],
                "url": result["finalUrl"],
                "contentType": result["contentType"],
            }
    return best


def navigation_page_slugs(config: dict[str, Any]) -> list[str]:
    slugs: list[str] = []

    def add(value: str) -> None:
        value = value.strip().strip("/")
        if not value or value.startswith(("http://", "https://", "#", "mailto:")):
            return
        value = value.split("#", 1)[0].strip("/")
        if not value or value in slugs:
            return
        slugs.append(value)

    def walk(node: Any, in_pages: bool = False) -> None:
        if len(slugs) >= 12:
            return
        if isinstance(node, str):
            if in_pages:
                add(node)
            return
        if isinstance(node, list):
            for item in node:
                walk(item, in_pages)
            return
        if isinstance(node, dict):
            for key, value in node.items():
                walk(value, in_pages or key == "pages")

    walk(config.get("navigation"))
    return slugs


def raw_markdown_candidates(docs_url: str, config: dict[str, Any]) -> list[str]:
    candidates: list[str] = []

    def add(value: str) -> None:
        value = value.strip().strip("/")
        if not value:
            return
        value = re.sub(r"\.mdx?$", "", value, flags=re.IGNORECASE) + ".md"
        if value not in candidates:
            candidates.append(value)

    for slug in navigation_page_slugs(config)[:6]:
        add(slug)
    path = urllib.parse.urlparse(docs_url).path.strip("/")
    if path:
        add(path)
    for fallback in ("introduction", "index", "quickstart", "getting-started", "overview"):
        add(fallback)
    return candidates[:8]


def probe_accept_markdown(docs_url: str) -> dict[str, Any]:
    parsed = urllib.parse.urlparse(docs_url)
    urls: list[str] = []

    def add(value: str) -> None:
        if value not in urls:
            urls.append(value)

    add(docs_url)
    for base in endpoint_bases(docs_url):
        add(base)
    best: dict[str, Any] = {"available": False, "status": 0, "url": docs_url, "contentType": ""}
    for url in urls[:5]:
        result = fetch_url(url, accept="text/markdown")
        if not best["status"]:
            best = {"available": False, "status": result["status"], "url": url, "contentType": result["contentType"]}
        content_type = str(result.get("contentType") or "").lower()
        if clean_markdown_response(result) and ("markdown" in content_type or "text/plain" in content_type):
            return {
                "available": True,
                "status": result["status"],
                "url": result["finalUrl"],
                "contentType": result["contentType"],
            }
    if parsed.scheme:
        return best
    return {"available": False, "status": 0, "url": docs_url, "contentType": ""}


def surface_cache_path(docs_url: str, raw_candidates: list[str]) -> Path:
    key = "surface-v2:" + docs_url + ":" + ",".join(raw_candidates)
    return CACHE / "surface-results" / f"{hashlib.sha256(key.encode()).hexdigest()}.json"


def probe_agent_surface(docs_url: str, config: dict[str, Any]) -> dict[str, Any]:
    raw_candidates = raw_markdown_candidates(docs_url, config)
    cache_path = surface_cache_path(docs_url, raw_candidates)
    if cache_path.exists():
        return json.loads(cache_path.read_text())

    llms_txt = probe_endpoint(docs_url, "llms.txt")
    llms_full = probe_endpoint(docs_url, "llms-full.txt")
    agents_md = probe_endpoint(docs_url, "AGENTS.md")
    skill_md = probe_endpoint(docs_url, "skill.md")
    accept_markdown = probe_accept_markdown(docs_url)
    raw_markdown: dict[str, Any] = {"available": False, "status": 0, "url": "", "contentType": ""}
    for candidate in raw_candidates:
        raw_markdown = probe_endpoint(docs_url, candidate)
        if raw_markdown["available"]:
            break

    result = {
        "llmsTxt": bool(llms_txt["available"]),
        "llmsFullTxt": bool(llms_full["available"]),
        "agentsMd": bool(agents_md["available"]),
        "skillMd": bool(skill_md["available"]),
        "agentInstructions": bool(agents_md["available"] or skill_md["available"]),
        "acceptMarkdown": bool(accept_markdown["available"]),
        "rawMarkdown": bool(raw_markdown["available"]),
        "markdownSurface": bool(accept_markdown["available"] or raw_markdown["available"]),
        "rawMarkdownPath": raw_markdown["url"] if raw_markdown["available"] else "",
    }
    result["surfaceCount"] = sum(
        1
        for key in ("llmsTxt", "llmsFullTxt", "agentInstructions", "markdownSurface")
        if result[key]
    )
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(result))
    return result


def mdx_component_metrics(docs_dir: Path) -> dict[str, Any]:
    tag_pattern = re.compile(r"</?[A-Z][A-Za-z0-9]*(?:\s[^<>]*?)?/?>")
    fenced_code = re.compile(r"```.*?```", re.DOTALL)
    tag_count = 0
    tag_characters = 0
    markdown_characters = 0
    for path in docs_dir.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in {".md", ".mdx"}:
            continue
        try:
            text = path.read_text(errors="ignore")
        except Exception:
            continue
        text = fenced_code.sub("", text)
        markdown_characters += len(text)
        matches = tag_pattern.findall(text)
        tag_count += len(matches)
        tag_characters += sum(len(match) for match in matches)
    return {
        "jsxComponentCount": tag_count,
        "jsxComponentTagCharacters": tag_characters,
        "markdownCharacters": markdown_characters,
    }


def analyze_audit_signals(audit: dict[str, Any], docs_dir: Path) -> dict[str, Any]:
    files = audit.get("files") or []
    pages = [file for file in files if file.get("kind") == "page"] or files
    page_count = max(1, len(pages))
    total_page_tokens = sum(int((file.get("metrics") or {}).get("estimatedTokens") or 0) for file in pages)
    total_page_tokens = max(1, total_page_tokens)
    large_pages = [file for file in pages if int((file.get("metrics") or {}).get("estimatedTokens") or 0) > 2400]
    large_page_tokens = sum(int((file.get("metrics") or {}).get("estimatedTokens") or 0) for file in large_pages)

    def page_rule_count(rule: str) -> int:
        return sum(
            1
            for file in pages
            if any(finding.get("rule") == rule for finding in (file.get("findings") or []))
        )

    top_level_rules = {finding.get("rule") for finding in (audit.get("findings") or [])}
    component_metrics = mdx_component_metrics(docs_dir)
    summary = audit.get("summary") or {}
    words = max(1, int(summary.get("words") or 0))
    estimated_tokens = max(1, int(summary.get("estimatedTokens") or 0))
    duplicate_pages = page_rule_count("duplicate-paragraph")
    repeated_pages = page_rule_count("repeated-content")
    missing_description_pages = page_rule_count("missing-description")
    weak_description_pages = page_rule_count("weak-description")
    return {
        "largePages": len(large_pages),
        "largePagePct": round(100 * len(large_pages) / page_count, 1),
        "largePageTokenSharePct": round(100 * large_page_tokens / total_page_tokens, 1),
        "missingDescriptionPages": missing_description_pages,
        "missingDescriptionPct": round(100 * missing_description_pages / page_count, 1),
        "weakDescriptionPages": weak_description_pages,
        "weakDescriptionPct": round(100 * weak_description_pages / page_count, 1),
        "duplicateParagraphPages": duplicate_pages,
        "duplicateParagraphPct": round(100 * duplicate_pages / page_count, 1),
        "repeatedContentPages": repeated_pages,
        "repeatedContentPct": round(100 * repeated_pages / page_count, 1),
        "fillerPhrasesPerThousandWords": float(summary.get("fillerPhrasesPerThousandWords") or 0),
        "jsxComponentCount": int(component_metrics["jsxComponentCount"]),
        "jsxComponentsPerThousandWords": round(1000 * int(component_metrics["jsxComponentCount"]) / words, 1),
        "jsxTokenSharePct": round(100 * (int(component_metrics["jsxComponentTagCharacters"]) / 4) / estimated_tokens, 1),
        "missingSiteDescription": "missing-site-description" in top_level_rules,
        "weakSiteDescription": "weak-site-description" in top_level_rules,
        "missingAgentInstructions": "missing-agent-instructions" in top_level_rules,
        "missingTimestamps": "missing-timestamps" in top_level_rules,
        "missingContextualActions": "missing-contextual-actions" in top_level_rules,
    }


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
    audit_issues: list[str] = []
    seen_rules: set[str] = set()
    for finding in findings:
        rule = str(finding.get("rule") or "").strip()
        message = str(finding.get("message") or rule or "").strip()
        path = str(finding.get("path") or "").strip()
        if path and message:
            message = f"{path}: {message}"
        if message and rule not in seen_rules:
            audit_issues.append(message)
            seen_rules.add(rule)
        if len(audit_issues) == 3:
            break

    dimensions = audit.get("dimensions") or {}
    token_efficiency = float(dimensions.get("token-efficiency") or 0)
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
        "score": 0,
        "grade": "unscored",
        "marginAuditScore": round(float(audit.get("score") or 0), 1),
        "tokenWastePct": round(max(0.0, min(95.0, 100.0 - token_efficiency)), 1),
        "dimensions": {
            "tokenEfficiency": round(float(dimensions.get("token-efficiency") or 0), 1),
            "agentReadability": round(float(dimensions.get("agent-readability") or 0), 1),
            "metadata": round(float(dimensions.get("metadata") or 0), 1),
        },
        "staticSignals": analyze_audit_signals(audit, docs_dir),
        "agentSurface": probe_agent_surface(docs_url, config),
        "estimatedTokens": int(summary.get("estimatedTokens") or 0),
        "words": int(summary.get("words") or 0),
        "filesAudited": int(summary.get("filesAudited") or 0),
        "findings": int(summary.get("findings") or 0),
        "auditIssues": audit_issues,
        "topIssues": [],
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


def clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, value))


def surface_score(surface: dict[str, Any]) -> float:
    return float(
        (15 if surface.get("llmsTxt") else 0)
        + (25 if surface.get("llmsFullTxt") else 0)
        + (20 if surface.get("agentInstructions") else 0)
        + (40 if surface.get("markdownSurface") else 0)
    )


def static_penalties(row: dict[str, Any]) -> list[dict[str, Any]]:
    signals = row.get("staticSignals") or {}
    penalties: list[dict[str, Any]] = []

    def add(key: str, points: float, issue: str) -> None:
        if points > 0.05:
            penalties.append({"key": key, "points": round(points, 2), "issue": issue})

    token_waste = float(row.get("tokenWastePct") or 0)
    large_share = float(signals.get("largePageTokenSharePct") or 0)
    missing_desc = float(signals.get("missingDescriptionPct") or 0)
    weak_desc = float(signals.get("weakDescriptionPct") or 0)
    duplicate = float(signals.get("duplicateParagraphPct") or 0)
    repeated = float(signals.get("repeatedContentPct") or 0)
    jsx_density = float(signals.get("jsxComponentsPerThousandWords") or 0)
    filler = float(signals.get("fillerPhrasesPerThousandWords") or 0)

    add("token-waste", min(8.0, token_waste * 0.4), f"Margin estimates {token_waste:.1f}% token waste")
    add("large-pages", min(18.0, large_share * 0.18), f"{large_share:.1f}% of page tokens are in pages over 2,400 tokens")
    add("missing-descriptions", min(14.0, missing_desc * 0.14), f"{missing_desc:.1f}% of audited pages are missing frontmatter descriptions")
    add("weak-descriptions", min(4.0, weak_desc * 0.04), f"{weak_desc:.1f}% of audited pages have weak frontmatter descriptions")
    add("duplicate-paragraphs", min(10.0, duplicate * 0.10), f"{duplicate:.1f}% of audited pages contain duplicate paragraphs")
    add("repeated-content", min(5.0, repeated * 0.05), f"{repeated:.1f}% of audited pages repeat content verbatim")
    add("jsx-density", min(5.0, jsx_density * 0.10), f"{jsx_density:.1f} JSX/MDX component tags per 1,000 words")
    add("filler-language", min(3.0, filler * 1.5), f"{filler:.1f} filler phrases per 1,000 words")
    if signals.get("missingSiteDescription"):
        add("missing-site-description", 3.0, "Mintlify config is missing a top-level site description")
    elif signals.get("weakSiteDescription"):
        add("weak-site-description", 2.0, "Mintlify config has a weak top-level site description")
    if signals.get("missingAgentInstructions"):
        add("missing-agent-instructions", 4.0, "Mintlify config is missing markdown.instructions for agents")
    if signals.get("missingTimestamps"):
        add("missing-timestamps", 1.0, "Mintlify config does not expose timestamps")
    if signals.get("missingContextualActions"):
        add("missing-contextual-actions", 1.0, "Mintlify config does not expose contextual actions")
    return penalties


def surface_gaps(surface: dict[str, Any]) -> list[dict[str, Any]]:
    gaps: list[dict[str, Any]] = []
    if not surface.get("llmsFullTxt"):
        gaps.append({"key": "missing-llms-full", "points": 25.0, "issue": "Live docs do not expose a clean /llms-full.txt"})
    if not surface.get("markdownSurface"):
        gaps.append({"key": "missing-markdown-surface", "points": 40.0, "issue": "Neither raw .md endpoints nor Accept: text/markdown returned clean markdown"})
    if not surface.get("agentInstructions"):
        gaps.append({"key": "missing-live-agent-instructions", "points": 20.0, "issue": "Live docs do not expose AGENTS.md or skill.md"})
    if not surface.get("llmsTxt"):
        gaps.append({"key": "missing-llms", "points": 15.0, "issue": "Live docs do not expose a clean /llms.txt"})
    return gaps


def apply_composite_scoring(row: dict[str, Any]) -> dict[str, Any]:
    row = dict(row)
    penalties = static_penalties(row)
    static_penalty_total = sum(item["points"] for item in penalties)
    static_score = clamp(float(row.get("marginAuditScore") or 0) - static_penalty_total)
    surface_value = surface_score(row.get("agentSurface") or {})
    score = round(0.6 * static_score + 0.4 * surface_value, 1)

    signals = row.get("staticSignals") or {}
    surface = row.get("agentSurface") or {}
    a_eligible = (
        float(row.get("tokenWastePct") or 0) < 10
        and float(signals.get("missingDescriptionPct") or 0) <= 2
        and float(signals.get("largePageTokenSharePct") or 0) <= 25
        and float(signals.get("duplicateParagraphPct") or 0) <= 15
        and bool(surface.get("llmsFullTxt"))
        and bool(surface.get("markdownSurface"))
    )
    numeric_grade = "A" if score >= 90 else "B" if score >= 80 else "C" if score >= 70 else "D" if score >= 55 else "F"
    grade = numeric_grade
    if numeric_grade == "A" and not a_eligible:
        grade = "B"

    issue_candidates = penalties + surface_gaps(surface)
    issue_candidates.sort(key=lambda item: -float(item["points"]))
    issues: list[str] = []
    for item in issue_candidates:
        issue = str(item.get("issue") or "").strip()
        if issue and issue not in issues:
            issues.append(issue)
        if len(issues) == 3:
            break
    if not issues:
        issues = list(row.get("auditIssues") or [])[:3]

    row["score"] = score
    row["grade"] = grade
    row["topIssues"] = issues
    row["scoreBreakdown"] = {
        "marginAuditScore": round(float(row.get("marginAuditScore") or 0), 1),
        "staticScore": round(static_score, 1),
        "surfaceScore": round(surface_value, 1),
        "staticPenaltyTotal": round(static_penalty_total, 1),
        "overallFormula": "0.60 × static source quality + 0.40 × live agent surface",
        "aEligible": a_eligible,
        "gradeCapApplied": numeric_grade == "A" and grade != "A",
        "penalties": [{"key": item["key"], "points": item["points"]} for item in penalties],
    }
    return row


def write_outputs(rows: list[dict[str, Any]], failures: list[dict[str, Any]], limit: int) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    rows = [
        apply_composite_scoring(row)
        for row in rows
        if row["repo"] not in DENYLIST and "github.com" not in urllib.parse.urlparse(row["docsUrl"]).netloc
    ]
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
            "source": "Public org-owned GitHub repositories containing Mintlify mint.json/docs.json configuration; obvious forks, templates, demos, archived docs, student projects, toy repositories, and rows without a verified non-GitHub docs URL were excluded on a best-effort basis",
            "scoring": "Composite of Margin audit CLI source signals and deterministic live agent-surface probes; no Vercel is-agentic metric and no model judgment",
            "marginAuditRevision": audit_revision(),
            "overallScore": "0.60 × static source quality + 0.40 × live agent surface. Static quality starts at the Margin audit score, then deducts observed token waste (40% of waste %, cap 8), oversized-page token share (0.18 × share %, cap 18), missing descriptions (0.14 × page %, cap 14), weak descriptions (0.04 × page %, cap 4), duplicate paragraphs (0.10 × page %, cap 10), repeated content (0.05 × page %, cap 5), JSX/MDX tag density (uppercase component tags outside fenced code, 0.10 × tags per 1,000 words, cap 5), filler language (1.5 × phrases per 1,000 words, cap 3), and fixed config gaps: missing/weak site description 3/2, missing markdown.instructions 4, missing timestamps 1, missing contextual actions 1.",
            "liveAgentSurface": "Live surface score /100: clean /llms.txt 15, clean /llms-full.txt 25, clean AGENTS.md or skill.md 20, and clean markdown delivery through either raw .md endpoints or Accept: text/markdown 40. HTML, JavaScript shells, JSON, and non-200 responses do not count.",
            "gradeBands": "Numeric bands: A 90+, B 80+, C 70+, D 55+, F below 55. A also requires <10% token waste, <=2% pages missing descriptions, <=25% of page tokens in oversized pages, <=15% pages with duplicate paragraphs, clean /llms-full.txt, and clean markdown delivery; otherwise the grade is capped at B.",
            "tokenWastePct": "Estimated as 100 - Margin token-efficiency score; directional, not tokenizer-exact",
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
                        print(f"[{len(rows)}/{args.limit}] {result['repo']} score={apply_composite_scoring(result)['score']}")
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
