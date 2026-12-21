# 四维动态世界、地层剖面与网页 / B 站 Toy 双端轻量交付配方

当完整版微缩世界扩展出昼夜四季、百人日程、多层地下街区与六套节庆后，直接把完整版搬上公网网页或手机 B 站 App 内嵌 WebView 会遇到**包体超限、首屏主线程卡顿数秒、移动端显存溢出崩溃（`webglcontextlost`）**三大瓶颈。按本配方在同仓构建 `gallery/` 轻量观赏入口，一套代码同时高质量交付「个人网站版」与「B 站 Toy 版」。

---

## 一、四维动态世界与侧边岩层剖面架构

### 1. 时间 × 四季 × 天气 × 节庆联动状态机

- **时间维度**：提供 `live`（此刻：读取访客设备本地时分秒，连续平滑计算太阳高度角、色温与 `nightLevel ∈ [0, 1]`，驱动街灯、灯塔光柱与室内暖窗依次亮起）及手动 `day` / `sunset` / `night` 三档。
- **季节与天气合法矩阵**：
  - 春/秋：晴、多云、微风、阵雨、薄雾、霜降；
  - 夏：晴、多云、大风、雷阵雨、太阳雨、海雾；
  - 冬：晴、阴、小雪、暴风雪、冰雾（水面与岸边结薄冰因子联动）；
  - 手动切季节时若当前天气不在新季节白名单内则自动回落到「晴」；默认「自动季节」模式可特许开放全年飘雪选项以照顾微缩雪景氛围。
- **节庆装扮与巡礼镜头**：内置公历＋农历日期表自动识别元旦、春节、端午、中秋、万圣、圣诞等节庆，按需切换灯笼/彩旗/南瓜灯/圣诞树装扮，并提供节日近景巡礼机位与「返回原视角」栈。

### 2. 双轨居民生命系统

- **完整版（重模拟）**：户口档案（`census`）+ 时段日程（`agendas`）+ 寻路调度（`dispatch`），配套离线 `audit` 脚本穷举多日期×晴雨雪时间片，静态保证床位工位一对一、零死锁与最小社交站位间距。
- **网页观赏版（轻群像）**：剥离寻路图与状态树，提炼为纯确定性时间函数 `poseAt(timeSec, seed)` 驱动的沿街散步、码头劳作与地下壁炉围坐循环动画，按部件合批进 `InstancedMesh`，百人同屏仅需个位数 Draw Call。

### 3. 侧边岩层剖面分窗（两条血泪显隐铁律）

在岛屿或沙盘外圈沉积岩裙边上按「方位（北面/西面）× 层级（B1/B2/洞景）」裁出拱形观察窗，切下的原位置岩块保存为 `WindowCovers`，与外圈岩壁共用同一张连续展开的 `EarthSection` 地质沉积贴图——合上时严丝合缝浑然一体，揭开时露出地下生活横剖面。

1. **铁律 A：一切条件显隐赋值必须强制 `Boolean(...)`**
   在完整版中常有「第一人称进屋才显示、外部剖面观看时隐藏」的内隔断或护墙板（如圆窗内衬 `BurrowWindowSeats`）。若写成：
   ```js
   // ❌ 致命错误：观赏版未传 visitor 时，结果为 undefined！
   // Three.js 底层判定 if (object.visible === false) return;
   // undefined !== false，内隔断会幽灵般全部显形，把剖面房间彻底挡死！
   inner.visible = visitor?.active && visitor.room === roomId;

   // ✅ 唯一正确写法：强制转为严格布尔值
   inner.visible = Boolean(visitor?.active && visitor.room === roomId);
   ```
2. **铁律 B：岩层全关时必须整组休眠归零**
   当 25 块侧边岩盖全部处于合上状态（`openCoverCount === 0`）时，**立即切回未开凿的轻量完整海岸网格，并将 `undergroundGroup.visible = false`、`coversGroup.visible = false`，同时在主循环中跳过 `undergroundGroup.update()`**，绝不隔着不透明岩层在主通道与 GTAO 通道里白算两百万个地下三角形。

---

## 二、同仓 `gallery/` 双入口与首屏零卡顿四板斧

### 1. Tree-shaking 彻底隔离重模块

在 `vite.gallery.config.js` 与 `vite.toy.config.js` 中关闭 `src/` 内部伪副作用传染，并把 `three` 拆成独立稳定缓存块：

```js
rollupOptions: {
  treeshake: {
    moduleSideEffects: (id) => !id.includes('/src/'),
  },
  output: {
    manualChunks: (id) => (id.includes('node_modules/three/') ? 'three' : undefined),
  },
}
```

### 2. Node 构建期无损预烘焙二进制包（`pack` / `readPack`）

- 将纯 CPU 密集型生成资产（细分海岸地形网格、高分辨率程序化胡桃木纹像素、地下开凿海岸＋25 块剖面岩盖）移入 Vite 构建插件，在 Node 端预计算为紧凑二进制块：`[4 字节头部长度] + [4 字节对齐 JSON 元数据（记录各字段 dtype/shape/byteOffset）] + [拼接 TypedArray 原始字节]`，经 `zlib.gzipSync` 压缩后通过 `this.emitFile({ type: 'asset', ... })` 发出带哈希指纹资源。
- 浏览器端零依赖解压还原：
  ```js
  async function readPack(url, fallbackBuilder) {
    try {
      const res = await fetch(url);
      if (!res.ok || typeof DecompressionStream === 'undefined' || !res.body) throw new Error('fallback');
      const buf = await new Response(res.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
      return unpackTypedArrays(buf);
    } catch {
      return fallbackBuilder(); // 老浏览器或本地离线单测平滑回退
    }
  }
  ```

### 3. 着色器行字典并行预连接（`programs.bin`）+ `gl.fenceSync` 防闪黑

- **离线采样**：本地跑一遍观赏版，用无头浏览器在初始化脚本中拦截 `shaderSource` 与 `linkProgram`，将所有顶点/片元源码按「去重代码行数组 + 行号索引序列」打包存为 `gallery/programs.bin`（数百个复杂变体仅约 150–250 KB）。
- **分帧并行预热**：线上检测 `gl.getExtension('KHR_parallel_shader_compile')`，在分步搭建场景的 `requestAnimationFrame` 间隙每帧提交 30–48 个程序给显卡驱动后台并行编译，轮询 `COMPLETION_STATUS_KHR` 驱动加载条 60% → 95% 平滑前进，不卡死加载页动画。
- **GPU 完成栅栏揭幕**：首帧 `composer.render()` 提交后，插入 `const sync = gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE, 0)`，跨帧轮询 `gl.clientWaitSync(sync, 0, 0)` 确认 `ALREADY_SIGNALED` 或 `CONDITION_SATISFIED` 后再淡出加载遮罩，彻底消灭揭幕瞬间黑闪。

### 4. 地下扩展层按需懒加载 + 多节庆保留几何索引

- **默认首屏零开销**：开场岩层默认合上，首屏只拉取地面资产，**完全不请求 `underground-*.js` 与地下预烘焙数据包**；用户首次点击「岩层 → 全开/北面/西面」（或 URL 含 `?strata=open`）时，才动态 `import('./underground.js')` 异步加载并无缝切换。
- **多主题几何保留 `index` 合批**：常驻内存的多套节庆装饰在合批前统一保留（或为无索引几何补齐）`index` 索引缓冲区，避免展开成非索引顶点导致内存暴涨（实测可削减约 66% 几何缓冲体积）。

---

## 三、B 站 Toy 专用构建规范与内置预检闭环（`vite.toy.config.js`）

B 站 Toy 作品运行在 `https://www.bilibili.com/toy/<slug>/` 子路径及手机 B 站 App 内嵌 WebView 中。使用独立 `vite.toy.config.js`（`npm run build:toy` → `dist-toy/`）逐项对齐平台硬门禁：

| 门禁维度 | 平台硬约束 / 常见白屏原因 | 标准工程解法 |
| --- | --- | --- |
| **子路径相对引用** | 任何 `/` 开头的根路径（`/assets/...`、`/demos/...`、`href="/works/..."`）在 `/toy/<slug>/` 下都会跳到 `bilibili.com/` 根域导致 404 | Vite 设 `base: './'`；在 `transformIndexHtml` 钩子中移除返回个人网站的 `<a href="/...">` 按钮与站点统计脚本；JS 内用 `import.meta.env.VITE_TOY` 屏蔽根路径海报请求 |
| **入口 HTML 与总包上限** | 根目录 `index.html` **解压后必须 ≤ 1 MB**（超限直接拒收）；整包默认 **≤ 50 MB** | 禁止使用单文件全内联打包；保持标准 Vite 外部 `assets/` 分块，`index.html` 控制在数 KB |
| **静态容器后缀白名单** | 容器放行 `.html/.css/.js/.json/.wasm/.data/.jpg/.jpeg/.png/.webp/.svg/.mp3` 等，非常规 `.bin` 易被拦截 | 在 `rollupOptions.output.assetFileNames` 中将 `.bin` 统一改写为 `assets/[name]-[hash].data` |
| **跨版本增量缓存** | 平台跨版本自动复用同名未变资源 | 保持 `contenthash` 文件指纹并将 `three` 独立分块，后续微调逻辑无需观众重下十几 MB 资源 |
| **手机 App WebView 防崩** | 手机 B 站 App 内点开视频挂件时，高分屏 DPR + 4096 阴影 + 4×MSAA 极易触发移动端显存上限闪退 | `VITE_TOY` 下若 URL 未指定 `?quality=` 且 `matchMedia('(pointer: coarse)').matches` 为真，自动以 `balanced`（均衡档：2048 阴影 / 2×MSAA）启动，保留手动切回原画入口 |
| **封面与图标硬规格** | 仅支持 `.jpg / .jpeg / .png`（**不支持 `.webp`**）；封面 **4:3（推荐 `1200×900`）**，图标 **1:1（推荐 `500×500`，且 ≤ 512 KB、≤ 1024 px）** | 在 `header.hidden = true; footer.hidden = true;` 隐藏全部顶底栏 UI 的纯净状态下，用无头或本地浏览器直出 `1200×900` `.jpg` 封面与完整居中微缩盒 `500×500` 图标 |
| **内置预检与解压实测** | ZIP 根目录必须直接含 `index.html`，正斜杠路径，无 `__MACOSX`/`.DS_Store`/`node_modules` | 运行本技能内置 `python scripts/toy_preflight.py dist-toy --pack-zip <name>.zip --cover <cover.jpg> --icon <icon.png> --slug <slug> --strict` 确认 `0 ERROR / 0 WARN`，再解压到临时目录挂载 `/toy/<slug>/` 子路径做浏览器无 404 验证 |
