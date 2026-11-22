# F103 固定示例准备

这里的脚本面向 `FixedF103Patched` 验证示例。需要 Python 3.9+ 和本机合法取得的 STM32Cube FW_F1 V1.8.7。请使用与输入分离且尚不存在的目标目录。失败时可在目标目录检查已有输出和日志。

## 已有生成基线

```text
python scripts/prepare_fixture.py --baseline <已有 FixedF103Patched 基线> --firmware <F1 V1.8.7 目录> --destination <新目录>
```

脚本检查目标 `.ioc` 的 MCU、PA5 及固件相对路径；复制前后检查基线与固件源文件清单和 SHA-256，并比较目标清单及哈希。它拒绝链接和 reparse point；快照不是并发修改的原子锁。

## 交互式 `-i` 路径

适合逐条查询、修改与回读配置，以及定位生成失败前最后一条成功命令。

先准备**实际可用的 CubeMX 6.18.1 交互启动 JSON**：格式见[探针记录](probe-record.md)，应启动 `-i`，并根据任务要求预先验证网络与写入隔离。常规模板不提供隔离；[Windows 实验性方案](offline-windows.md)需要单独准备权限和应用副本。不要指向真实工程或自动修改 CubeMX 安装。

```text
python scripts/bootstrap_fixture.py --firmware <F1 V1.8.7 目录> --launch <已准备的 launch.json> --destination <新目录>
```

脚本复制并核对固件包，使用 `cubemx_guard.py` 依次检查版本、加载 F103、设置并回读 PA5、生成 CMake 工程，再检查 `.ioc`、关键文件和 GPIO 初始化函数。结果、计划与原始日志保存在新目录；非零退出或指定错误会使操作失败。通过只表示明确列出的检查通过，**不表示构建、实板或隔离已验证**。

Windows 本机 CubeMX 6.18.1 的未修改生成器曾因重复路径而缺失 `sysmem.c`、`syscalls.c`。真实首次重建成功的探针使用了临时副本中的生成器路径修正；本仓库不包含该修正，也不会自动应用。若原版遇到上述错误，保留日志并停止，不要补造成功。其他版本需要先验证，不应放宽版本检查。

生成前后固件文件的 SHA-256 清单会比较；本流程不保证捕获扫描之间发生又恢复的短暂并发修改。目标工程需按[验收工作流](verification.md)进一步核对和编译。

## 安静模式 `-q` 路径

适合自动执行固定的 F103 示例生成和 Debug 构建。脚本在新目录从零生成 `STM32F103CBT6` 工程，将 PA5 设为 GPIO 输出，并使用生成的 CMake preset 编译。运行前让 `PATH` 能找到 CMake、Ninja 和 `arm-none-eabi-gcc`。

```powershell
$CubeMX = '<CubeMX 安装目录>/STM32CubeMX.exe'
$Firmware = '<STM32Cube_FW_F1_V1.8.7 目录>'
$Output = '<尚不存在的工作目录>'
python scripts/doctor.py --cubemx $CubeMX --check-quiet
python scripts/quiet_fixture.py --cubemx $CubeMX --firmware $Firmware --destination $Output
```

`doctor.py --check-quiet` 用 `-q` 执行 `get version` 和 `exit`。退出码为 0 且输出包含版本查询成功才报告支持。无法验证时返回非零并输出原因。构建入口会在创建输出目录前执行同一探针。Windows 路径使用安装自带的 Java 控制台启动器。CubeMX 6.18.1 的 `-q` 仍会初始化 AWT，需要可用的图形会话。离线运行需要外部网络隔离。

Windows 的 `-q` 启动器给当前 JVM 传入 `-DMX_UPDATER_SKIP_UPDATE=1`，跳过启动时下载新的固件目录定义。CubeMX 6.18.1 可在下载完成之前执行批处理，此时空目录会导致固件被标记为不可用，项目名重置为 `Untitled`。

成功时输出 ELF 路径 `output/FixedF103Patched/build/Debug/FixedF103Patched.elf`。从工作目录中的 `cubemx.log`、`configure.log` 和 `build.log` 可查看各阶段输出。

Windows 上可用未修改的 CubeMX 6.18.1 安装运行此流程。首次生成时，CubeMX 会在复制 `sysmem.c` 和 `syscalls.c` 时拼接两次工程路径。脚本只识别这两项的精确重复路径错误，从同一安装的内置模板补齐缺失文件。原始报错留在 `cubemx.log`，成功结果的 `restored_system_sources` 列出补齐的文件。其他生成错误或缺失文件仍会使流程失败。
