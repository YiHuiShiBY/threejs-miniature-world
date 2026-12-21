# 光学管线、PBR 亮度校准、分帧反射与黑屏排障手册（独立内化版）

本文档内置 Three.js 微缩箱庭世界所需的全部高画质实时渲染配方与故障诊断流程，无需借助任何外部渲染技能即可独立完成画质提档与黑屏/发灰/花屏排查。

---

## 一、扫描 PBR 贴图接入与亮度补偿四杠杆

### 1. 贴图下载校验与色彩空间铁律

- **落盘校验（严防假贴图）**：拉取 CC0 扫描贴图（如 Poly Haven）时，必须加 HTTP 错误失败标志（`curl -sfL`）并核查文件字节数（1K JPG 通常 `> 50 KB`，2K JPG 通常 `> 200 KB`），防止把重定向页或 404 HTML 存成 `.jpg` 导致静默黑贴图。
- **`colorSpace` 与采样铁律**：
  ```js
  const maxAniso = Math.min(8, renderer.capabilities.getMaxAnisotropy());

  colorTex.colorSpace = THREE.SRGBColorSpace;      // 仅颜色/漫反射贴图设 sRGB！
  normalTex.colorSpace = THREE.NoColorSpace;       // 法线贴图必须保持线性！
  roughnessTex.colorSpace = THREE.NoColorSpace;    // 粗糙度/AO/金属度必须保持线性！

  for (const tex of [colorTex, normalTex, roughnessTex]) {
    tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
    tex.anisotropy = maxAniso;
  }
  ```
  > 一旦误把 `normalMap` 或 `roughnessMap` 设成 `SRGBColorSpace`，法线中值 `(0.5, 0.5, 1.0)` 会发生伽马偏移导致受光面全部歪斜，粗糙度也会被压低变成满街油光。

### 2. 亮度补偿四杠杆优先级（解决「换真贴图后画面变暗发闷」）

真实扫描 Albedo 贴图的平均反射率远低于纯白 `0xffffff`，从纯色粗模换上扫描贴图后，画面往往整体变暗 20%–30%。在 `ACESFilmicToneMapping` 下，如果直接猛拉 `toneMappingExposure`，会把天空与水面高光推入色调曲线肩部，导致天空惨白发灰而暗部依然浑浊。**必须严格按以下优先级逐级补偿**：

1. **第一杠杆：材质 `color` 乘数（Albedo Tint）**
   把过暗贴图材质的 `material.color` 设回 `0xd8d8d8`–`0xffffff`，释放扫描贴图原本的明度动态范围。
2. **第二杠杆：环境光强度（`scene.environmentIntensity` 或材质 `envMapIntensity`）**
   提至 `1.0`–`1.35`，自然托起背光墙面、窄巷与屋檐下暗部细节。
3. **第三杠杆：主方向光与程序化天空亮度（改天空后必须重烘焙 PMREM！）**
   调整太阳 `DirectionalLight.intensity` 与天空穹顶参数后，**必须立即重跑 `pmremGenerator.fromScene(skyScene)` 更新 `scene.environment`**，否则 IBL 仍是旧天空的暗环境贴图。
4. **第四杠杆：`renderer.toneMappingExposure`**
   仅作最后一步全局微调，日常保持在 `0.95`–`1.15` 安全区间。

---

## 二、微缩玻璃盒光学后期链与「透明罩剔除」核心代码

微缩箱庭常有外罩玻璃盒、水面、窗外晨雾光束与雨雪粒子。接入 `GTAOPass` 时，**如果不做透明物体隔离，外层玻璃罩在深度缓冲里就是一堵不透明实墙，会把盒内所有建筑的接触阴影全部挡死或涂脏**。

### 1. 标准 HalfFloat 后期链组装与透明罩隔离

```js
import * as THREE from 'three';
import { EffectComposer } from 'three/examples/jsm/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/examples/jsm/postprocessing/RenderPass.js';
import { GTAOPass } from 'three/examples/jsm/postprocessing/GTAOPass.js';
import { UnrealBloomPass } from 'three/examples/jsm/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/examples/jsm/postprocessing/OutputPass.js';

// 1. 高/中/低三档共用同一个 HalfFloat 目标，切档只改 samples 与尺寸，避免材质重编译
const rt = new THREE.WebGLRenderTarget(width, height, {
  type: THREE.HalfFloatType,
  samples: 4, // 高档 4，均衡 2，流畅 0
});
const composer = new EffectComposer(renderer, rt);
composer.addPass(new RenderPass(scene, camera));

// 2. GTAO 接触阴影：必须临时隐藏外罩玻璃、水面、体积光束、粒子并置空 background
const gtaoPass = new GTAOPass(scene, camera, width, height);
gtaoPass.output = GTAOPass.OUTPUT.Default;
gtaoPass.blendIntensity = 0.88;
gtaoPass.updateGtaoMaterial({
  radius: 0.32,
  distanceExponent: 1.4,
  thickness: 0.8,
  scale: 1.0,
  samples: 16,
  distanceFallOff: 1.0,
});

// aoExcluded 收集：玻璃盒六面、海面网格、雾气光束、雨雪烟尘粒子、UI 辅助线
const origGtaoRender = gtaoPass.render.bind(gtaoPass);
gtaoPass.render = (rdr, writeBuffer, readBuffer, deltaTime, maskActive) => {
  const savedBg = scene.background;
  const savedVis = aoExcluded.map((obj) => {
    const v = obj.visible;
    obj.visible = false;
    return v;
  });
  scene.background = null;
  try {
    origGtaoRender(rdr, writeBuffer, readBuffer, deltaTime, maskActive);
  } finally {
    scene.background = savedBg;
    for (let i = 0; i < aoExcluded.length; i++) aoExcluded[i].visible = savedVis[i];
  }
};
composer.addPass(gtaoPass);

// 3. 高阈值克制型 Bloom：只让灯塔灯芯、暖窗与浪尖高光起微辉，绝不糊掉建筑纹理
const bloomPass = new UnrealBloomPass(new THREE.Vector2(width, height), 0.22, 0.45, 0.89);
composer.addPass(bloomPass);

// 4. 色调映射输出（renderer.toneMapping = THREE.ACESFilmicToneMapping）
composer.addPass(new OutputPass());
```

---

## 三、主阴影节流与三路分帧镜面反射减负

### 1. 主阴影手动节流（杜绝一帧重画 4 次 4096 阴影图）

一帧画面往往包含「镜面反射渲染 + GTAO 深度法线渲染 + 主画面渲染」。若保持 Three.js 默认 `renderer.shadowMap.autoUpdate = true`，每遍离屏渲染都会把 4096 阴影贴图重算一遍！

```js
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.shadowMap.autoUpdate = false;
mainLight.shadow.autoUpdate = false;

let lastShadowAt = -Infinity;
function requestShadowRefresh(nowMs, sceneDirty, qualityTier) {
  const minInterval = qualityTier === 'high' ? 33 : qualityTier === 'balanced' ? 66 : 125;
  if (sceneDirty || nowMs - lastShadowAt >= minInterval) {
    renderer.shadowMap.needsUpdate = true;
    mainLight.shadow.needsUpdate = true;
    lastShadowAt = nowMs;
  }
}
```

### 2. `REFLECTION_LAYER` 构件尺寸过滤 + 跨帧轮询刷新

当场景同时存在海面、玻璃盒内壁、书桌胡桃木面等多路 `Reflector` 平面反射时：

1. **按包围盒第二长边过滤入层物体**：
   遍历静态场景，只将「包围盒排序后第二长边 `>= 0.12` 的建筑山体」或「高自发光灯具（`emissiveIntensity >= 0.5`）」加入 `REFLECTION_LAYER`（如 Layer 2），并将反射虚拟相机设为仅看该层。细碎栏杆、瓦片缝、室内家具在倒影中肉眼不可见，剔除后可直接砍掉 60%–75% 反射 Draw Call。
2. **动态跨帧轮流刷新**：
   把 N 路镜面放进队列：相机拖拽或动画播放期间，**每帧只开启并刷新其中 1 路镜面**（`frameIndex % mirrors.length`），其余镜面直接复用上一帧离屏纹理；当相机停稳静止的第一帧，再一次性补刷尚未同步的镜面。

---

## 四、GLSL 与几何安全三条保命铁律（防 `NaN` 全屏黑屏）

1. **注入 GLSL 的浮点数必须带小数点**：
   JS 拼接进 Shader 字符串的数值一律使用 `num.toFixed(4)`（避免整数 `1` 拼入 `float k = 1;` 导致部分驱动直接编译失败）。
2. **`pow()` / `sqrt()` / `inversesqrt()` 前必须做非负或非零钳制**：
   像 `1.0 - dist2 / radius2` 这类衰减式在半径边界上极易因浮点误差算出 `-1e-16`（负零）。在 WebGL2 GLSL 中，`pow(x, y)` 当 `x < 0.0` 时结果未定义（直接产出 `NaN`）！**只要全屏有 1 个像素变成 `NaN`，进入 `UnrealBloomPass` 降采样模糊链后会在一帧之内传染成全屏纯黑或大黑块**。一律写：
   ```glsl
   float safeVal = pow(max(0.0, base), exponent);
   float safeInv = inversesqrt(max(1e-6, lenSq));
   ```
3. **程序化几何严禁写入 `NaN` / `Infinity` 顶点**：
   放样、布尔开孔、法线归一化遇到退化零向量时必须有回退法线 `(0, 1, 0)`，生成后可用内置 [audit_scene_budget.mjs](../scripts/audit_scene_budget.mjs) 一键扫描全部 `BufferAttribute`。

---

## 五、黑屏、发灰、花屏证据分层排障流程（拒绝盲猜）

首先在项目中预留五个零侵入 URL 诊断参数：
- `#cam=x,y,z,tx,ty,tz`：锁死相机位置与观察目标点；
- `?fx=off`：绕过 `EffectComposer`，直接调用 `renderer.render(scene, camera)`；
- `?ao=off` / `?bloom=off` / `?ibl=off` / `?reflect=off`：单变量关闭 GTAO、辉光、PMREM 环境光或镜面反射。

当遇到「画面全黑、惨白发灰、局部黑块或帧率骤降」时，按以下四步二分定位：

1. **第 1 层：抓日志与真实像素亮度（防缓存假象）**
   - 监听浏览器 `console`（重点抓 `THREE.WebGLProgram: Shader Error` 与纹理 404）和 `pageerror`；
   - 每次验证截图**必须使用带时间戳的新文件名**（避免看图工具缓存旧图误判），并计算画面平均亮度 `avgLum = (0.299*R + 0.587*G + 0.114*B) / 255`（全黑通常 `< 0.005`，正常日景通常 `0.25–0.62`，夜景暖窗 `0.06–0.18`）。
2. **第 2 层：`?fx=off` 一刀切分前向与后期**
   - 若 `?fx=off` 画面完全正常，开启后期即全黑或糊黑 → 95% 是 **Bloom `NaN` 传染**或 **`GTAOPass` 未剔除玻璃罩/粒子**；接着分别测 `?bloom=off` 与 `?ao=off` 即可一锤定音。
   - 若 `?fx=off` 依然全黑 → 查相机是否掉进地底/望向虚空（打印 `camera.position` 与 `near/far`）、`scene.environment` 与主光强度是否为 `0`、Canvas 尺寸是否为 `0×0`。
3. **第 3 层：场景子树二分隐藏抓「毒网格」**
   如果是某个特定模块导致 `NaN` 或崩溃，在浏览器控制台或 Playwright `page.evaluate` 中将 `scene.children` 对半设 `visible = false` 并重绘，3–4 轮二分即可精确锁定到具体那一个资产工厂函数。
4. **第 4 层：无头浏览器（SwiftShader）截图注意事项**
   在无独立 GPU 的无头 Chromium（SwiftShader 软件光栅化）下做自动化截图验收时：
   - 必须等待全部异步贴图/预烘焙 `.data` 解压挂载完成，并显式调用一次渲染刷新后再截图；
   - SwiftShader 软件渲染复杂后期链只有 1–5 FPS 属于正常现象，**绝不能拿 SwiftShader 的 FPS 当作性能退化依据**——性能门禁应结合真实 GPU 实测与 [audit_scene_budget.mjs](../scripts/audit_scene_budget.mjs) 的静态预算指标（Draw Call、实例化三角面、阴影刷新频率）综合判定。
