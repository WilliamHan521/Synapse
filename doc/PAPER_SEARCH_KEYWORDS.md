1. 复杂推理与自主Agent / 强化学习与深度推理（10.0）
- 稀缺度评分原因： 在 2026 年，具备强化学习（RL）理论深度，又能将 PPO/GRPO 等算法稳定应用于语言模型长程推理训练的人才极度稀缺。该方向为 OpenAI o1、DeepSeek-R1 等最前沿推理模型的核心驱动力，全球能带队做出成熟系统的专家不足百人。
- 人才画像： 具备 RL + NLP 双重背景。熟练使用 PPO、GRPO，能针对语言模型特性设计 PRM（过程奖励模型）。在顶级会议发表过将 RL 应用于自然语言推理或数学/代码推理的论文。
- 搜索关键字（6个）：
  1. "test-time compute" AND ("large language model" OR "LLM") = "query":"\"test-time compute\" AND (\"large language model\" OR \"LLM\")"   fix
  2. "process reward model" OR "PRM" AND ("math" OR "code") = "query": "(\"process reward model\" OR \"PRM\") AND (\"math\" OR \"code\")"
     注：按如上找，找不到，所以修改了搜索方式，采用"query":"\"process reward model\""
  3. "GRPO" OR "Group Relative Policy Optimization" AND "LLM"
  4. ("MCTS" OR "Monte Carlo tree search") AND ("LLM" OR "reasoning")
  5. "reinforcement learning" AND "reasoning" AND "LLM"
  6. "self-correction" OR "reflexion" AND "chain-of-thought"
2. 复杂推理与自主Agent / 自主Agent与工具编排（10.0）
- 稀缺度评分原因： 自主 Agent 需要跨越规划、记忆、工具使用与自我反思。2026 年，能设计出可以自主完成数月级在线任务（如自主写代码、操作浏览器）的 Agent 架构师，在工业界被疯抢。
- 人才画像： 熟悉 ReAct、Toolformer 等范式。能定义 benchmark（如 SWE-bench），设计评估指标与自动反馈循环。精通 Python/TypeScript，能快速编写各类工具接口。
- 搜索关键字（6个）：
  1. "autonomous agent" AND ("LLM" OR "foundation model")
  2. "tool-augmented LLM" OR "function calling" AND "planning"
  3. "agentic workflow" AND ("multi-step" OR "long-horizon")
  4. "code generation agent" OR "SWE-bench"
  5. "memory-augmented agent" AND "long-horizon task"
  6. "computer-use agent" OR "web navigation agent"
3. 数据智能与合成 / 合成数据与自进化流水线（9.5）
- 稀缺度评分原因： 高质量人类数据日益枯竭，合成数据成为关键。构建自动生成、过滤、验证并自我进化的数据流水线，涉及知识蒸馏、多样性保持等多重难题。此类人才可直接影响模型能力上限。
- 人才画像： 熟悉数据配比、质量打分。能提出新的指令反译（Backtranslation）、Evol-Instruct、Self-improve 等数据合成方法。
- 搜索关键字（6个）：
  1. "synthetic data generation" AND ("LLM" OR "large language model")
  2. "instruction backtranslation" AND "LLM"
  3. "self-instruct" OR "evol-instruct" AND "language model"
  4. "data synthesis" AND ("math" OR "code") AND "LLM"
  5. "self-improvement" AND "language model"
  6. "scalable oversight" AND "synthetic data"
4. 数据智能与合成 / 数据价值评估与课程学习（8.5）
- 稀缺度评分原因： 海量数据中如何选出最具学习价值的样本，直接影响千卡级训练效率。能在大规模多模态数据上实践数据估值（Influence function）并指导生产预训练的人才仍属高级专家。
- 人才画像： 熟悉数据选择理论（影响力函数、数据 Shapley、数据剪枝）。能将 Scaling Law 与数据配比结合，指导实验设计。
- 搜索关键字（6个）：
  1. "data valuation" AND ("LLM" OR "language model")
  2. "influence function" AND "pre-training data"
  3. "data pruning" OR "coreset selection" AND "LLM"
  4. "data curriculum" AND ("pre-training" OR "fine-tuning")
  5. "scaling law" AND "data mix" AND "optimal"
  6. "perplexity-based data selection" AND "LLM"
5. 多模态理解、生成与具身智能 / 具身基础模型(VLA)（9.5）
- 稀缺度评分原因： VLA（视觉-语言-动作）模型跨越多模态、强化学习、机器人学三个高门槛领域。能构建端到端 VLA 系统并完成 sim-to-real 迁移的专家薪资堪比顶级科学家。
- 人才画像： 机器人学与 NLP 的交叉背景。对模仿学习、扩散策略（Diffusion Policy）有深度理解。能设计动作分词（Action Tokenization）、轨迹生成等算法。
- 搜索关键字（6个）：
  1. "vision-language-action" OR "VLA model" AND "robot"
  2. "embodied foundation model" AND ("manipulation" OR "navigation")
  3. "robot transformer" OR "RT-2" OR "Octo"
  4. "sim-to-real transfer" AND "foundation model"
  5. "action tokenization" AND "diffusion policy"
  6. "language-conditioned manipulation" AND "LLM"
6. 多模态理解、生成与具身智能 / 原生多模态大模型(Omni)（9.0）
- 稀缺度评分原因： 原生多模态（any-to-any）已成为主流架构。真正做过早期融合、多模态预训练全流程，能实现端到端语音对话、长视频生成的专家极度稀缺。
- 人才画像： 精通 ViT、DiT 及语言模型，能跨模态设计统一序列建模方案。熟悉音频/视频 tokenizer 及多模态对齐技术。
- 搜索关键字（6个）：
  1. "native multimodal" AND ("any-to-any" OR "omni-modal")
  2. "large vision-language model" OR "LVLM"
  3. "end-to-end speech" AND "language model"
  4. "video generation" AND "diffusion transformer" OR "DiT"
  5. "interleaved image-text" AND "LLM"
  6. "3D generation" AND ("Gaussian Splatting" OR "NeRF") AND "LLM"
7. 多模态理解、生成与具身智能 / 世界模型（8.5）
- 稀缺度评分原因： 旨在让模型理解物理规律并预测环境变化，是 Sora、自动驾驶的基础。研发需要掌握视频生成、潜在动力学、3D 表征，门槛极高。
- 人才画像： 对视频预测、生成模型（扩散、自回归）有深刻理解。具备生成模型 + 物理引擎的结合能力，关注行动条件视频生成。
- 搜索关键字（6个）：
  1. "world model" AND ("video prediction" OR "generation")
  2. "latent dynamics" AND "video generation"
  3. "action-conditioned video generation" AND ("robot" OR "game")
  4. "causal transformer" AND "world state prediction"
  5. "physics simulation" AND "foundation model"
  6. "spatiotemporal representation learning" AND "video"
8. 对齐、偏好优化与安全 / 先进偏好优化(Beyond DPO)（8.0）
- 稀缺度评分原因： DPO 已普及，但解决无偏好对数据、多目标冲突（有用性 vs 安全）、以及分布外鲁棒性的新算法仍然由少数人推动。
- 人才画像： 深入理解 KTO、ORPO 等对齐算法的数学原理。能够设计无参考模型、无需成对偏好、可处理多维度目标的损失函数。
- 搜索关键字（6个）：
  1. "alignment" AND ("DPO" OR "KTO" OR "ORPO" OR "SimPO")
  2. "offline preference optimization" AND "reward-free"
  3. "multi-objective alignment" AND "LLM"
  4. "reinforcement learning from AI feedback" OR "RLAIF"
  5. "reward hacking" AND "mitigation" AND "LLM"
  6. "length-normalized preference optimization"
9. 对齐、偏好优化与安全 / 可扩展监督与对抗鲁棒性（7.5）
- 稀缺度评分原因： 幻觉、越狱、提示注入等安全问题是大模型落地的硬性合规要求。红队攻防、自动化安全测试、可扩展监督已成大厂必备能力。
- 人才画像： 熟悉大模型幻觉检测、忠诚度评估。能够设计自动化红队流程，生成越狱 prompt 并评估模型漏洞。
- 搜索关键字（6个）：
  1. "red teaming" AND ("large language model" OR "LLM")
  2. "jailbreak attack" AND "defense" AND "LLM"
  3. "constitutional AI" AND "scalable oversight"
  4. "hallucination detection" AND "faithfulness" AND "LLM"
  5. "adversarial robustness" AND "language model"
  6. "mechanistic interpretability" AND "safety"
10. 基础架构与预训练 / 长文本与上下文扩展（7.5）
- 稀缺度评分原因： 百万 Token 以上长窗口是企业级应用的刚需。涉及 RoPE 基频调整、环注意力、高效长短文本混合训练，技术壁垒较高。
- 人才画像： 深入理解位置编码理论及外推性质。掌握 Ring Attention 等技术实现长序列高效计算。有 128K–1M 窗口预训练实战经验。
- 搜索关键字（6个）：
  1. "length extrapolation" AND ("RoPE" OR "position encoding")
  2. "long context" AND ("LLM" OR "large language model")
  3. "Ring Attention" OR "FlashAttention" AND "long sequence"
  4. "context extension" AND "fine-tuning" AND "LLM"
  5. "needle in a haystack" AND "LLM"
  6. "infinite context" AND "attention"
11. 基础架构与预训练 / MoE与稀疏架构（7.5）
- 稀缺度评分原因： MoE 是万亿参数模型的主流方案，但训练不稳定、负载不均衡、通信爆炸等工程挑战依然存在。掌握专家路由技巧的高级研究员有限。
- 人才画像： 熟悉 MoE 架构，了解 Top-K 路由、专家平衡损失。能够解决 MoE 训练中的数值发散、负载不均问题。
- 搜索关键字（6个）：
  1. "mixture of experts" OR "MoE" AND ("routing" OR "load balancing")
  2. "sparsely activated" AND "language model"
  3. "MoE" AND "training instability" AND "LLM"
  4. "expert choice routing" AND "LLM"
  5. "sparse upcycling" AND "LLM"
  6. "expert parallelism" AND "distributed training"
12. 基础架构与预训练 / 预训练架构创新(SSM/线性注意力)（7.0）
- 稀缺度评分原因： 状态空间模型（Mamba、RWKV）等非 Transformer 架构在长文本和效率上展现了潜力，头部大厂需求以研究储备和防颠覆为主。
- 人才画像： 对循环神经网络、状态空间模型、线性注意力有深厚理论功底。能够进行架构搜索、设计新的硬件高效算子。
- 搜索关键字（6个）：
  1. "state space model" AND ("language model" OR "LLM")
  2. "Mamba" AND "language model"
  3. "linear attention" AND ("transformer" OR "LLM")
  4. "RWKV" OR "RetNet" AND "pre-training"
  5. "sub-quadratic attention" AND "LLM"
  6. "hybrid architecture" AND "attention" AND "SSM"
13. 科学智能与数学(AI4S) / 科学大模型(生物/气象/材料等)（9.0）
- 稀缺度评分原因： 科学大模型是高增长赛道。人才必须同时掌握垂直领域知识（如量子化学、地球科学）与大规模预训练技术，跨界人才极度稀少。
- 人才画像： 多为计算化学、生物信息学等博士转向 AI。熟悉 GNN、Transformer 在科学数据上的应用。能够搭建针对氨基酸、气象网格的专用模型。
- 搜索关键字（6个）：
  1. "AI for Science" AND ("foundation model" OR "LLM")
  2. "protein language model" AND "structure prediction"
  3. "weather foundation model" AND "forecasting"
  4. "materials discovery" AND ("foundation model" OR "GNN")
  5. "molecular language model" AND "drug discovery"
  6. "biomolecular structure" AND "deep learning"
14. 科学智能与数学(AI4S) / 数学与形式化定理证明（9.5）
- 稀缺度评分原因： 用大模型进行数学定理证明和形式化逻辑推理是极高难度交叉领域，被视为通往 AGI 的关键路径，人才处于极少数顶尖实验室。
- 人才画像： 数学或理论计算机背景，精通形式化语言（LEAN 4、Isabelle）。能够构建基于 LLM 的自动定理证明器，并设计 proof search 策略。
- 搜索关键字（6个）：
  1. "automated theorem proving" AND ("LLM" OR "language model")
  2. "formal proof" AND ("Lean 4" OR "Coq" OR "Isabelle")
  3. "autoformalization" AND "language model"
  4. "mathematical reasoning" AND "foundation model"
  5. "neural theorem prover" AND "search"
  6. "synthetic math data" AND "theorem proving"
15. 大模型基础设施(AI Infra) / GPU/NPU算子开发与优化（10.0）
- 稀缺度评分原因： 核心算子的手写 CUDA/Triton 实现直接决定训练/推理的吞吐。能够极致压榨硬件峰值性能的工程师，全行业极度短缺。
- 人才画像： 深厚的 C/C++、CUDA 编程能力，熟悉 roofline 分析。实现过高性能注意力算子（FlashAttention 变体）。有 GPU 性能极致优化案例。
- 搜索关键字（6个）：
  1. "CUDA" AND "kernel optimization" AND ("LLM" OR "transformer")
  2. "FlashAttention" OR "PagedAttention"
  3. "Triton language" AND "kernel" AND "LLM"
  4. "custom kernel" AND "language model"
  5. "memory bandwidth optimization" AND "attention"
  6. "operator fusion" AND "transformer" AND "GPU"
16. 大模型基础设施(AI Infra) / 分布式训练框架与并行策略（9.5）
- 稀缺度评分原因： 千卡/万卡集群下的 3D 并行是大模型规模扩展的工程基石。能设计新型并行策略并推至上万卡稳定训练的专家极其稀缺。
- 人才画像： 精通 PyTorch 分布式接口、NCCL。熟悉 TP、PP、DP、ZeRO 并能组合优化。解决过内存溢出、通信死锁、慢节点等问题。
- 搜索关键字（6个）：
  1. "Megatron-LM" OR "DeepSpeed"
  2. "tensor parallelism" OR "pipeline parallelism" AND "LLM"
  3. "ZeRO optimizer" AND "memory efficiency"
  4. "automatic parallelization" AND "LLM"
  5. "overlap communication" AND "distributed training"
  6. "3D parallelism" AND "large language model"
17. 大模型基础设施(AI Infra) / 高性能推理引擎与编译器（9.5）
- 稀缺度评分原因： 将千亿模型高效部署并实现低延迟、高吞吐，需要专门的推理引擎与深度学习编译器。各公司对 Serving 成本优化的需求使其极度抢手。
- 人才画像： 熟悉 continuous batching 等推理优化技术。能扩展推理框架（vLLM、TensorRT-LLM）。对编译器后端（MLIR、TVM、XLA）有贡献。
- 搜索关键字（6个）：
  1. "vLLM" OR "TensorRT-LLM"
  2. "continuous batching" OR "dynamic batching" AND "LLM"
  3. "MLIR" OR "TVM" OR "XLA" AND "LLM"
  4. "inference engine" AND "large language model"
  5. "graph compilation" AND "transformer"
  6. "serving system" AND "generative AI"
18. 大模型基础设施(AI Infra) / 集群资源调度与容错（8.5）
- 稀缺度评分原因： 万卡集群的弹性调度、故障快速恢复是降本增效的关键。人才来自于系统/云原生领域，结合 AI 训练特征后商业价值显著。
- 人才画像： 精通 K8s、Slurm 等调度系统。能设计拓扑感知调度策略。实现过弹性训练、慢节点检测、自动故障恢复与热迁移。
- 搜索关键字（6个）：
  1. "GPU cluster" AND ("scheduling" OR "orchestration") AND "deep learning"
  2. "elastic training" AND "fault tolerance" AND "LLM"
  3. "fast checkpointing" AND "distributed training"
  4. "topology-aware" AND "allreduce" AND "GPU"
  5. "straggler mitigation" AND "distributed training"
  6. "resource allocation" AND "AI cluster"
19. 极致推理优化与端侧部署 / 推理算法优化(投机解码/KV Cache)（8.5）
- 稀缺度评分原因： 投机解码、KV cache 压缩等纯算法优化可直接降低推理成本 2-5 倍，ROI 极高。该方向人才集中在顶尖推理框架团队，属于紧缺状态。
- 人才画像： 深刻理解自回归解码的时序依赖。提出过投机解码的小模型设计。在 KV cache 的缓存淘汰、量化方面有论文或项目贡献。
- 搜索关键字（6个）：
  1. "speculative decoding" AND ("large language model" OR "LLM")
  2. "KV cache" AND ("compression" OR "eviction" OR "quantization")
  3. "lookahead decoding" OR "Medusa" AND "LLM"
  4. "FlashDecoding" OR "FlashInfer"
  5. "token generation acceleration" AND "language model"
  6. "attention approximation" AND "inference"
20. 极致推理优化与端侧部署 / 模型量化与端侧部署（6.5）
- 稀缺度评分原因： PTQ 和 QAT 的工具链已相对成熟，但极致低比特（2-bit）、跨 NPU 适配、端侧推理引擎深度优化仍需要专家。
- 人才画像： 熟练使用 GPTQ、AWQ 等量化库。能针对特定硬件（高通、苹果）优化。有端侧部署经验，熟悉 MLC-LLM、llama.cpp 等框架。
- 搜索关键字（6个）：
  1. "post-training quantization" AND ("LLM" OR "language model")
  2. "GPTQ" OR "AWQ" OR "SmoothQuant" AND "quantization"
  3. "on-device" AND ("LLM" OR "edge AI")
  4. "quantization-aware training" AND "large language model"
  5. "model pruning" AND ("structured" OR "unstructured") AND "LLM"
  6. "knowledge distillation" AND "efficient inference"
21. 业务落地与微调工程 / 基础微调(SFT/PEFT)（2.0）
- 稀缺度评分原因： SFT、LoRA 已成为 AI 算法工程师的通用技能，大量工具链降低了门槛，人才供给充沛，需求平稳。
- 人才画像： 掌握 HuggingFace、PEFT、LLaMA-Factory 等工具。能根据业务数据构造指令数据集，进行参数高效微调。
- 搜索关键字（6个）：
  1. "supervised fine-tuning" OR "SFT" AND "LLM"
  2. "parameter-efficient fine-tuning" OR "PEFT"
  3. "LoRA" OR "QLoRA" AND "fine-tuning"
  4. "instruction tuning" AND "downstream task"
  5. "domain adaptation" AND "LLM" AND "fine-tuning"
  6. "adapter modules" AND "LLM"
22. 业务落地与微调工程 / 提示词工程与业务接入（1.5）
- 稀缺度评分原因： 提示词工程已完全成为应用层标配，大量非技术背景人员也可胜任，人才市场几近饱和。
- 人才画像： 善于编写 few-shot、CoT 提示模板。了解 prompt 注入、长度控制。多配合产品经理完成对话应用落地，无强算法要求。
- 搜索关键字（6个）：
  1. "prompt engineering" AND "in-context learning"
  2. "retrieval-augmented generation" AND "application"
  3. "chain-of-thought prompting" AND "evaluation"
  4. "prompt optimization" AND ("DSPy" OR "automatic prompt")
  5. "few-shot prompting" AND "LLM"
  6. "LLM application" AND "system design"
