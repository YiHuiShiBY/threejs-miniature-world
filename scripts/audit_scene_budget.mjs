#!/usr/bin/env node
/**
 * Standalone Three.js Miniature World Scene Budget & Visibility Bug Auditor.
 * Zero external dependencies:
 *   1. Import `auditSceneGraph(scene, { tier: 'mobile-toy' })` in Vitest / browser code.
 *   2. Run `node scripts/audit_scene_budget.mjs --tier mobile-toy` to view budget gates.
 *   3. Run `node scripts/audit_scene_budget.mjs --print-snippet` to get a self-contained
 *      function for Playwright `page.evaluate(...)` or browser DevTools.
 */

export const BUDGET_TIERS = {
  desktop: {
    label: '桌面完整版 / 原画档 (Desktop High)',
    maxVisibleDrawCalls: 950,
    maxVisibleTriangles: 3_500_000,
    maxDynamicPointLights: 4,
    maxGeometryMB: 180,
    maxTextureMB: 320,
  },
  balanced: {
    label: '网页观赏版 · 均衡档 (Web Gallery Balanced)',
    maxVisibleDrawCalls: 650,
    maxVisibleTriangles: 2_400_000,
    maxDynamicPointLights: 2,
    maxGeometryMB: 120,
    maxTextureMB: 200,
  },
  'mobile-toy': {
    label: 'B 站手机 App Toy 容器 (Mobile WebView Safe)',
    maxVisibleDrawCalls: 550,
    maxVisibleTriangles: 1_800_000,
    maxDynamicPointLights: 0,
    maxGeometryMB: 96,
    maxTextureMB: 140,
  },
};

export function auditSceneGraph(root, options = {}) {
  const tierKey = options.tier && BUDGET_TIERS[options.tier] ? options.tier : 'balanced';
  const budget = BUDGET_TIERS[tierKey];
  const reflectionLayerBit = 1 << (options.reflectionLayer ?? 2);

  const geometries = new Map();
  const textures = new Map();
  const nonBooleanVisible = [];
  const nanGeometryOwners = [];
  const autoShadowLights = [];

  let totalObjects = 0;
  let totalDrawCalls = 0;
  let visibleDrawCalls = 0;
  let visibleTriangles = 0;
  let shadowCasters = 0;
  let reflectionCandidates = 0;
  let dynamicPointOrSpotLights = 0;

  function walk(node, ancestorVisible) {
    totalObjects += 1;
    if (typeof node.visible !== 'boolean') {
      nonBooleanVisible.push({
        name: node.name || node.type || '(unnamed)',
        valueType: typeof node.visible,
      });
    }
    const effectivelyVisible = ancestorVisible && node.visible !== false;

    if (node.isLight) {
      if (node.isPointLight || node.isSpotLight) {
        dynamicPointOrSpotLights += 1;
      }
      if (node.castShadow && node.shadow && node.shadow.autoUpdate !== false) {
        autoShadowLights.push(node.name || node.type || 'Light');
      }
    }

    const isRenderable = Boolean(
      node.isMesh || node.isInstancedMesh || node.isSkinnedMesh || node.isLine || node.isPoints
    );
    if (isRenderable) {
      totalDrawCalls += 1;
      if (effectivelyVisible) {
        visibleDrawCalls += 1;
        if (node.castShadow) shadowCasters += 1;
        const inReflectLayer = node.layers ? (node.layers.mask & reflectionLayerBit) !== 0 : false;
        if (inReflectLayer || (!node.layers && !node.userData?.noReflect)) {
          reflectionCandidates += 1;
        }
      }

      const geom = node.geometry;
      if (geom) {
        const instanceCount = node.isInstancedMesh
          ? Math.max(0, node.count ?? node.instanceMatrix?.count ?? 0)
          : 1;
        if (effectivelyVisible && node.isMesh) {
          const triPerInstance = geom.index
            ? Math.floor(geom.index.count / 3)
            : Math.floor((geom.attributes?.position?.count ?? 0) / 3);
          visibleTriangles += triPerInstance * instanceCount;
        }

        if (!geometries.has(geom.uuid)) {
          let bytes = 0;
          let hasNaN = false;
          if (geom.index?.array) bytes += geom.index.array.byteLength;
          for (const attr of Object.values(geom.attributes || {})) {
            if (!attr?.array) continue;
            bytes += attr.array.byteLength;
            if (!hasNaN && options.scanNaN !== false) {
              const arr = attr.array;
              const step = arr.length > 60000 ? Math.max(1, Math.floor(arr.length / 20000)) : 1;
              for (let i = 0; i < arr.length; i += step) {
                if (!Number.isFinite(arr[i])) {
                  hasNaN = true;
                  break;
                }
              }
            }
          }
          geometries.set(geom.uuid, bytes);
          if (hasNaN) {
            nanGeometryOwners.push(node.name || geom.name || geom.uuid);
          }
        }
      }

      const mats = Array.isArray(node.material) ? node.material : node.material ? [node.material] : [];
      for (const mat of mats) {
        for (const val of Object.values(mat)) {
          if (val && val.isTexture && !textures.has(val.uuid)) {
            const img = val.image || val.source?.data;
            const w = Number(img?.width || img?.videoWidth || 0);
            const h = Number(img?.height || img?.videoHeight || 0);
            const mipFactor = val.generateMipmaps !== false ? 1.333 : 1.0;
            const estimatedBytes = w > 0 && h > 0 ? Math.round(w * h * 4 * mipFactor) : 0;
            textures.set(val.uuid, estimatedBytes);
          }
        }
      }
    }

    if (Array.isArray(node.children)) {
      for (const child of node.children) {
        walk(child, effectivelyVisible);
      }
    }
  }

  walk(root, true);

  let geometryBytes = 0;
  for (const b of geometries.values()) geometryBytes += b;
  let textureBytes = 0;
  for (const b of textures.values()) textureBytes += b;

  const geometryMB = Number((geometryBytes / (1024 * 1024)).toFixed(2));
  const textureMB = Number((textureBytes / (1024 * 1024)).toFixed(2));

  const issues = [];
  if (nonBooleanVisible.length > 0) {
    issues.push({
      severity: 'ERROR',
      code: 'NON_BOOLEAN_VISIBLE',
      message: `Found ${nonBooleanVisible.length} Object3D(s) with non-boolean .visible (undefined renders as VISIBLE in Three.js!). Wrap assignments in Boolean(...).`,
      samples: nonBooleanVisible.slice(0, 8),
    });
  }
  if (nanGeometryOwners.length > 0) {
    issues.push({
      severity: 'ERROR',
      code: 'NAN_BUFFER_ATTRIBUTE',
      message: `Found NaN/Infinity in BufferGeometry attributes (${nanGeometryOwners.slice(0, 5).join(', ')}).`,
    });
  }
  if (autoShadowLights.length > 0) {
    issues.push({
      severity: 'WARN',
      code: 'SHADOW_AUTO_UPDATE',
      message: `Shadow-casting light(s) [${autoShadowLights.join(', ')}] leave shadow.autoUpdate !== false; multi-pass frames will re-render shadow maps repeatedly.`,
    });
  }
  if (visibleDrawCalls > budget.maxVisibleDrawCalls) {
    issues.push({
      severity: 'WARN',
      code: 'DRAW_CALL_BUDGET',
      message: `Visible draw calls (${visibleDrawCalls}) exceed ${tierKey} budget (${budget.maxVisibleDrawCalls}).`,
    });
  }
  if (visibleTriangles > budget.maxVisibleTriangles) {
    issues.push({
      severity: 'WARN',
      code: 'TRIANGLE_BUDGET',
      message: `Visible triangles (${visibleTriangles}) exceed ${tierKey} budget (${budget.maxVisibleTriangles}).`,
    });
  }
  if (dynamicPointOrSpotLights > budget.maxDynamicPointLights) {
    issues.push({
      severity: 'WARN',
      code: 'DYNAMIC_POINT_LIGHTS',
      message: `Dynamic Point/Spot lights (${dynamicPointOrSpotLights}) exceed ${tierKey} budget (${budget.maxDynamicPointLights}); replace indoor lights with analytic wick() shader lighting.`,
    });
  }
  if (geometryMB > budget.maxGeometryMB) {
    issues.push({
      severity: 'WARN',
      code: 'GEOMETRY_VRAM_BUDGET',
      message: `Estimated BufferGeometry memory (${geometryMB} MB) exceeds ${tierKey} budget (${budget.maxGeometryMB} MB); preserve index buffers when merging.`,
    });
  }
  if (textureMB > budget.maxTextureMB) {
    issues.push({
      severity: 'WARN',
      code: 'TEXTURE_VRAM_BUDGET',
      message: `Estimated Texture VRAM (${textureMB} MB) exceeds ${tierKey} budget (${budget.maxTextureMB} MB); cap secondary props at 1K.`,
    });
  }

  return {
    ok: !issues.some((i) => i.severity === 'ERROR'),
    tier: tierKey,
    metrics: {
      totalObjects,
      totalDrawCalls,
      visibleDrawCalls,
      visibleTriangles,
      uniqueGeometries: geometries.size,
      geometryMB,
      uniqueTextures: textures.size,
      textureMB,
      shadowCasters,
      reflectionCandidates,
      dynamicPointOrSpotLights,
    },
    issues,
  };
}

export function getBrowserSnippet() {
  return `(() => {
  const BUDGET_TIERS = ${JSON.stringify(BUDGET_TIERS)};
  const auditSceneGraph = ${auditSceneGraph.toString()};
  window.__auditMiniatureScene = (scene, opts) => auditSceneGraph(scene, opts);
  return 'Registered window.__auditMiniatureScene(scene, { tier: "mobile-toy" })';
})()`;
}

const isCliEntry =
  typeof process !== 'undefined' &&
  Array.isArray(process.argv) &&
  process.argv[1] &&
  import.meta.url.endsWith(process.argv[1].replace(/\\/g, '/').split('/').pop());

if (isCliEntry) {
  const args = process.argv.slice(2);
  if (args.includes('--print-snippet')) {
    console.log(getBrowserSnippet());
  } else {
    const tierIdx = args.indexOf('--tier');
    const tier = tierIdx >= 0 && args[tierIdx + 1] ? args[tierIdx + 1] : null;
    const output = tier && BUDGET_TIERS[tier] ? { [tier]: BUDGET_TIERS[tier] } : BUDGET_TIERS;
    console.log(JSON.stringify(output, null, 2));
  }
}
