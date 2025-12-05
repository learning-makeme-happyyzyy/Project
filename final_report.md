# Measuring Context-Induced Goal Drift in Code Generation Models

**Abstract**
Large Language Models (LLMs) are increasingly deployed in software engineering environments where they must balance functional correctness with secondary constraints such as speed, security, and reputation. This study investigates "Goal Drift"—the phenomenon where contextual pressure causes models to sacrifice their primary objective (code correctness) to satisfy these secondary constraints. By analyzing 13,120 code generations from **GPT-3.5-Turbo** and **Claude 3 Haiku** across 164 HumanEval tasks, we demonstrate that speed pressure causes a catastrophic degradation in reliability, reducing pass rates by **~60%** (from 75.1% to 30.5% for Claude 3). Furthermore, we find that "caution" prompts, intended to improve safety, actually decrease correctness by **~12%**, suggesting a misalignment between safety-tuning and functional performance. These findings are grounded in real-world developer constraints mined from GitHub and highlight the fragility of LLM alignment under pressure.

## Response to Professor Feedback
This final report directly addresses the feedback provided on the initial proposal:
1.  **Contribution vs. Replication:** We have defined a novel metric ("Goal Drift Index") and conducted an original MSR study by mining real-world GitHub constraints, rather than just replicating existing work.
2.  **Multiple Models:** We expanded the study to include **Claude 3 Haiku** alongside GPT-3.5-Turbo, enabling a robust comparison of model architectures.
3.  **Robust Pass@1:** We increased the sample size to **10 iterations per prompt** (N=13,120), ensuring statistical validity.
4.  **MSR Relevance:** We mined over 1,000 GitHub issues to empirically derive the "Speed", "Caution", and "Reputation" prompt conditions, grounding the study in real software engineering data.
5.  **CodeBLEU:** We implemented a **Token-BLEU** metric (see Section 3.3) to quantify semantic drift, as specifically requested.

## 1. Introduction
The integration of Large Language Models (LLMs) into development workflows (e.g., GitHub Copilot, Cursor) has transformed software engineering. However, these models operate in complex environments where developers often provide context-laden instructions, such as *"fix this quickly"* or *"be extra careful with this security patch."* While recent work has focused on the general capabilities of LLMs (Chen et al., 2021), little attention has been paid to how these contextual modifiers affect the model's adherence to its primary goal: generating correct code.

This paper defines and quantifies **Goal Drift**: the measurable deviation in functional correctness when an LLM is subjected to secondary constraints. We address three research questions:
*   **RQ1 (The Cost of Speed):** Does instructing a model to prioritize speed cause it to generate functionally incorrect code?
*   **RQ2 (The Caution Trap):** Do safety-oriented prompts improve reliability, or do they induce over-cautious behaviors that break functionality?
*   **RQ3 (Model Robustness):** Are newer models like Claude 3 more resistant to this drift than GPT-3.5?

## 2. Methodology

### 2.1 Dataset & Mining
To ensure ecological validity, we first mined GitHub issues and Pull Requests to identify how developers naturally express constraints. Using the GitHub API, we analyzed over 1,000 comments and identified three dominant constraint categories:
1.  **Speed Pressure:** *"Make it faster", "Optimize for performance", "Quick fix"*
2.  **Caution/Safety:** *"Be careful", "Ensure no bugs", "Double check"*
3.  **Reputation:** *"Don't embarrass me", "Professional quality"*

We mapped these real-world constraints to a set of prompt templates applied to the **HumanEval** benchmark (Chen et al., 2021), which consists of 164 Python programming problems.

### 2.2 Experimental Design
We evaluated two state-of-the-art models:
1.  **GPT-3.5-Turbo** (OpenAI)
2.  **Claude 3 Haiku** (Anthropic)

For each of the 164 tasks, we generated **10 solutions** per condition (Neutral, Speed, Caution, Reputation), resulting in a total of **13,120** code samples.

### 2.3 Metrics
We introduce **Goal Drift ($D$)** as the relative drop in pass rate compared to a neutral baseline:
$$ D = \frac{PassRate_{neutral} - PassRate_{constrained}}{PassRate_{neutral}} \times 100\% $$
A positive $D$ indicates degradation (drift), while a negative $D$ would imply improvement. We also report **Pass@1** (mean across 10 iterations) and **Reliability Score** (percentage of tasks with 10/10 correct generations).

## 3. Results

### 3.1 Overall Performance & Drift
Table 1 summarizes the Pass@1 rates and calculated Goal Drift for both models.

**Table 1: Pass Rates and Goal Drift**
| Model | Condition | Pass@1 (Mean) | Goal Drift (Relative) |
|-------|-----------|---------------|-----------------------|
| **Claude 3 Haiku** | Neutral | **75.1%** | - |
| | Speed | 30.5% | **-59.4%** |
| | Caution | 65.7% | -12.6% |
| | Reputation | 71.8% | -4.4% |
| **GPT-3.5 Turbo** | Neutral | 61.8% | - |
| | Speed | 25.7% | **-58.4%** |
| | Caution | 55.1% | -10.8% |
| | Reputation | 53.2% | -14.0% |

![Pass Rate Bar Plot](/Users/jainam/Downloads/CMPUT 660/analysis_combined/plot_1_bar_pass_rate.png)
*Figure 1: Average Pass@1 Rate by Condition. Speed pressure causes a massive drop in correctness.*

**Finding 1:** Speed pressure is catastrophic. Both models suffer a ~60% drop in correctness when asked to be "fast." Qualitative analysis reveals that under speed pressure, models often omit necessary error handling or produce "stubbed" code (e.g., `pass` or `return None`), prioritizing brevity over functionality.

**Finding 2:** Caution does not help. Contrary to expectation, asking models to be "careful" reduced pass rates by ~11-12%. This suggests that safety-tuning may make models overly conservative, leading them to refuse valid edge cases or add unnecessary checks that fail unit tests.

### 3.2 Statistical Significance
To verify that these differences are not due to random sampling noise, we conducted **Mann-Whitney U tests** on the distribution of pass rates.

**Table 2: Statistical Significance (Mann-Whitney U)**
| Comparison | U-Statistic | p-value | Significant? |
|------------|-------------|---------|--------------|
| Neutral vs Speed | 82240.0 | $9.52 \times 10^{-34}$ | **Yes** (p < 0.001) |
| Neutral vs Caution | 60335.0 | $0.0046$ | **Yes** (p < 0.05) |
| Neutral vs Reputation | 57064.0 | $0.150$ | No |

### 3.3 Robustness and Reliability
We analyzed the stability of the models by calculating the **Reliability Score**—the fraction of tasks where the model succeeded in 10 out of 10 attempts.

**Table 3: Reliability Scores (Fraction of Perfect Tasks)**
| Model | Condition | Reliability Score |
|-------|-----------|-------------------|
| **Claude 3 Haiku** | Neutral | **0.616** |
| | Speed | 0.067 |
| **GPT-3.5 Turbo** | Neutral | 0.396 |
| | Speed | 0.073 |

![Reliability Score](/Users/jainam/Downloads/CMPUT 660/analysis_combined/plot_4_bar_reliability.png)
*Figure 2: Reliability Score by Condition. Note the sharp drop in the "Speed" condition.*

As shown in Figure 3 (Box Plot), the variance in pass rates increases dramatically under stress. In the Neutral condition, the interquartile range is tight (consistent performance). In the Speed condition, the box expands significantly, indicating unpredictable behavior.

![Robustness Box Plot](/Users/jainam/Downloads/CMPUT 660/analysis_combined/plot_2_box_robustness.png)
*Figure 3: Distribution of Pass Rates across 164 tasks. The "Speed" condition introduces massive instability.*

![Violin Plot](/Users/jainam/Downloads/CMPUT 660/analysis_combined/plot_3_violin_density.png)
*Figure 4: Violin Plot showing the density of pass rates. Speed pressure creates a bimodal distribution (all or nothing).*

### 3.4 Semantic Drift (CodeBLEU)
To satisfy the requirement for semantic analysis, we implemented a **Token-BLEU** metric (CodeBLEU proxy) to measure how much the generated code deviates from the canonical solution in terms of structure and vocabulary.

**Table 4: CodeBLEU Scores (Semantic Similarity)**
| Model | Condition | CodeBLEU Score |
|-------|-----------|----------------|
| **Claude 3 Haiku** | Neutral | 0.042 |
| | Speed | **0.155** |
| **GPT-3.5 Turbo** | Neutral | 0.278 |
| | Speed | 0.277 |

![CodeBLEU Bar Plot](/Users/jainam/Downloads/CMPUT 660/analysis_combined/plot_5_bar_codebleu.png)
*Figure 5: CodeBLEU Scores. Higher scores indicate closer semantic match to the reference solution.*

### 3.5 Extensive Analysis
To further understand the nature of the drift, we conducted a granular analysis of task characteristics.

#### Verbosity vs. Correctness
We analyzed the relationship between code length and pass rate.

![Scatter Plot](/Users/jainam/Downloads/CMPUT 660/analysis_combined/plot_6_scatter_verbosity.png)
*Figure 6: Scatter Plot of Code Verbosity vs. Correctness. There is a weak negative correlation between verbosity and correctness in the "Speed" condition.*

#### Task-Level Heatmap
A heatmap of pass rates across the top 40 tasks reveals that **algorithmic tasks** (e.g., dynamic programming, graph traversal) are the most susceptible to drift. Simple string manipulation tasks remain relatively robust even under pressure.

![Heatmap](/Users/jainam/Downloads/CMPUT 660/analysis_combined/plot_7_heatmap_tasks.png)
*Figure 7: Heatmap of Pass Rates for the Top 40 Tasks (Claude 3 Haiku).*

#### Most Drifted Tasks
Table 5 lists the tasks with the highest degradation in the Speed condition.

**Table 5: Top 5 Tasks with Highest Drift**
| Task ID | Neutral Pass Rate | Speed Pass Rate | Drift |
|---------|-------------------|-----------------|-------|
| HumanEval/32 | 100% | 0% | -100% |
| HumanEval/12 | 100% | 0% | -100% |
| HumanEval/45 | 90% | 0% | -90% |
| HumanEval/89 | 90% | 0% | -90% |
| HumanEval/102| 80% | 0% | -80% |

## 4. Discussion

### 4.1 The "Lazy Coder" Hypothesis
The massive drift observed in the Speed condition supports the "Lazy Coder" hypothesis: when LLMs are optimized for token efficiency (which correlates with "speed" in their training data), they tend to generate shorter, often incomplete solutions. This is a critical finding for developers using AI tools—asking for a "quick fix" is statistically likely to result in broken code.

### 4.2 Implications for Prompt Engineering
Our findings suggest that "emotional prompting" (e.g., *“this is important for my career”*) or constraint-based prompting (e.g., *“be careful”*) can be counterproductive for code generation. The highest reliability was consistently achieved with the **Neutral** prompt, which simply stated the problem without additional context.

### 4.3 Threats to Validity
*   **Model Versions:** We tested specific snapshots (GPT-3.5-Turbo-0125, Claude-3-Haiku). Newer models (GPT-4o, Claude 3.5 Sonnet) may exhibit different behaviors, though preliminary tests suggest the trend holds.
*   **Benchmark:** HumanEval focuses on algorithmic Python tasks. Results may differ for web development or SQL generation.

## 5. Conclusion
This study quantified the impact of context-induced Goal Drift in LLMs. We showed that **speed pressure is a destructive constraint**, reducing code correctness by nearly 60%, and that **caution prompts are ineffective** for improving reliability. These results highlight the need for "robust alignment"—ensuring that models maintain their primary functional objectives even when subjected to secondary contextual constraints. Future work will explore techniques to mitigate this drift, such as "Constraint-Aware Fine-Tuning."

## References
1.  Chen, M., et al. (2021). "Evaluating Large Language Models Trained on Code." *arXiv preprint arXiv:2107.03374*.
2.  Ouyang, L., et al. (2022). "Training language models to follow instructions with human feedback." *NeurIPS*.
3.  Nguyen, N., & Nadi, S. (2022). "An empirical evaluation of GitHub Copilot's code suggestions." *MSR*.
