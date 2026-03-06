# Line of Enquiry 2: SWE-agent ACI design and effectiveness

## JSON Findings

```json
{
  "sub_question": "SWE-agent: What is the Agent-Computer Interface (ACI) design, how does its system prompt structure tasks, and what makes it effective at SWE-bench?",
  "confidence": "high",
  "satisfactorily_explored": "yes",
  "findings": [
    {
      "finding": "The Agent-Computer Interface (ACI) is a purpose-built set of tools and interaction formats designed for LLM ergonomics rather than human ergonomics. The core insight is that LM agents are a new category of end users with distinct needs, and custom interfaces substantially improve performance without modifying model weights.",
      "sources": ["arxiv.org/abs/2405.15793", "github.com/SWE-agent/SWE-agent/blob/main/docs/background/aci.md"]
    },
    {
      "finding": "Four key ACI design features: (1) syntax validation via automatic linting on edits, rejecting syntactically invalid changes; (2) optimized file viewing showing ~100 lines per turn with line numbers, scrolling, and search; (3) efficient directory searching that lists only matching filenames rather than full context; (4) explicit feedback for empty outputs ('Your command ran successfully and did not produce any output').",
      "sources": ["swe-agent.com/1.0/background/aci/", "github.com/SWE-agent/SWE-agent/blob/main/docs/background/aci.md"]
    },
    {
      "finding": "Ablation study on 300 SWE-bench Lite instances showed: removing the custom edit command causes a 7.7 percentage point drop; removing linting causes a 3.0 percentage point drop; the full ACI solves 10.7 percentage points more than a baseline shell-only agent. SWE-agent achieved 12.5% pass@1 on SWE-bench (vs 3.8% prior SOTA) and 87.7% on HumanEvalFix.",
      "sources": ["arxiv.org/abs/2405.15793", "emergentmind.com/topics/swe-agent-scaffold"]
    },
    {
      "finding": "The system prompt uses a structured five-step workflow: (1) find and read relevant code, (2) create and execute a reproduction script to confirm the error, (3) edit source code to resolve the issue, (4) rerun the reproduction script to verify the fix, (5) consider edge cases. The system_template establishes the agent as 'a helpful assistant that can interact with a computer to solve tasks.' The instance_template provides repository context, PR description, and the directive to make 'minimal changes to non-tests files.'",
      "sources": ["github.com/princeton-nlp/SWE-agent/blob/main/config/default.yaml", "swe-agent.com/latest/config/config/"]
    },
    {
      "finding": "The action space generates atomic {thought, command} pairs per step. Custom commands include find_file, search_file, search_dir (concise output, max ~50 hits), open (with line-number-annotated window), scroll_up/scroll_down, edit (line-range targeted with lint validation), and submit. A state_command runs after every action to extract current open file and working directory for prompt templates.",
      "sources": ["swe-agent.com/latest/config/tools/", "emergentmind.com/topics/swe-agent-scaffold"]
    },
    {
      "finding": "History management preserves only the 5 most recent action-observation pairs to prevent token overflow. Environment variables disable pagers (PAGER=cat, GIT_PAGER=cat) and progress bars to keep output clean. Format errors allow up to 2 retries before episode termination. The next_step_template and next_step_no_output_template provide structured observation formatting.",
      "sources": ["swe-agent.com/latest/config/templates/", "emergentmind.com/topics/swe-agent-scaffold"]
    },
    {
      "finding": "Trajectory analysis reveals: failed trajectories are 12.6-18.5% longer than successful ones. File-level fault localization reaches 95.9% accuracy on successes and 81.4% on failures, but function-level accuracy is only 33.5% -- success depends on approximate rather than exact code modifications. 51.7% of trajectories contain at least one failed edit (caught by linting). Anti-patterns include repetitive non-adaptive cycles and fix generation without intermediate testing.",
      "sources": ["arxiv.org/html/2511.00197v1", "arxiv.org/abs/2405.15793"]
    },
    {
      "finding": "The successor mini-swe-agent achieves >74% on SWE-bench Verified in ~100 lines by dropping custom tools entirely and using only bash with subprocess.run. This suggests that as models improve, elaborate ACI scaffolding becomes less necessary -- the key insight shifts from tool engineering to leveraging model capability. However, the original ACI principles (structured feedback, error guardrails, constrained outputs) remain influential in how all modern coding agents design their tool interfaces.",
      "sources": ["github.com/SWE-agent/mini-swe-agent"]
    }
  ],
  "gaps": [
    "Could not access the full NeurIPS PDF to extract all ablation numbers (e.g., impact of removing search commands specifically)",
    "Limited access to the exact prompt template text beyond summaries -- the default.yaml on GitHub provided structure but not verbatim multi-line templates",
    "The paper's analysis of per-category performance (by repository, difficulty, issue type) was not fully accessible"
  ]
}
```

## Findings (prose)

The Agent-Computer Interface (ACI) is the central contribution of the SWE-agent paper (Yang et al., NeurIPS 2024). The key insight is that LLM agents constitute a fundamentally new class of computer users with different needs from humans. Where a human developer might comfortably use `grep`, `vim`, and raw shell commands, an LLM struggles with unbounded output, ambiguous feedback, and context window limitations. The ACI addresses this by providing a curated set of commands -- `open`, `scroll_up`, `scroll_down`, `edit`, `search_file`, `search_dir`, `find_file`, `create`, and `submit` -- each designed to produce compact, structured, unambiguous output. The file viewer, for instance, displays exactly ~100 lines at a time with line numbers and ellipsis markers for unseen content, replacing the overwhelming output of `cat` on large files ([arxiv.org/abs/2405.15793](https://arxiv.org/abs/2405.15793), [swe-agent.com/1.0/background/aci](https://swe-agent.com/1.0/background/aci/)).

The four evidence-based ACI design features are: (1) automatic syntax validation via linting on every edit, which rejects invalid changes before they propagate; (2) an optimized file viewer with windowed display, scrolling, and in-file search; (3) directory search commands that output only matching filenames rather than verbose context blocks; and (4) explicit confirmation messages when commands produce no output, preventing the agent from misinterpreting silence as failure. An ablation study on 300 SWE-bench Lite instances quantified the impact: removing the custom edit command dropped performance by 7.7 percentage points, removing linting dropped it by 3.0 points, and the full ACI solved 10.7 percentage points more than a shell-only baseline. The complete system achieved 12.5% pass@1 on the full SWE-bench test set, a 3.3x improvement over the prior non-interactive SOTA of 3.8% ([arxiv.org/abs/2405.15793](https://arxiv.org/abs/2405.15793), [emergentmind.com/topics/swe-agent-scaffold](https://www.emergentmind.com/topics/swe-agent-scaffold)).

The system prompt is structured around a five-step problem-solving workflow embedded in the `instance_template`: (1) find and read code relevant to the issue, (2) create and execute a reproduction script to confirm the bug, (3) edit source code to resolve the issue, (4) rerun the reproduction script to verify the fix, and (5) consider edge cases. The `system_template` establishes the agent as "a helpful assistant that can interact with a computer to solve tasks," while the instance template provides repository context, the PR/issue description, and the directive to make "minimal changes to non-tests files." This structured framing is critical -- it prevents the agent from attempting overly broad refactors and anchors it to a verify-before-submit discipline ([github.com/princeton-nlp/SWE-agent config/default.yaml](https://github.com/princeton-nlp/SWE-agent/blob/main/config/default.yaml), [swe-agent.com/latest/config/config](https://swe-agent.com/latest/config/config/)).

The agent loop generates atomic `{thought, command}` pairs at each step. A `state_command` runs after every action to extract the current open file and working directory, which are injected into prompt templates as variables. History management is aggressive: only the 5 most recent action-observation pairs are preserved in context, preventing token overflow while enabling in-context learning from recent steps. Environment variables are set to disable pagers (`PAGER=cat`), progress bars, and other interactive UI elements that would confuse the model. Format errors (malformed responses) allow up to 2 retries before episode termination, and the erroneous turn is removed from history upon recovery ([swe-agent.com/latest/config/templates](https://swe-agent.com/latest/config/templates/), [emergentmind.com/topics/swe-agent-scaffold](https://www.emergentmind.com/topics/swe-agent-scaffold)).

Error recovery through linting is one of the most impactful design choices. When the agent issues an `edit` command, the system automatically runs a linter on the result. If syntax errors are detected, the edit is rejected and the agent receives structured error feedback, preventing cascading failures. Trajectory analysis from a study of 2,294 task instances found that 51.7% of SWE-agent trajectories contain at least one failed edit caught by linting -- meaning without this guardrail, over half of all attempts would propagate syntax errors into subsequent reasoning steps. The guardrail mechanism exemplifies a broader principle: rather than hoping the model will self-correct, the ACI enforces correctness constraints at the interface level ([arxiv.org/html/2511.00197v1](https://arxiv.org/html/2511.00197v1), [arxiv.org/abs/2405.15793](https://arxiv.org/abs/2405.15793)).

Trajectory analysis reveals clear patterns distinguishing success from failure. Failed trajectories are 12.6% longer on SWE-bench Lite and 18.5% longer on Verified, but the differences are modest compared to other agent frameworks, suggesting SWE-agent's incremental approach reduces catastrophic failures. File-level fault localization is strong even in failures (81.4% accuracy), but function-level accuracy is only 33.5% -- indicating that success depends more on approximate localization and iterative refinement than on precisely identifying the exact function to modify. Anti-patterns in failed trajectories include repetitive non-adaptive cycles (trying the same approach without variation), generating fixes without intermediate testing, and regressions from misunderstanding configuration requirements. Successful trajectories balance exploration, explanation, fix generation, and testing in a productive cycle ([arxiv.org/html/2511.00197v1](https://arxiv.org/html/2511.00197v1)).

A notable development is mini-swe-agent, the official successor, which achieves over 74% on SWE-bench Verified in approximately 100 lines of code -- by dropping all custom tools and using only bash via `subprocess.run`. This dramatic simplification suggests that as LLMs improve, the elaborate ACI scaffolding that was critical in 2024 becomes less necessary. However, the underlying principles remain deeply influential: every modern coding agent (Claude Code, Cursor, Codex) incorporates structured feedback, error guardrails, constrained output formatting, and explicit confirmation messages -- the DNA of the ACI concept, even when not using SWE-agent's specific tool implementations ([github.com/SWE-agent/mini-swe-agent](https://github.com/SWE-agent/mini-swe-agent)).

## Sources

### All Sources Accessed
| # | URL | Title | Tier | Useful? |
|---|-----|-------|------|---------|
| 1 | https://arxiv.org/abs/2405.15793 | SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering | Tier 1 | Yes |
| 2 | https://github.com/SWE-agent/SWE-agent/blob/main/docs/background/aci.md | ACI Background Documentation | Tier 1 | Yes |
| 3 | https://swe-agent.com/1.0/background/aci/ | Agent Tools - SWE-agent Documentation | Tier 1 | Yes |
| 4 | https://swe-agent.com/latest/config/config/ | Config Files - SWE-agent Documentation | Tier 1 | Yes |
| 5 | https://swe-agent.com/latest/config/templates/ | Templates - SWE-agent Documentation | Tier 1 | Yes |
| 6 | https://swe-agent.com/latest/config/tools/ | Tools - SWE-agent Documentation | Tier 1 | Yes |
| 7 | https://github.com/princeton-nlp/SWE-agent/blob/main/config/default.yaml | Default Configuration YAML | Tier 1 | Yes |
| 8 | https://github.com/SWE-agent/mini-swe-agent | Mini-SWE-agent Repository | Tier 1 | Yes |
| 9 | https://proceedings.neurips.cc/paper_files/paper/2024/file/5a7c947568c1b1328ccc5230172e1e7c-Paper-Conference.pdf | NeurIPS 2024 Conference Paper (PDF inaccessible) | Tier 1 | No |
| 10 | https://www.emergentmind.com/topics/swe-agent-scaffold | SWE-Agent Scaffold: Autonomous Software Engineering | Tier 2 | Yes |
| 11 | https://www.emergentmind.com/topics/swe-agent-frameworks | SWE-Agent Frameworks Overview | Tier 2 | Yes |
| 12 | https://arxiv.org/html/2511.00197v1 | Understanding Code Agent Behaviour: Trajectory Analysis | Tier 1 | Yes |
| 13 | https://www.dbreunig.com/2026/02/10/system-prompts-define-the-agent-as-much-as-the-model.html | How System Prompts Define Agent Behavior | Tier 2 | No (403) |
| 14 | https://machine-learning-made-simple.medium.com/how-swe-agent-uses-large-language-models-and-agent-computer-interfaces-to-improve-software-c2bccc107673 | How SWE-Agent uses LLMs and ACIs | Tier 3 | No (403) |
| 15 | https://medium.com/@prdeepak.babu/thinking-out-loud-on-swe-agent-agent-computer-interfaces-2cbb3baa9b27 | Thinking Out Loud on SWE-Agent | Tier 3 | No (403) |

### Sources Cited in Findings
| # | URL | Title | Key Contribution |
|---|-----|-------|-----------------|
| 1 | https://arxiv.org/abs/2405.15793 | SWE-agent Paper (NeurIPS 2024) | Core ACI concept, ablation study results, performance numbers |
| 2 | https://github.com/SWE-agent/SWE-agent/blob/main/docs/background/aci.md | ACI Background Docs | Four key design features, design philosophy |
| 3 | https://swe-agent.com/1.0/background/aci/ | ACI Documentation | Design principles, feature descriptions |
| 4 | https://github.com/princeton-nlp/SWE-agent/blob/main/config/default.yaml | Default Config | System/instance templates, five-step workflow, tool configuration |
| 5 | https://swe-agent.com/latest/config/config/ | Config Documentation | Template variables, state_command, env_variables |
| 6 | https://swe-agent.com/latest/config/templates/ | Templates Documentation | Format error handling, next_step templates |
| 7 | https://swe-agent.com/latest/config/tools/ | Tools Documentation | Tool bundle structure, state command, tool categories |
| 8 | https://www.emergentmind.com/topics/swe-agent-scaffold | Scaffold Analysis | Performance metrics, history management, design effectiveness |
| 9 | https://arxiv.org/html/2511.00197v1 | Trajectory Analysis Paper | Success/failure patterns, localization accuracy, anti-patterns |
| 10 | https://github.com/SWE-agent/mini-swe-agent | Mini-SWE-agent | Successor design, simplified architecture, 74% SWE-bench Verified |

## Evaluation

**Confidence**: high
**Satisfactorily Explored**: yes
**Reasoning**: The ACI concept, its design principles, ablation results, system prompt structure, and trajectory analysis are well-documented across multiple Tier 1 sources (the paper, official docs, GitHub repos) and corroborated by independent analyses. The main gap is not having the full verbatim prompt templates, but the structural elements and their rationale are clear.

### Further Research Needed
- Exact verbatim text of the system_template and instance_template prompts (the default.yaml on GitHub has them but was only partially extractable)
- Per-ablation-condition numbers beyond edit and linting (e.g., impact of removing search commands specifically, impact of window size changes)
- Comparison of SWE-agent's ACI to OpenHands/OpenDevin's approach -- both tackle similar problems with different interface philosophies
