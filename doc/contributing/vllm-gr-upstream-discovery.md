# vLLM-GR 上游版本发现

此命令只读查询上游 vLLM 的正式 release、tag 和 CUDA wheel 元数据，生成
`candidate.json`。实现位于 `adapters/vllm_gr/upstream_discovery.py`，不调用 LLM，
不推送分支、创建 PR、改标签或启动设备测试，也不自动生成 Copilot 升级任务。

## 输入与运行

基线锁属于 **GR**，不是 Copilot 的依赖版本锁。先准备所需 GR checkout；默认从
该 checkout 的 `.github/vllm-upstream.json` 读取基线。官方 GR 尚未提交该锁时，
可用 `--baseline-lock` 显式传入对应 GR 基线的 JSON；没有锁则退出 1，不猜测版本，
也不能将待验收的 0.31 候选当作已经通过的旧基线。

```bash
python tools/discover_vllm_gr_upstream.py \
  --gr-repo /path/to/vllm-gr \
  --target-tag v0.31.0 \
  --output /path/to/run/candidate.json

# 外部 GR 锁可加 --baseline-lock /path/to/gr-baseline.json。
# 新进程显式承接前次结果；不传此参数时复用已有的 --output 文件。
python tools/discover_vllm_gr_upstream.py \
  --gr-repo /path/to/vllm-gr \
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
job，仅由 `workflow_dispatch` 或 `schedule` 执行，输出摘要和 artifact。

手动输入包括 GR 仓库、基线 ref、该 checkout 内锁的相对路径和可选目标 tag。
定时默认读取 `vllm-project/vllm-gr:main` 的 `.github/vllm-upstream.json`，
该锁缺失时明确失败。因此定时服务上线前，需要先确定有效的 GR 基线输入；
本次迁移不宣称已经启用持续发现或已经通过 Actions 实跑。

手动触发须先在**工具所在仓库**的默认分支注册工作流，再选择候选 ref；定时
触发也只运行工具仓库默认分支。可以先在已授权 fork 验证，无需先合入 GR 或
PR #920。默认分支尚未注册时，可先通过 push / PR 的 fixture job 验证候选。
正式部署后另核对实际 cron、输入身份和只读权限。

```bash
python -m pytest test/test_vllm_gr_upstream_discovery.py
```

前次 artifact 自动下载、PR 状态衔接、自动任务生成和自动发布属于后续独立
交付，当前工作流不持久化或承接上次发现结果。手动运行需要这种保护时，先保存
artifact，再在本地显式传 `--previous-candidate`。
