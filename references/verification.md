# 快照、验收和构建

以下命令仅是工具接口，按实际系统替换路径；需要 Python 3.9 或更新版本。先阅读目标工程 `.ioc`、源码和硬件约束，明确实际期望值，不要照搬样例配置。

## 隔离副本

```text
python scripts/transaction.py create --source <工程目录> --workspace <不存在的独立目录>
python scripts/transaction.py diff --workspace <独立目录>
python scripts/transaction.py restore --workspace <独立目录> --destination <不存在的独立目录>
```

`create` 生成 `baseline`、`working` 和 SHA-256 文件清单；修改或生成只能在 `working` 中进行。创建时会比对复制前后的原工程和两份副本；拒绝符号链接或 Windows reparse point。`diff` 先核验基线，再报告新增、删除、修改的文件；`restore` 只恢复到全新目录。失败可能留下不完整目录供检查。工具不会应用或回滚到原工程：审阅差异并确认原工程没有并发变化后，按用户授权处理。它不保护快照清单免受恶意篡改，也不保证并发修改时的原子性。

## 迁移和生成超时

1. 读取 `.ioc` 的 `MxCube.Version` 和 `MxDb.Version`，对照实际运行的 CubeMX 与数据库。加载旧工程可能需要选择迁移或兼容模式。兼容模式可能下载缺失的旧数据库。按任务授权和本地依赖选择，保留迁移差异。
2. 给 `cubemx_guard.py` 传入 `--workspace <快照目录>`，计划指向其中的 `working`。把事件与日志写在 `baseline` 和 `working` 之外。控制器核验快照，退出后记录相对基线的 `workspace_diff` 或 `workspace_diff_error`。运行环境和计划仍负责限制生成路径及外部脚本。
3. `timeout_stage` 为 `config_load` 或 `project_generate` 时，检查日志和实际弹窗以定位卡住的位置。NVIC 等生成确认出现前，CubeMX 可能已保存新的 `.ioc`，而对应源码仍来自基线。保留此副本为失败证据，用 `restore` 恢复到新目录，再为新尝试建立快照。即使文件清单无差异，也要按退出状态判断生成是否完成。

## 明确的生成验收

保存 JSON 规格（相对路径均相对于工程根目录；`.ioc` 值与文件中的原始文本一致）：

```json
{
  "ioc": "FlightController.ioc",
  "ioc_values": {"PA9.Signal": "USART1_TX", "PA10.Signal": "USART1_RX"},
  "files": ["Core/Src/usart.c", "Core/Inc/usart.h"],
  "functions": [{"file": "Core/Src/usart.c", "name": "MX_USART1_UART_Init"}],
  "unchanged_ioc_prefixes": ["RCC.", "NVIC."],
  "user_code_files": ["Core/Src/usart.c"]
}
```

```text
python scripts/verify_project.py --project <工作副本> --baseline <基线> --spec <规格.json>
```

工具只检查显式要求的项，返回 JSON 和退出码；缺基线、缺文件、内容不符或 USER CODE 标记不匹配视为失败。函数仅作文本级定义检查，不是 C 解析或语义验证；`.ioc` 解析并非完整 Java properties 实现。未经列出的项没有验证，不能从通过结果推断接线、运行频率或硬件安全。

需要检查所有 `.ioc` 属性时，加入 `"allowed_ioc_changes": ["PA8.Signal", "PA8.Locked"]`，按任务列出可变化的**完整属性名**。此列表为差异白名单，目标值用 `ioc_values` 断言。若 CubeMX 为新引脚重新编号，只加入核实过的 `Mcu.Pin<n>` 键。将已获授权且核实过的版本变更列入白名单。两种配置差异检查都在 `changes` 中报告键和前后值，`null` 表示键缺失。验收失败时可以按授权进行诊断构建，最终报告仍应给出未通过的验收项。

## 强制 DMA 中断

CubeMX 6.18.1 实测中，`NVIC.ForceEnableDMAVector=true` 会强制启用已分配 DMA 资源的中断。用 `NVIC get_enable_state <IRQ>` 分别在改引脚前后、保存前后回读，再核对写盘的 `.ioc`、生成的 `dma.c` 和中断处理函数。

- **F1 RemoteControl（STM32F103C8T6）。** ADC1 使用 `DMA1_Channel1`。关闭 `DMA1_Channel1_IRQn` 后回读为 `false`，再次保存会将该 IRQ 写为 `true`。
- **F4 STM32F407VGT6。** ADC1 使用 `DMA2_Stream0`。关闭 `DMA2_Stream0_IRQn` 后，执行 `set pin PA5 GPIO_Output` 即回读到 `true`，此时尚未执行保存。保持 PA5 未配置、关闭 IRQ 后直接执行 `config save`，也会重新打开 IRQ。三轮 PA5 生成均写入 `true`，并生成 `HAL_NVIC_EnableIRQ` 和对应的 DMA 中断处理函数。
- 关闭强制选项会改变 `NVIC.ForceEnableDMAVector`。F1 和 F4 对照的 `.ioc` 均省略了对应 IRQ 条目。F4 对照还确认生成的中断启用调用和处理函数随之消失，ADC1 的 DMA 配置仍在。

## 保留基线配置的局部合入

任务只改目标引脚时，先核对该引脚的配置与源码片段是否可独立合入。

1. 保留原样生成物和严格验收报告，在同一基线下另建工作副本。只合入目标引脚的 `.ioc` 属性及必要的 `Mcu.Pin<n>`、`Mcu.PinsNb` 变化。对照前后引脚表，确认其他引脚的信号与基线一致。RemoteControl 实测合入的是 `PA8.Signal=GPIO_Input`、`PA8.Locked=true` 及引脚列表变化。
2. 从实际生成物只合入目标引脚的初始化片段。RemoteControl 对应 `Core/Src/gpio.c` 中 PA8 的 `GPIO_MODE_INPUT` 和 `GPIO_NOPULL`。在构建前审查文件差异，核对 NVIC、DMA、中断处理函数和链接脚本与基线一致。
3. 用原规格运行 `verify_project.py`，保持 `allowed_ioc_changes` 和 `unchanged_ioc_prefixes` 的约束，再构建并检查目标 ELF。在报告中注明是局部合入。按上述实测条件再次用 CubeMX 6.18.1 保存，强制规则仍会打开对应 IRQ。局部合入的副本每次再保存或重生成后，都要检查差异并用原规格验收。

### F4 仅合入 PA5 实测

1. **准备 IRQ 关闭的基线。** STM32F407VGT6 实测留存的原始 `.ioc` 中，PA5 未配置、`NVIC.ForceEnableDMAVector=true`，`NVIC.DMA2_Stream0_IRQn` 首字段为 `false`。当时只留存了 `.ioc`，因此在新隔离副本中临时把 `NVIC.ForceEnableDMAVector` 设为 `false`，保持 PA5 未配置，用 CubeMX 6.18.1 执行 `NVIC disable DMA2_Stream0_IRQn`，回读 `false` 后保存并生成。逐键比对确认生成的 `.ioc` 只改了强制选项、删掉了该 IRQ 条目。核对 `Src/adc.c` 仍将 ADC1 连接到 `DMA2_Stream0`，`Src/dma.c` 无该 IRQ 的启用调用，`Src/stm32f4xx_it.c` 无对应处理函数。保留生成日志和生成的 `.ioc`，再将留存的原始 `.ioc` 原样放回该隔离副本，用 `transaction.py create` 建立快照。基线因此保留 `ForceEnableDMAVector=true` 和显式关闭的 IRQ，源码对应 IRQ 关闭的状态。
2. **用同一规格验收原样生成物。** 白名单只允许 `PA5.Signal`、`PA5.Locked`、`Mcu.Pin1`、`Mcu.Pin2` 和 `Mcu.PinsNb`，并检查 `ADC1.`、`Dma.`、`NVIC.` 和 `RCC.` 与基线一致。原样生成物将 `NVIC.DMA2_Stream0_IRQn` 的首字段改为 `true`，同时触发目标值、NVIC 前缀和白名单三项检查失败。新增 DMA 中断处理函数也带来了新的 `USER CODE` 区段，使 `Src/stm32f4xx_it.c` 的区段比较失败。
3. **只合入 PA5。** 在快照的 `working` 中，从原样生成物合入上述五个属性和 `Src/gpio.c` 中 `MX_GPIO_Init` 的 PA5 初始化，包括初始低电平、推挽输出、无上下拉和低速。文件差异只有 `F407DmaProbe.ioc` 和 `Src/gpio.c`。用同一份规格重跑 `verify_project.py`，35 项全部通过。使用 CMake Debug 预设、ARM GCC 14.3.1 和 Ninja 1.13.1 在独立构建目录成功链接 `F407DmaProbe.elf`，符号表中的 `DMA2_Stream0_IRQHandler` 仍是指向 `Default_Handler` 的弱符号。构建后复核，工程文件差异仍只有上述两项。

## 构建

在已审阅的工作副本里，根据工程实际 `CMakePresets.json` 和工具链选择构建命令；有 Debug 预设时可使用 `cmake --preset Debug` 和 `cmake --build --preset Debug -j 1`。CMake 配置过程会执行工程脚本，先检查来源；构建结果不能代替上面的配置验收或实板验证。`doctor.py` 可检查本机工具路径和版本，但不会启动 CubeMX，也不能证明固件包兼容或环境离线。

如果 GNU ld 报链接脚本语法错误，先保留失败日志并与基线比较。CubeMX 6.18.1 在 RemoteControl 重生成时重写了 `_Min_Stack_Size` 行，留下游离的注释第二行。仅当差异精确匹配这一截断时，可以在快照工作副本内恢复原注释：

```text
python scripts/transaction.py repair-linker-comment --workspace <快照目录> --file <工程内相对路径.ld>
```

此命令在快照目录保留 `<文件名>.before-repair`，再将已核验的基线内容恢复到工作副本。栈值或其它内容发生变化时会拒绝。恢复后重新构建并检查目标 ELF，报告原样生成的失败和恢复后的构建结果。
