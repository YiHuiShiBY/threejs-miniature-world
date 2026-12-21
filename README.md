# Three.js Miniature World (`threejs-miniature-world`)

> **从一张参考图到可交互、四季流转、可揭开地层剖面、网页与手机端即点即玩的 Three.js 微缩箱庭世界——零外部技能依赖的七阶营造与轻量交付 Skill。**

提炼自实时三维微缩作品[《盒子中的小镇》](https://yihuishi.com/works/glass-town/)的九段递进创作提示词与完整工程实践。覆盖从首版空间定界粗模、同源单品精修管理台、多 Git 工作树并行建造、步态级空间碰撞与高密度室内去塑料感合批、玻璃盒光学后期与分帧镜面反射、四维时令节庆与侧边岩层剖面，直到个人网站与 B 站 Toy 容器双端轻量交付的完整闭环。

---

## 一、Git 安装方式

### 1. 使用 `skills` CLI 一键安装（推荐，自动适配 Claude Code / Codex / Antigravity / Cursor）

```bash
npx skills add YiHuiShiBY/threejs-miniature-world
```

### 2. 使用 `git clone` 直接安装（零 Node 依赖，方便随时 `git pull` 更新）

```bash
# 通用全局技能目录（Antigravity / Codex / 多客户端共享）
git clone https://github.com/YiHuiShiBY/threejs-miniature-world.git ~/.agents/skills/threejs-miniature-world

# 或安装至 Claude Code 全局目录
git clone https://github.com/YiHuiShiBY/threejs-miniature-world.git ~/.claude/skills/threejs-miniature-world

# 或安装至 Codex 专属目录
git clone https://github.com/YiHuiShiBY/threejs-miniature-world.git ~/.codex/skills/threejs-miniature-world

# 或仅安装到当前项目的 .agents/skills 下
git clone https://github.com/YiHuiShiBY/threejs-miniature-world.git .agents/skills/threejs-miniature-world
```

### 3. 下载 `.skill` / `.zip` 离线安装包

前往本仓库 [Releases](https://github.com/YiHuiShiBY/threejs-miniature-world/releases) 页面下载：

- **`threejs-miniature-world.skill`**：Codex 桌面端双击导入，或 Claude 网页版 / 桌面端 `Settings → Capabilities → Skills → Upload skill` 直接上传。
- **`threejs-miniature-world.zip`**：通用压缩包，解压后放入任一 `skills/` 目录即可。

---

## 二、核心特性

- **完全独立自包含（Zero External Skill Dependencies）**：内置 PBR 扫描贴图校准、亮度四杠杆、玻璃罩 `GTAOPass` 透明隔离、GLSL 防 `NaN` 铁律与黑屏/发灰四层二分排障手册，无需依赖任何外部渲染技能。
- **七阶任意切入**：既支持从一张设定图从零开新项目，也支持中途切入既有 Three.js 场景做单品精修、室内去塑料感、增加昼夜四季节庆或地下剖面，以及瘦身打包发布。
- **内置零第三方依赖工程脚本**：
  - `scripts/audit_scene_budget.mjs`：原生 ESM 场景图静态审计器，一键统计桌面/网页/手机 WebView 三档 Draw Call、实例化三角面、几何与贴图显存预算、动态光源数、几何 `NaN` 及 `object.visible === undefined` 幽灵显形隐患。
  - `scripts/toy_preflight.py`：纯 Python 3 标准库（无需 `pip install`）B 站 Toy POSIX `.zip` 打包与门禁静态预检器（自动核查根目录 `index.html ≤ 1 MB`、总包 `≤ 50 MB`、子路径 `/` 根相对路径 404 陷阱、后缀白名单、缓存指纹，以及二进制解析 4:3 封面与 `≤ 512 KB` 1:1 图标尺寸）。

---

## 三、仓库结构

```text
threejs-miniature-world/
├── SKILL.md                             # 主技能入口：阶段路由表与七阶营造流水线
├── agents/
│   └── openai.yaml                      # Codex / OpenAI 兼容界面元数据
├── references/
│   ├── prompts-and-refinement.md        # P01–P09 递进提示词模板、《精修规范》8 条、步态校准与室内 surfaceId/wick() 合批
│   ├── optics-pbr-and-debug.md          # PBR 亮度四杠杆、GTAO 玻璃罩剔除、分帧反射、防 NaN 铁律与黑屏二分排障
│   └── living-world-and-delivery.md     # 四维时令节庆、岩层剖面显隐铁律、gzip 预烘焙、着色器预连接与网站/B站 Toy 打包
├── scripts/
│   ├── toy_preflight.py                 # 零依赖 Python 3 B 站 Toy 打包与门禁静态预检器
│   ├── audit_scene_budget.mjs           # 零依赖 ESM 场景预算与显隐隐患审计工具
│   └── package_skill.py                 # 仓库自检、隐私路径扫描与离线 .skill/.zip 打包脚本
├── LICENSE                              # MIT License
└── README.md
```

---

## 四、触发示例

安装后直接用自然语言描述目标（或显式调用 `$threejs-miniature-world`）：

- **从零营造**：「参考这张插画，按微缩小镇七阶流程帮我用 Three.js 搭一个放在书桌玻璃盒里的海岛渔村，先出第一阶粗模和固定对比机位。」
- **搭同源单品精修台**：「在精修房子前，先帮我搭 `/admin/` 单品管理台并与主场景共用 `registry.js`，再立一份《三维模型精修规范.md》。」
- **室内去塑料感与画质提档**：「剖开的二层书店里家具看着像同一块彩色塑料，而且几十盏壁灯很卡，按室内三步实验和 `surfaceId` + `wick()` 方案帮我改造。」
- **地层剖面与动态时令**：「给沙盘加上跟随本地时间的昼夜、四季合法天气联动，以及可按方位开关的地下岩层横剖面。」
- **轻量发布与 Toy 打包**：「帮我建一个首屏不卡顿的 `gallery/` 观赏版，并打包成符合 B 站 Toy 规范的 `.zip`、4:3 封面和 1:1 图标，跑通静态预检零报错。」

---

## 五、开源许可

基于 [MIT License](./LICENSE) 开源发布。
