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

**Outcome.** [SysLLMatic: Large Language Models are Software System Optimizers](https://arxiv.org/pdf/2506.01249). H. Peng, A. Gupte, R. Hasler, N. Eliopoulos, C. Ho, R. Mantri, L. Deng, K. Läufer, G.K. Thiruvathukal, and **Davis**. Journal of Systems and Software (JSS) 2026. The energy team's line of work became a journal paper. Arjun Gupte, Chien Chou Ho, Rishi Mantri and Leo Deng are co-authors.

## Fall 2023

**Outcome.** [PeaTMOSS: A Dataset and Initial Analysis of Pre-Trained Models in Open-Source Software](https://arxiv.org/pdf/2402.00699). W. Jiang, J. Yasmin, J. Jones, N. Synovic, J. Kuo, N. Bielanski, Y. Tian, G.K. Thiruvathukal, and **Davis**. Proceedings of the 21st Annual Conference on Mining Software Repositories (MSR) 2024. A dataset of pre-trained models and the downstream projects that depend on them, built with substantial undergraduate effort.

## Fall 2022

**Outcome.** [PTMTorrent: A Dataset for Mining Open-source Pre-trained Model Packages](https://arxiv.org/pdf/2303.08934). W. Jiang*, N. Synovic*, P. Jajal, T.R. Schorlemmer, A. Tewari, B. Pareek, G.K. Thiruvathukal, and **Davis**. Proceedings of the 20th Annual Conference on Mining Software Repositories — Data and Tool Showcase Track (MSR-Data’23) 2023. A dataset for mining open-source pre-trained model registries, and the groundwork the later PeaTMOSS dataset built on.

## Spring 2021

**Outcome.** [An Experience Report on Machine Learning Reproducibility: Guidance for Practitioners and TensorFlow Model Garden Contributors](https://arxiv.org/pdf/2107.00821). V. Banna, A. Chinnakotla, Z. Yan, A. Vegesana, N. Vivek, K. Krishnappa, W. Jiang, Y.H. Lu, G.K. Thiruvathukal, and **Davis**. arXiv 2021. An experience report on machine-learning reproducibility, written with the TensorFlow Model Garden team at Google.

