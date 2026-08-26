# INTEGRATION.md — 反指纹浏览器内核对接文档 （portablelinux 移植 - ponytail: 复用 Windows 文档，启动器与路径已适配 Linux）

> 本文档面向**上一级业务系统**（Electron 封装层/自动化驱动层）的对接。
> 本项目只提供**浏览器内核层**能力——所有业务功能（账号管理、代理池、随机指纹引擎、
> 参数联动生成、鼠标轨迹插值、UI、团队协作等）在**其他项目**实现，不在本仓库范围。

---

## 1. 项目定位与边界

| 维度 | 说明 |
|---|---|
| 本质 | Chromium 151（ungoogled-chromium-windows）定制补丁——**指纹伪装浏览器内核** |
| 交付形态 | `build/src/out/Default/chrome` + `launch.sh` 启动器 + 配置驱动的指纹能力 |
| 业务层 | **不在本项目**——由上一级系统（Electron 等）基于本内核 + 配置 + CDP 实现 |
| 隔离模型 | **每实例一 profile**（`--user-data-dir` / launch `-ProfileDir`）——业务系统为每个账号环境启动独立实例 |
| 零干预原则 | 无 FP_CONFIG 配置时浏览器行为与官方 Chromium 完全一致 |

## 2. 对接总览

```
业务系统（Electron/驱动层）
  │  ① 生成配置（JSON——含约束校验，见 §5）
  │  ② 调用 launch.sh（或直接启动 chrome）
  ▼
本内核（chrome + fp-fingerprint.patch）
  │  ③ 读取 FP_CONFIG（环境变量/文件）→ 各指纹面生效
  │  ④ 可选：开启 CDP 调试端口 → 自动化/验证
  ▼
目标网站（收到伪装后的指纹 + 网络特征）
```

## 3. 启动接口（launch.sh）

```powershell
powershell -File launch.sh `
  -ProfileDir "profiles\acct_001"   # 独立 profile（账号隔离）
  -FPConfig   "profiles\acct_001\config.json"  # 指纹配置（JSON 文件）
  -UserAgent  "Mozilla/5.0 (Windows NT 10.0; Win64; x64) ... Chrome/151.0.7922.108 Safari/537.36"
  -Lang       "en-US"               # navigator.language + Accept-Language 头（--accept-lang 联动）
  -Proxy      "socks5://u:p@1.2.3.4:1080"   # 可选：代理透传
  -WindowSize "1920,1080"           # 窗口/视口尺寸
  -DebugPort  9222                  # CDP 端口（默认 0=关闭——不开则不暴露调试面）
  -Headless                        # 可选：无头模式（建议业务场景用有头）
```

| 参数 | 类型 | 默认 | 说明 |
|---|---|---|---|
| `-ProfileDir` | string | 自动 | 独立用户数据目录（每账号环境必须独立） |
| `-FPConfig` | string | '' | 指纹配置 JSON 文件路径 |
| `-UserAgent` | string | '' | UA 注入（含网络头；**建议必传**——headless 默认 UA 含 HeadlessChrome） |
| `-Lang` | string | zh-CN | 语言（navigator.language/languages + **Accept-Language 请求头**） |
| `-Proxy` | string | '' | HTTP/SOCKS5 代理（透传） |
| `-WindowSize` | string | 1366,768 | 窗口尺寸（与 screen 配置联动注意，见 §5.2） |
| `-DebugPort` | int | 0 | CDP 端口（0=关闭——**默认不开**，仅自动化/验证时开启） |
| `-Headless` | switch | - | 无头模式 |
| `-KeepSandbox` | switch | - | 保留沙箱（默认关闭以兼容自动化） |
| `-StartUrl` | string | '' | 启动即打开的 URL |

## 4. 指纹配置（FP_CONFIG）

### 4.1 传递方式（优先级从高到低）

1. **`FP_CONFIG_DATA` 环境变量**：内联 JSON（推荐——沙箱安全、无文件依赖）
2. **`FP_CONFIG` 环境变量**：指向 JSON 文件路径
3. **`FP_<KEY>` 环境变量**：单键回退（如 `FP_SCREEN_WIDTH=1920`）

### 4.2 值类型规则（**重要——错误类型静默失败**）

| 读取器 | JSON 格式 | 示例 |
|---|---|---|
| `FpConfigInt`/`FpConfigInt64` | **数字（无引号）** | `"screen_width": 1920` |
| `FpConfigString` | **带引号字符串** | `"tz_id": "America/New_York"` |

> 数字键写成带引号字符串会**解析失败返回默认**（功能静默不生效）——对接时务必按类型写。
> 未列出的键不写即可（零干预——不传 = 真实值）。

### 4.3 配置示例

```json
{
  "hardware_concurrency": 8, "device_memory": 8, "max_touch_points": 10,
  "screen_width": 1920, "screen_height": 1080,
  "screen_avail_width": 1920, "screen_avail_height": 1040,
  "screen_color_depth": 24, "do_not_track": "1",
  "audio_sample_rate": 48000, "audio_max_channels": 4, "audio_output_latency_ms": 25,
  "webgl_max_texture_size": 8192, "webgl_max_renderbuffer_size": 8192,
  "webgl_max_viewport_dims": 8192,
  "webgl_aliased_point_size_range": "1,256",
  "webgl_aliased_line_width_range": "1,16",
  "webgl_vendor": "Google Inc. (NVIDIA)",
  "webgl_renderer": "ANGLE (NVIDIA GeForce RTX 4090 Direct3D11 vs_5_0 ps_5_0)",
  "webgl_extensions": "WEBGL_debug_shaders",
  "webgl_shader_precision_highp": "127,127,23",
  "webgpu_vendor": "0x10de", "webgpu_architecture": "nvidia",
  "webgpu_device": "0x2684", "webgpu_description": "NVIDIA GeForce RTX 4090",
  "geo_latitude": "37.7749", "geo_longitude": "-122.4194", "geo_accuracy": "100",
  "speech_voices_count": 2, "speech_voices_lang": "en-US",
  "media_devices_audio_input": 1, "media_devices_video_input": 1,
  "media_devices_audio_output": 1,
  "canvas_noise_seed": 12345, "canvas_noise_strength": 2,
  "tz_id": "America/New_York",
  "fonts_blocklist": "Consolas", "fonts_whitelist": "",
  "measure_text_seed": 555,
  "net_effective_type": "4g", "net_rtt_ms": 50, "net_downlink_mbps": "10",
  "permissions_status": "granted",
  "storage_usage_bytes": 1048576, "storage_quota_bytes": 10737418240,
  "perf_now_precision_ms": 100,
  "media_codecs_denylist": "vp09",
  "prefers_color_scheme": "dark",
  "battery_charging": "false", "battery_level": "0.87",
  "client_rects_seed": 999,
  "webrtc_ip": "104.28.165.131",
  "audio_data_seed": 777, "audio_data_strength": "0.0005"
}
```

### 4.4 参数规格总表（56 键——类型/范围/默认/约束）

> 类型标注：`int`=JSON 数字（FpConfigInt）；`int64`=JSON 数字（FpConfigInt64）；
> `str`=JSON 带引号字符串；`str-float`/`str-bool`=字符串形式解析的浮点/布尔。
> 默认 = 未配置时的行为（"真实"= 浏览器真实值；具体值 = 该键的默认）。
> 约束列引用 §6 的 C1-C17。

| # | 键 | 类型 | 范围/格式 | 默认 | 约束 |
|---|---|---|---|---|---|
| 1 | `hardware_concurrency` | int | 1–256（常见 2/4/8/16） | 真实 | C4 |
| 2 | `device_memory` | int | 1–64（常见 2/4/8/16） | 真实 | C4 |
| 3 | `max_touch_points` | int | 0–10（0=无触摸；触屏 5/10） | 真实 | C5 |
| 4 | `screen_width` | int | 320–7680 | 真实 | C2 C3 |
| 5 | `screen_height` | int | 240–4320 | 真实 | C2 C3 |
| 6 | `screen_avail_width` | int | 1–screen_width（≤） | 真实 | C2 |
| 7 | `screen_avail_height` | int | 1–screen_height（≤） | 真实 | C2 |
| 8 | `screen_color_depth` | int | 16/24/30/32 | 真实 | — |
| 9 | `audio_sample_rate` | int | 8000–192000（常见 44100/48000） | 真实 | — |
| 10 | `audio_max_channels` | int | 1–32（常见 2/4/6/8） | 真实 | — |
| 11 | `audio_output_latency_ms` | int | 10–500（常见 20–40） | 真实 | — |
| 12 | `webgl_max_texture_size` | int | 2^n（4096/8192/16384/32768） | 真实 | C8 |
| 13 | `webgl_max_renderbuffer_size` | int | 2^n（同上） | 真实 | C8 |
| 14 | `webgl_max_viewport_dims` | int | 2^n（同上） | 真实 | C8 |
| 15 | `webgl_aliased_point_size_range` | str | `"min,max"` 正整数，min≥1，max>min | 真实 | C8 |
| 16 | `webgl_aliased_line_width_range` | str | `"min,max"` 正整数 | 真实 | C8 |
| 17 | `webgl_vendor` | str | ANGLE 格式（`Google Inc. (NVIDIA)`） | 真实 | C6 |
| 18 | `webgl_renderer` | str | ANGLE 格式（`ANGLE (NVIDIA ... Direct3D11)`） | 真实 | C7 |
| 19 | `webgl_extensions` | str | 逗号分隔扩展名（追加模式） | 真实+追加 | C8 |
| 20 | `webgl_shader_precision_highp` | str | `"rangeMin,rangeMax,precision"` 正整数（高端 `127,127,23`） | 真实 | C8 |
| 21 | `webgpu_vendor` | str | 厂商 ID（`0x10de`/`0x1002`/`0x8086`/`0x106b`） | 真实 | C6 |
| 22 | `webgpu_architecture` | str | nvidia/amd/intel/apple 等 | 真实 | C6 |
| 23 | `webgpu_device` | str | 十六进制设备 ID（`0x2684`） | 真实（默认不暴露） | C7 |
| 24 | `webgpu_description` | str | 型号描述 | 真实（默认不暴露） | C7 |
| 25 | `geo_latitude` | str-float | -90–90 | 真实 | C11 |
| 26 | `geo_longitude` | str-float | -180–180 | 真实 | C11 |
| 27 | `geo_accuracy` | str-float | >0（常见 10–1000） | 真实 | — |
| 28 | `speech_voices_count` | int | ≥1（≤真实数量） | 真实 | — |
| 29 | `speech_voices_lang` | str | BCP-47（`en-US`） | 真实 | C10 |
| 30 | `media_devices_audio_input` | int | 0–10 | 真实 | — |
| 31 | `media_devices_video_input` | int | 0–10 | 真实 | — |
| 32 | `media_devices_audio_output` | int | 0–10 | 真实 | — |
| 33 | `canvas_noise_seed` | int64 | >0 启用 | 0（关闭） | C15 |
| 34 | `canvas_noise_strength` | int | 1–8 | 2 | C15 |
| 35 | `audio_data_seed` | int64 | >0 启用 | 0（关闭） | C15 |
| 36 | `audio_data_strength` | str-float | 0–1 | 0.0005 | C15 |
| 37 | `measure_text_seed` | int64 | >0 启用 | 0（关闭） | C15 |
| 38 | `client_rects_seed` | int64 | >0 启用 | 0（关闭） | C15 |
| 39 | `tz_id` | str | IANA 时区 ID（`America/New_York`） | 真实 | C10 C11 |
| 40 | `fonts_blocklist` | str | 逗号分隔字体族（大小写不敏感） | 空 | C9 |
| 41 | `fonts_whitelist` | str | 逗号分隔字体族（有值时优先于 blocklist） | 空 | C9 |
| 42 | `net_effective_type` | str | slow-2g/2g/3g/4g | 真实 | C13 |
| 43 | `net_rtt_ms` | int | 1–2000（4g: 50–150；3g: 150–400） | 真实 | C13 |
| 44 | `net_downlink_mbps` | str-float | 0–100（4g: 5–20；3g: 0.5–2） | 真实 | C13 |
| 45 | `permissions_status` | str | granted/prompt/denied | 真实 | — |
| 46 | `storage_usage_bytes` | int64 | 0–storage_quota_bytes（<） | 真实 | C14 |
| 47 | `storage_quota_bytes` | int64 | >usage（常见 1–10GB=10737418240） | 真实 | C14 |
| 48 | `perf_now_precision_ms` | int | >1（10/100/1000） | 0（关闭） | — |
| 49 | `media_codecs_denylist` | str | 逗号分隔 codec 子串（`vp09,av01`） | 空 | C16 |
| 50 | `prefers_color_scheme` | str | light/dark | 真实 | — |
| 51 | `do_not_track` | str | "1"/"0" | 真实 | — |
| 52 | `webrtc_ip` | str | 合法 IPv4（`104.28.165.131`） | 真实 | C12 |
| 53 | `battery_charging` | str-bool | "true"/"false"/"1"/"0" | 真实 | — |
| 54 | `battery_level` | str-float | 0.0–1.0 | 真实 | — |
| 55 | `webgpu_features` | str | 逗号分隔 GPUFeatureName（`shader-f16,subgroups`）——**整体替换**暴露的特性集 | 真实 | C17 |
| 56 | `webgpu_limits` | str | `name=value` CSV（`maxTextureDimension2D=16384,maxBufferSize=268435456`）；GPUSupportedLimits 全部 36 名——**合并覆盖**默认值，未知名静默忽略 | 真实 | C17 |

> 规格校验建议：业务系统以本表为 schema 做生成前校验（类型/范围/约束 C1-C17）；非法值静默回退默认（不报错）——生成层负责前置校验。

## 5. 功能接口详细对接信息

> 每个指纹面的：配置键 / 类型 / 格式 / 实现层 / 验证方式 / **约束**。

### 5.1 基础导航面

| 项 | 接口 | 说明 |
|---|---|---|
| UA | launch `-UserAgent` | 完整 UA 字符串（含网络头 + userAgentData 同步）。**约束：平台必须为 Windows**（引擎层 DirectWrite 光栅化特征固定——macOS UA 会被 ClientRects/字体渲染特征戳穿） |
| 语言 | launch `-Lang` | navigator.language/languages + **Accept-Language 请求头**（自动联动）。约束见 §5.7 |
| 屏幕 | `screen_width/height/avail_width/avail_height/color_depth`（int） | Screen API。**约束：width ≥ avail_width；height ≥ avail_height；-WindowSize ≤ screen 尺寸** |

### 5.2 硬件面

| 键 | 类型 | 约束 |
|---|---|---|
| `hardware_concurrency` | int | 与 `device_memory` 常见组合（8核/8GB、4核/4GB、16核/32GB）——高并发配低内存可疑 |
| `device_memory` | int | 同上 |
| `max_touch_points` | int | 桌面 UA 配 0 或小值；**移动 UA 必须 ≥5**（触屏特征联动） |

### 5.3 GPU 面（WebGL + WebGPU——**跨 API 一致性是本项目最关键的约束**）

| 键 | 类型 | 格式 |
|---|---|---|
| `webgl_max_texture_size` / `webgl_max_renderbuffer_size` / `webgl_max_viewport_dims` | int | 同一 GPU 级别：低端 4096 / 主流 8192 / 高端 16384——**三值级别一致** |
| `webgl_aliased_point_size_range` / `webgl_aliased_line_width_range` | string | `"min,max"`（常见 `"1,256"` / `"1,16"`） |
| `webgl_vendor` / `webgl_renderer` | string | ANGLE 格式（`Google Inc. (NVIDIA)` / `ANGLE (NVIDIA ... Direct3D11)`) |
| `webgl_extensions` | string | 逗号分隔追加扩展（与 GPU 匹配——NVIDIA 有特定扩展集） |
| `webgl_shader_precision_highp` | string | `"rangeMin,rangeMax,precision"`——高端 GPU `127,127,23`；低端 `63,63,16` 等（与 GPU 级别一致） |
| `webgpu_vendor` | string | GPU 厂商 ID（`0x10de`=NVIDIA/`0x1002`=AMD/`0x8086`=Intel/`0x106b`=Apple） |
| `webgpu_architecture` | string | `nvidia`/`amd`/`intel`/`apple` 等 |
| `webgpu_device` | string | 设备 ID（十六进制） |
| `webgpu_description` | string | 型号描述 |
| `webgpu_features` | string | 逗号分隔特性名——**替换整个特性集**（与声明型号能力一致：RTX 4090 ↔ `shader-f16,subgroups,...`） |
| `webgpu_limits` | string | `name=value` CSV **合并覆盖** adapter limits（与声明 GPU 档位一致——不能 Apple info 配 NVIDIA 级 limits） |

**GPU 面跨 API 约束（违反即检测信号）**：
1. `webgl_vendor` ↔ `webgpu_vendor` **必须同一 GPU 厂商**
2. `webgl_renderer` 的型号 ↔ `webgpu_device/description` **同一型号**
3. 平台一致性：NVIDIA/AMD（Windows）→ ANGLE Direct3D 渲染器；Apple → ANGLE OpenGL/Apple GPU
4. 扩展列表、shader precision、max 尺寸**全部与同一 GPU 级别匹配**（不能 4096 尺寸 + 顶级 precision 混搭）
5. `webgpu_features`/`webgpu_limits` 与声明的 GPU 型号档位一致（C17）——info 报 Intel 但 features/limits 是 NVIDIA 特征 = 矛盾。已知边界：requestDevice 的 requiredLimits 校验仍走真实适配器上限（伪装覆盖 JS 可见面）

### 5.4 媒体面

| 键 | 类型 | 约束 |
|---|---|---|
| `audio_sample_rate` / `audio_max_channels` / `audio_output_latency_ms` | int | 常见 44100/48000 + 2ch + 20-40ms 延迟 |
| `audio_data_seed` / `audio_data_strength` | int64 / string(float) | 输出数据确定性噪声；strength 默认 0.0005（0-1） |
| `speech_voices_count` / `speech_voices_lang` | int / string | 语言与 §5.7 一致 |
| `media_devices_audio_input/video_input/audio_output` | int | 枚举数量截断（常见 1/1/1 或 1-4） |
| `media_codecs_denylist` | string | 逗号分隔 codec 子串（如 `vp09,av01`）——**与 GPU 软/硬解一致**（宣称 AMD 但 vp9 硬解行为是 NVIDIA 特征→矛盾） |
| `battery_charging` / `battery_level` | string(bool) / string(float) | level 0-1；charging 与 level 合理（充电中 level 通常 >0.1） |

### 5.5 内容面（噪声类——**确定性 + 环境隔离约束**）

| 键 | 类型 | 说明 |
|---|---|---|
| `canvas_noise_seed` / `canvas_noise_strength` | int64 / int | toDataURL/toBlob/getImageData + **OffscreenCanvas.convertToBlob（Worker 面）** 确定性噪声（透明像素保护——clearRect 语义） |
| `measure_text_seed` | int64 | 字体度量每字体微扰（防 Cavalry 探测） |
| `client_rects_seed` | int64 | getClientRects/getBoundingClientRect 亚像素微扰（<0.2px） |

**种子约束（反指纹核心）**：
- 每个配置键的 seed **决定该环境的指纹 hash**——**同一业务环境（账号）必须固定 seed**（跨会话稳定）
- **不同环境必须使用不同 seed**（同 seed = 同指纹 = 环境间关联暴露！）——业务系统为每个账号生成唯一 seed 组合

### 5.6 字体面

| 键 | 类型 | 约束 |
|---|---|---|
| `fonts_blocklist` | string | 逗号分隔（黑名单——check/渲染/度量三层统一隐藏，引擎匹配源头拦截） |
| `fonts_whitelist` | string | 逗号分隔（白名单——**有值时白名单优先于 blocklist**；白名单外的系统字体隐藏） |
| `measure_text_seed` | int64 | 度量微扰（见 §5.5） |

**字体约束**：
1. 白名单/黑名单**必须保留通用族**（sans-serif/serif/monospace/cursive/fantasy/system-ui——否则回退死循环）
2. 白名单**建议包含常用等宽字体**（Consolas/Courier New——否则 monospace 映射字体被隐藏 → 等宽回退视觉变形）
3. 字体集与声明的 OS 一致（Windows 字体集：Arial/Segoe UI/Consolas 等）——与 UA 平台联动（§5.1）
4. 网页字体（@font-face）不受影响（绕过 FontCache——图标字体/自定义字体正常）

### 5.7 区域面（时区/语言/地理/代理——**区域一致性约束**）

| 键 | 接口/类型 | 约束 |
|---|---|---|
| `tz_id` | string（IANA 时区） | 与 `-Lang` 匹配（America/New_York ↔ en-US）；与代理 IP 属地匹配（业务层联动） |
| `-Lang` | launch 参数 | 与 tz_id、Accept-Language 一致 |
| `geo_latitude/longitude/accuracy` | int/float | **坐标必须落在 tz_id 时区内**（37.7749,-122.4194 ↔ America/Los_Angeles——纽约坐标配纽约时区）；accuracy 合理（10-1000m） |
| `webrtc_ip` | string（IP） | **必须与代理出口 IP 一致**（§5.8） |

**区域约束（检测方重点核对）**：UA 语言 → navigator.language → Accept-Language 头 → 时区 → 坐标 → IP 属地——**整链一致**。业务系统生成配置时以"目标 IP 属地"为锚点推导整链（本内核提供能力，联动推导在业务层）。

**联动校验方法（C10 验收清单——配置生效后逐项断言，CDP `Runtime.evaluate` 或页面内执行）**：

| 链路环节 | 校验表达式 | 期望 |
|---|---|---|
| 语言 | `navigator.language` / `navigator.languages[0]` | == `-Lang` 值 |
| 时区 | `Intl.DateTimeFormat().resolvedOptions().timeZone` | == `tz_id` |
| 时区偏移 | `new Date().getTimezoneOffset()` | 与 tz_id 当前标准偏移一致（America/New_York：夏令时 240 / 冬令时 300） |
| Accept-Language 头 | 服务端回显请求头，或 CDP `Network.requestWillBeSentExtraInfo` | 首选语言 == `-Lang`（如 `en-US,en;q=0.9`） |
| 语音语言 | `speechSynthesis.getVoices()` 各 `voice.lang` | 与 `-Lang` 同语言（配 `speech_voices_lang` 时一致） |
| 坐标属地 | 业务层对 geo_latitude/longitude 反向地理编码 | 落在 `tz_id` 时区范围内 |

> 内核不做联动校验（零干预原则）——整链推导与前置校验均在业务层生成配置时完成；本表为对接方验收清单。

### 5.8 网络面

| 键 | 类型 | 约束 |
|---|---|---|
| `webrtc_ip` | string | ICE/SDP/网络层 IP 全覆盖（含 getStats）——**必须与代理出口 IP 一致**（不一致 = WebRTC 暴露真实 IP 之外的矛盾） |
| `net_effective_type` / `net_rtt_ms` / `net_downlink_mbps` | string / int / string | 合理组合：4g ↔ rtt 50-150ms ↔ downlink 5-20；3g ↔ 150-400 ↔ 0.5-2——**低延迟配 2g 类型矛盾** |
| `-Proxy` | launch 参数 | HTTP/SOCKS5 透传——业务系统在代理建立后探测出口 IP 并写入 `webrtc_ip` |

### 5.9 行为面

| 键 | 类型 | 约束 |
|---|---|---|
| `permissions_status` | string | granted/prompt/denied（全局）——**全 granted 可疑**（真实浏览器混合状态）；业务层可组合更细粒度（需扩展时另行接入） |
| `storage_usage_bytes` / `storage_quota_bytes` | int64 | **usage < quota**（用量必须小于配额；常见配额 1-10GB） |
| `perf_now_precision_ms` | int | 时间戳量化网格（100 = 100ms 网格——与高精度检测对抗） |
| `prefers_color_scheme` | string | light/dark——与系统/OS 一致（无强约束） |
| `do_not_track` | string | "1"/"0" |

## 6. 一致性约束总表（对接校验清单）

业务系统生成配置后**必须**校验：

| # | 约束 | 违反后果 |
|---|---|---|
| C1 | UA 平台 = Windows（引擎层固定） | ClientRects/字体渲染特征戳穿跨 OS 伪装 |
| C2 | screen_width ≥ avail_width；height ≥ avail_height | 屏幕逻辑矛盾 |
| C3 | -WindowSize ≤ screen 尺寸 | 视口大于屏幕异常 |
| C4 | hardware_concurrency 与 device_memory 级别匹配 | 硬件组合不真实 |
| C5 | 移动 UA → max_touch_points ≥5；桌面 → 0/小值 | 触屏特征矛盾 |
| C6 | **webgl_vendor ↔ webgpu_vendor 同厂商** | 跨 API GPU 矛盾（检测信号） |
| C7 | webgl_renderer ↔ webgpu_device/description 同型号 | 同上 |
| C8 | WebGL max 尺寸/precision/扩展与 GPU 级别一致 | GPU 能力矛盾 |
| C9 | 字体白名单/黑名单保留通用族 + 常用等宽 | 回退死循环/视觉变形 |
| C10 | tz_id ↔ -Lang ↔ Accept-Language ↔ 坐标 ↔ IP 属地整链一致 | 区域矛盾（检测重点） |
| C11 | geo 坐标落在 tz_id 时区 | 坐标/时区矛盾 |
| C12 | **webrtc_ip = 代理出口 IP** | WebRTC 与代理矛盾（暴露） |
| C13 | net_* 三键合理组合 | 网络特征矛盾 |
| C14 | storage_usage < quota | 存储逻辑矛盾 |
| C15 | 同环境 seed 固定；**跨环境 seed 不同** | 环境间指纹关联暴露 |
| C16 | media_codecs_denylist 与 GPU 软/硬解一致 | 编解码特征矛盾 |
| C17 | webgpu_features/webgpu_limits 与声明的 GPU 型号档位一致 | WebGPU 能力面矛盾 |

## 7. Agentic 接口（MCP P1）

- 端点: POST http://127.0.0.1:8123/mcp (StreamableHTTP, enableJsonResponse, 无 token)
- 接入: claude mcp add --transport http fingerenv http://127.0.0.1:8123/mcp
- 工具 53: pages 8 / obs 8 / inter 14 / files 3 / win 5 实装 38; tg 5 unsupported_by_kernel; bm 6 + hist 4 NOT_IMPLEMENTED_P2
- 定位: 每工具可选 envId, 缺省最近启动实例; 实例须带 debugPort:true 启动
- 安全: 仅 127.0.0.1, 无鉴权 — 同机任意进程可控浏览器及登录态, 远程需自行隧道隔离
- 输出: save_pdf/save_screenshot/download_file 仅允许 biz-data/output/** 相对路径

## 8. 验证与质量保障（对接方可复用）

| 工具 | 用途 |
|---|---|
| `devutils/check_patch.py` | 补丁静态 8 项检查（54 键完整性/文档/无调试残留）——<1s |
| `devutils/smoke_fp.ps1` | **CDP 冒烟**：启动实例 + 按配置键逐一断言实际生效（含 WebGPU features/limits 探测）——退出码 0 才过 |
| `devutils/gen_patch6.py` | 补丁生成器（源码反推 + 完整性校验）——升级 Chromium 后重新生成 |
| `devutils/mobile_profile.json` | 移动设备配置模板（§5.2/§5.3 约束已内嵌——移动 UA/触摸/屏幕/GPU 联动示例） |

冒烟调用示例（业务系统验证自身配置）：
```powershell
powershell -File devutils/smoke_fp.ps1 -ConfigData '{"screen_width":1920,...}'
# 输出 PASS/FAIL 清单；退出码 0 = 全部断言通过
```

## 9. 版本升级与维护

- 补丁头部含 **MERGE/UPGRADE GUIDE**（`patches/ungoogled-chromium/windows/fp-fingerprint.patch` 前 26 行）
- 升级流程：新 Chromium src → `patch.exe` 应用（失配即报错，无静默）→ 适配失配 hunk（高风险区：WebGL/Canvas/WebRTC/字体匹配）→ `gen_patch6.py` 重生成（自动 54 键完整性校验）→ 编译 + 冒烟
- 锚点为函数签名级；每文件段注释含 RANGE/PURPOSE/CONFIG/MERGE 与风险等级（LOW/MEDIUM/HIGH）

## 10. 边界声明（业务层由其他项目实现——本项目不提供）

- ❌ 随机指纹引擎（BrowserForge 式市场分布生成）——本内核提供能力，随机/推导逻辑在业务层
- ❌ 参数联动生成（IP→时区/语言/UA 自动推导）——§6 约束表供业务层实现校验
- ❌ 鼠标轨迹插值（驱动层——CDP 逐点 dispatch 即可，无需内核）
- ❌ 账号管理/代理池/团队协作/RPA/UI
- ❌ 移动设备模拟组合预设（本内核提供各维度能力 + 模板，组合逻辑在业务层）
- ❌ TLS/JA3 指纹伪装（记录——高成本，风控场景按需另行评估）

## 11. 里程碑与已知限制

- 完整能力与决策记录见 `MILESTONES.md`
- 已知限制：跨 OS 渲染层特征（DirectWrite）无法伪装（C1）；字体白名单的 monospace 映射回退（配置建议已注明）；queryLocalFonts 在 151 未启用（无需处理）；权限状态为全局档（细粒度需扩展）
