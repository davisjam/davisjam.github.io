---
layout: single
title: "Undergraduate researchers in my lab"
permalink: /undergraduate-research/
author_profile: true
---

<!-- Enumerative sections on this page are GENERATED from the davis-web
     canonical records by generators/generate_vip_page.py.
     Edit the narrative in data/vip.yaml, or the facts in data/*.yaml.
     Hand edits here will be overwritten. -->

Much of my group's undergraduate research runs through [VIP@Purdue](https://www.purdue.edu/vip/), the Vertically Integrated Projects program. Students join a team for a semester or more, work alongside graduate students on a live research question, and write a report at the end of each term. Teams are vertically integrated by design: a first-year student and a senior work on the same problem, and the senior is usually the one explaining it.

The reports below are the students' own. They are posted as submitted, because the point of the programme is that undergraduates do real research and produce real artifacts -- several of these teams carried their work into peer-reviewed publications, listed alongside the semester they grew from.

## Fall 2026

<div class="vip-grid" markdown="0">
  <div class="vip-card">
    <a class="vip-card__thumb" href="{{ site.url }}{{ site.baseurl }}/files/vip/fall-2026/EmbedEval_Final_Report_Fall_2026.pdf">
      <img src="{{ site.url }}{{ site.baseurl }}/files/vip/thumbs/EmbedEval_Final_Report_Fall_2026.png"
           alt="First page of the report: EmbedEval: Benchmarking Coding Agents on Real-World RTOS Software Engineering Tasks" loading="lazy">
    </a>
    <h3 class="vip-card__title">EmbedEval: Benchmarking Coding Agents on Real-World RTOS Software Engineering Tasks</h3>
    <p class="vip-card__roster">Devesh Maheshwari, Alex Zhang.</p>
    <p class="vip-card__deck">EmbedEval is a benchmark for evaluating AI coding agents on real-world software engineering tasks in real-time operating systems (RTOSs). Built from merged pull requests across five open-source RTOS repositories (Zephyr, RIOT, Apache NuttX, Apache Mynewt, and Contiki-NG), it contains 520 validated tasks with reproducible simulation and emulation environments, hidden grading tests, and verified problem statements. We evaluated four open-weight language models on 220 tasks using Purdue's SPARK computing cluster, observing resolution rates between 41.4% and 60.0%, consistently below their published SWE-bench Verified results. EmbedEval provides a framework for measuring coding-agent capabilities in embedded systems and supporting the development of more specialized agents.</p>
    <p class="vip-card__dl"><a href="{{ site.url }}{{ site.baseurl }}/files/vip/fall-2026/EmbedEval_Final_Report_Fall_2026.pdf">Download the report (PDF)</a></p>
  </div>
  <div class="vip-card">
    <a class="vip-card__thumb" href="{{ site.url }}{{ site.baseurl }}/files/vip/fall-2026/MemSafety_Final_Report_Fall2026.pdf">
      <img src="{{ site.url }}{{ site.baseurl }}/files/vip/thumbs/MemSafety_Final_Report_Fall2026.png"
           alt="First page of the report: Retrieval-Augmented Loop Invariant Generation for C Memory Safety" loading="lazy">
    </a>
    <h3 class="vip-card__title">Retrieval-Augmented Loop Invariant Generation for C Memory Safety</h3>
    <p class="vip-card__roster">Ayush Singh, Abhi Theo Hakhu, Lohit Jagarlamudi, Vickram Chennupati.</p>
    <p class="vip-card__deck">Loops that read or write past the end of a buffer are among the most common memory-safety bugs in C. The CBMC model checker can prove a loop safe for every input size, but only if it is given a loop invariant, which is hard to write by hand. This Data Mine VIP project tests whether a small open-weight language model can write these invariants if it is shown one closely matched, already-verified example. We built a benchmark of 105 C loops covering 15 bug and loop patterns drawn from the NIST Juliet suite and SV-COMP, validated every loop with CBMC, and ran Qwen2.5-Coder-7B on Purdue's DGX Spark nodes. A matched example raised the share of invariants CBMC accepted from 9.7% with no example and 18.1% with a generic example to 32.8%. Next steps are larger models, a retriever that works from code alone, and real-world code.</p>
    <p class="vip-card__dl"><a href="{{ site.url }}{{ site.baseurl }}/files/vip/fall-2026/MemSafety_Final_Report_Fall2026.pdf">Download the report (PDF)</a></p>
  </div>
  <div class="vip-card">
    <a class="vip-card__thumb" href="{{ site.url }}{{ site.baseurl }}/files/vip/fall-2026/vip_code_optimization.pdf">
      <img src="{{ site.url }}{{ site.baseurl }}/files/vip/thumbs/vip_code_optimization.png"
           alt="First page of the report: Python Code Optimization Using Local LLMs" loading="lazy">
    </a>
    <h3 class="vip-card__title">Python Code Optimization Using Local LLMs</h3>
    <p class="vip-card__roster">Aybars Yunusoglu, Amr Rageh, Alan Hsi.</p>
    <p class="vip-card__deck">This team built a framework for optimizing existing Python code with open-weight LLMs served locally on Purdue's Scholar Spark nodes. The hard part turned out to be deciding whether a proposed optimization preserved behavior: several passed the project's own tests while changing it. On HumanEval 70 both versions returned the same value, but the original emptied the caller's list and the proposal left it untouched. So they built a behavior oracle that compares return values, types, exceptions and mutations of caller data, accepts a speedup only on the lower bound of a 95% confidence interval, and feeds the smallest counterexample back to the model. They then tested the oracle itself -- 99.2% mutation detection, and a per-check ablation showing the project's tests caught three of ten planted defects where generated inputs caught eight. Across four models on 31 COFFE tasks, 81-90% of runs produced an accepted optimization. Next: whole repositories rather than single functions.</p>
    <p class="vip-card__dl"><a href="{{ site.url }}{{ site.baseurl }}/files/vip/fall-2026/vip_code_optimization.pdf">Download the report (PDF)</a></p>
  </div>
  <div class="vip-card">
    <a class="vip-card__thumb" href="{{ site.url }}{{ site.baseurl }}/files/vip/fall-2026/MultiGPUFinalReportIEEE.pdf">
      <img src="{{ site.url }}{{ site.baseurl }}/files/vip/thumbs/MultiGPUFinalReportIEEE.png"
           alt="First page of the report: Evaluating Model-Generated All-Reduce Code on Two GPUs" loading="lazy">
    </a>
    <h3 class="vip-card__title">Evaluating Model-Generated All-Reduce Code on Two GPUs</h3>
    <p class="vip-card__roster">Andre Lee, Srreyansh Sethi, Manas Maligi.</p>
    <p class="vip-card__deck">Can measurements from running generated code help a language model write faster multi-GPU programs without breaking them? This team built the pipeline to find out: a LoRA adapter trained with Group Relative Policy Optimization, connected to an independent two-GPU evaluator. They tested the trainer before trusting it -- when all four sampled responses scored identically, which would leave GRPO nothing to compare, they injected a differing diagnostic reward and confirmed a nonzero gradient, changed weights, and working generation after a checkpoint reload. They then asked Qwen2.5-0.5B-Instruct to improve a reference all-reduce and evaluated the result on two NVIDIA A40s, pinning the exact file by SHA-256. The model reproduced the reference algorithm; both matched on all five correctness trials at 0.3451 and 0.3445 milliseconds, a difference small against trial variation. The semester ends with a working pipeline, an honest null result, and a designed experiment to isolate whether execution feedback helps.</p>
    <p class="vip-card__dl"><a href="{{ site.url }}{{ site.baseurl }}/files/vip/fall-2026/MultiGPUFinalReportIEEE.pdf">Download the report (PDF)</a></p>
  </div>
  <div class="vip-card">
    <a class="vip-card__thumb" href="{{ site.url }}{{ site.baseurl }}/files/vip/fall-2026/MAGE_VIP_Final_Report.pdf">
      <img src="{{ site.url }}{{ site.baseurl }}/files/vip/thumbs/MAGE_VIP_Final_Report.png"
           alt="First page of the report: From Code to Constraints: Applying MAGE to Existing Repositories" loading="lazy">
    </a>
    <h3 class="vip-card__title">From Code to Constraints: Applying MAGE to Existing Repositories</h3>
    <p class="vip-card__roster">Aditya Gandhi, Velan Arunmozhi, Alexander Lu, Andrew Billings, Salil Belgal, Ricky Wong.</p>
    <p class="vip-card__deck">Large codebases exceed an agent's context window, which makes relationships across files hard to see and the effects of a change hard to anticipate. Model-Based Agentic Engineering (MAGE) proposes that agents work from structured models of a system's architecture, components, and dependencies, but existing repositories rarely carry such models. This team built a toolkit that constructs six engineering models from source, links every model claim to the evidence behind it, and checks architectural constraints against the code. Observations and constraints are stored separately: an agent may revise an observation when its evidence changes, while revising a constraint requires an engineer's approval. In Python and TypeScript pilots the toolkit located every planted dependency violation, and its maintenance tests distinguished evidence that had moved from evidence that had changed. Without MAGE, an open-weight coding agent completed five of twelve SWE-Bench Pro tasks, establishing the baseline for a controlled comparison. Whether maintained models repay their maintenance cost remains open.</p>
    <p class="vip-card__dl"><a href="{{ site.url }}{{ site.baseurl }}/files/vip/fall-2026/MAGE_VIP_Final_Report.pdf">Download the report (PDF)</a></p>
  </div>
</div>

## Fall 2025

<div class="vip-grid" markdown="0">
  <div class="vip-card">
    <a class="vip-card__thumb" href="{{ site.url }}{{ site.baseurl }}/files/vip/fall-2025/VIP-LLMAgentDiscovery-Fall2025-report.pdf">
      <img src="{{ site.url }}{{ site.baseurl }}/files/vip/thumbs/VIP-LLMAgentDiscovery-Fall2025-report.png"
           alt="First page of the report: Discovery and Recommendation of LLM-Based Agents" loading="lazy">
    </a>
    <h3 class="vip-card__title">Discovery and Recommendation of LLM-Based Agents</h3>
    <p class="vip-card__roster">Parv Kumar, Lavangi Yadava, Zach Homrich, Omar Attia, Rohan Potta.</p>
    <p class="vip-card__deck">Agent registries have appeared quickly and separately, so the layer meant to make agents discoverable is itself fragmented: finding the right agent for a task means knowing which registry to ask and how it describes capability. This team worked on a standardised discovery layer and recommendation algorithms over it, matching on what an agent can do rather than on where it happens to be listed. They also built benchmarks and metrics for agent selection, so competing discovery mechanisms can be compared rather than argued about. Four of the five carried this forward from the Spring 2025 multi-agent team.</p>
    <p class="vip-card__dl"><a href="{{ site.url }}{{ site.baseurl }}/files/vip/fall-2025/VIP-LLMAgentDiscovery-Fall2025-report.pdf">Download the report (PDF)</a></p>
  </div>
</div>

## Spring 2025

<div class="vip-grid" markdown="0">
  <div class="vip-card">
    <a class="vip-card__thumb" href="{{ site.url }}{{ site.baseurl }}/files/vip/spring-2025/VIP-LLMEnergy-Spring2025-report.pdf">
      <img src="{{ site.url }}{{ site.baseurl }}/files/vip/thumbs/VIP-LLMEnergy-Spring2025-report.png"
           alt="First page of the report: Optimizing Application Software for Greater Energy Efficiency using Large Language Models" loading="lazy">
    </a>
    <h3 class="vip-card__title">Optimizing Application Software for Greater Energy Efficiency using Large Language Models</h3>
    <p class="vip-card__roster">Arjun Gupte, Leo Deng, Chien Chou Ho, Rishi Mantri, Michael Setiawan.</p>
    <p class="vip-card__deck">Data centres now consume a significant and growing share of global electricity, and AI workloads have sharpened the problem. This team asked whether large language models can optimise ordinary application software for energy rather than speed, which is a different objective and often a conflicting one. They built and measured LLM-driven optimisation passes against real programs, treating measured energy as the ground truth rather than trusting the model's own account of what it had improved.</p>
    <p class="vip-card__dl"><a href="{{ site.url }}{{ site.baseurl }}/files/vip/spring-2025/VIP-LLMEnergy-Spring2025-report.pdf">Download the report (PDF)</a></p>
  </div>
  <div class="vip-card">
    <a class="vip-card__thumb" href="{{ site.url }}{{ site.baseurl }}/files/vip/spring-2025/VIP-LLMAgents-Spring2025-report.pdf">
      <img src="{{ site.url }}{{ site.baseurl }}/files/vip/thumbs/VIP-LLMAgents-Spring2025-report.png"
           alt="First page of the report: LLM-Based Multi-Agent Collaboration for Software Development" loading="lazy">
    </a>
    <h3 class="vip-card__title">LLM-Based Multi-Agent Collaboration for Software Development</h3>
    <p class="vip-card__roster">Parv Kumar, Zach Homrich, Parth Kapila, Rohan Potta, Lavangi Yadava.</p>
    <p class="vip-card__deck">Multi-agent frameworks such as AutoGen, CrewAI and MetaGPT assign software tasks across cooperating LLM agents, but coordination between those agents is where they tend to break down. The team studied how these frameworks allocate work, where handoffs lose information, and how the systems cope when requirements change mid-task. The result is an empirical account of where multi-agent collaboration actually helps and where the orchestration overhead costs more than it returns.</p>
    <p class="vip-card__dl"><a href="{{ site.url }}{{ site.baseurl }}/files/vip/spring-2025/VIP-LLMAgents-Spring2025-report.pdf">Download the report (PDF)</a></p>
  </div>
  <div class="vip-card">
    <a class="vip-card__thumb" href="{{ site.url }}{{ site.baseurl }}/files/vip/spring-2025/VIP-ModelRecommendation-Spring2025-report.pdf">
      <img src="{{ site.url }}{{ site.baseurl }}/files/vip/thumbs/VIP-ModelRecommendation-Spring2025-report.png"
           alt="First page of the report: Enhancing PTM Model Recommendation with Hardware Awareness" loading="lazy">
    </a>
    <h3 class="vip-card__title">Enhancing PTM Model Recommendation with Hardware Awareness</h3>
    <p class="vip-card__roster">Kyle Massie, Lawrence Smith, Hyeonwoo Heo, Minh Tran, Christopher Xu.</p>
    <p class="vip-card__deck">Model zoos such as Hugging Face hold hundreds of thousands of pre-trained models, and picking one is already hard on accuracy alone. This team added the constraint practitioners actually face: the model has to run on specific hardware, within a latency and memory budget. They extended model recommendation to reason about the deployment target, so the suggestion accounts for where the model will run rather than only what it can do.</p>
    <p class="vip-card__dl"><a href="{{ site.url }}{{ site.baseurl }}/files/vip/spring-2025/VIP-ModelRecommendation-Spring2025-report.pdf">Download the report (PDF)</a></p>
  </div>
  <div class="vip-card">
    <a class="vip-card__thumb" href="{{ site.url }}{{ site.baseurl }}/files/vip/spring-2025/VIP-PromptJailbreak-Spring2025-report.pdf">
      <img src="{{ site.url }}{{ site.baseurl }}/files/vip/thumbs/VIP-PromptJailbreak-Spring2025-report.png"
           alt="First page of the report: Advancing Jailbreak Strategies: A Hybrid Approach to Exploiting LLM Vulnerabilities and Bypassing Modern Defenses" loading="lazy">
    </a>
    <h3 class="vip-card__title">Advancing Jailbreak Strategies: A Hybrid Approach to Exploiting LLM Vulnerabilities and Bypassing Modern Defenses</h3>
    <p class="vip-card__roster">Mohamed Ahmed, Mohamed Abdelmouty, Alex Park, Gunvanth Kandula.</p>
    <p class="vip-card__deck">Jailbreaks against language models split broadly into token-level attacks, which are effective but conspicuous, and prompt-level attacks, which read naturally but are easier to defend. This team combined the two, building hybrid strategies that borrow the strength of each, and tested them against current defences. The work is adversarial by construction: the measure of success is what gets past mitigations that were designed with the older, separate attack classes in mind.</p>
    <p class="vip-card__dl"><a href="{{ site.url }}{{ site.baseurl }}/files/vip/spring-2025/VIP-PromptJailbreak-Spring2025-report.pdf">Download the report (PDF)</a></p>
  </div>
  <div class="vip-card">
    <a class="vip-card__thumb" href="{{ site.url }}{{ site.baseurl }}/files/vip/spring-2025/VIP-ONNXConversion-Spring2025-report.pdf">
      <img src="{{ site.url }}{{ site.baseurl }}/files/vip/thumbs/VIP-ONNXConversion-Spring2025-report.png"
           alt="First page of the report: Localizing Errors in ONNX Conversions" loading="lazy">
    </a>
    <h3 class="vip-card__title">Localizing Errors in ONNX Conversions</h3>
    <p class="vip-card__roster">Chris Sigmund, Rohan Mudugere, Shrenick Gannamani, Ivan Ni, Lingyu Li, Donhyung Ko. Authors contributed equally.</p>
    <p class="vip-card__deck">ONNX lets a model move between frameworks, and when that conversion goes wrong the symptom usually appears far from the cause. This team worked on localising conversion errors to the node at which they are introduced, rather than observing only that the converted model misbehaves. They built an automated approach to narrow a failure to its conversion stage, which turns a whole-model discrepancy into a specific, fixable defect.</p>
    <p class="vip-card__dl"><a href="{{ site.url }}{{ site.baseurl }}/files/vip/spring-2025/VIP-ONNXConversion-Spring2025-report.pdf">Download the report (PDF)</a></p>
  </div>
</div>

<div class="vip-grid" markdown="0">
  <div class="vip-card vip-card--outcome">
    <a class="vip-card__thumb" href="https://arxiv.org/pdf/2506.01249">
      <img src="{{ site.url }}{{ site.baseurl }}/files/vip/thumbs/outcome-J-3.png"
           alt="First page of the paper: SysLLMatic: Large Language Models are Software System Optimizers" loading="lazy">
    </a>
    <p class="vip-card__kicker">Outcome</p>
    <h3 class="vip-card__title"><a href="https://arxiv.org/pdf/2506.01249">SysLLMatic: Large Language Models are Software System Optimizers</a></h3>
    <p class="vip-card__roster">H. Peng, A. Gupte, R. Hasler, N. Eliopoulos, C. Ho, R. Mantri, L. Deng, K. Läufer, G.K. Thiruvathukal, and Davis.</p>
    <p class="vip-card__deck">The energy team's line of work became a journal paper. Arjun Gupte, Chien Chou Ho, Rishi Mantri and Leo Deng are co-authors.</p>
    <p class="vip-card__dl">Journal of Systems and Software (JSS) 2026</p>
  </div>
</div>

## Fall 2023

<div class="vip-grid" markdown="0">
  <div class="vip-card vip-card--outcome">
    <a class="vip-card__thumb" href="https://arxiv.org/pdf/2402.00699">
      <img src="{{ site.url }}{{ site.baseurl }}/files/vip/thumbs/outcome-C-28.png"
           alt="First page of the paper: PeaTMOSS: A Dataset and Initial Analysis of Pre-Trained Models in Open-Source Software" loading="lazy">
    </a>
    <p class="vip-card__kicker">Outcome</p>
    <h3 class="vip-card__title"><a href="https://arxiv.org/pdf/2402.00699">PeaTMOSS: A Dataset and Initial Analysis of Pre-Trained Models in Open-Source Software</a></h3>
    <p class="vip-card__roster">W. Jiang, J. Yasmin, J. Jones, N. Synovic, J. Kuo, N. Bielanski, Y. Tian, G.K. Thiruvathukal, and Davis.</p>
    <p class="vip-card__deck">A dataset of pre-trained models and the downstream projects that depend on them, built with substantial undergraduate effort.</p>
    <p class="vip-card__dl">Proceedings of the 21st Annual Conference on Mining Software Repositories (MSR) 2024</p>
  </div>
</div>

## Fall 2022

<div class="vip-grid" markdown="0">
  <div class="vip-card vip-card--outcome">
    <a class="vip-card__thumb" href="https://arxiv.org/pdf/2303.08934">
      <img src="{{ site.url }}{{ site.baseurl }}/files/vip/thumbs/outcome-W-19.png"
           alt="First page of the paper: PTMTorrent: A Dataset for Mining Open-source Pre-trained Model Packages" loading="lazy">
    </a>
    <p class="vip-card__kicker">Outcome</p>
    <h3 class="vip-card__title"><a href="https://arxiv.org/pdf/2303.08934">PTMTorrent: A Dataset for Mining Open-source Pre-trained Model Packages</a></h3>
    <p class="vip-card__roster">W. Jiang*, N. Synovic*, P. Jajal, T.R. Schorlemmer, A. Tewari, B. Pareek, G.K. Thiruvathukal, and Davis.</p>
    <p class="vip-card__deck">A dataset for mining open-source pre-trained model registries, and the groundwork the later PeaTMOSS dataset built on.</p>
    <p class="vip-card__dl">Proceedings of the 20th Annual Conference on Mining Software Repositories — Data and Tool Showcase Track (MSR-Data’23) 2023</p>
  </div>
</div>

## Spring 2021

<div class="vip-grid" markdown="0">
  <div class="vip-card vip-card--outcome">
    <a class="vip-card__thumb" href="https://arxiv.org/pdf/2107.00821">
      <img src="{{ site.url }}{{ site.baseurl }}/files/vip/thumbs/outcome-R-15.png"
           alt="First page of the paper: An Experience Report on Machine Learning Reproducibility: Guidance for Practitioners and TensorFlow Model Garden Contributors" loading="lazy">
    </a>
    <p class="vip-card__kicker">Outcome</p>
    <h3 class="vip-card__title"><a href="https://arxiv.org/pdf/2107.00821">An Experience Report on Machine Learning Reproducibility: Guidance for Practitioners and TensorFlow Model Garden Contributors</a></h3>
    <p class="vip-card__roster">V. Banna, A. Chinnakotla, Z. Yan, A. Vegesana, N. Vivek, K. Krishnappa, W. Jiang, Y.H. Lu, G.K. Thiruvathukal, and Davis.</p>
    <p class="vip-card__deck">An experience report on machine-learning reproducibility, written with the TensorFlow Model Garden team at Google.</p>
    <p class="vip-card__dl">arXiv 2021</p>
  </div>
</div>

