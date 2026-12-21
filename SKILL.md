---
name: threejs-miniature-world
description: >-
  独立完整的 Three.js 微缩箱庭世界全流程营造、画质升级、动态世界构建与多端轻量交付技能。按「空间定界粗模 → 同源单品管理台 → 多工作树并行机制 → 精修规范与步态室内材质校准 → 统一光学管线与分帧反射 → 四维时令节庆与地层剖面 → 网页观赏版及 B 站 Toy 双端打包」七阶流水线运行，内置 PBR 去塑料感校准、黑屏花屏排障与预检打包脚本，不依赖任何外部技能。适用于从参考图或构想新建 3D 微缩场景（玻璃盒小镇、书桌沙盘、立体剖面建筑群）、搭建单品精修台、组织多子代理并行建城、升级光影贴图、增加昼夜四季节庆或侧边岩层开关，以及瘦身发布到个人网站或 B 站 Toy。
license: MIT
metadata:
  version: "1.0.0"
  short-description: "七阶营造可交互 Three.js 微缩箱庭世界并双端轻量交付"
---

# Three.js 微缩箱庭世界 · 七阶营造与多端交付（独立完整版）

提炼自实时三维微缩作品《盒子中的小镇》公开的九段创作提示词与完整工程实践：把「一张参考图或世界观构想」稳步推进为「百人生活、四季流转、可揭开地层剖面，且能在网页与手机 B 站 App 内即点即玩」的实时三维微缩世界。

> **完全自包含**：本技能内置从粗模定界、PBR 扫描贴图与光学后期校准、WebGL 黑屏/发灰二分排障，到 B 站 Toy 静态预检打包的全部规范与脚本，**不依赖任何外部技能或外部仓库脚本**。

---

## 一、先判断切入阶段（支持从任意阶段切入）

不必每次从第 1 阶重头跑。先核对当前目标仓库现状，直接进入对应阶段并按需阅读本技能内置参考或运行内置脚本：

| 仓库现状 / 用户意图 | 切入阶段 | 内置参考与脚本 |
| --- | --- | --- |
| 只有参考图或一句话构想，从零开新项目 | **第 1 → 2 → 3 阶**（粗模定界、同源单品台、Git 工作树规则） | [prompts-and-refinement.md](./references/prompts-and-refinement.md) |
| 已有粗模，准备大规模精修建筑、街道台阶或室内家具 | **第 3 → 4 阶**（先立《精修规范》+ 单品台同源并行 + 步态与室内校准） | [prompts-and-refinement.md](./references/prompts-and-refinement.md)、[audit_scene_budget.mjs](./scripts/audit_scene_budget.mjs) |
| 场景看着假/塑料感重、玻璃盒倒影卡顿、换贴图变暗，或画面全黑/发灰/花屏 | **第 4（室内节）→ 5 阶**（关灯实验 + PBR 四杠杆 + 光学链 + 证据分层排障） | [optics-pbr-and-debug.md](./references/optics-pbr-and-debug.md)、[audit_scene_budget.mjs](./scripts/audit_scene_budget.mjs) |
| 要加昼夜/四季/多天气/节日装扮/居民群像/侧边岩层剖面开关 | **第 6 阶**（四维时令状态机 + 双轨居民 + 剖面分窗显隐铁律） | [living-world-and-delivery.md](./references/living-world-and-delivery.md) |
| 要瘦身嵌入个人网站观赏，或打包 `.zip` + 封面图标上传 B 站 Toy | **第 7 阶**（预烘焙 `.data` + 着色器预连接 + 懒加载 + 内置预检打包） | [living-world-and-delivery.md](./references/living-world-and-delivery.md)、[toy_preflight.py](./scripts/toy_preflight.py) |

---

## 二、七阶标准营造流水线

### 第 1 阶：空间定界与粗模底座（对应提示词 P01 + P03）

1. **先锁全局尺度常量（严禁各文件散写魔法数字）**：
   在 `src/core/config.js` 集中定义外框半宽（如 `BOX_HALF`）、底座边界、平均水位 `WATER_Y`、各层地坪标高以及确定性地形高度函数 `getTerrainHeight(x, z)`。
2. **首版只抓构图、体块比例与相机手感**：
   用基础几何搭出地形轮廓与核心地标（灯塔、街巷、小屋、外罩玻璃盒与书桌/纯净展台双语境），配齐左键环绕、右键平移、滚轮朝鼠标指针缩放，以及 `?cam=预设名` 与 `#cam=x,y,z,tx,ty,tz` 确定性机位直达参数（后续所有前后对比与回归排障都靠它锁死机位）。
3. **落盘初始 Git 基线**：
   粗模可交互且无报错后立即初始化本地 Git 仓库保存初始提交；此后每完成一个独立模块验收后即提交，中文格式统一为 `模块：干了什么`。

### 第 2 阶：单品管理台——主场景与工作台「同源共模」（对应提示词 P02）

> **核心铁律**：大规模精修前必须先搭 `/admin/` 单品管理台。**严禁把模型复制一份到管理台单独改**。

1. 每件独立资产（建筑、船只、桌椅、植被、道具）封装为纯工厂函数 `export function createXxx(options)`，在 `src/assets/registry.js` 登记键名、分类与推荐观察距离。
2. `/admin/index.html?item=<key>` 读取同一个 `registry.js`，在干净无干扰背景下单独挂载该物体，支持微距环绕、线框/法线检查与包围盒尺寸读数——单品台里改完保存，主场景自动同步生效。
3. 随着立体空间复杂度提升，可在同一 `/admin/` 扩充两个高价值同源视图：
   - **分项图册（`?view=atlas`）**：以施工设计文档为唯一数据源解析章节，左侧对照尺度说明与平面图，右侧直跳现场机位；
   - **三维地层剖面台（`?section=b1` / `?view=island`）**：扫描地表高度场与地下房间包围盒，可视化厘米级剩余岩体厚度，防止地下扩建挖穿海床或相邻房间。

### 第 3 阶：主线保护与多工作树并行机制（对应提示词 P04）

开启多子代理并行精修或扩建街区前，先在项目根目录 `AGENTS.md` 固化并严格执行以下规则：

1. **主目录只读保护**：主工作区始终检出主分支（`master` / `main`），只用于稳定基准预览（固定独占端口）与快进合并；**严禁在主目录直接编辑、暂存或解冲突**。
2. **一任务一分支一工作树一端口**：每个写入子任务从最新主线新建分支与独立 `git worktree`，独立执行 `npm ci`，绑定互不冲突的空闲本机端口（加 `--strictPort`），严禁终止他人预览进程或拿主线画面冒充分支验收。
3. **单文件单写者与文件锁串行合入**：
   - `src/main.js`、`registry.js`、`config.js`、`package-lock.json` 等共享入口先约定接口，最后统一接线；
   - 子任务只按路径 `git add` 自己负责的文件，先在分支工作树合入最新主线跑通 `git diff --check`、测试与 `npm run build`；
   - 集成时独占打开 `.git/<project>-integration.lock` 文件锁，复核祖先关系后执行 `git merge --ff-only <verified-sha>`，合后复测通过即清理临时工作树与分支。

### 第 4 阶：先立《精修规范》，再并行精修、步态踩实与室内防塑料（P06 → P05 + P07）

1. **未立规，不动模（P06）**：
   先结合项目艺术基调落盘《三维模型精修规范.md》（8 条完整模板见 [prompts-and-refinement.md](./references/prompts-and-refinement.md)），锁死外包络尺寸不膨胀、核心地标先行打样（P07）、CC0 扫描 PBR 贴图分级（视觉焦点近景 2K / 其余 1K；颜色贴图 `SRGBColorSpace`、法线与粗糙度线性空间）、UV 物理密度与实例化随机偏移、倒角/板缝/窗深/接地风化细部。
2. **步态级空间踩实（拒绝「最后一步跳上广场」）**：
   精修放回主场景后，除排查悬空与屋檐穿模外，**必须按角色真实身高、步幅与踏步级高走通每一条动线**（长台阶拆段加休息平台、门扇旋转扫掠区避开栏杆与行人、窄巷留足会车净宽），并在同一 `#cam=` 机位留存远景＋近景前后对比截图。
3. **高密度室内防塑料感与零点灯合批法**：
   - 改前先做三步单变量实验：**关灯实验**（主光与 IBL 置零，揪出仍自己发光的 `MeshBasicMaterial` 死光内装）、**材质分色检查**（消除整屋共用同一 `roughness` 的彩色塑料感）、**单关 Bloom / GTAO 实验**（确认局部光距离衰减与家具脚接触影）；
   - 室内/地下上千件细碎陈设**绝不拆成几百个独立 Mesh，也绝不堆叠 `THREE.PointLight`**：按街区合批进极少数 `BufferGeometry`，写入顶点属性 `surfaceId` 在 `onBeforeCompile` 中区分顺纹木/端面年轮/织物/釉面/黄铜，用轻量解析函数 `wick()` 计算壁灯与炉火暖光池，并统一设 `castShadow = false`、`userData.noReflect = true`（详见 [prompts-and-refinement.md](./references/prompts-and-refinement.md)）。
   - 用内置脚本 [audit_scene_budget.mjs](./scripts/audit_scene_budget.mjs) 审计 Draw Call、显存预算与非布尔 `.visible` 隐患。

### 第 5 阶：统一光学管线、分帧反射与黑屏排障（对应提示词 P08）

完整代码骨架、亮度校准与排障步骤见 [optics-pbr-and-debug.md](./references/optics-pbr-and-debug.md)：

1. **PMREM 环境光与主阴影节流**：天空穹顶生成 PMREM IBL 环境贴图（改天空亮度后必须重烘焙 PMREM）+ 主方向光 4096 软阴影；**必须设 `mainLight.shadow.autoUpdate = false`**，一帧多遍渲染只更新一次阴影，纯相机环绕时按高/中/低画质 30 / 15 / 8 Hz 限频刷新。
2. **微缩玻璃盒后期链与透明罩剔除铁律**：HalfFloat MSAA `EffectComposer` 按 `RenderPass` → `GTAOPass`（半径 ~0.3–0.35，采样 16，强度 ~0.85–0.9）→ 深度雾/体积光束 → 高阈值低强度 `UnrealBloomPass`（阈值 ~0.88–0.9，强度 ~0.16–0.3，仅灯芯与浪尖起辉）→ `OutputPass` → 调色分级组装。
   - **必避大坑**：在 `GTAOPass` 渲染法线与深度前，**必须临时隐藏外层玻璃盒、水面、光束、雾气与粒子并置空 `scene.background`**，渲染完立即恢复；否则透明玻璃罩会被当成实体墙挡死盒内全部环境光遮蔽！
3. **三路镜面反射减负**：海面、玻璃盒内壁、木桌面反射统一走专用 `REFLECTION_LAYER`，仅放行包围盒第二长边 `>= 0.12` 的大体块与高自发光灯具；相机运动或动画期间**跨帧轮流每帧只刷 1 路反射**，停稳后再补齐其余镜面。
4. **PBR 亮度四杠杆与防 `NaN` 排障**：换真实扫描贴图变暗 20%–30% 时，严守 `材质 color 乘数 → envMapIntensity → 光源/天空并重烘焙 PMREM → toneMappingExposure` 调节顺序；自定义 GLSL 严守浮点数带小数点与 `pow(max(0.0, x), e)` 非负钳制，防止负零产生 `NaN` 被 Bloom 扩散成全屏黑屏。遇到黑屏/发灰一律走 `?fx=off` 与分组隐藏二分排障。

### 第 6 阶：动态世界、时令节庆与立体剖面（对应提示词 P09 + 地下扩展）

完整状态机设计与双端适配见 [living-world-and-delivery.md](./references/living-world-and-delivery.md)：

1. **时间 × 四季 × 天气 × 节庆四维联动**：
   - 时间支持「此刻（读取访客设备本地时间平滑映射 `nightLevel`）」与手动白天/落日/夜晚；
   - 四季绑定各自合乎常识的天气白名单（如春秋霜降、夏太阳雨、冬降雪/暴雪/冰雾），手动切季保留兼容天气否则转晴，「自动季节」可特许默认飘雪保留开场意境；
   - 公历＋农历对照识别元旦、春节、端午、中秋、万圣、圣诞等节庆装扮，配套节日近景巡礼机位与一键回原机位；
   - 草木风摆、海浪法线与泡沫、鱼群、海鸥、炊烟、随夜色渐亮的窗火统一受全局风力与冰封系数驱动。
2. **双轨居民生命架构**：
   - 完整版可运行百人确定性日程（户口 + 日程 + 调度，配 `audit` 脚本穷举多天气多时段校验床位唯一、零死锁与站位净距）；
   - 网页观赏版抽离为纯确定性时间函数驱动的 `InstancedMesh` 循环群像，几百人仅占个位数 Draw Call。
3. **侧边岩层剖面分窗（两条必守显隐铁律）**：
   - 在外圈沉积岩裙边按方位 × 层级裁切剖面拱窗，原岩片存为 `WindowCovers` 并共用同一张连续展开的 `EarthSection` 沉积岩贴图，支持全开/按面/逐扇开关；
   - **铁律 A（强制布尔化 `.visible`）**：凡仅限第一人称进屋才显示的内墙或护墙板，赋给 `object.visible` 时**必须包裹 `Boolean(...)`**！Three.js 底层仅在 `object.visible === false` 时跳过渲染；缺省 `visitor` 时 `visitor?.active && ...` 会算出 `undefined`，导致内墙幽灵般显形封死整个剖面开口；
   - **铁律 B（全关整组零开销休眠）**：当所有侧边岩片合上时，**必须立即将地下内部整组设 `visible = false`、切回未开凿海岸并跳过地下 `update()`**，使主通道、GTAO 与 CPU 更新开销彻底归零。

### 第 7 阶：网页观赏版与 B 站 Toy 双端轻量交付

同仓建立 `gallery/` 轻量观赏入口，一套资产同时产出个人网站版与 B 站 Toy 版（详细配置见 [living-world-and-delivery.md](./references/living-world-and-delivery.md)）：

1. **首屏零卡顿与显存瘦身四板斧**：
   - **Node 构建期无损预烘焙（`.bin` / `.data`）**：在 Vite 构建钩子中预生成细分地形海岸、高分辨率程序化木纹、开凿岩盖并 `gzip`，浏览器端用 `DecompressionStream('gzip')` 直解还原 TypedArray（保留 `try/catch` 回退运行时生成）；
   - **着色器行字典并行预连接（`programs.bin`）**：离线采集去重代码行字典，线上借 `KHR_parallel_shader_compile` 在建模帧间隙分批后台编译链接，首帧提交后用 `gl.fenceSync` 等待离屏反射、阴影与合成全部落盘再淡出加载层；
   - **重型扩展层按需懒加载 + 索引合批**：地下世界等重模块用动态 `import()` 拆成独立 JS chunk 与独立数据包，默认合上时首屏 **0 请求、0 显存占用**；常驻多套节日几何合批时**保留 `index` 索引缓冲**（可省约 66% 顶点缓冲内存）；
   - **高/中/低三档画质共享同一 HalfFloat HDR 目标**：切档只改像素预算、阴影分辨率（4096 / 2048 / 1024）、MSAA 与 `ao.enabled`，零材质重编译。
2. **个人网站与 B 站 Toy 差异化构建门禁**：
   - **个人网站版（`dist-gallery/`）**：同步至站点演示目录并接入站点统计，默认停在本地预览验收，未获明确发布指令绝不推线上；
   - **B 站 Toy 版（`dist-toy/` → `.zip`）**：
     - 设 `base: './'` 并保留 `contenthash`，入口 `index.html` 解压后 **≤ 1 MB**，整包默认 **≤ 50 MB**；
     - **零根路径与零外链**：剥离所有 `/` 开头的根相对路径（如 `/assets/...`、`href="/works/..."`），防止在 `https://www.bilibili.com/toy/<slug>/` 子路径下 404；
     - 预烘焙二进制产物统一映射为容器白名单后缀 **`.data`**；
     - 触屏移动端（`matchMedia('(pointer: coarse)')`，适配手机 B 站 App 内嵌 WebView）未显式传 `?quality=` 时自动默认 `balanced`（均衡档）防显存溢出闪退；
     - 在隐藏全部顶底 UI 的纯净画面下实拍 **`1200×900`（4:3 `.jpg`）封面** 与 **`500×500`（1:1 `≤ 512 KB`）图标**。
3. **内置一键打包与静态门禁校验**：
   使用本技能自带的零依赖标准库脚本 [toy_preflight.py](./scripts/toy_preflight.py) 完成打包与预检：
   ```bash
   python scripts/toy_preflight.py dist-toy --pack-zip glass-town-toy.zip --cover toy-cover-1200x900.jpg --icon toy-icon-500x500.png --slug glass_town --strict
   ```
   必须确认输出 **`0 ERROR / 0 WARN`**，并将生成的 `.zip` 解压到临时子路径目录用本地 HTTP 服务真机/浏览器实测无 404 后再交付上传（同时提醒用户：B 站 Toy 的 `slug` 页面地址一旦首次发布即永久锁定不可修改）。
