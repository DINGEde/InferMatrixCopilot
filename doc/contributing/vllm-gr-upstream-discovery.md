# vLLM-GR 上游版本发现

此命令只读查询上游 vLLM 的正式 release、tag 和 CUDA wheel 元数据，生成
`candidate.json`。版本发现的实现位于 `adapters/vllm_gr/upstream_discovery.py`，不调用 LLM，
不推送分支、创建 PR、改标签或启动设备测试，也不自动生成 Copilot 升级任务。

## 输入与运行

基线锁属于 **GR**，不是 Copilot 的依赖版本锁。先准备所需 GR checkout；默认从
该 checkout 的 `.github/vllm-upstream.json` 读取基线。官方 GR 尚未提交该锁时，
可用 `--baseline-lock` 显式传入对应 GR 基线的 JSON；没有锁则退出 1，不猜测版本，
也不能将待验收的候选当作已经通过的旧基线。

[PR #1044 合入提交](https://github.com/vllm-project/vllm-gr/commit/3bae7484f2d9f495ad52881703cfa6b5a70b49cb)
声明 CUDA vLLM `v0.34.0` 与 vLLM-Ascend `v0.34.0rc1`。这个提交没有随仓提交
`.github/vllm-upstream.json`。在该版本上试跑发现时，传入经过核对的外部 GR 锁，
其中 `vllm.commit` 使用上游 vLLM tag 的 `62d4bc3c7e33b1b6c906e233e6af2d3506c482ca`，
CUDA wheel 选择 `cu130` / `x86_64`。默认行为是发现比基线更新的正式版本，也可以用
`--target-tag` 指定已确认发布的新版本。

```bash
python tools/discover_vllm_gr_upstream.py \
  --gr-repo /path/to/vllm-gr \
  --baseline-lock /path/to/gr-034-baseline.json \
  --output /path/to/run/candidate.json

# 如果 GR checkout 已包含受版本控制的锁，可省略 --baseline-lock。
# 新进程显式承接前次结果；不传此参数时复用已有的 --output 文件。
python tools/discover_vllm_gr_upstream.py \
  --gr-repo /path/to/vllm-gr \
  --baseline-lock /path/to/gr-034-baseline.json \
  --previous-candidate /path/to/run/candidate.json \
  --output /path/to/run/candidate-next.json
```

Python 3.11+ 和 Git 即可运行命令，无需安装 GR、vLLM 或厂商运行时。`GH_TOKEN`
或 `GITHUB_TOKEN` 可用于公开 GitHub API 的读取；命令不打印令牌。
`--gr-repo` 必须指向目标 Git checkout 根目录，报告输出必须位于 GR checkout
以外。程序只通过 AST / TOML / JSON 读取 GR 的 setup、运行时声明和锁，不执行
目标 `setup.py`，不导入 GR 的 `tools.ci.resolve_runtime` 或设备模块。

锁中至少需要 `vllm.tag/commit`、`cuda.variant/arch`、`ascend.tag`。版本须与 GR
源码声明、CUDA pin 和源码版本回退一致。旧版 `_env_check.py` 布局也受支持。
报告中的 `gr_base_sha` 是该 GR checkout 的 HEAD；`from_vllm_commit` 是 GR 锁里
记录的旧版 **vLLM** 提交，二者不能互换。若使用外部或未提交的锁，调用方还需
在验收证据中保留该锁的内容或哈希；GR HEAD 本身不能证明这些未提交输入的身份。

输出保留原 GR 发现草稿的字段和候选身份算法。指定目标必须是比基线更新的正式
版本；自动选择优先当前次版本的新补丁，再考虑下一次版本。带附注 tag 会递归
解析；同名 tag 改指、wheel 缺失或 SHA 变化、声明不匹配时失败并保留前次报告。
没有合适候选时退出 0，报告 `status=no_candidate`。wheel SHA 和大小取自官方
release 资产元数据，并核对按提交划分的 wheel 索引；此命令不下载和执行 wheel，
实际安装仍须另行下载、校验和验收。

## 工作流与合入前验证

`.github/workflows/vllm-gr-upstream-discovery.yml` 的 PR / push 入口只运行离线
fixture 测试，不依赖官方 GR 当前是否已经有锁。在线 `discover` 是单独的只读
job，由 `workflow_dispatch` 执行，输出摘要和 artifact。

手动输入包括 GR 仓库、基线 ref、该 checkout 内锁的相对路径和可选目标 tag。
先在**工具所在仓库**的默认分支注册工作流，再选择包含有效基线锁的 GR ref。
默认锁路径是 `.github/vllm-upstream.json`。启用定时发现前，先确认默认 GR ref
提供有效锁，并通过手动触发验证输入身份、报告和只读权限。

```bash
python -m pytest test/test_vllm_gr_upstream_discovery.py
```

前次 artifact 自动下载、PR 状态衔接、自动任务生成和自动发布属于后续独立
交付，当前工作流不持久化或承接上次版本发现的候选结果。手动运行需要这种保护时，先保存
artifact，再在本地显式传 `--previous-candidate`。

## 冻结性能和精度基线

在 Copilot 的 **Discover vLLM-GR upstream releases** 工作流中选择 `freeze`。
默认 `discover` 也先执行这一阶段。预检从官方 GR `main` 解析出完整 commit
和 Git tree，读取该 commit 的 `tests/baseline/`，再查对应 Buildkite 作业。
遇到合入前的 PR 作业时，按产物记录的实际测试 commit 核对 Git tree。
`freeze` 可独立运行，适合 GR 基线版本锁尚未提交时。把工作流的
`vllm-gr-benchmark-baseline` artifact 和 run ID 保留到本轮升级结束。

候选完成设备测试后，选 `compare`，提供 `baseline_run_id` 和完整 `candidate_sha`。
工作流下载既有快照并检索候选 CI 结果。需要用另外一次 Buildkite 测量时，
可指定 `benchmark_build`，产物仍须匹配所选源码树。本地也可以运行：

```bash
python tools/benchmark_vllm_gr_upgrade.py --output /path/to/benchmark-baseline.json
python tools/benchmark_vllm_gr_upgrade.py \
  --baseline /path/to/benchmark-baseline.json \
  --candidate <full-gr-candidate-sha> \
  --output /path/to/benchmark-comparison.json
```

快照保留已提交门槛、实测指标、运行时版本、工作负载指纹、Buildkite 作业和
工件哈希。冻结后同一输出文件不能覆盖。对照用同型号设备和同一工作负载，
包括权重、tokenizer、样本及有效图配置。索引按源码树和设备查找，
benchmark 缺失、样本变动或身份无法核对时显示 `pending`。

每项指标独立输出相对冻结实测的差值和现行门槛结果。L4 Beam 延迟沿用 3%
容差，也对升级前实测执行相对比较。Recall 按设备选择每任务下限，跌破下限正待
复测时标记 `pending`，前三次均低于下限才判回归。仍过线的精度下降标记
`review`。Video-100 保留精度阻断和时延告警各自的政策。`regression` 的退出码为
2，工作流仍上传报告。`pending` 和 `review` 都会保留原因或逐项差值。

当前直接识别 Beam 的 `result_*.json` 和 Decode Recall 的
`b4_baseline_candidate.json` 及 `b4_repeat_summary.json`。Video-100 还需要 GR
作业随 Offline、HTTP 和 `serving.json` 上传 `video-100-identity.json`。
该工件包含 `commit`、实测 `accelerator`、`model_revision` 与 `workload_sha256`。
由 GR 测试端从已解析的权重和 tokenizer、按序样本与真值、约束和实际执行配置
生成工作负载 SHA256。缺少此工件的历史 Video-100 作业会标记 `pending`。
预检读取 CI 工件，设备实测和正式校准仍由 GR 的 benchmark 作业执行。
