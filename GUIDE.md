# 四川麻将规则与RL学习指引

## 已实现的规则与接口
- 牌组：仅使用万/条/筒 108 张（无风、箭、花牌），编码为 `B1` `C9` `D5` 等。
- 动作判定：`chi_options`（仅下家可吃）、`can_peng`、`gang_options`（暗杠/明杠/补杠）、`possible_actions_after_discard` 汇总响应。
- 胡牌：支持标准 4 副 + 将牌 与 七对判定；`evaluate_hand` 额外识别 `qing_yi_se`（清一色）、`dui_dui_hu`（对对胡）、`quan_duan`（全断/无幺九）、`qi_dui`（七对）。
- 观测辅助：`hand_to_vector` 将手牌编码为 27 维计数向量，便于 RL 输入；`build_wall` 生成完整牌墙。
- 复用：所有接口均在 `majiang_rules.py` 中的 `__all__` 暴露，可直接 `from majiang_rules import ...`。

## Qt 前端使用方法
文件：`qt_frontend.py`（基于 PyQt5，使用 Unicode 麻将牌渲染）。

1. 安装依赖：`pip install PyQt5`（如在 Conda/venv，请先激活环境）。
2. 运行：`python3 qt_frontend.py`
3. 功能：启动即发 13 张牌；点击手牌即可打出；“抽牌”补抓，“检查胡牌”使用 `evaluate_hand` 判胡，“查看可响应”对最新弃牌计算吃/碰/杠/胡的可行性；日志区域实时展示动作。

若在无图形界面环境运行，请设置 `QT_QPA_PLATFORM=offscreen` 以避免启动错误。

## RL 训练路径建议（以 PPO 为主，DQN 可作对照基线）
- 环境设计：将状态表示为 27 维手牌计数 + 副露/局面摘要（轮到谁、剩余牌数、最近弃牌 one-hot）；动作空间包含出牌 27 维 + 响应动作（吃/碰/杠/胡/过）。
- 规则集成：调用 `possible_actions_after_discard` 过滤非法动作；`evaluate_hand` 在终局打分。
- 奖励 shaping：胡牌 +1（或番数归一化），放炮 -1，自摸 +1.2，杠 +0.1；中途弃牌零奖励，防止过拟合“拖延”。
- 算法流程：先用 DQN 做小规模自对弈拿到可行策略；再切换 PPO（或 MAPPO）提升稳定性与探索。PPO 超参数起点：学习率 3e-4，clip 0.2，GAE λ 0.95，γ 0.99，batch size 8192，4~8 并行环境。
- 数据收集：并行自对弈（可先 2 玩家近似，逐步扩展到 4 人）；每局以规则判定结束，记录 (obs, action, reward, next_obs, done)。
- 评估：固定一组旧策略作为对手，滚动评测胜率/番数；可加入随机玩家测试鲁棒性。

## 针对你的学习路径
1. 先用 `main.py` 的示例理解编码/接口；自行构造几手牌验证 `evaluate_hand` 与 `possible_actions_after_discard`。
2. 在 Jupyter/脚本中模拟完整回合流程：发牌、摸牌、出牌、响应，确保规则调用正确。
3. 封装一个 OpenAI Gym / PettingZoo 环境，观测向量直接复用 `hand_to_vector`；用随机/贪心策略跑通一局，调试奖励。
4. 训练：先跑 DQN（较易实现）验证动作掩码；再切换 PPO/MAPPO，增加并行环境数，观察胜率曲线。
5. 迭代：收集失败局的状态，人工检查是否存在规则漏洞，再对规则或奖励进行微调。
