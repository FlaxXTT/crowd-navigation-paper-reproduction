# 复现工作台源码核对

核对版本为 `0a662ebd37afb3817afee8f37c3f9f10e619e90d`。远端 `HEAD` 与本地 `git rev-parse HEAD` 一致。离线目录 `upstream/` 保留这一提交的源树和 Git 对象。本页描述该版本的运行规则；本次执行是否满足规则，须以本次运行记录判定。[固定版本的源码树](https://github.com/FlaxXTT/paper-reproduction-workbench/tree/0a662ebd37afb3817afee8f37c3f9f10e619e90d)

## 上游的实际行为

### 自动编排与异常退出

n8n 依次投递执行与三路审计任务，轮询回执。执行异常进入错误分支。判定通过则存报告；退回、且仍有轮次时才提交反馈并启动下一轮。这里的 CI 指每轮证据提交后的程序化验收。 [`build_workflow.py` 第 68–103 行](https://github.com/FlaxXTT/paper-reproduction-workbench/blob/0a662ebd37afb3817afee8f37c3f9f10e619e90d/build_workflow.py#L68-L103)

### 锁定协议和图表证据

登记时保存独立验收计划及摘要。首次提取 1–48 条限值，每条须有论文原句、已锁定目标和数值边界，每个目标至少有一条指标限值。图中进入门禁的观测还须注明文件、面板和意义。证据不足的图面板可记为 needs_evidence。 [`paper_limits.py` 第 8–67 行](https://github.com/FlaxXTT/paper-reproduction-workbench/blob/0a662ebd37afb3817afee8f37c3f9f10e619e90d/paper_limits.py#L8-L67)、[`coordinator.py` 第 615–625 行](https://github.com/FlaxXTT/paper-reproduction-workbench/blob/0a662ebd37afb3817afee8f37c3f9f10e619e90d/coordinator.py#L615-L625)

### 盲态执行与归档

盲态执行器收到方法材料、匿名目标、脱敏修订动作和稳定工作区。仓库检索延至揭盲。每轮先保存候选，再复跑、检查限值、登记两方证据摘要，随后写揭盲回执。 [`coordinator.py` 第 637–659 行](https://github.com/FlaxXTT/paper-reproduction-workbench/blob/0a662ebd37afb3817afee8f37c3f9f10e619e90d/coordinator.py#L637-L659)、[`coordinator.py` 第 462–482 行](https://github.com/FlaxXTT/paper-reproduction-workbench/blob/0a662ebd37afb3817afee8f37c3f9f10e619e90d/coordinator.py#L462-L482)、[`coordinator.py` 第 735–741 行](https://github.com/FlaxXTT/paper-reproduction-workbench/blob/0a662ebd37afb3817afee8f37c3f9f10e619e90d/coordinator.py#L735-L741)

### 新工作区与独立复跑

复跑方收到固定代码快照、执行条件、新工作区和新令牌。其请求中没有候选输出。协调器从双方逐样本数据核算并逐项校验样本、上报值、重跑一致性及论文容差。服务回执本身不能证明机器隔离。 [`coordinator.py` 第 427–447 行](https://github.com/FlaxXTT/paper-reproduction-workbench/blob/0a662ebd37afb3817afee8f37c3f9f10e619e90d/coordinator.py#L427-L447)、[`reproduction_evidence.py` 第 279–322 行](https://github.com/FlaxXTT/paper-reproduction-workbench/blob/0a662ebd37afb3817afee8f37c3f9f10e619e90d/reproduction_evidence.py#L279-L322)

### CI 决定评审是否启动

两方须同时满足锁定限值。任一断言失败，当轮三路审计、挑刺、仲裁和常规终审跳过，程序直接产生失败反馈；连续失败诊断单独处理。 [`paper_limits.py` 第 69–104 行](https://github.com/FlaxXTT/paper-reproduction-workbench/blob/0a662ebd37afb3817afee8f37c3f9f10e619e90d/paper_limits.py#L69-L104)、[`coordinator.py` 第 660–675 行](https://github.com/FlaxXTT/paper-reproduction-workbench/blob/0a662ebd37afb3817afee8f37c3f9f10e619e90d/coordinator.py#L660-L675)、[`coordinator.py` 第 701–710 行](https://github.com/FlaxXTT/paper-reproduction-workbench/blob/0a662ebd37afb3817afee8f37c3f9f10e619e90d/coordinator.py#L701-L710)、[`coordinator.py` 第 750–766 行](https://github.com/FlaxXTT/paper-reproduction-workbench/blob/0a662ebd37afb3817afee8f37c3f9f10e619e90d/coordinator.py#L750-L766)

### 全新评审上下文

执行器可延续自己的会话，其他 Agent 角色默认 fresh。Bridge 校验唯一请求编号和会话回执，协调器拒收该运行中重复使用的评审会话 ID。复审可接收前轮问题 ID、至多 240 字符的结论和可选断言名。 [`agent_routes.py` 第 80–107 行](https://github.com/FlaxXTT/paper-reproduction-workbench/blob/0a662ebd37afb3817afee8f37c3f9f10e619e90d/agent_routes.py#L80-L107)、[`agent_routes.py` 第 19–25 行](https://github.com/FlaxXTT/paper-reproduction-workbench/blob/0a662ebd37afb3817afee8f37c3f9f10e619e90d/agent_routes.py#L19-L25)、[`coordinator.py` 第 248–256 行](https://github.com/FlaxXTT/paper-reproduction-workbench/blob/0a662ebd37afb3817afee8f37c3f9f10e619e90d/coordinator.py#L248-L256)、[`coordinator.py` 第 396–405 行](https://github.com/FlaxXTT/paper-reproduction-workbench/blob/0a662ebd37afb3817afee8f37c3f9f10e619e90d/coordinator.py#L396-L405)

### 三视角、挑刺与裁决

方法、实验、结果各自审计。另开会话提出至多 32 项疑点；第二位逐条保留或驳回并说明理由。保留项须有可执行修订和可解析的论文与当轮证据引用，才进入仲裁。最终通过还要求模型同意、全部 CI 通过、无悬而未决的审计问题、历史问题复验通过。 [`adversarial_review.py` 第 7–60 行](https://github.com/FlaxXTT/paper-reproduction-workbench/blob/0a662ebd37afb3817afee8f37c3f9f10e619e90d/adversarial_review.py#L7-L60)、[`coordinator.py` 第 507–530 行](https://github.com/FlaxXTT/paper-reproduction-workbench/blob/0a662ebd37afb3817afee8f37c3f9f10e619e90d/coordinator.py#L507-L530)、[`coordinator.py` 第 742–761 行](https://github.com/FlaxXTT/paper-reproduction-workbench/blob/0a662ebd37afb3817afee8f37c3f9f10e619e90d/coordinator.py#L742-L761)

### 任务和问题的去重

异步任务按运行、轮次、角色组成的键只提交一次。断言沿用原 ID；审计问题由角色、目标、措辞和位置计算短摘要，终审文字意见由原文计算摘要。相同键合并，未通过复验的旧问题继承。不同措辞可能产生不同键。 [`coordinator.py` 第 259–289 行](https://github.com/FlaxXTT/paper-reproduction-workbench/blob/0a662ebd37afb3817afee8f37c3f9f10e619e90d/coordinator.py#L259-L289)、[`reproduction_evidence.py` 第 435–489 行](https://github.com/FlaxXTT/paper-reproduction-workbench/blob/0a662ebd37afb3817afee8f37c3f9f10e619e90d/reproduction_evidence.py#L435-L489)

### 轮次预算和停止条件

最多 3 轮。连续两轮 CI 失败立即停止，由单次诊断调用读取最近两轮各至多 8 项摘要。协调器先落盘并加锁，诊断报错也会停止。内置聊天接口的诊断输出上限为 1,024 token。达到轮数上限仍未获批则报告 needs_review。 [`coordinator.py` 第 533–571 行](https://github.com/FlaxXTT/paper-reproduction-workbench/blob/0a662ebd37afb3817afee8f37c3f9f10e619e90d/coordinator.py#L533-L571)、[`coordinator.py` 第 751–771 行](https://github.com/FlaxXTT/paper-reproduction-workbench/blob/0a662ebd37afb3817afee8f37c3f9f10e619e90d/coordinator.py#L751-L771)、[`live_adapters.py` 第 303–318 行](https://github.com/FlaxXTT/paper-reproduction-workbench/blob/0a662ebd37afb3817afee8f37c3f9f10e619e90d/live_adapters.py#L303-L318)、[`coordinator.py` 第 793–812 行](https://github.com/FlaxXTT/paper-reproduction-workbench/blob/0a662ebd37afb3817afee8f37c3f9f10e619e90d/coordinator.py#L793-L812)

## 本地迁移与判定边界

- Windows 本地编排与独立工作目录属于本次执行方式。上游桌面程序面向 macOS；完整实时模式要求独立执行器、复跑服务及评审端。操作系统进程隔离与全新模型会话须分别提供证据。
- 若本地给代码差异、参数、种子或场景建立排重指纹，固定生成退回理由，或因无新材料提前结束，应列为本地策略。上述源码的确定性停止条件为获批、轮次用尽、连续两轮 CI 失败，以及编排任务异常。
- 上游未给这篇人群导航论文设定任何具体数值、几何阈值或审阅通过票数。缺失作者输入时，候选与复跑一致只说明同一输入下可重复。论文数值的验收另需可比的协议、数据和来源明确的容差。

## 离线核对

在本文件所在目录执行以下只读命令。第二条显示原始提交中的代码，第三条检查工作树与提交的差异。

```powershell
git -C upstream rev-parse HEAD
git -C upstream show HEAD:coordinator.py
git -C upstream diff --exit-code HEAD
```

