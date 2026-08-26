# MILESTONES （portablelinux 移植 - 补丁与验证同 Windows 151，启动器为 launch.sh）

反指纹浏览器项目里程碑追踪（ungoogled-chromium-windows 自定义补丁）。

## 已完成

### M0-M4 基础（commit 531591a / 571f447 / 510dab7）

- [x] **M0 基础设施**：fp_config_helpers.h（FP_CONFIG_DATA / FP_CONFIG 文件 / FP_<KEY> 三级读取）、fp-fingerprint.patch 补丁管线、build-all.ps1 打包
- [x] **M1 基础指纹**：UA 版本号（launch 注入）、screen/avail/colorDepth、maxTouchPoints、hardwareConcurrency、deviceMemory、doNotTrack、WebGL 大小/vendor/renderer、Audio（sampleRate/channels/latency）、WebRTC IP 覆盖（webrtc_ip + mDNS）、geolocation
- [x] **M2 语音与设备**：speechSynthesis.getVoices 截断/语言覆盖；enumerateDevices 截断
- [x] **M3 字体**：评估后曾跳过 → M7 以 fonts_blocklist 方式实现
- [x] **M4 CDP stealth**：launch.ps1 默认 DebugPort=0

### M5-M12 需求缺口补齐（commit a968efd → 84bad46）

- [x] **M5 Canvas 噪声**（a968efd）：toDataURL/toBlob 确定性扰动（canvas_noise_seed/canvas_noise_strength），SplitMix64 逐像素、RGB-only；同 seed 跨会话 hash 一致；无配置零干预
- [x] **M6 时区覆盖**（5b2ac34）：tz_id → TimeZoneController::SetTimeZoneOverride（core_initializer.cc，RAII handle 保活）；Date/Intl 同步生效
- [x] **M7 字体黑名单**（a88c470）：fonts_blocklist（逗号分隔、大小写不敏感）→ document.fonts.check 报缺失
- [x] **M8 WebGL 补全**（ec22a4c）：MAX_VIEWPORT_DIMS（webgl_max_viewport_dims）、ALIASED_POINT/LINE_WIDTH_RANGE（webgl_aliased_*_range）；webgl_extensions 追加（已接线验证）
- [x] **M9 网络/权限/存储**（7cd27bc）：net_effective_type/net_rtt_ms/net_downlink_mbps；permissions_status（PermissionStatus::state() 最终读口拦截）；storage_usage_bytes/storage_quota_bytes（FpConfigInt64）
- [x] **M10 时间精度**（45d9195）：perf_now_precision_ms 量化 performance.now（绝对网格保单调）
- [x] **M11 媒体能力**（a01329b）：media_codecs_denylist（contentType 子串匹配强制 unsupported）；prefers_color_scheme（light/dark）
- [x] **M12 WebRTC getStats 面**（84bad46）：验证通过（SDP/getStats 全为覆盖 IP），零新补丁

## 验证状态

- 全量回归通过（综合配置 30+ 项）：hw/dm/touch/screen/dnt/webdriver/canvas/tz/fonts/conn/perm/storage/dark/perf/devices/vp9/vorbis
- M5 专项：同 seed 跨会话 hash 一致（21ee0a86a7b17319）；基线 591f22830af28e9d
- M6：America/New_York + getTimezoneOffset=240（EDT）；无配置 Asia/Shanghai -480
- M9：3g/50/2.5、granted、1MB/10GB；M10：基线 0.10ms 精度 vs 100ms 网格
- 最终产物：zip 190.7MB + installer 122.5MB（151.0.7922.108-1.1）

## 配置键速查

**数字（JSON number）**：hardware_concurrency / device_memory / max_touch_points / screen_* / audio_sample_rate / audio_max_channels / audio_output_latency_ms / webgl_max_texture_size / webgl_max_renderbuffer_size / webgl_max_viewport_dims / geo_latitude / geo_longitude / geo_accuracy / speech_voices_count / media_devices_* / canvas_noise_seed / canvas_noise_strength / net_rtt_ms / storage_usage_bytes / storage_quota_bytes / perf_now_precision_ms

**字符串（JSON string）**：do_not_track / webgl_vendor / webgl_renderer / webgl_extensions / webgl_aliased_point_size_range / webgl_aliased_line_width_range / speech_voices_lang / tz_id / fonts_blocklist / net_effective_type / net_downlink_mbps / permissions_status / media_codecs_denylist / prefers_color_scheme

**特例**：webrtc_ip（webrtc 层独立 JSON 读取）

### P0/P1 缺口修复（Camoufox 对比后）

- [x] **P0-1 Canvas 透明区域修复**（0eb60a1）：噪声跳过 alpha=0 像素 + 仅改首个非零 RGB 通道（Camoufox 式最小噪声）——透明 canvas 导出与基线字节一致（411656f8627d948e==基线），CreepJS 后清空检测安全；不透明内容仍噪声
- [x] **P0-2 音频输出数据噪声**（527b35d）：OfflineAudioContext 渲染输出 + AnalyserNode float 读取确定性变换（audio_data_seed/audio_data_strength）——离线 hash 12958e40 vs 基线 2fdb0a4c；跨会话一致；播放路径不受影响
- [x] **P1-3 字体度量噪声**（5a6ed89）：measureText 每字体确定性微调（measure_text_seed，因子基于 seed+family）——相对宽度比例变化（1.062804 vs 1.063483），Cavalry 式度量探测失效
- [x] **P2 决策**（eb90cd2）：WebGL contextAttributes / Navigator 细粒度——检测价值低，记录待办不做

### 字体审计（Font Audit）

- [x] **字体匹配源头层伪装**（6ee0e22）：审计发现黑名单只覆盖 check()，度量法（span/measureText 宽度）仍暴露隐藏字体（Consolas 515px 特征宽度实测）——统一拦截移至 FontCache::GetFontData（隐藏字体返回 nullptr 触发正常回退——check() + 渲染 + 度量三层一致失效）；新增 **fonts_whitelist** 白名单模式（商业标准：Multilogin masked/AdsPower/Camoufox）；通用族（sans-serif/serif/monospace 等）永远豁免（回退安全）；网页字体（@font-face）绕过 FontCache 天然放行
- 验证：黑名单 Consolas 渲染 515→727（不可再匹配特征）；白名单 [Arial] 时 Consolas 宽度==monospace（不可区分）；基线 515≠468 可探测
- 配置建议：白名单需含常用等宽字体（否则 monospace 映射字体被隐藏导致等宽回退——代码文本视觉变形）
- 键数 45→46（+fonts_whitelist）

### 商业对齐缺口补齐（D1-D9）

- [x] **D2 WebGL shaderPrecision**：getShaderPrecisionFormat highp 覆盖（webgl_shader_precision_highp，格式 rangeMin,rangeMax,precision）——验证 127,127,23 生效
- [x] **D3 getImageData 噪声**：读回路径应用 FpApplyPixelNoise（复用 canvas_noise_seed/strength——与 toDataURL 同方案）——hash 变化 + 两次一致 + 透明纯净
- [x] **D4 Accept-Language 联动**：实测确认 --lang 不生成请求头（CDP 与服务端双重验证）——launch.ps1 加 --accept-lang 联动（零补丁）——服务端确认 en-US,en;q=0.9 生效
- [x] **D1 WebGPU metadata**：GPUAdapter vendor/architecture/device/description 覆盖（webgpu_* 4 键）——默认分支仅在配置 device/description 时暴露（零干预保持）；D10 一致性提示（webgpu_vendor 与 webgl_vendor 联动）
- [x] **D6 Battery API**：battery_charging/battery_level 覆盖——验证 0.87/false
- [x] **D5 ClientRects 亚像素**：getClientRects/getBoundingClientRect API 层确定性微扰（client_rects_seed，<0.2px——布局不动）——验证 9.932,20.043 vs 基线 10.000,20.000（上游 FingerprintingClientRectsNoise 为随机版未采用——确定性原则）
- [x] **D7 移动配置模板**：devutils/mobile_profile.json（UA/视口/屏幕/touch/字体白名单联动示例——对齐 Multilogin Android 配置文件）
- [x] **D8 设备 label**：商业产品未文档化 label 自定义（Multilogin 仅数量）——记录不做（数量已覆盖=对齐标准）
- [x] **D9 端口扫描防护**：网络层防护非反指纹核心——记录不做
- 键数 46→54（+8）；补丁 78 hunks；check_patch/gen_patch6 同步

### 紫鸟浏览器功能对齐（2026-08 深挖）

**调研结论**（librarian 深挖）：紫鸟官方公开的指纹配置 = **仅 UA + 内核版本**（账号详情页可编辑、"智能匹配"按内核版本自动匹配 UA 版本）；Canvas/WebGL/时区/字体等维度**无官方文档**（实现层不披露）；开放平台 API 无指纹字段；设备=网络通道（与指纹伪装无关）；WebDriver/CDP 集成完全公开（与我们同构）；无内置指纹检测器；内核 Chrome>129 + Firefox 双内核。

**对齐结论**：
- ✅ **UA-内核联动**：紫鸟"智能匹配"（UA 版本与内核版本一致）——我们已满足（launch 注入 151.0.7922.108 = 内核 151；约束 C1 已文档化）——业务层可实现自动匹配
- ✅ **CDP/WebDriver 对接同构**：紫鸟 CDP debuggingPort + Selenium/Puppeteer/Playwright——我们 DebugPort + CDP 完全同构
- ✅ **环境一致性**：紫鸟"IP+UA+时区+缓存云端统一"——我们 profile 隔离 + 配置固定实现等价（业务层做云端同步）
- ✅ **指纹面覆盖**：紫鸟未披露维度（Canvas/WebGL/时区/字体等）我们 54 键全面覆盖——公开面零差距
- 📋 **多内核（Firefox）**：紫鸟 Chrome+Firefox 双内核——记录不做（本项目定位 Chromium 单内核深度定制；Firefox 内核 = 另一套补丁体系，超出范围）
- 📋 **移动端 Android 内核**：紫鸟 Android 跑自家内核（指纹细节未公开）——我们移动模板（D7）+ 触摸/屏幕配置已具备能力，组合逻辑在业务层

### biz/ 业务层文档（商业指纹浏览器）

- [x] **业务层全量文档**（biz/ 子目录——9 份；后增 00 业务需求 / PRD / 10 AI Agent / 11 开发计划，现共 13 份）：README（定位/边界/文档导航）+ 01 架构（分层/模块/数据流/内核对接契约）+ 02 环境管理 + 03 指纹配置（生成/联动 L1-L6/约束校验 C1-C16 落地）+ 04 代理网络（池/出口探测/webrtc_ip 联动 C12）+ 05 实例编排 + 06 自动化驱动（CDP/鼠标轨迹插值）+ 07 会话持久化 + 08 桌面应用（Electron）+ 09 辅助业务（自检/协作/RPA）
- [x] 文档以 INTEGRATION.md 为内核契约基线（54 键/§4.4 规格表/§6 约束 C1-C16/§3 启动参数逐项引用）；fix-2 发现并修复 §4.3 geo 示例与 §4.4 类型标注冲突（实现为 FpConfigString——需带引号——已按实现修正）
- [x] 每份模块文档含：数据模型/接口签名级定义/量化指标/红蓝对抗（≥3 条）
- [x] **HTML 可点击原型**（biz/prototype/index.html——单文件 SPA，mock 数据可交互）：7 视图（环境/配置/代理/任务/AI/监控/设置）+ 创建环境 4 步向导 + 任务批量执行进度（含风控暂停/重试）+ AI 会话流（快照/行动/结果）+ 指纹自检报告 + 关联风险告警；node 语法校验 + DOM stub 运行时冒烟全路径通过（零控制台错误），供用户走查确认需求与设计完整性
- [x] **原型 v2 按 DESIGN.md 重做**（同文件，157KB/1500 行）：功能区划分（§2.2：页头统计+筛选+列表+抽屉/任务左配置右执行/AI 输入+时间线+侧栏）；~30 功能状态机（§3）异常路径全可交互——向导探测失败重试/换代理、C12 拒绝+换代理、启动失败弹窗（原因+建议）、销毁后果清单勾选、批量部分失败清单、任务风控冷却倒计时+恢复/失败重试/终止确认、AI 行动失败→重试/换策略/人工介入+风控暂停会话、代理添加测试失败/漂移冻结→修复→解冻确认/C10 拒绝绑定、配置即时校验（类型 T-1/约束 C-1）+关联键跳转+脏标记离开确认+模板管理、自检 FAIL 期望/实际/建议+联动重试、设置主密码强度/重置后果警告；全局模式（§4）状态徽标含文字/错误=原因+建议/首启 3 步引导/加载禁用语义。验收：node 校验 + DOM stub 冒烟覆盖主流程+关键异常路径零 console 错误
- [x] **原型 v3 桌面化呈现**（同文件，172KB/1667 行——功能零丢失，仅改呈现框架）：①窗口框架=自定义标题栏（FingerEnv+环境名+最小化/最大化/关闭 mock：最小化=托盘视觉+toast、最大化=全宽切换、关闭=退出确认弹窗）；②桌面级紧凑密度（行高 6px 单元格/小圆角 5px/平阴影/顶栏 44px/控件 padding 减半/表格斑马纹+th 排序头+箭头）；③控件观感=扁平紧凑原生风（无大圆角卡片堆叠）；④新增桌面交互=右键上下文菜单（环境/代理/任务行→启动/停止/详情/复制/销毁/探测/解绑/终止——复用现有 action）、Ctrl 增选+Shift 范围多选（环境+代理，联动批量条）、底部状态栏（环境/运行/暂停/代理/任务/AI 配额——renderShell 同步）；⑤顶栏保留（紧凑工具条：胶囊+环境选择器+新建环境/任务）。验收：node 校验 + v2 全量回归冒烟（主流程+关键异常路径全过=功能零丢失）+ v3 桌面交互冒烟（标题栏/右键菜单 4+4+2 项/多选范围/排序/代理批量/状态栏）零 console 错误
- [x] **原型 v4 WinForm 经典化**（同文件，180KB/1739 行——紫鸟式经典管理应用，功能零丢失）：①窗口框架=浅色系统标题栏（30px 经典蓝渐变 + 标准系统按钮：最小化/最大化平面灰钮、关闭红色方块——mock 交互保留）；②经典菜单栏（文件/账号/任务/代理/工具/帮助——点击展开经典下拉，菜单项全部复用现有 action：新建环境/批量启动/停止/销毁/自检/添加代理/探测/刷新/关于/走查指引等）；③经典工具栏（菜单栏下 32px 平面图标+文字按钮：新建环境/启动/停止/自检/刷新/设置）；④紫鸟式布局=左侧浅色导航分组（账号管理/网络资源/任务自动化/系统——图标+文字，选中经典蓝高亮+左竖条）+主内容区+底部状态栏改分格（每格右边线：环境/运行/暂停 | 代理 x/y | 任务 | AI 配额）；⑤控件经典化（圆角≤2px、Tahoma/Segoe UI 字体、按钮浅灰渐变+细边框、表格列头经典浅灰蓝渐变、输入框直角细边框无光环）；⑥配色全浅色（窗口白/控件 #F0F0F0 系/品牌蓝 #2B5FA8/标题栏列头系统蓝渐变，移除深色主题——仅 toast/AI 头像保留小面积深色点缀）。验收：node 校验 + v2 全量回归（异常路径全过=零丢失）+ v4 冒烟（菜单栏 6 项展开/菜单项复用弹窗/4 分组导航/工具栏 action/标题栏三按钮/右键菜单/多选保留）零 console 错误
- [x] **原型 v5 商业式重排**（同文件，205KB/1949 行——保留 v4 WinForm 观感，按 AdsPower/紫鸟实际布局与操作重排，功能零丢失）：①列表=表格主（IP+国家列默认核心列、状态列显式、最后打开列）；②行操作【打开】最高频=安全检测页(4 项进度)→二次确认【打开账号】→自动打开平台+填充账密（mock，opened 状态+已打开徽标）；③批量=勾选+商业工具栏（批量打开/关闭/改代理/检查代理/清缓存+启动/停止/销毁）；④向导 AdsPower 五步式=基础设置(名称/内核/OS/分组/标签/Cookie)→代理配置(粘贴一行式 主机:端口:账号:密码+【检查代理】绿色成功/格式错误/失败重试)→账号平台(平台/账密/2FA+重复校验禁止创建)→指纹设置(右侧实时指纹概要预览)→高级设置(数据同步/随机指纹)；⑤代理表(ID/类型/备注/关联环境/国家)+批量添加(一行一个)+删除(关联环境转直连提示)；⑥筛选多条件叠加+已打开过滤+分组过滤；⑦操作仪式（检查代理绿色提示/风险确认弹窗/指纹实时预览）；⑧左侧导航商业式（账号资源/网络资源(含分组管理)/自动化/系统(含操作日志)——新增分组管理+操作日志 2 视图=9 视图）；⑨高频路径三步（新建→配置代理检查→打开）；⑩信息优先级 IP+国家/状态/最后打开。验收：node 校验 + v5 冒烟（五步向导/检查代理失败重试/重复校验拒绝/打开二次确认/批量 6 类/批量添加代理/删除转直连/分组增删/日志清空/C12/任务/AI/自检）+ v5b 回归（T-1/C-1/脏状态/冻结/漂移解冻/单测失败/终止/人工介入/风控暂停/销毁/主密码/右键/多选）零 console 错误
- [x] **原型 v6 新增 REQ-PX-6/7/8**（同文件，220KB/2061 行——v5 全保留 + 代理三新需求）：REQ-PX-6 接口获取=代理页【从 API 获取】配置弹窗（BrightData/Oxylabs/IPFoxy/Proxy302 + 密钥加密存储说明 + 拉取规则/数量上限/刷新周期 1h/6h/24h/关闭 + 启用开关）→拉取进度→入池（新增 N/失效标记 invalid 不物理删/已绑定不受影响 sticky 语义）；401 密钥失效→不重试+集成暂停+告警；页头刷新状态（上次/下次/周期）；手动刷新（force）；REQ-PX-7 自动测试与分类=【测试并分类】入池自动测试（连通/速度/匿名度/类型识别三源投票/地区识别）→表格加类型标签列（住宅/ISP/数据中心/移动/未知——unknown 不进指定类型池）/速度等级（快中慢）/匿名度（高匿/透明标记）+类型/速度下拉筛选；REQ-PX-8 策略三选=向导步骤 2 策略卡片（①指定 sticky 默认（现有粘贴+检查）②按类型（类型池下拉→池内分配/失效自动重分配保持类型提示）③随机（匹配池类型+地区过滤→随机抽取提示——对齐 AdsPower 快速创建随机））——环境存 proxyStrategy/pool 字段、列表策略徽标（按类型/随机橙色 tag）、详情抽屉策略行。验收：node 校验 + v6 冒烟（API 配置/拉取入池+失效标记/401 暂停/手动刷新 next 计算/测试分类 14 pass/类型+速度组合筛选/策略三选创建 byType+random/抽屉策略）+ v5 双回归全过=功能零丢失
- [x] **原型 v7 新增 REQ-PX-9/10/11（代理池体系）**（同文件，236KB/2202 行——v6 全保留）：REQ-PX-9 供应商管理=代理页底部供应商区（名称/导入方式（文件/API）/密钥状态（已配置/未配置/已暂停）/启用/最后导入/累计导入）+【文件导入】弹窗（CSV/TXT mock→解析进度→入池 2 成功 1 失败→标注供应商+更新导入记录）；API 导入复用 PX-6（归属服务商）；REQ-PX-10 池体系=代理页新增【代理列表/代理池】双 tab——池视图：默认池自动归类（供应商池 4 + 国家池 6，tag 组合/节点数/绑定 profile，随代理增减实时更新）+ 自定义池（tag 组合创建：类型/地区/速度/供应商四维选择 + 匹配节点实时预览 + 创建）；池内节点查看弹窗；REQ-PX-11 池绑定与保护=向导策略 byType 升级为【绑定池】byPool（选池下拉——默认+自定义池，显示节点数/绑定数，池内分配+失效自动重分配+使用中池受删除保护提示）；环境列表徽标"绑定池"、抽屉策略行；删除保护：使用中池删除→拒绝+绑定 profile 引用列表+【解除绑定并删除】（引用环境转回 sticky）→未绑定池→确认删除（节点保留在代理列表）。验收：node 校验 + v7 冒烟（文件导入入池+供应商标注/默认池 4+6+自定义 2/池内节点查看/自定义池 tag 组合创建+预览/绑定池策略创建/删除保护拒绝→强制解绑删除→未绑定确认删除）+ v6/v5 双回归全过=功能零丢失
- [x] **原型 v8 新增 REQ-PX-12/13（ASN + 双协议测速分级）**（同文件，241KB/2245 行——v7 全保留）：REQ-PX-12 ASN=代理 mock 补 asn（AS45102/AS16509/AS8075/AS15169/AS4760）→表格加 ASN 列（tooltip 说明可参与池组合）→自定义池 tag 选择器加第 5 维 ASN（从代理派生 asnList）+ poolMatchTags/tagDesc 支持 asn→池内节点弹窗加 ASN/5 级延迟/可用性列；REQ-PX-13 双协议测速=5 级速度分级 gradeInfo（<50 绿/50-100 浅绿/100-200 黄/200-300 橙/300-500 红）列徽标+ms、失败率可用性 availOf（<10% 可用/10-30% 降级/>30% 不可用）列、测速协议适配 probeProto（HTTP/SOCKS5→HTTP 测速、直连→ICMP）显示、每节点"下次测速"倒计时（data-probe + 1s tick 局部刷新）、**每分钟测速模拟 speedTick**（倒计时归零→延迟/失败率随机波动+偶发降级/恢复→标记不可用/恢复+toast、历史近 5 次记录+悬停查看）、表格 footer 5 级图例+可用性说明+页头"测速周期：每 1 分钟"；池分配联动=绑定池提示升级"最低延迟可用节点优先（5 级分级+失败率过滤）"。验收：node 校验 + v8 冒烟（ASN 全打标/5 级归级 4 档正确/可用性三档/协议适配/speedTick 刷新+hist+1/降级→不可用→恢复/ASN 池组合创建+预览+弹窗含 ASN）+ v7/v6 双回归全过=功能零丢失
- [x] **原型 v9 新增 REQ-PX-14（本地前置代理）**（同文件，248KB/2308 行——v8 全保留）：设置页新增「本地前置代理」配置区（启用开关/SOCKS5 host+port/可选认证（用户名密码勾选）/作用域（全局=所有环境 · 指定环境=环境级覆盖+环境下拉）/状态显示（未配置/已配置·可用/不可达+最后测试）/【测试连接】按钮——mock：host 含 bad → 连接失败（超时+原因）→ 状态不可达；正常 → 连接成功+延迟 → 状态已配置）；链路组件（lpBadge/chainText/linkChainHtml）三处展示：①代理页页头链路卡（浏览器 → 本地前置 SOCKS5（可用绿/不可达红徽标）→ 池节点/直连 → 目标 + 说明"业务代理出口 IP 不变；仅前置时前置出口为实际出口（C12 最终出口校验）；前置不参与池分类/测速/绑定"）②环境详情抽屉链路行（前置+业务段+目标）③向导代理步骤 sticky 模式链路提示（出口 IP 保持指定代理出口）。验收：node 校验 + v9 冒烟（启用/测试失败→不可达/认证字段/测试成功→已配置+延迟/作用域环境级覆盖/代理页链路含前置徽标/抽屉链路/向导链路提示 + ASN/测速/池/API/C12/打开/AI 回归）+ v8/v7 双回归全过=功能零丢失
- [x] **原型 v10 新增浏览器实例占位控件（独立 profile 打开账号可视化）**（同文件，256KB/2389 行——v9 全保留）：导航新增「运行中实例」视图（账号资源组第 2 项）；【打开】流程增强=安全检测 → 确认【打开账号】→ 环境 status=running + state.instances 入列 + **自动跳转实例视图** → 控件加载动画（地址栏转圈"正在加载 facebook.com…" + 内容区"独立 profile 加载中…"）→ 1.6s 后 ready（平台渐变占位色块 + 独立 profile：环境名/出口 IP/时区/UA 短版 + "账号已自动填充并登录"）；控件结构=迷你窗口（标题栏：活动指示点（任务中绿脉冲/AI 蓝脉冲/空闲灰）+ 环境名 + **"独立 profile"徽标** + 出口链路 IP（含前置前缀）+ 指纹摘要（模板·时区）+ 最小化/关闭按钮）+ 地址栏 + 内容占位；多实例=2 列平铺共存互不干扰；关闭联动=inst-close → 环境 stopped + opened=false + 实例移除（停止环境 doEnvStop/批量停止/销毁 doDestroy 均联动移除实例）；最小化=收起为底部标签条（chip 可还原/关闭）；任务/AI 活动指示（t1 运行中含该环境 → "任务中"绿点；AI 会话目标 → AI 蓝点）。验收：node 校验 + v10 冒烟（打开→实例 loading→ready/独立 profile 徽标+URL+加载完成/多实例 2→3/任务活动指示/关闭联动 e1.stopped/最小化/还原/全部关闭 0）+ v9/v8 双回归全过=功能零丢失
- [x] **原型 v11 补显式"打开账号"操作（对照紫鸟流程）**（同文件，261KB/2437 行——v10 全保留）：①显式语义=确认页标题「打开账号 · 环境名」+动作描述"启动独立 profile 实例 → 自动打开平台并自动填充账密登录账号 <账号名>"（含账号对象）+打开 toast 含账号名+操作日志"登录 xx@x.com"；②账号维度显式=环境列表名称列加账号名小字+实例控件账号条；③实例控件账号交互（核心）=新增**账号条**（平台首字头像 + 账号名 + 登录状态徽标（已登录绿/登录中转圈/未登录灰）+ 退出登录按钮）+**账号操作区**（发帖/互动/浏览/刷新按钮——已登录才可用，点击→操作反馈"最近操作：发帖（占位）"+toast 提示占位）+内容区升级（登录中显示"正在自动填充账密登录…"；已登录显示"账号已登录——可执行运营操作"；**退出登录后显示"已退出登录"遮罩+【登录账号】按钮**）；④完整登录闭环=打开→自动填充账密登录（logging→1s→logged）→退出登录（确认弹窗）→未登录态（操作禁用+遮罩）→【登录账号】重新登录（logging→logged）。验收：node 校验 + v11 冒烟（确认页含账号名+自动填充文案/打开 login=logging→ready→logged/账号条账号名+已登录徽标+操作区/操作反馈 post/退出登录确认→loggedout 遮罩+登录按钮+操作禁用/重新登录→logged/多实例/关闭联动/最小化/任务指示/前置/ASN/测速/池/API/C12/AI/自检）+ v10/v9 双回归全过=功能零丢失
- [x] **原型 v12 补前置代理业务交互闭环（对照 04 §3.5/REQ-PX-14 设计）**（同文件，266KB/2464 行——v11 全保留）：①打开账号前置链路业务=确认页加**链路 kv**（经前置 host:port（可用/不可达徽标）→ 出口 IP——"出口 IP 保持业务代理出口"+仅前置场景"出口=前置出口（C12 校验最终出口）"）；**前置不可达业务拦截**=环境【打开账号】→ 拦截弹窗（"无法打开账号 · 前置不可达——链上全部不可达但节点未坏（不污染节点失败率；不自动切换池 REQ-PX-2）"+影响环境）+【重试连接】（host 正常则恢复并继续流程；仍 bad 则失败提示）+【忽略前置直接打开】（绕过前置直连——实例 bypass 标记+标题栏"绕过前置直连 →"）；②环境级覆盖业务呈现=envViaLp 作用域判定（global 全经前置 / env 仅指定环境）+抽屉链路"**经前置绿徽标 / 不经前置灰徽标**（环境级覆盖：仅 X 经前置）"+实例控件出口链路按 envViaLp 区分（前置→出口 / 直连→出口）；③仅前置场景=无业务代理+经前置 → 实例控件"**仅前置**"橙徽标+出口显示**前置出口**（lp.exitIp mock——测试连接成功时生成）+确认页/内容区"C12 校验最终出口"说明；④前置健康监控业务=代理页链路卡不可达时**业务影响红条**（"影响 N 个经前置环境的账号打开"+列出环境名）+设置页状态行 hint（不可达影响数/环境级覆盖说明/全局说明）。验收：node 校验 + v12 冒烟（不可达影响 7 环境/拦截弹窗含重试忽略/重试失败/忽略→bypass 实例+绕过前置 UI/恢复→确认页经前置链路→打开 logged/环境级覆盖 e1×e2✓ 影响 1/仅前置确认页说明+实例徽标+出口=前置出口/代理页业务影响提示 + 登录/操作/退出/重登/多实例/ASN/测速/池/API/AI/自检）+ v11/v10 双回归全过=功能零丢失
- [x] **原型 v13 桌面设置体系 + 角色权限 + 告警中心**（同文件，2871 行——v12 全保留）：①常规设置 7 项（启动时打开环境/关闭行为/窗口缩放/设为默认浏览器/主密码/AI 模型选择/数据迁移——08 §2.5 逐项落地，含 set-default-browser/masterpw/migrate 交互闭环）；②角色权限即时生效=顶栏角色下拉（Boss/超管/管理员/成员）+ hasPerm/permCheck（成员：环境新建/导入/导出/销毁/打开账号+代理添加+池操作+菜单敏感项禁用；管理员：池创建/删除禁用——data-disabled 灰化+无权限标题）；③告警中心=监控页告警列表+未读徽标+单条已读/全部已读；④窗口管理补充=浏览器栏实例卡复用 instCard（登录/操作/退出/重登/弹出窗口/最小化/关闭）+ F1 快捷键面板 + Delete 批量销毁 + Ctrl+字母快捷键。验收：node 校验 + Playwright 真实浏览器冒烟（设置 7 项渲染/角色 member 禁打开账号+admin 禁池操作/告警已读/inst 链路 14 项/Delete 批量销毁 7→6/F1 面板/快捷键）+ v12 全回归=功能零丢失

## M13 Agentic Browser P1 (2026-08-22) — in-process MCP (8123/mcp, 53 tools, zero kernel) — DONE

- [x] deps 027495f (@modelcontextprotocol/sdk+zod)
- [x] McpSession 499 lines (784ddd6 biz/core/src/cdp.js)
- [x] registry 53 (13f65b2 biz/core/src/mcp.js: pages 8 / obs 8 / inter 14 / files 3 / win 5 =38 real; tg 5 unsupported_by_kernel; bm 6 + hist 4 NOT_IMPLEMENTED_P2)
- [x] wiring +4 lines (0082cbc biz/desktop/src/server.js POST /mcp)
- [x] smoke 18/18 (d71337f biz/core/test/mcp_smoke.js live)
- [x] docs §7 (INTEGRATION.md §7 + M13 + 10_ai_agent.md P1 落地)

## 待办（可选扩展）

- [x] 时区+语言联动校验文档化（2026-08-26：INTEGRATION.md §5.7 增 C10 验收清单——6 链路环节校验表达式表：navigator.language/tz Intl/getTimezoneOffset/Accept-Language 头/speech voices lang/坐标反向地理编码；内核零干预原则声明）
- [x] WebGPU 参数面（2026-08-26：+webgpu_features/webgpu_limits 两键，54→56；gpu_adapter.cc 构造函数注入——features=CSV 整体替换（枚举空间 kEnumSize 扫描匹配 AsString，零手写映射表）、limits="name=value" CSV 合并覆盖 ComboLimits（36 名 if-else，u32 显式 cast）；gen_patch6/check_patch EXPECTED_KEYS 同步、PATCH_DOCS 更新、INTEGRATION §4.4 #55/#56+§5.3+§6 C17；编译过 + CDP 冒烟 3/3 PASS（features 替换集/limits 覆盖值/vendor 回归）；坑：smoke 启动行 --disable-gpu 杀 GPU 进程致 requestAdapter=null——已移除该标志（headless=new 下真 GPU 正常）；诊断教训：navigator.gpu 带 [SecureContext]，about:blank 上探测必假阴性，须用 file:// 页面）
- [ ] 每权限细分状态（permissions_status 当前为全局）


