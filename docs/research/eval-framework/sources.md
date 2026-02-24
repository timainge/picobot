# Sources: Evaluation Framework for AI Agent Capabilities

**Date**: 2026-02-22

---

## Benchmark Surveys and Guides

- [Best AI Agent Evaluation Benchmarks: 2025 Complete Guide](https://o-mega.ai/articles/the-best-ai-agent-evals-and-benchmarks-full-2025-guide) -- Comprehensive guide covering all major agent benchmarks with performance data and complexity gradients.
- [AI Agent Benchmark Compendium](https://github.com/philschmid/ai-agent-benchmark-compendium) -- Compendium of 50+ benchmarks categorized by function calling, tool use, coding, and computer interaction.
- [10 AI Agent Benchmarks](https://www.evidentlyai.com/blog/ai-agent-benchmarks) -- Overview of 10 key benchmarks with task types, scoring methods, and performance patterns.
- [2025-2026 AI Computer-Use Benchmarks and Top AI Agents Guide](https://o-mega.ai/articles/the-2025-2026-guide-to-ai-computer-use-benchmarks-and-top-ai-agents) -- Focus on computer use benchmarks (CUB, OSWorld, WebArena) with current performance data.
- [Evaluation and Benchmarking of LLM Agents: A Survey](https://arxiv.org/html/2507.21504v1) -- Academic survey covering evaluation methodologies and benchmarking approaches.
- [Beyond Accuracy: A Multi-Dimensional Framework for Evaluating Enterprise Agentic AI Systems](https://arxiv.org/html/2511.14136v1) -- Enterprise-focused evaluation framework with CLASSic dimensions (Cost, Latency, Accuracy, Stability, Security).

## Specific Benchmarks

- [GAIA: A Benchmark for General AI Assistants](https://arxiv.org/pdf/2311.12983) -- Original GAIA paper with 466 tasks across 3 difficulty levels.
- [GAIA Benchmark Overview](https://arduin.io/blog/gaia-overview/) -- Detailed breakdown of GAIA task levels and scoring.
- [GAIA Leaderboard](https://hal.cs.princeton.edu/gaia) -- Current leaderboard results.
- [GAIA Dataset (Hugging Face)](https://huggingface.co/datasets/gaia-benchmark/GAIA) -- Dataset download and documentation.
- [SWE-bench Evaluation Guide](https://www.swebench.com/SWE-bench/guides/evaluation/) -- Evaluation methodology for SWE-bench.
- [SWE-bench Verified Dataset](https://huggingface.co/datasets/SWE-bench/SWE-bench_Verified) -- Verified subset of SWE-bench.
- [WebArena Verified](https://github.com/ServiceNow/webarena-verified) -- Verified version with structured JSON schema for deterministic scoring.
- [WebArena Verified Quick Start](https://servicenow.github.io/webarena-verified/) -- Setup and task format documentation.
- [Inspect Evals](https://inspect.aisi.org.uk/evals/) -- UK AISI's collection of 100+ pre-built evaluations.
- [Inspect AI Framework](https://inspect.aisi.org.uk/) -- Open-source Python framework for building and running LLM evaluations.

## Agent Eval Best Practices

- [Demystifying Evals for AI Agents (Anthropic)](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents) -- Anthropic's guide to task design, grader types, pass@k/pass^k metrics, and practical framework advice.
- [Beyond Task Completion: An Assessment Framework for Evaluating Agentic AI Systems](https://arxiv.org/html/2512.12791v1) -- Four-pillar evaluation framework (LLM, Memory, Tools, Environment).
- [Evaluating AI Agents: Real-World Lessons from Building Agentic Systems at Amazon](https://aws.amazon.com/blogs/machine-learning/evaluating-ai-agents-real-world-lessons-from-building-agentic-systems-at-amazon/) -- Enterprise evaluation lessons from Amazon.
- [Evaluating AI Agents in 2025: A Practical Guide](https://www.turingcollege.com/blog/evaluating-ai-agents-practical-guide) -- Practical guide with evaluation strategies.
- [Evaluating AI Agents in 2025 (Adaline Labs)](https://labs.adaline.ai/p/evaluating-ai-agents-in-2025) -- Agent evaluation methodology overview.
- [Agent Evaluation: How to Test and Measure Agentic AI Performance](https://machinelearningmastery.com/agent-evaluation-how-to-test-and-measure-agentic-ai-performance/) -- Testing and measurement strategies.

## Evaluation Metrics

- [AI Agent Evaluation: Comprehensive Framework for Measuring Agent Performance](https://www.lxt.ai/blog/ai-agent-evaluation/) -- Three-layer evaluation framework (system efficiency, session outcomes, node precision).
- [AI Evaluation Metrics 2026](https://masterofcode.com/blog/ai-agent-evaluation) -- Current evaluation metrics tested by conversation experts.
- [Evaluating Agentic AI Systems: Frameworks, Metrics, and Best Practices](https://www.getmaxim.ai/articles/evaluating-agentic-ai-systems-frameworks-metrics-and-best-practices/) -- Metrics including token efficiency, cost, and tool call accuracy.
- [Evaluating Agentic Workflows: The Essential Metrics That Matter](https://www.getmaxim.ai/articles/evaluating-agentic-workflows-the-essential-metrics-that-matter/) -- Workflow-level metrics for agentic systems.
- [AI Agent Evaluation: Metrics, Strategies, and Best Practices](https://www.getmaxim.ai/articles/ai-agent-evaluation-metrics-strategies-and-best-practices/) -- Comprehensive metrics guide.
- [How to Evaluate Agentic AI Pipelines (Stack AI)](https://www.stack-ai.com/blog/how-to-evaluate-agentic-ai-pipelines-metrics-frameworks-and-real-world-examples) -- Pipeline evaluation with real-world examples.

## LLM-as-Judge

- [LLM-as-a-Judge: A Complete Guide to Using LLMs for Evaluations](https://www.evidentlyai.com/llm-guide/llm-as-a-judge) -- Technical implementation guide covering scoring approaches, rubric design, calibration, and bias mitigation.
- [LLM-as-Judge Done Right: Calibrating, Guarding, and Debiasing](https://kinde.com/learn/ai-for-software-engineering/best-practice/llm-as-a-judge-done-right-calibrating-guarding-debiasing-your-evaluators/) -- Calibration and debiasing strategies.
- [LLM-As-Judge: 7 Best Practices and Evaluation Templates](https://www.montecarlodata.com/blog-llm-as-judge/) -- Practical best practices with templates.
- [G-Eval: The Definitive Guide](https://www.confident-ai.com/blog/g-eval-the-definitive-guide) -- G-Eval framework for chain-of-thought evaluation.
- [LLM-as-a-Judge: A Practical Guide (Towards Data Science)](https://towardsdatascience.com/llm-as-a-judge-a-practical-guide/) -- Implementation patterns and bias mitigation.
- [LLM as a Judge: A Practical, Reliable Path to Evaluating AI Systems at Scale](https://www.getmaxim.ai/articles/llm-as-a-judge-a-practical-reliable-path-to-evaluating-ai-systems-at-scale/) -- Scaling LLM judge systems.
- [The LLM-as-a-Judge Paradigm (Comet)](https://www.comet.com/site/blog/llm-as-a-judge/) -- Building reliable, scalable evaluation.
- [F.A.Q on LLM Judges: 7 Questions We Often Get](https://www.evidentlyai.com/blog/llm-judges-faq) -- Common questions and answers about LLM judges.
- [When AIs Judge AIs: The Rise of Agent-as-a-Judge](https://arxiv.org/html/2508.02994v1) -- Agent-as-judge vs LLM-as-judge cost/quality tradeoffs.
- [LLM-as-a-Judge Evaluation (Emergent Mind)](https://www.emergentmind.com/topics/llm-as-a-judge-evaluations) -- Topic overview with recent research.
- [LLM-as-a-Judge / Autoraters (Aman's AI Journal)](https://aman.ai/primers/ai/LLM-as-a-judge/) -- Primer covering inter-rater reliability metrics.
- [LLM as a Judge (Arize)](https://arize.com/llm-as-a-judge/) -- Pre-built evaluators and implementation patterns.

## CI/CD Integration

- [Best AI Evals Tools for CI/CD in 2025 (Braintrust)](https://www.braintrust.dev/articles/best-ai-evals-tools-cicd-2025) -- Comparison of CI/CD eval tools (Braintrust, Promptfoo, Arize Phoenix, Langfuse, LangSmith).
- [AI Agents in CI/CD Pipelines for Continuous Quality (Mabl)](https://www.mabl.com/blog/ai-agents-cicd-pipelines-continuous-quality) -- CI/CD integration patterns.
- [Observing and Evaluating AI Agentic Workflows with Strands and Arize](https://aws.amazon.com/blogs/machine-learning/observing-and-evaluating-ai-agentic-workflows-with-strands-agents-sdk-and-arize-ax/) -- AWS agentic workflow observability.
- [Top 5 Tools to Evaluate and Observe AI Agents in 2025](https://www.getmaxim.ai/articles/top-5-tools-to-evaluate-and-observe-ai-agents-in-2025/) -- Tool comparison (Maxim AI, Langfuse, Arize, Galileo, LangSmith).
- [AI Agent Monitoring: Best Practices, Tools, and Metrics for 2026](https://uptimerobot.com/knowledge-hub/monitoring/ai-agent-monitoring-best-practices-tools-and-metrics/) -- Production monitoring best practices.

## Pass@k Metrics and Statistical Methods

- [Pass@K Evaluation Metric (Emergent Mind)](https://www.emergentmind.com/topics/pass-k-objective) -- Explanation of pass@k computation.
- [Pass@k Metrics in Generative Systems](https://www.emergentmind.com/topics/pass-k-metrics) -- Metric design for generative systems.
- [Don't Pass@k: A Bayesian Framework for LLM Evaluation](https://arxiv.org/pdf/2510.04265) -- Bayesian alternative providing more stable rankings.
- [Pass@K Metric for RLVR](https://arxiv.org/pdf/2511.16231) -- Analysis of pass@k as diagnostic tool vs objective.
- [A Strategic Field Guide for Generative AI and Agent Evaluation](https://medium.com/@vfcarida/a-strategic-field-guide-for-generative-ai-and-agent-evaluation-techniques-metrics-and-maturity-e425b394181e) -- Comprehensive evaluation field guide.

## Pitfalls and Limitations

- [Gaming the System: Goodhart's Law Exemplified in AI Leaderboard Controversy](https://blog.collinear.ai/p/gaming-the-system-goodharts-law-exemplified-in-ai-leaderboard-controversy) -- Real-world example of Goodhart's law in LMSYS Arena.
- [The Paradox of AI Benchmarks: Challenges in Evaluation](https://thesequence.substack.com/p/the-sequence-opinion-750-the-paradox) -- Systemic issues in AI benchmarking.
- [Can We Trust AI Benchmarks? An Interdisciplinary Review](https://arxiv.org/html/2502.06559v1) -- Academic review of benchmark trustworthiness.
- [Closing the Eval-Deployment Gap in AI Systems](https://medium.com/@adnanmasood/closing-the-eval-deployment-gap-in-ai-systems-discrepancy-between-benchmark-performance-and-d27c33361b93) -- Gap between benchmark scores and real-world performance.
- [Measuring Goodhart's Law (OpenAI)](https://openai.com/index/measuring-goodharts-law/) -- OpenAI's analysis of Goodhart effects in RLHF.
- [AI Systems Are Great at Tests. But How Do They Perform in Real Life?](https://theconversation.com/ai-systems-are-great-at-tests-but-how-do-they-perform-in-real-life-260176) -- Analysis of benchmark-to-deployment gap.
- [Why Your Multi-Agent System is Failing: The 17x Error Trap](https://towardsdatascience.com/why-your-multi-agent-system-is-failing-escaping-the-17x-error-trap-of-the-bag-of-agents/) -- Multi-agent coordination failure modes.

## Evaluation Frameworks and Tools

- [Inspect AI (GitHub)](https://github.com/UKGovernmentBEIS/inspect_evals) -- UK AISI's open-source eval framework with 100+ evaluations.
- [EleutherAI LM Evaluation Harness](https://github.com/EleutherAI/lm-evaluation-harness) -- Few-shot evaluation framework for language models.
- [AI Agent Eval Harness](https://github.com/najeed/ai-agent-eval-harness) -- Open-source rules-based framework for evaluating AI agent performance.
- [OpenAI Evals](https://evals.openai.com/) -- OpenAI's evaluation platform.
- [Braintrust](https://www.braintrust.dev/blog/evaluating-agents) -- Agent evaluation with CI/CD integration.
- [Bloom: Open Source Tool for Automated Behavioral Evaluations (Anthropic)](https://alignment.anthropic.com/2025/bloom-auto-evals/) -- Automated behavioral evaluation tool.

## Task Complexity and Performance Analysis

- [AI Agent Performance: Success Rates and ROI in 2026](https://research.aimultiple.com/ai-agent-performance/) -- Performance data and ROI analysis.
- [AI Agentic Programming: A Survey of Techniques, Challenges, and Opportunities](https://arxiv.org/html/2508.11126v1) -- Survey of agentic programming approaches.
- [Measuring the Performance of Models on Real-World Tasks (OpenAI)](https://openai.com/index/gdpval/) -- OpenAI's approach to real-world task evaluation.
- [LLM Agent Benchmark on Real-World Enterprise Tasks (Aisera)](https://aisera.com/ai-agents-evaluation/) -- Enterprise task benchmark results.
