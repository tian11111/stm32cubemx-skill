# CubeMX 探针记录

以下是历史实测摘要。原始日志、临时运行器、CubeMX 软件与固件包不在本仓库中，不能据此独立复现这些实验。各例均未验证实板。

## 已观察的行为

- 2026-11-22，Windows、CubeMX 6.18.1：完整 RemoteControl 工程在版本迁移选择处阻塞。NVIC 确认出现前，CubeMX 已保存 `.ioc`，此时 GPIO 源码仍来自基线。加入快照审计后，真实复测区分了加载超时与生成超时，并从基线恢复了生成超时的工作副本。对同一工程已留存的原样生成物，逐键验收检出了 `NVIC.DMA1_Channel1_IRQn` 的变化。原样构建因 `_Min_Stack_Size` 跨行注释被截断而链接失败，精确恢复注释后通过 Debug 构建。复测的生成确认阶段受桌面工具故障阻塞，构建复测使用上次实机生成的保留副本。
- 同一 RemoteControl 工程（STM32F103C8T6、F1 V1.8.7）后续完成了用户确认后的现场生成。ADC1 使用 `DMA1_Channel1`。`NVIC.ForceEnableDMAVector=true` 时，执行 `NVIC disable DMA1_Channel1_IRQn` 可回读 `false`，再次保存后的 `.ioc` 记录为 `true`。只合入实机生成的 PA8 配置和 GPIO 初始化后，副本仅修改 `.ioc` 和 `gpio.c`，全部 13 个 NVIC 属性与基线一致，原白名单下的 86 项检查和 Debug 构建均通过。操作见[保留基线配置的局部合入](verification.md#保留基线配置的局部合入)。
- 2026-11-23，Windows、原版 CubeMX 6.18.1、STM32F407VGT6、F4 V1.28.3。使用 PA0 的 ADC1 和 `DMA2_Stream0`（通道 0）。强制选项开启时，三个隔离副本均先关闭 `DMA2_Stream0_IRQn` 并回读 `false`，再将 PA5 设为 `GPIO_Output`。设置后、保存前即回读到 `true`。三轮均成功保存和生成，`.ioc` 中的 IRQ 均为 `true`，`dma.c` 启用该 IRQ，`stm32f4xx_it.c` 的 `DMA2_Stream0_IRQHandler` 调用 `HAL_DMA_IRQHandler(&hdma_adc1)`。保持 PA5 未配置的对照中，关闭 IRQ 后直接保存也会将它打开，写盘的 `.ioc` 只有该 IRQ 条目变化。关闭强制选项的对照中，修改 PA5、保存期间 IRQ 保持 `false`，生成后的 `.ioc` 省略该 IRQ 条目，源码保留 ADC1 的 DMA 配置，IRQ 启用调用及对应处理函数均未生成。此轮验证了保存和生成，未构建。
- 同一 F4 工程随后验证了 PA5 局部合入。以留存的 `.ioc` 和补生成的 IRQ 关闭源码建立基线。PA5 原样生成物因打开 `DMA2_Stream0_IRQn` 并添加相应的 `USER CODE` 区段，未通过原规格。合入后只改动 `F407DmaProbe.ioc` 和 `Src/gpio.c`，同一规格的 35 项检查全部通过，Debug 构建成功链接 `F407DmaProbe.elf`。[基线准备与验收步骤](verification.md#f4-仅合入-pa5-实测)
- 2026-11-11：从本机 F1 V1.8.7 固件包、已准备的零 capability AppContainer 和临时修正的 CubeMX 6.18.1 副本，通过 `bootstrap_fixture.py` 从空目录生成 F103 示例；控制器及明确的 GPIO、系统文件检查通过，固件复制前后哈希一致。此实验未验证构建或实板，也不能推广至未经修正的生成器。
- 2026-11-11：使用独立目录固定固件包与 F103 基线的相对位置后，在 Windows 上通过 CubeMX 6.18.1 临时修正副本完成加载、修改和重生成，并通过目标配置与文件验收。准备脚本只接受指定版本与预期相对路径，并拒绝已有输出目录；实际包和基线不随仓库发布。
- 对此前 `0xC0000008` 退出问题增加了目标进程退出码与控制器终止动作记录：3 次版本查询、3 次重生成，以及 8 次带终止动作记录的重生成均正常。8 次中目标进程和启动器返回码均为 0，未记录强制终止。此前异常未复现、根因未知，不应视为已经修复。
- 2026-11-10，Windows、CubeMX 6.18.1：在零 capability AppContainer 中分别加载 `STM32G030F6Px`（TSSOP20）和 `STM32L412RBTx`（LQFP64），查询 PA5 功能、设为 `GPIO_Output`、回读并导出引脚 CSV，命令均成功。G0 使用仓库实验性离线启动器又完成一次同样的配置。两个系列没有验证代码生成、构建或硬件；本机未找到其固件包，不能将工具显示的固件版本视为已安装。运行所用临时应用副本含 F4 生成器补丁，但这两次没有执行生成。
- 实验性 Windows 启动器在既有权限的临时副本上完成 CubeMX 版本查询与 G0 配置，日志记录 `appcontainer=1 capabilities=0`；错误 SID 在目标启动前被拒绝，随后成功复用相同 profile 名称。此前以新增目标 SID 查询进行的一次尝试在退出时出现 `0xC0000008`；移除该查询后对照成功，根因未完全确认。启动器仅在已准备的环境下实测，准备步骤及限制见 [offline-windows.md](offline-windows.md)。
- Windows 上 CubeMX 6.18.1、F103：在已有工程的临时副本中，将 PA6 改为 `GPIO_Output`；同一交互会话回读并重生成后，`.ioc` 和 `gpio.c` 反映了修改，其他引脚信号与 RCC 参数未改变，工程构建成功。
- 无效引脚信号返回 `KO` 后，交互控制器没有发送后续生成命令；普通 CubeMX 批处理遇到 `KO` 则可能继续。控制器还经历过模拟异常测试。
- F103 时钟实验中，`clock set PLLMUL 8` 和 `9` 分别对应工具读数 64 MHz 和 72 MHz；C 宏形式曾返回 `KO`，`clock set hclk` 曾阻塞。不能将这些结果推广到所有器件或版本。
- Windows 上 CubeMX 6.18.1、F407：空目录生成返回 `OK`，但日志中 `syscalls.c`、`sysmem.c` 写入路径重复拼接了工程绝对路径，文件未生成。对临时程序副本的字节码检查发现 `MakefileGenerator.addGccSystemFiles` 无条件将工程路径拼在源码目录前；此处源码目录已经是绝对路径。相对工程路径的对照实验则在保存配置时出现空路径根异常。
- 对仅用于探针的临时 CubeMX 副本修正两处路径拼接后，F407 全新工程自动生成两份源码，并在无网络 capability 的 AppContainer 内以本机 Clang/LLD、GCC 库和临时兼容链接脚本构建成功。生成的 CMake 文件仍包含重复源文件条目及绝对路径。该临时补丁不在本仓库，仅覆盖探针条件。该次空目录实验未验证原版生成器可一次完成生成，也未验证标准 GCC/Ninja 构建。
- 网络自检只覆盖本机回环及本机网卡测试端口：普通进程连接成功，零网络 capability 的 AppContainer 进程未连接成功。这不证明所有网络路径均已测试。Java 参数和交互控制器本身都不提供操作系统级网络隔离。

## 常规 Windows 交互启动模板

此模板仅展示控制器的 `launch.json` 格式，入口来自安装手册，**未在上述同等离线隔离条件下单独验证**；它不限制网络和磁盘写入。将路径替换为本机 CubeMX 的绝对路径，并按实际安装检查参数。

```json
{
  "argv": [
    "C:/PATH/TO/STM32CubeMX/jre/bin/java.exe",
    "-Dfile.encoding=UTF8",
    "--add-opens=java.desktop/java.awt=ALL-UNNAMED",
    "--add-exports=java.desktop/sun.awt=ALL-UNNAMED",
    "-Djavax.net.ssl.trustStoreType=WINDOWS-ROOT",
    "-jar",
    "C:/PATH/TO/STM32CubeMX/STM32CubeMX.exe",
    "-i"
  ],
  "cwd": "C:/PATH/TO/STM32CubeMX",
  "env": {}
}
```
