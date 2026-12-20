---
title: 模型与后端隔离
created: '2026-12-20'
updated: '2026-12-20'
type: rule
tags: [vllm-gr, execution-platforms]
sources:
- vllm-project/vllm-gr@a6486594ccb3bcaddd54fe05b34d79b287b73416:tests/platforms/test_runtime_boundaries.py
- https://github.com/vllm-project/vllm-gr/pull/1220
---

# 模型与后端隔离

## REV-Isolate — 推理框架主干与模型、后端隔离

- **触发** 修改共享 Engine、Scheduler、请求入口或 Worker 生命周期时，检查新增导入、判断、默认值和注册副作用。
- **必须** 主干只消费公共契约。模型判断和能力声明放入 `vllm_gr/models/`，模型层不判断设备。由 `vllm_gr/platforms/` 组合能力与设备约束，执行细节归入平台或 `vllm_gr/v1/worker/<backend>/`。部署特例留在对应配置。
- **禁止** 在主干或共享 helper 引入模型类、厂商分支和专用开关。保持代码整洁，复用已有接口，删除失效补丁、临时转发和重复适配。
- **验收** 在无需设备插件的环境执行 [运行时边界测试](https://github.com/vllm-project/vllm-gr/blob/a6486594ccb3bcaddd54fe05b34d79b287b73416/tests/platforms/test_runtime_boundaries.py)，确认主干不选择具体模型或设备、模型不引用后端、平台负责准入。扩展扫描范围以覆盖新增共享路径。
