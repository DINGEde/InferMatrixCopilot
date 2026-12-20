---
title: CI and benchmark validation for GR upgrades
created: '2026-12-08'
updated: '2026-12-20'
type: rule
tags: [vllm-gr, ci]
sources:
- https://github.com/vllm-project/vllm-gr/pull/1220
- vllm-project/vllm-gr@a6486594ccb3bcaddd54fe05b34d79b287b73416:docs/contributing/ci/benchmark_acceptance.md
- vllm-project/vllm-gr@3bae7484f2d9f495ad52881703cfa6b5a70b49cb:docs/contributing/ci/benchmark_acceptance.md
- https://github.com/vllm-project/vllm-gr/actions/runs/48023348401/job/147329716463
- https://buildkite.com/vllm/vllm-gr/builds/224/list?sid=01a25483-792a-4a56-a8a3-0f858187684d
- https://buildkite.com/vllm/vllm-gr/builds/230/list?sid=01a254f1-6072-4c32-b29e-05fcbb976e37
- https://buildkite.com/vllm/vllm-gr/builds/233
---

# CI and benchmark validation for GR upgrades

## GR-PACKAGING-GATES — Test selection and benchmark identity

- **Trigger** An upstream upgrade, test move, Buildkite selector change, or update to a benchmark profile or floor.
- **Check** Compare collection against the selected Ready, Merge and Nightly job definitions with strict test levels. Run all configured Linux static hooks after fixing a fail-fast error. Resolve the effective graph grid, token budget, workload and device baseline before the benchmark. Apply the same effective override to the runner and comparator.
- **Avoid** Counting a skipped or unmatched selection as passing, or applying a floor calibrated for a different hardware model. Preserve the calibration evidence when updating a threshold.
- **Acceptance** Record selected and executed tests, the static checks and source identity, the normalized benchmark inputs and the matching device result. Follow [packaging and test entrypoints](architecture.md) and the [attention comparison rule](../attention/rules.md).

## GR-PACKAGING-AGENT — Buildkite job fails before startup

- **Trigger** A Buildkite device attempt has no start timestamp or test process and reports an agent or container startup failure.
- **Check** Identify the job attempt, queue, agent assignment and image digest. Retry the affected job when authorized and retain both attempts. If the failure recurs before startup, inspect the corresponding Pod Events and retain the container name and kubelet reason when available.
- **Avoid** Inferring a pytest or kernel failure from the agent exit alone. Keep the exact provisioning reason unresolved when the visible log is incomplete.
- **Acceptance** Record the new attempt's executed test result, or the provisioning evidence and remaining blocker. See the [Buildkite entrypoints](architecture.md) and [Worker readiness boundary](../model-runner/architecture.md).

## REV-Upgrade — vLLM 版本升级与回滚

- **触发** 升级 vLLM 或变更平台运行时约束。
- **必须** 按平台区分目标版本和保留版本，逐项审计补丁、协议字节、slots、IPC 回执与暂停恢复语义。上游已覆盖的实现应删除并同步补丁清单。
- **禁止** 仅修改依赖文件，或把必须配套的执行器和版本约束拆成无法独立回滚的提交。
- **验收** 按[升级 SOP](runtime-upgrade.md)验证干净环境安装、跨进程序列化和生命周期。确认安装元数据、镜像、运行检查和对应 Worker 能一起回滚。

## REV-RankParity — Beam 逐样本精度验收

- **触发** 运行时或编译配置改变，要求排序输出兼容旧版。
- **必须** 固定模型、样本顺序和请求宽度，记录引擎初始化后的实际配置。按样本比较 Top-K 集合、有序列表、分数和整体 Recall，记录图回放及回退。
- **禁止** 用聚合指标无显著变化证明排序一致，或将局部兼容开关推广为全局默认。
- **验收** 对必须显式设置的开关，比较器应拒绝缺失和相反值。按[对照实验](https://github.com/vllm-project/vllm-gr/pull/1220#discussion_r4977514077)隔离变量复测，注明实验版本和最终代码的差异。

## REV-PerfProof — 性能基线与版本证据

- **触发** 跨版本比较涉及脚本、计时边界或目标设备变化。
- **必须** 核对硬件、负载、输入指纹、预热、输出物化、解码与同步。保留脚本摘要，同组 A/B 和校准使用相同脚本。计时语义改变后更新协议并重新校准。
- **禁止** 直接用候选数据覆盖已审核基线，或对缺少匹配基线的设备宣称性能持平。
- **验收** 按[门禁协议](https://github.com/vllm-project/vllm-gr/blob/a6486594ccb3bcaddd54fe05b34d79b287b73416/docs/contributing/ci/benchmark_acceptance.md)分别报告测量故障、无法判定及真实回退。记录全量、复测和最终提交，核对代码树与未覆盖路径。
