/* ============================================================================
 * TP. Đà Nẵng 3D Digital Twin — Studio Three.js r128 Real-Time Viewer
 * 2.400 km² (60×40 km, 24 ô 10×10 km) | 273.255 Công trình | 95.188 Cây xanh
 * Hệ quy chiếu chuẩn: +X Đông | +Y Cao độ MSL | +Z Nam (khớp 0.000 m mọi biên)
 * ============================================================================ */
(function () {
  'use strict';

  const container = document.getElementById('viewport-container');
  const subtitleEl = document.getElementById('subtitle-status');
  const fpsBadge = document.getElementById('fps-badge');
  const perfDot = document.getElementById('perf-dot');
  const qualityPillLabel = document.getElementById('quality-pill-label');
  const perfDprReadout = document.getElementById('perf-dpr-readout');
  const labelsOverlay = document.getElementById('labels-overlay');
  const deviceBadge = document.getElementById('device-badge');
  const hudHintEl = document.getElementById('hud-hint-primary');
  const focusPing = document.getElementById('focus-ping');
  const controlPanel = document.getElementById('control-panel');
  const togglePanelBtn = document.getElementById('toggle-panel-btn');
  const minimapCard = document.getElementById('minimap-card');
  const minimapFab = document.getElementById('minimap-fab');
  const minimapFabCount = document.getElementById('minimap-fab-count');
  const streamProgressWrap = document.getElementById('stream-progress-wrap');
  const streamProgressBar = document.getElementById('stream-progress-bar');
  const streamProgressText = document.getElementById('stream-progress-text');
  const compassNeedle = document.getElementById('compass-needle');
  const tiltToggleLabel = document.getElementById('tilt-toggle-label');
  const shadowResLabel = document.getElementById('shadow-res-label');

  // Hằng số chiếu tọa độ chuẩn Đà Nẵng (khớp GRID_CONTRACT.json & BlendMax GIS 3D v4.1)
  const LAT0 = 16.1050;
  const LON0 = 108.1500;
  const R_EARTH = 6378137.0;
  const COS_LAT0 = Math.max(0.15, Math.cos(LAT0 * Math.PI / 180));
  const MX0 = R_EARTH * (LON0 * Math.PI / 180);
  const MY0 = R_EARTH * Math.log(Math.tan(Math.PI / 4 + (LAT0 * Math.PI / 180) / 2));

  function worldToLatLon(x, z) {
    const mx = MX0 + x / COS_LAT0;
    const my = MY0 - z / COS_LAT0;
    const lon = (mx / R_EARTH) * 180 / Math.PI;
    const lat = (2 * Math.atan(Math.exp(my / R_EARTH)) - Math.PI / 2) * 180 / Math.PI;
    return { lat, lon };
  }

  // ==================== 1. AUTO DEVICE & QUALITY PROFILE ====================
  const deviceProfile = { type: 'desktop', input: 'mouse', isMobile: false, isTouch: false };
  function detectDeviceProfile() {
    const w = window.innerWidth;
    const h = window.innerHeight;
    const shortSide = Math.min(w, h);
    const coarse = window.matchMedia && window.matchMedia('(pointer: coarse)').matches;
    const fine = window.matchMedia && window.matchMedia('(any-pointer: fine)').matches;
    const hasTouch = coarse || (navigator.maxTouchPoints || 0) > 0 || ('ontouchstart' in window);
    deviceProfile.type = (shortSide < 540 || w < 768) ? 'mobile' : ((hasTouch && w <= 1180) || (w >= 768 && w <= 1024)) ? 'tablet' : 'desktop';
    deviceProfile.isMobile = deviceProfile.type === 'mobile';
    deviceProfile.isTouch = hasTouch;
    deviceProfile.input = hasTouch ? (fine ? 'hybrid' : 'touch') : 'mouse';
    document.documentElement.setAttribute('data-device', deviceProfile.type);
    document.documentElement.setAttribute('data-input', deviceProfile.input);
    if (deviceBadge) {
      deviceBadge.textContent = deviceProfile.type === 'mobile' ? 'Mobile' : deviceProfile.type === 'tablet' ? 'Tablet' : (deviceProfile.input === 'hybrid' ? 'Cảm ứng' : 'PC');
    }
    if (hudHintEl && deviceProfile.input === 'touch') {
      hudHintEl.textContent = '1 ngón: Xoay · 2 ngón: Trượt & Zoom · Chạm đúp: Bay tới';
    }
  }
  detectDeviceProfile();

  const qualityState = {
    tier: 'auto',
    adaptiveDpr: true,
    appliedDpr: 1,
    lastDprChangeAt: 0,
    isInteracting: false,
  };

  function getTargetBaseDpr() {
    const dpr = window.devicePixelRatio || 1;
    if (qualityState.tier === 'mobile') return 1.0;
    if (qualityState.tier === 'balanced') return Math.min(dpr, 1.5);
    if (qualityState.tier === 'ultra') return Math.min(dpr, 2.0);
    return deviceProfile.isMobile ? Math.min(dpr, 1.35) : Math.min(dpr, 1.85);
  }

  function getInteractiveDpr(baseDpr) {
    if (!qualityState.adaptiveDpr) return baseDpr;
    return deviceProfile.isMobile ? Math.min(baseDpr, 0.85) : Math.min(1.15, Math.max(0.85, baseDpr * 0.72));
  }

  // ==================== 2. THREE.JS SCENE, SKY DOME & LIGHTING ====================
  const renderer = new THREE.WebGLRenderer({
    antialias: true,
    preserveDrawingBuffer: false,
    powerPreference: 'high-performance',
    stencil: false,
    logarithmicDepthBuffer: true,
  });
  qualityState.appliedDpr = getTargetBaseDpr();
  renderer.setPixelRatio(qualityState.appliedDpr);
  renderer.setSize(window.innerWidth, window.innerHeight);
  renderer.outputEncoding = THREE.sRGBEncoding;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.02;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.shadowMap.autoUpdate = false;
  renderer.shadowMap.needsUpdate = true;
  container.appendChild(renderer.domElement);

  function setRendererDprIfNeeded(nextDpr, force) {
    const clamped = Math.max(0.7, Math.min(2.0, nextDpr));
    if (!force && Math.abs(clamped - qualityState.appliedDpr) < 0.06) return;
    const now = performance.now();
    if (!force && now - qualityState.lastDprChangeAt < 180) return;
    qualityState.appliedDpr = clamped;
    qualityState.lastDprChangeAt = now;
    renderer.setPixelRatio(clamped);
    if (perfDprReadout) perfDprReadout.textContent = `DPR ${clamped.toFixed(2)}×`;
  }
  if (perfDprReadout) perfDprReadout.textContent = `DPR ${qualityState.appliedDpr.toFixed(2)}×`;

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0xcce4f7);
  scene.fog = new THREE.FogExp2(0xcce4f7, 0.000016);

  const camera = new THREE.PerspectiveCamera(48, window.innerWidth / window.innerHeight, 3.5, 160000);

  // Sky Dome Gradient cho vùng biển núi Đà Nẵng
  const skyUniforms = {
    topColor: { value: new THREE.Color(0x2867a8) },
    horizonColor: { value: new THREE.Color(0xd5e8f8) },
    bottomColor: { value: new THREE.Color(0x13384f) },
  };
  const skyDome = new THREE.Mesh(
    new THREE.SphereGeometry(95000, 32, 16),
    new THREE.ShaderMaterial({
      uniforms: skyUniforms,
      side: THREE.BackSide,
      depthWrite: false,
      depthTest: false,
      fog: false,
      vertexShader: 'varying vec3 vWPos; void main(){ vWPos = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
      fragmentShader: `
        uniform vec3 topColor; uniform vec3 horizonColor; uniform vec3 bottomColor; varying vec3 vWPos;
        void main(){
          float h = normalize(vWPos).y;
          vec3 col = h >= 0.0
            ? mix(horizonColor, topColor, pow(clamp(h, 0.0, 1.0), 0.55))
            : mix(horizonColor, bottomColor, clamp(-h * 4.0, 0.0, 1.0));
          gl_FragColor = vec4(col, 1.0);
        }
      `,
    })
  );
  skyDome.renderOrder = -1000;
  skyDome.frustumCulled = false;
  scene.add(skyDome);

  const hemiLight = new THREE.HemisphereLight(0xe0f2fe, 0x334155, 0.85);
  scene.add(hemiLight);

  const sunLight = new THREE.DirectionalLight(0xfff6e5, 2.05);
  sunLight.castShadow = true;
  const shadowRes = deviceProfile.isMobile ? 1024 : 2048;
  sunLight.shadow.mapSize.set(shadowRes, shadowRes);
  if (shadowResLabel) shadowResLabel.textContent = `Bóng đổ thực ${shadowRes}px`;
  sunLight.shadow.camera.near = 200;
  sunLight.shadow.camera.far = 45000;
  sunLight.shadow.bias = -0.0005;
  sunLight.shadow.normalBias = 0.08;
  scene.add(sunLight);
  scene.add(sunLight.target);

  // Nhóm phân tầng lớp dữ liệu
  const groups = {
    terrain: new THREE.Group(),
    buildings: new THREE.Group(),
    roads: new THREE.Group(),
    water: new THREE.Group(),
    trees: new THREE.Group(),
    landmarks: new THREE.Group(),
    microblocks: new THREE.Group(),
    grid: new THREE.Group(),
    measure: new THREE.Group(),
  };
  Object.values(groups).forEach(g => scene.add(g));
  groups.grid.visible = false;

  const layerVisible = {
    terrain: true,
    buildings: true,
    roads: true,
    water: true,
    trees: true,
    labels: true,
    grid: false,
  };

  // ==================== 3. CAMERA CONTROLLER (SKETCHUP-STYLE ORBIT/PAN/FLY) ====================
  const WORLD_BOUNDS = { xMin: -36000, xMax: 26000, zMin: -16000, zMax: 26000 };
  const camState = {
    target: new THREE.Vector3(7800, 10, 4200),
    goalTarget: new THREE.Vector3(7800, 10, 4200),
    dist: 24000,
    goalDist: 24000,
    yaw: -0.45,
    goalYaw: -0.45,
    pitch: 0.56,
    goalPitch: 0.56,
    damping: 0.14,
    flyAnim: null,
  };

  let saved3DPitch = 0.56;
  let leftClickMode = 'orbit';
  let lastInputAt = performance.now();
  let lastMotionAt = performance.now();
  let isPointerDragging = false;
  let shadowDirty = true;
  let lastShadowUpdateAt = 0;
  let lastCompassDeg = -999;
  let lastIs2D = null;

  function noteUserInput() {
    lastInputAt = performance.now();
    lastMotionAt = lastInputAt;
  }

  function clampTargetBounds(v) {
    v.x = Math.max(WORLD_BOUNDS.xMin, Math.min(WORLD_BOUNDS.xMax, v.x));
    v.z = Math.max(WORLD_BOUNDS.zMin, Math.min(WORLD_BOUNDS.zMax, v.z));
    v.y = Math.max(-2, Math.min(1800, v.y));
  }

  function updateSunShadowBox(isMoving) {
    const now = performance.now();
    if (!shadowDirty) return;
    if (isMoving && now - lastShadowUpdateAt < 180) return;
    const span = Math.max(1200, Math.min(16000, camState.dist * 0.85));
    const tx = Math.round(camState.target.x / 50) * 50;
    const ty = Math.round(camState.target.y / 10) * 10;
    const tz = Math.round(camState.target.z / 50) * 50;
    const dCam = sunLight.shadow.camera;
    dCam.left = -span;
    dCam.right = span;
    dCam.top = span;
    dCam.bottom = -span;
    dCam.updateProjectionMatrix();
    const dir = sunLight.userData.sunDir || new THREE.Vector3(0.55, 0.72, 0.42).normalize();
    sunLight.target.position.set(tx, ty, tz);
    sunLight.position.set(tx + dir.x * 16000, ty + dir.y * 16000, tz + dir.z * 16000);
    sunLight.target.updateMatrixWorld();
    sunLight.updateMatrixWorld();
    renderer.shadowMap.needsUpdate = true;
    shadowDirty = false;
    lastShadowUpdateAt = now;
  }

  function applyCameraTransform(isMoving) {
    const nextNear = Math.max(4.0, Math.min(220.0, camState.dist * 0.01));
    if (Math.abs(nextNear - camera.near) > Math.max(0.5, camera.near * 0.08)) {
      camera.near = nextNear;
      camera.updateProjectionMatrix();
    }
    const cp = Math.cos(camState.pitch);
    const sp = Math.sin(camState.pitch);
    const sy = Math.sin(camState.yaw);
    const cy = Math.cos(camState.yaw);
    camera.position.set(
      camState.target.x + camState.dist * cp * sy,
      Math.max(4, camState.target.y + camState.dist * sp),
      camState.target.z + camState.dist * cp * cy
    );
    camera.lookAt(camState.target);
    camera.updateMatrixWorld();
    skyDome.position.copy(camera.position);

    if (compassNeedle) {
      const deg = Math.round((-camState.yaw * 180 / Math.PI) * 2) * 0.5;
      if (deg !== lastCompassDeg) {
        lastCompassDeg = deg;
        compassNeedle.style.transform = `rotate(${deg}deg)`;
      }
    }
    if (tiltToggleLabel) {
      const is2DNow = camState.pitch > 1.05;
      if (is2DNow !== lastIs2D) {
        lastIs2D = is2DNow;
        tiltToggleLabel.textContent = is2DNow ? '2D' : '3D';
      }
    }
    updateSunShadowBox(isMoving);
  }

  function flyTo(x, z, dist = 3200, y = 15, pitch = 0.50, optYaw) {
    const endDist = Math.max(80, Math.min(55000, dist));
    const rawEndYaw = typeof optYaw === 'number' ? optYaw : camState.goalYaw;
    const dYaw = ((rawEndYaw - camState.yaw + Math.PI) % (Math.PI * 2) + Math.PI * 2) % (Math.PI * 2) - Math.PI;
    camState.flyAnim = {
      startTarget: camState.target.clone(),
      endTarget: new THREE.Vector3(x, y, z),
      startDist: camState.dist,
      endDist,
      startPitch: camState.pitch,
      endPitch: pitch,
      startYaw: camState.yaw,
      endYaw: camState.yaw + dYaw,
      elapsed: 0,
      duration: 0.92,
    };
    camState.goalTarget.set(x, y, z);
    camState.goalDist = endDist;
    camState.goalPitch = pitch;
    camState.goalYaw = camState.yaw + dYaw;
    noteUserInput();
  }

  function cancelFlyAnim() {
    if (camState.flyAnim) {
      camState.goalTarget.copy(camState.target);
      camState.goalDist = camState.dist;
      camState.goalYaw = camState.yaw;
      camState.goalPitch = camState.pitch;
      camState.flyAnim = null;
    }
  }

  function panByScreenDelta(dx, dy) {
    const panScale = camState.goalDist * 0.00145;
    const fx = -Math.sin(camState.yaw);
    const fz = -Math.cos(camState.yaw);
    const rx = Math.cos(camState.yaw);
    const rz = -Math.sin(camState.yaw);
    camState.goalTarget.x -= (dx * rx - dy * fx) * panScale;
    camState.goalTarget.z -= (dx * rz - dy * fz) * panScale;
    clampTargetBounds(camState.goalTarget);
  }

  const raycaster = new THREE.Raycaster();
  const tmpVec2 = new THREE.Vector2();
  const groundPlane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0);
  const tmpHit = new THREE.Vector3();
  const _sphereW = new THREE.Sphere();

  function pickWorldPoint(clientX, clientY) {
    tmpVec2.set((clientX / window.innerWidth) * 2 - 1, -(clientY / window.innerHeight) * 2 + 1);
    raycaster.setFromCamera(tmpVec2, camera);
    const candidates = [];
    [groups.landmarks, groups.microblocks, groups.buildings, groups.terrain].forEach(root => {
      if (!root.visible) return;
      root.traverse(obj => {
        if (!obj.isMesh || !obj.visible || !obj.geometry) return;
        const bs = obj.geometry.boundingSphere;
        if (!bs) { candidates.push(obj); return; }
        _sphereW.copy(bs).applyMatrix4(obj.matrixWorld);
        if (raycaster.ray.intersectsSphere(_sphereW)) candidates.push(obj);
      });
    });
    if (candidates.length > 0 && candidates.length <= 48) {
      const hits = raycaster.intersectObjects(candidates, false);
      if (hits.length > 0) return { point: hits[0].point.clone(), mesh: hits[0].object };
    }
    if (raycaster.ray.intersectPlane(groundPlane, tmpHit)) {
      return { point: tmpHit.clone(), mesh: null };
    }
    return null;
  }

  function zoomTowardPoint(scaleFactor, clientX, clientY) {
    cancelFlyAnim();
    noteUserInput();
    const prev = camState.goalDist;
    const next = Math.max(70, Math.min(58000, prev * scaleFactor));
    const ratio = 1 - next / prev;
    if (Math.abs(ratio) > 0.0001) {
      tmpVec2.set((clientX / window.innerWidth) * 2 - 1, -(clientY / window.innerHeight) * 2 + 1);
      raycaster.setFromCamera(tmpVec2, camera);
      if (raycaster.ray.intersectPlane(groundPlane, tmpHit)) {
        const hd = Math.hypot(tmpHit.x - camState.goalTarget.x, tmpHit.z - camState.goalTarget.z);
        if (hd < camState.goalDist * 3.8) {
          const pull = Math.max(-0.55, Math.min(0.55, ratio));
          camState.goalTarget.x += (tmpHit.x - camState.goalTarget.x) * pull * 0.85;
          camState.goalTarget.z += (tmpHit.z - camState.goalTarget.z) * pull * 0.85;
          clampTargetBounds(camState.goalTarget);
        }
      }
    }
    camState.goalDist = next;
  }

  // Pointer, Wheel, Touch & Keyboard Controls
  const canvas = renderer.domElement;
  let dragBtn = -1;
  let lastPX = 0;
  let lastPY = 0;
  let downPX = 0;
  let downPY = 0;
  let activePointers = new Map();
  let pinchDist0 = 0;
  let pinchDistGoal0 = 0;

  canvas.addEventListener('contextmenu', e => e.preventDefault());
  canvas.addEventListener('pointerdown', e => {
    activePointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (activePointers.size === 2) {
      const pts = Array.from(activePointers.values());
      pinchDist0 = Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y);
      pinchDistGoal0 = camState.goalDist;
      return;
    }
    isPointerDragging = true;
    dragBtn = e.button;
    lastPX = downPX = e.clientX;
    lastPY = downPY = e.clientY;
    cancelFlyAnim();
    noteUserInput();
  });

  window.addEventListener('pointermove', e => {
    if (activePointers.has(e.pointerId)) {
      activePointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    }
    if (activePointers.size === 2) {
      const pts = Array.from(activePointers.values());
      const d = Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y);
      if (pinchDist0 > 10) {
        camState.goalDist = Math.max(70, Math.min(58000, pinchDistGoal0 * (pinchDist0 / d)));
        noteUserInput();
      }
      return;
    }
    if (!isPointerDragging) return;
    const dx = e.clientX - lastPX;
    const dy = e.clientY - lastPY;
    lastPX = e.clientX;
    lastPY = e.clientY;
    noteUserInput();
    const doPan = (dragBtn === 2 || dragBtn === 1 || e.shiftKey || leftClickMode === 'pan');
    if (doPan) {
      panByScreenDelta(dx, dy);
    } else {
      camState.goalYaw -= dx * 0.0052;
      camState.goalPitch = Math.max(0.08, Math.min(1.52, camState.goalPitch + dy * 0.0048));
    }
  });

  window.addEventListener('pointerup', e => {
    activePointers.delete(e.pointerId);
    if (!isPointerDragging) return;
    const moved = Math.hypot(e.clientX - downPX, e.clientY - downPY);
    isPointerDragging = false;
    if (moved < 5 && dragBtn === 0 && measureActive) {
      handleMeasureClick(e.clientX, e.clientY);
    }
    dragBtn = -1;
  });

  canvas.addEventListener('wheel', e => {
    e.preventDefault();
    const factor = e.deltaY > 0 ? 1.13 : 0.885;
    zoomTowardPoint(factor, e.clientX, e.clientY);
  }, { passive: false });

  canvas.addEventListener('dblclick', e => {
    const hit = pickWorldPoint(e.clientX, e.clientY);
    if (!hit) return;
    if (focusPing) {
      focusPing.hidden = false;
      focusPing.style.left = `${e.clientX}px`;
      focusPing.style.top = `${e.clientY}px`;
      setTimeout(() => { focusPing.hidden = true; }, 520);
    }
    flyTo(hit.point.x, hit.point.z, Math.max(320, camState.dist * 0.42), hit.point.y);
  });

  const pressedKeys = new Set();
  window.addEventListener('keydown', e => {
    if (document.activeElement && /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) {
      if (e.key === 'Escape') document.activeElement.blur();
      return;
    }
    pressedKeys.add(e.key.toLowerCase());
    if (e.key === '/') {
      e.preventDefault();
      document.getElementById('search-input')?.focus();
    } else if (e.key.toLowerCase() === 'r') {
      flyToPreset('overview');
    } else if (e.key.toLowerCase() === 'b') {
      controlPanel?.classList.toggle('collapsed');
    } else if (e.key.toLowerCase() === 'h') {
      document.body.classList.toggle('cinema-mode');
      const exitBtn = document.getElementById('exit-cinema-btn');
      if (exitBtn) exitBtn.hidden = !document.body.classList.contains('cinema-mode');
    } else if (e.key.toLowerCase() === 'g') {
      toggleTilt2D3D();
    } else if (e.key.toLowerCase() === 'k') {
      toggleMeasureMode();
    } else if (e.key.toLowerCase() === 'p') {
      captureScreenshot();
    }
  });
  window.addEventListener('keyup', e => pressedKeys.delete(e.key.toLowerCase()));

  // ==================== 4. 3D MEASURE TOOL ====================
  let measureActive = false;
  let measurePts = [];
  const measureBtn = document.getElementById('measure-btn');
  const measureHud = document.getElementById('measure-hud');
  const measureReadout = document.getElementById('measure-readout');

  function clearMeasure() {
    measurePts = [];
    while (groups.measure.children.length) groups.measure.remove(groups.measure.children[0]);
    if (measureReadout) measureReadout.textContent = 'Chọn điểm thứ 1 trên địa hình hoặc công trình…';
  }
  function toggleMeasureMode() {
    measureActive = !measureActive;
    measureBtn?.classList.toggle('active', measureActive);
    if (measureHud) measureHud.hidden = !measureActive;
    if (!measureActive) clearMeasure();
  }
  function handleMeasureClick(cx, cy) {
    const hit = pickWorldPoint(cx, cy);
    if (!hit) return;
    if (measurePts.length >= 2) clearMeasure();
    measurePts.push(hit.point);
    const pin = new THREE.Mesh(
      new THREE.SphereGeometry(Math.max(4, camState.dist * 0.004), 12, 12),
      new THREE.MeshBasicMaterial({ color: 0x38bdf8 })
    );
    pin.position.copy(hit.point);
    groups.measure.add(pin);
    if (measurePts.length === 1) {
      if (measureReadout) measureReadout.textContent = `Điểm A (${hit.point.y.toFixed(1)} m). Chọn tiếp điểm B…`;
    } else {
      const a = measurePts[0];
      const b = measurePts[1];
      const geo = new THREE.BufferGeometry().setFromPoints([a, b]);
      const line = new THREE.Line(geo, new THREE.LineBasicMaterial({ color: 0xfacc15 }));
      groups.measure.add(line);
      const horiz = Math.hypot(b.x - a.x, b.z - a.z);
      const dist3d = a.distanceTo(b);
      const dy = b.y - a.y;
      if (measureReadout) {
        measureReadout.textContent = `Ngang: ${horiz.toFixed(1)} m · 3D: ${dist3d.toFixed(1)} m · Chênh cao: ${dy >= 0 ? '+' : ''}${dy.toFixed(1)} m`;
      }
    }
  }
  measureBtn?.addEventListener('click', toggleMeasureMode);
  document.getElementById('measure-clear-btn')?.addEventListener('click', clearMeasure);
  document.getElementById('measure-close-btn')?.addEventListener('click', () => {
    measureActive = false;
    measureBtn?.classList.remove('active');
    if (measureHud) measureHud.hidden = true;
    clearMeasure();
  });

  // ==================== 5. TIME OF DAY, ATMOSPHERE & NIGHT GLOW ====================
  const nightGlowMats = new Set();
  let currentNightFactor = 0.0;
  let currentMinutes = 600;
  let currentFogPct = 12;

  function patchHighriseFacadeShader(mat) {
    if (!mat || !mat.name || !mat.name.includes('BM_Mat_Facade_hr_') || mat.userData._patchedFacade) return;
    mat.userData._patchedFacade = true;
    mat.onBeforeCompile = shader => {
      shader.fragmentShader = shader.fragmentShader.replace(
        '#include <map_fragment>',
        `#ifdef USE_MAP
          vec2 dnUv = vec2(vUv.x, vUv.y > 0.125 ? 0.125 + 0.875 * fract((vUv.y - 0.125) / 0.875) : vUv.y);
          vec4 sampledDiffuseColor = texture2D( map, dnUv );
          #ifdef DECODE_VIDEO_TEXTURE
            sampledDiffuseColor = sRGBTransferEOTF( sampledDiffuseColor );
          #endif
          diffuseColor *= sampledDiffuseColor;
        #endif`
      );
    };
    mat.needsUpdate = true;
  }

  function registerMaterialFeatures(mat, isLandmark) {
    if (!mat) return;
    patchHighriseFacadeShader(mat);
    const nm = (mat.name || '').toUpperCase();
    if (nm.includes('TERRAIN') || nm.includes('WATER') || nm.includes('TREE')) return;
    if (mat.emissive && !nightGlowMats.has(mat)) {
      const isFacade = nm.includes('FACADE');
      const isRoad = nm.includes('ROAD');
      mat.userData.nightColor = new THREE.Color(isFacade ? 0xffdfb0 : isRoad ? 0x64748b : 0x3b485e);
      mat.userData.nightMax = isLandmark ? 0.55 : isFacade ? 0.42 : isRoad ? 0.10 : 0.03;
      nightGlowMats.add(mat);
      mat.emissive.copy(mat.userData.nightColor);
      mat.emissiveIntensity = currentNightFactor * mat.userData.nightMax;
    }
  }

  function updateAtmosphere() {
    const t = currentMinutes / 1440; // 0..1
    const sunAngle = (t - 0.25) * Math.PI * 2;
    const elev = Math.sin(sunAngle);
    const az = 0.72 + t * 1.4;
    const dir = new THREE.Vector3(Math.cos(az) * Math.cos(Math.max(0.08, elev)), Math.max(0.12, elev), Math.sin(az) * Math.cos(Math.max(0.08, elev))).normalize();
    sunLight.userData.sunDir = dir;

    const isNight = currentMinutes < 330 || currentMinutes > 1110;
    const isGolden = (currentMinutes >= 330 && currentMinutes <= 430) || (currentMinutes >= 1000 && currentMinutes <= 1110);
    if (isNight) {
      skyUniforms.topColor.value.setHex(0x050b16);
      skyUniforms.horizonColor.value.setHex(0x0f1f36);
      skyUniforms.bottomColor.value.setHex(0x030812);
      sunLight.color.setHex(0x8bb4e8);
      sunLight.intensity = 0.52;
      hemiLight.color.setHex(0x1e3a5f);
      hemiLight.groundColor.setHex(0x0f172a);
      hemiLight.intensity = 0.58;
    } else if (isGolden) {
      skyUniforms.topColor.value.setHex(0x3a6499);
      skyUniforms.horizonColor.value.setHex(0xf4b686);
      skyUniforms.bottomColor.value.setHex(0x17374b);
      sunLight.color.setHex(0xffcb96);
      sunLight.intensity = 1.95;
      hemiLight.color.setHex(0xfde68a);
      hemiLight.groundColor.setHex(0x334155);
      hemiLight.intensity = 0.75;
    } else {
      skyUniforms.topColor.value.setHex(0x2867a8);
      skyUniforms.horizonColor.value.setHex(0xd4e8f8);
      skyUniforms.bottomColor.value.setHex(0x12384f);
      sunLight.color.setHex(0xfff7ea);
      sunLight.intensity = 2.08;
      hemiLight.color.setHex(0xdbeafe);
      hemiLight.groundColor.setHex(0x334155);
      hemiLight.intensity = 0.85;
    }
    scene.fog.color.copy(skyUniforms.horizonColor.value);
    scene.fog.density = 0.000004 + (currentFogPct / 100) * 0.000045;
    nightGlowMats.forEach(m => {
      m.emissive.copy(m.userData.nightColor);
      m.emissiveIntensity = currentNightFactor * m.userData.nightMax;
    });
    if (seaMaterial) {
      seaMaterial.color.setHex(isNight ? 0x092438 : isGolden ? 0x1d526b : 0x155d7d);
    }
    shadowDirty = true;
  }

  // ==================== 6. GLTF / DRACO STREAMER & TREE INSTANCES ====================
  const dracoLoader = new THREE.DRACOLoader();
  dracoLoader.setDecoderPath('./js/vendor/draco/');
  dracoLoader.setWorkerLimit(2);
  const gltfLoader = new THREE.GLTFLoader();
  gltfLoader.setDRACOLoader(dracoLoader);

  // Cây xanh 2-tier InstancedMesh chia 4 sắc độ nhiệt đới Sơn Trà / Bà Nà / đường phố
  const treeCanopyGeo = new THREE.ConeGeometry(4.8, 12.0, 5);
  treeCanopyGeo.translate(0, 10.0, 0);
  const treeCanopyMats = [0x1c4f2c, 0x2a6936, 0x357b3d, 0x225a44].map(
    c => new THREE.MeshStandardMaterial({ color: c, roughness: 0.88, metalness: 0.0 })
  );

  let worldData = null;
  const loadedTiles = new Map();
  const loadedLandmarks = new Map();
  const loadedMicroblocks = new Map();
  const queuedIds = new Set();
  const tileQueue = [];
  const heroAssetQueue = [];
  const labelEntries = [];
  let activeLoads = 0;
  let activeHeroLoads = 0;
  let totalTreesRendered = 0;
  let seaLoaded = false;
  let seaMaterial = null;
  let readyLandmarkCutouts = [];
  let readyMicroblockCutouts = [];

  function classifyMeshLayer(name) {
    const s = (name || '').toUpperCase();
    if (s.includes('TERRAIN')) return 'terrain';
    if (s.includes('WATER') || s.includes('SEA')) return 'water';
    if (s.includes('ROAD')) return 'roads';
    return 'buildings';
  }

  function updateStatsUI() {
    const readyCount = loadedTiles.size;
    const total = worldData ? worldData.tiles.length : 24;
    const elTiles = document.getElementById('stat-tiles');
    if (elTiles) elTiles.textContent = `${readyCount} / ${total}`;
    const elLm = document.getElementById('stat-landmarks');
    if (elLm) elLm.textContent = `${loadedLandmarks.size} / ${worldData ? worldData.landmarks.length : 36}`;
    const elMb = document.getElementById('stat-microblocks');
    if (elMb) elMb.textContent = `${loadedMicroblocks.size} / ${worldData ? worldData.microblocks.length : 22}`;
    const elTrees = document.getElementById('stat-trees');
    if (elTrees) elTrees.textContent = totalTreesRendered.toLocaleString('vi-VN');
    const mpProg = document.getElementById('minimap-progress');
    if (mpProg) mpProg.textContent = `${readyCount}/${total}`;
    if (minimapFabCount) minimapFabCount.textContent = `${readyCount}/${total}`;
    if (streamProgressWrap && streamProgressBar && streamProgressText) {
      const busy = activeLoads > 0 || tileQueue.length > 0;
      streamProgressWrap.hidden = !busy;
      if (busy) {
        const pct = Math.min(100, Math.round((readyCount / total) * 100));
        streamProgressBar.style.width = `${pct}%`;
        streamProgressText.textContent = `Đang nạp địa hình Đà Nẵng (${readyCount}/${total} ô)…`;
      }
    }
    if (subtitleEl && worldData) {
      subtitleEl.textContent = `${readyCount}/${total} ô 3D · 273.255 công trình · ${totalTreesRendered.toLocaleString('vi-VN')} cây`;
    }
  }

  function loadTreesForTile(tile, entry) {
    if (!tile.trees_url) return;
    fetch(tile.trees_url)
      .then(r => (r.ok ? r.arrayBuffer() : null))
      .then(buf => {
        if (!buf || !loadedTiles.has(tile.tile_id)) return;
        const count = Math.floor(buf.byteLength / 20);
        if (!count) return;
        const f = new Float32Array(buf);
        const buckets = [[], [], [], []];
        for (let i = 0; i < count; i++) {
          const b = i * 5;
          const tx = f[b];
          const tz = f[b + 2];
          if (pointInBoxes(tx, tz, readyMicroblockCutouts) || pointInCircles(tx, tz, readyLandmarkCutouts, 0.92)) {
            continue;
          }
          buckets[i & 3].push(tx, f[b + 1], tz, f[b + 3], f[b + 4]);
        }
        const tGroup = new THREE.Group();
        const dummy = new THREE.Object3D();
        buckets.forEach((arr, sp) => {
          const n = arr.length / 5;
          if (!n) return;
          const inst = new THREE.InstancedMesh(treeCanopyGeo, treeCanopyMats[sp], n);
          inst.castShadow = false;
          inst.receiveShadow = false;
          for (let j = 0; j < n; j++) {
            const p = j * 5;
            dummy.position.set(arr[p], arr[p + 1], arr[p + 2]);
            dummy.rotation.set(0, arr[p + 4], 0);
            dummy.scale.setScalar(arr[p + 3]);
            dummy.updateMatrix();
            inst.setMatrixAt(j, dummy.matrix);
          }
          inst.instanceMatrix.needsUpdate = true;
          tGroup.add(inst);
        });
        groups.trees.add(tGroup);
        entry.treeGroup = tGroup;
        entry.treeCount = count;
        totalTreesRendered += count;
        updateStatsUI();
      })
      .catch(() => {});
  }

  const _cutV0 = new THREE.Vector3();
  const _cutV1 = new THREE.Vector3();
  const _cutV2 = new THREE.Vector3();
  const _cutBox = new THREE.Box3();

  function buildActiveCutouts() {
    readyLandmarkCutouts = [];
    readyMicroblockCutouts = [];
    if (!worldData) return;
    (worldData.landmarks || []).forEach(lm => {
      if (lm.status === 'ready' || lm.glb_ready) {
        const s0 = (lm.span_m && lm.span_m[0]) || 80;
        const s1 = (lm.span_m && lm.span_m[1]) || 80;
        const r = Math.max(28, lm.cutout_radius_m || (Math.max(s0, s1) * 0.52));
        readyLandmarkCutouts.push({ x: lm.x, z: lm.z, r });
      }
    });
    (worldData.microblocks || []).forEach(mb => {
      if (mb.status === 'ready' || mb.glb_ready) {
        const b = mb.bounds || {
          x_min: mb.center_x - 500,
          x_max: mb.center_x + 500,
          z_min: mb.center_z - 500,
          z_max: mb.center_z + 500,
        };
        readyMicroblockCutouts.push({
          xMin: b.x_min,
          xMax: b.x_max,
          zMin: b.z_min,
          zMax: b.z_max,
        });
      }
    });
  }

  function pointInBoxes(x, z, boxes) {
    if (!boxes || !boxes.length) return false;
    for (let i = 0; i < boxes.length; i++) {
      const b = boxes[i];
      if (x >= b.xMin && x <= b.xMax && z >= b.zMin && z <= b.zMax) return true;
    }
    return false;
  }

  function pointInCircles(x, z, circles, scale) {
    if (!circles || !circles.length) return false;
    const sc = scale || 1.0;
    for (let i = 0; i < circles.length; i++) {
      const c = circles[i];
      const dx = x - c.x;
      const dz = z - c.z;
      const rr = c.r * sc;
      if (dx * dx + dz * dz <= rr * rr) return true;
    }
    return false;
  }

  function cutoutMeshTriangles(mesh, boxes, circles, requireAllVertsInBox) {
    const hasBoxes = boxes && boxes.length > 0;
    const hasCircles = circles && circles.length > 0;
    if (!hasBoxes && !hasCircles) return;
    const geo = mesh && mesh.geometry;
    const pos = geo && geo.attributes && geo.attributes.position;
    if (!pos || pos.count < 3) return;

    if (!geo.boundingBox) geo.computeBoundingBox();
    _cutBox.copy(geo.boundingBox).applyMatrix4(mesh.matrixWorld);
    let hitsAny = false;
    if (hasBoxes) {
      for (let i = 0; i < boxes.length; i++) {
        const b = boxes[i];
        if (_cutBox.max.x >= b.xMin && _cutBox.min.x <= b.xMax && _cutBox.max.z >= b.zMin && _cutBox.min.z <= b.zMax) {
          hitsAny = true;
          break;
        }
      }
    }
    if (!hitsAny && hasCircles) {
      for (let i = 0; i < circles.length; i++) {
        const c = circles[i];
        if (_cutBox.max.x >= c.x - c.r && _cutBox.min.x <= c.x + c.r && _cutBox.max.z >= c.z - c.r && _cutBox.min.z <= c.z + c.r) {
          hitsAny = true;
          break;
        }
      }
    }
    if (!hitsAny) return;

    const idxAttr = geo.index;
    const triCount = idxAttr ? Math.floor(idxAttr.count / 3) : Math.floor(pos.count / 3);
    const kept = [];
    let dropped = 0;
    const mw = mesh.matrixWorld;

    for (let t = 0; t < triCount; t++) {
      const i0 = idxAttr ? idxAttr.getX(t * 3) : t * 3;
      const i1 = idxAttr ? idxAttr.getX(t * 3 + 1) : t * 3 + 1;
      const i2 = idxAttr ? idxAttr.getX(t * 3 + 2) : t * 3 + 2;
      _cutV0.fromBufferAttribute(pos, i0).applyMatrix4(mw);
      _cutV1.fromBufferAttribute(pos, i1).applyMatrix4(mw);
      _cutV2.fromBufferAttribute(pos, i2).applyMatrix4(mw);

      let skip = false;
      if (requireAllVertsInBox && hasBoxes) {
        for (let k = 0; k < boxes.length; k++) {
          const b = boxes[k];
          if (
            _cutV0.x >= b.xMin && _cutV0.x <= b.xMax && _cutV0.z >= b.zMin && _cutV0.z <= b.zMax &&
            _cutV1.x >= b.xMin && _cutV1.x <= b.xMax && _cutV1.z >= b.zMin && _cutV1.z <= b.zMax &&
            _cutV2.x >= b.xMin && _cutV2.x <= b.xMax && _cutV2.z >= b.zMin && _cutV2.z <= b.zMax
          ) {
            skip = true;
            break;
          }
        }
      } else {
        const cx = (_cutV0.x + _cutV1.x + _cutV2.x) / 3;
        const cz = (_cutV0.z + _cutV1.z + _cutV2.z) / 3;
        if ((hasBoxes && pointInBoxes(cx, cz, boxes)) || (hasCircles && pointInCircles(cx, cz, circles, 1.0))) {
          skip = true;
        }
      }

      if (skip) {
        dropped++;
      } else {
        kept.push(i0, i1, i2);
      }
    }

    if (dropped > 0) {
      const arr = pos.count > 65535 ? new Uint32Array(kept) : new Uint16Array(kept);
      geo.setIndex(new THREE.BufferAttribute(arr, 1));
      geo.computeBoundingBox();
      geo.computeBoundingSphere();
    }
  }

  function depressSeaFloorVertices(mesh) {
    const pos = mesh && mesh.geometry && mesh.geometry.attributes && mesh.geometry.attributes.position;
    if (!pos) return;
    let changed = false;
    for (let i = 0; i < pos.count; i++) {
      if (pos.getY(i) <= -0.25) {
        pos.setY(i, -1.20);
        changed = true;
      }
    }
    if (changed) {
      pos.needsUpdate = true;
      mesh.geometry.computeBoundingBox();
      mesh.geometry.computeBoundingSphere();
    }
  }

  function ingestGltfMeshes(gltfScene, entry, kind) {
    const maxAniso = renderer.capabilities.getMaxAnisotropy ? Math.min(8, renderer.capabilities.getMaxAnisotropy()) : 4;
    const mode = kind === true ? 'landmark' : (kind === false ? 'tile' : (kind || 'tile'));
    const isLandmark = mode === 'landmark';
    const isMicroblock = mode === 'microblock';
    gltfScene.updateMatrixWorld(true);
    const collected = [];
    gltfScene.traverse(o => {
      if (o.isMesh) collected.push(o);
    });
    for (const obj of collected) {
      const objName = obj.name || (obj.parent && obj.parent.name) || '';
      const nm = objName.toUpperCase();
      const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
      let targetGroup = groups.buildings;

      if (isLandmark) {
        targetGroup = groups.landmarks;
        obj.castShadow = true;
        obj.receiveShadow = true;
        mats.forEach(m => {
          if (!m) return;
          if (m.map) m.map.anisotropy = maxAniso;
          registerMaterialFeatures(m, true);
        });
      } else if (isMicroblock) {
        targetGroup = groups.microblocks;
        const isMbTerrain = nm.includes('TERRAIN');
        const isMbWater = nm.includes('WATER') || nm.includes('SEA');
        if (isMbTerrain) {
          depressSeaFloorVertices(obj);
        } else if (!isMbWater) {
          cutoutMeshTriangles(obj, [], readyLandmarkCutouts, false);
        }
        obj.castShadow = !isMbTerrain && !isMbWater;
        obj.receiveShadow = true;
        mats.forEach(m => {
          if (!m) return;
          if (m.map) m.map.anisotropy = maxAniso;
          if (isMbTerrain) {
            m.polygonOffset = true;
            m.polygonOffsetFactor = -1;
            m.polygonOffsetUnits = -1;
          } else if (isMbWater) {
            m.roughness = 0.14;
            m.metalness = 0.15;
            m.polygonOffset = true;
            m.polygonOffsetFactor = -3;
            m.polygonOffsetUnits = -3;
            if (nm.includes('SEA')) {
              m.transparent = false;
              m.opacity = 1.0;
              m.depthWrite = true;
            }
          }
          registerMaterialFeatures(m, false);
        });
      } else {
        const layer = classifyMeshLayer(objName);
        targetGroup = groups[layer];
        const isHighrise = nm.includes('HIGHRISE');
        if (layer === 'terrain') {
          depressSeaFloorVertices(obj);
        } else if (layer === 'buildings') {
          cutoutMeshTriangles(obj, readyMicroblockCutouts, readyLandmarkCutouts, false);
        } else if (layer === 'roads') {
          cutoutMeshTriangles(obj, readyMicroblockCutouts, [], false);
        }
        obj.castShadow = isHighrise;
        obj.receiveShadow = true;
        mats.forEach(m => {
          if (!m) return;
          if (m.map) m.map.anisotropy = maxAniso;
          if (layer === 'terrain') {
            m.polygonOffset = true;
            m.polygonOffsetFactor = 2;
            m.polygonOffsetUnits = 2;
          } else if (layer === 'roads') {
            m.polygonOffset = true;
            m.polygonOffsetFactor = -1;
            m.polygonOffsetUnits = -1;
          } else if (layer === 'water') {
            m.roughness = 0.14;
            m.metalness = 0.15;
            m.polygonOffset = true;
            m.polygonOffsetFactor = -2;
            m.polygonOffsetUnits = -2;
            if (nm.includes('SEA')) {
              m.transparent = false;
              m.opacity = 1.0;
              m.depthWrite = true;
            }
          }
          registerMaterialFeatures(m, false);
        });
      }

      targetGroup.attach(obj);
      entry.meshes.push(obj);
    }
  }

  function loadExtraGlbs(urls, entry) {
    if (!urls || !urls.length) return;
    urls.forEach(url => {
      gltfLoader.load(url, gltf => {
        if (!loadedTiles.has(entry.tile.tile_id)) return;
        ingestGltfMeshes(gltf.scene, entry, 'tile');
        shadowDirty = true;
      });
    });
  }

  function pumpTileQueue() {
    const maxConc = deviceProfile.isMobile ? 2 : 3;
    while (activeLoads < maxConc && tileQueue.length > 0) {
      const tile = tileQueue.shift();
      if (!tile || loadedTiles.has(tile.tile_id)) continue;
      activeLoads++;
      gltfLoader.load(
        tile.glb_url,
        gltf => {
          try {
            if (loadedTiles.has(tile.tile_id)) return;
            const entry = { tile, meshes: [], treeGroup: null, treeCount: 0 };
            ingestGltfMeshes(gltf.scene, entry, 'tile');
            loadedTiles.set(tile.tile_id, entry);
            const extraUrls = Array.isArray(tile.extra_glb_urls)
              ? tile.extra_glb_urls
              : (tile.extra_glb_url ? [tile.extra_glb_url] : []);
            loadExtraGlbs(extraUrls, entry);
            loadTreesForTile(tile, entry);
            updateMinimapHighlight();
            updateStatsUI();
            shadowDirty = true;
          } finally {
            activeLoads = Math.max(0, activeLoads - 1);
            queuedIds.delete(tile.tile_id);
            pumpTileQueue();
          }
        },
        undefined,
        () => {
          activeLoads = Math.max(0, activeLoads - 1);
          queuedIds.delete(tile.tile_id);
          pumpTileQueue();
        }
      );
    }
  }

  function scheduleTileStreaming() {
    if (!worldData) return;
    const loadR = deviceProfile.isMobile ? 34000 : 56000;
    const candidates = [];
    for (const tile of worldData.tiles) {
      if (loadedTiles.has(tile.tile_id) || queuedIds.has(tile.tile_id)) continue;
      const d = Math.hypot(tile.center_x - camState.goalTarget.x, tile.center_z - camState.goalTarget.z);
      if (d <= loadR) candidates.push({ tile, d });
    }
    candidates.sort((a, b) => a.d - b.d);
    for (const c of candidates) {
      queuedIds.add(c.tile.tile_id);
      tileQueue.push(c.tile);
    }
    pumpTileQueue();
  }

  function loadSeaSurface() {
    if (seaLoaded || !worldData) return;
    seaLoaded = true;
    const isNight = currentMinutes < 330 || currentMinutes > 1110;
    const isGolden = (currentMinutes >= 330 && currentMinutes <= 430) || (currentMinutes >= 1000 && currentMinutes <= 1110);
    const seaGeo = new THREE.PlaneGeometry(60000, 40000, 60, 40);
    seaGeo.rotateX(-Math.PI / 2);
    seaMaterial = new THREE.MeshStandardMaterial({
      color: isNight ? 0x092438 : isGolden ? 0x1d526b : 0x155d7d,
      roughness: 0.16,
      metalness: 0.14,
      transparent: false,
      depthWrite: true,
      polygonOffset: true,
      polygonOffsetFactor: -2,
      polygonOffsetUnits: -2,
    });
    const seaMesh = new THREE.Mesh(seaGeo, seaMaterial);
    seaMesh.name = '04_Water_Sea_DaNang';
    seaMesh.position.set(-5000, 0.08, 5000);
    seaMesh.receiveShadow = true;
    seaMesh.castShadow = false;
    groups.water.add(seaMesh);
  }

  const landmarkSkirtMat = new THREE.MeshStandardMaterial({
    color: 0x4f594d,
    roughness: 0.94,
    metalness: 0.0,
  });

  function attachFoundationSkirt(meshes, skirtH, lmId) {
    if (!meshes || !meshes.length || !(skirtH > 0)) return;
    const bb = new THREE.Box3();
    for (let i = 0; i < meshes.length; i++) {
      meshes[i].updateMatrixWorld(true);
      bb.expandByObject(meshes[i]);
    }
    if (bb.isEmpty()) return;
    const dx = Math.max(12, bb.max.x - bb.min.x);
    const dz = Math.max(12, bb.max.z - bb.min.z);
    const cx = (bb.min.x + bb.max.x) * 0.5;
    const cz = (bb.min.z + bb.max.z) * 0.5;
    const geo = new THREE.BoxGeometry(dx * 0.92, skirtH, dz * 0.92);
    const skirt = new THREE.Mesh(geo, landmarkSkirtMat);
    skirt.name = `LM_SKIRT_${lmId}`;
    skirt.position.set(cx, bb.min.y + 0.8 - skirtH * 0.5, cz);
    skirt.castShadow = true;
    skirt.receiveShadow = true;
    groups.landmarks.add(skirt);
    meshes.push(skirt);
  }

  function pumpHeroAssetQueue() {
    const maxConc = deviceProfile.isMobile ? 2 : 3;
    while (activeHeroLoads < maxConc && heroAssetQueue.length > 0) {
      const job = heroAssetQueue.shift();
      if (!job) continue;
      if (job.kind === 'landmark' && loadedLandmarks.has(job.item.id)) continue;
      if (job.kind === 'microblock' && loadedMicroblocks.has(job.item.block_id)) continue;
      activeHeroLoads++;
      gltfLoader.load(
        job.url,
        gltf => {
          try {
            if (job.kind === 'landmark') {
              if (!loadedLandmarks.has(job.item.id)) {
                gltf.scene.position.set(job.item.x, job.item.ground_y || 0, job.item.z);
                const entry = { meshes: [] };
                ingestGltfMeshes(gltf.scene, entry, 'landmark');
                if (job.item.foundation_skirt_m > 0) {
                  attachFoundationSkirt(entry.meshes, job.item.foundation_skirt_m, job.item.id);
                }
                loadedLandmarks.set(job.item.id, entry);
              }
            } else {
              if (!loadedMicroblocks.has(job.item.block_id)) {
                const entry = { meshes: [] };
                ingestGltfMeshes(gltf.scene, entry, 'microblock');
                loadedMicroblocks.set(job.item.block_id, entry);
              }
            }
            updateStatsUI();
            shadowDirty = true;
          } finally {
            activeHeroLoads = Math.max(0, activeHeroLoads - 1);
            pumpHeroAssetQueue();
          }
        },
        undefined,
        () => {
          activeHeroLoads = Math.max(0, activeHeroLoads - 1);
          pumpHeroAssetQueue();
        }
      );
    }
  }

  function loadAvailableHeroAssets() {
    if (!worldData) return;
    heroAssetQueue.length = 0;
    const jobs = [];
    (worldData.landmarks || []).forEach(lm => {
      if ((lm.status === 'ready' || lm.glb_ready) && !loadedLandmarks.has(lm.id)) {
        const url = lm.glb_url || `./assets/${lm.glb_rel}`;
        const d = Math.hypot(lm.x - camState.target.x, lm.z - camState.target.z);
        jobs.push({ kind: 'landmark', item: lm, url, rank: 0, dist: d });
      }
    });
    (worldData.microblocks || []).forEach(mb => {
      if ((mb.status === 'ready' || mb.glb_ready) && !loadedMicroblocks.has(mb.block_id)) {
        const url = mb.glb_url || `./assets/microblocks/${mb.block_id}.glb`;
        const d = Math.hypot(mb.center_x - camState.target.x, mb.center_z - camState.target.z);
        jobs.push({ kind: 'microblock', item: mb, url, rank: 1, dist: d });
      }
    });
    jobs.sort((a, b) => (a.rank - b.rank) || (a.dist - b.dist));
    jobs.forEach(j => heroAssetQueue.push(j));
    pumpHeroAssetQueue();
  }

  // ==================== 7. UI BUILDERS (MINIMAP, LABELS, SEARCH, STUDIO) ====================
  const minimapCells = new Map();
  function buildMinimap() {
    const gridEl = document.getElementById('minimap-grid');
    if (!gridEl || !worldData) return;
    gridEl.innerHTML = '';
    minimapCells.clear();
    // Thứ tự hiển thị: gy từ Bắc (+1) xuống Nam (-2), gx từ Tây (-3) sang Đông (+2)
    const byGxy = new Map();
    worldData.tiles.forEach(t => byGxy.set(`${t.gx},${t.gy}`, t));
    for (let gy = 1; gy >= -2; gy--) {
      for (let gx = -3; gx <= 2; gx++) {
        const tile = byGxy.get(`${gx},${gy}`);
        const cell = document.createElement('button');
        cell.type = 'button';
        cell.className = 'mini-cell ready';
        if (!tile) {
          cell.classList.add('empty');
        } else {
          cell.textContent = tile.tile_id.replace('T_', '').replace('_', '');
          cell.style.fontSize = '6.5px';
          cell.title = `${tile.tile_id} (${tile.elevation_m.min_y_m}..${tile.elevation_m.max_y_m} m)`;
          cell.addEventListener('click', () => {
            flyTo(tile.center_x, tile.center_z, 8500, Math.max(20, tile.elevation_m.median_y_m));
          });
          minimapCells.set(tile.tile_id, cell);
        }
        gridEl.appendChild(cell);
      }
    }
    updateMinimapHighlight();
  }

  function updateMinimapHighlight() {
    minimapCells.forEach((cell, tid) => {
      cell.classList.toggle('streamed', loadedTiles.has(tid));
    });
  }

  function buildGridWireframes() {
    if (!worldData) return;
    worldData.tiles.forEach(t => {
      const b = t.bounds_gltf;
      const pts = [
        new THREE.Vector3(b.x_min, 5, b.z_min),
        new THREE.Vector3(b.x_max, 5, b.z_min),
        new THREE.Vector3(b.x_max, 5, b.z_max),
        new THREE.Vector3(b.x_min, 5, b.z_max),
        new THREE.Vector3(b.x_min, 5, b.z_min),
      ];
      const geo = new THREE.BufferGeometry().setFromPoints(pts);
      groups.grid.add(new THREE.Line(geo, new THREE.LineBasicMaterial({ color: 0x38bdf8, transparent: true, opacity: 0.45 })));
    });
  }

  function buildLandmarkLabels() {
    if (!labelsOverlay || !worldData) return;
    labelsOverlay.innerHTML = '';
    labelEntries.length = 0;
    (worldData.landmarks || []).forEach(lm => {
      const el = document.createElement('button');
      el.type = 'button';
      el.className = 'landmark-tag hero';
      el.textContent = lm.name;
      el.style.pointerEvents = 'auto';
      el.addEventListener('click', () => {
        flyTo(lm.x, lm.z, Math.max(650, Math.min(2600, (lm.span_m?.[0] || 200) * 3.5)), lm.ground_y + (lm.height_m || 20) * 0.3);
      });
      labelsOverlay.appendChild(el);
      labelEntries.push({
        el,
        pos: new THREE.Vector3(lm.x, (lm.ground_y || 0) + (lm.height_m || 25) + 18, lm.z),
        priority: lm.priority || 2,
      });
    });
  }

  const _projV = new THREE.Vector3();
  function updateLandmarkLabels() {
    if (!layerVisible.labels || !labelEntries.length) {
      if (labelsOverlay) labelsOverlay.style.display = 'none';
      return;
    }
    if (labelsOverlay) labelsOverlay.style.display = 'block';
    const w = window.innerWidth;
    const h = window.innerHeight;
    const placed = [];
    const items = labelEntries.map(it => {
      _projV.copy(it.pos).project(camera);
      const d = camera.position.distanceTo(it.pos);
      return { it, ndcX: _projV.x, ndcY: _projV.y, ndcZ: _projV.z, d };
    });
    items.sort((a, b) => (a.it.priority - b.it.priority) || (a.d - b.d));
    for (const row of items) {
      const { it, ndcX, ndcY, ndcZ } = row;
      if (ndcZ < -1 || ndcZ > 1 || Math.abs(ndcX) > 0.92 || ndcY < -0.82 || ndcY > 0.78) {
        it.el.style.opacity = '0';
        it.el.style.visibility = 'hidden';
        continue;
      }
      const sx = (ndcX * 0.5 + 0.5) * w;
      const sy = (-ndcY * 0.5 + 0.5) * h;
      let overlap = false;
      for (const p of placed) {
        if (Math.abs(sx - p.x) < 135 && Math.abs(sy - p.y) < 28) { overlap = true; break; }
      }
      if (overlap) {
        it.el.style.opacity = '0';
        it.el.style.visibility = 'hidden';
      } else {
        placed.push({ x: sx, y: sy });
        it.el.style.visibility = 'visible';
        it.el.style.opacity = '1';
        it.el.style.transform = `translate3d(${Math.round(sx)}px, ${Math.round(sy)}px, 0) translate(-50%, -100%)`;
      }
    }
  }

  function flyToPreset(presetId) {
    if (!worldData || !worldData.camera_presets) return;
    const p = worldData.camera_presets.find(x => x.id === presetId) || worldData.camera_presets[0];
    if (p) flyTo(p.x, p.z, p.dist, p.y, p.pitch, p.yaw);
  }

  function buildPlacesLists(filterText = '') {
    if (!worldData) return;
    const q = filterText.trim().toLowerCase();

    const pList = document.getElementById('presets-list');
    if (pList) {
      pList.innerHTML = '';
      (worldData.camera_presets || []).filter(p => !q || p.label.toLowerCase().includes(q)).forEach(p => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'item-btn';
        btn.innerHTML = `<span>${p.label}</span><span class="badge lod3">Góc nhìn</span>`;
        btn.addEventListener('click', () => flyTo(p.x, p.z, p.dist, p.y, p.pitch, p.yaw));
        pList.appendChild(btn);
      });
    }

    const lmList = document.getElementById('landmarks-list');
    if (lmList) {
      lmList.innerHTML = '';
      (worldData.landmarks || []).filter(l => !q || l.name.toLowerCase().includes(q) || l.tile_id.toLowerCase().includes(q)).forEach(l => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'item-btn';
        const st = (l.status === 'ready' || l.glb_ready) ? '<span class="badge ready">1:1 GLB</span>' : `<span class="badge pending">${l.tile_id}</span>`;
        btn.innerHTML = `<span>${l.name}</span>${st}`;
        btn.addEventListener('click', () => flyTo(l.x, l.z, 1400, l.ground_y + 20));
        lmList.appendChild(btn);
      });
    }

    const mbList = document.getElementById('lod3-zones-list');
    if (mbList) {
      mbList.innerHTML = '';
      (worldData.microblocks || []).filter(m => !q || m.title.toLowerCase().includes(q) || m.block_id.toLowerCase().includes(q)).forEach(m => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'item-btn';
        const st = (m.status === 'ready' || m.glb_ready) ? '<span class="badge ready">1:1 GLB</span>' : `<span class="badge pending">${m.parent_tile_id}</span>`;
        btn.innerHTML = `<span>${m.title}</span>${st}`;
        btn.addEventListener('click', () => flyTo(m.center_x, m.center_z, 1800, Math.max(10, m.ground_y)));
        mbList.appendChild(btn);
      });
    }

    const tList = document.getElementById('tiles-list');
    if (tList) {
      tList.innerHTML = '';
      worldData.tiles.filter(t => !q || t.tile_id.toLowerCase().includes(q)).forEach(t => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'item-btn';
        btn.innerHTML = `<span>${t.tile_id} (${t.elevation_m.min_y_m.toFixed(0)}..${t.elevation_m.max_y_m.toFixed(0)} m)</span><span class="badge ready">${t.trees_count} cây</span>`;
        btn.addEventListener('click', () => flyTo(t.center_x, t.center_z, 8500, Math.max(20, t.elevation_m.median_y_m)));
        tList.appendChild(btn);
      });
    }
  }

  function setupSearch() {
    const input = document.getElementById('search-input');
    const results = document.getElementById('search-results');
    if (!input || !results) return;
    input.addEventListener('input', () => {
      const q = input.value.trim().toLowerCase();
      if (!q || !worldData) { results.hidden = true; return; }
      const matches = [];
      (worldData.landmarks || []).forEach(l => {
        if (l.name.toLowerCase().includes(q)) matches.push({ label: l.name, sub: `Địa danh · ${l.tile_id}`, fn: () => flyTo(l.x, l.z, 1400, l.ground_y + 20) });
      });
      (worldData.microblocks || []).forEach(m => {
        if (m.title.toLowerCase().includes(q)) matches.push({ label: m.title, sub: `Tiểu khu · ${m.parent_tile_id}`, fn: () => flyTo(m.center_x, m.center_z, 1800, Math.max(10, m.ground_y)) });
      });
      (worldData.tiles || []).forEach(t => {
        if (t.tile_id.toLowerCase().includes(q)) matches.push({ label: t.tile_id, sub: `Ô 10×10 km (${t.elevation_m.max_y_m.toFixed(0)} m)`, fn: () => flyTo(t.center_x, t.center_z, 8500, Math.max(20, t.elevation_m.median_y_m)) });
      });
      results.innerHTML = '';
      if (!matches.length) { results.hidden = true; return; }
      matches.slice(0, 8).forEach(m => {
        const b = document.createElement('button');
        b.type = 'button';
        b.className = 'search-item';
        b.innerHTML = `<strong>${m.label}</strong><small>${m.sub}</small>`;
        b.addEventListener('click', () => { m.fn(); results.hidden = true; input.blur(); });
        results.appendChild(b);
      });
      results.hidden = false;
    });
    document.addEventListener('click', e => {
      if (!e.target.closest('#search-wrap')) results.hidden = true;
    });
  }

  function alignNorth() {
    cancelFlyAnim();
    noteUserInput();
    camState.goalYaw = Math.round(camState.yaw / (Math.PI * 2)) * (Math.PI * 2);
  }
  function toggleTilt2D3D() {
    cancelFlyAnim();
    noteUserInput();
    if (camState.goalPitch > 1.05) {
      camState.goalPitch = saved3DPitch;
    } else {
      saved3DPitch = Math.max(0.25, Math.min(0.95, camState.pitch));
      camState.goalPitch = 1.44;
    }
  }
  function captureScreenshot() {
    renderer.render(scene, camera);
    const url = renderer.domElement.toDataURL('image/jpeg', 0.94);
    const a = document.createElement('a');
    a.href = url;
    a.download = `DaNang_3D_${Date.now()}.jpg`;
    a.click();
  }

  // ==================== 8. EVENT BINDINGS & ANIMATION LOOP ====================
  function bindUI() {
    togglePanelBtn?.addEventListener('click', () => controlPanel?.classList.toggle('collapsed'));
    document.getElementById('panel-close-mobile')?.addEventListener('click', () => controlPanel?.classList.add('collapsed'));
    document.getElementById('reset-cam-btn')?.addEventListener('click', () => flyToPreset('overview'));
    document.getElementById('compass-btn')?.addEventListener('click', alignNorth);
    document.getElementById('tilt-toggle-btn')?.addEventListener('click', toggleTilt2D3D);
    document.getElementById('photo-btn')?.addEventListener('click', captureScreenshot);
    document.getElementById('refresh-btn')?.addEventListener('click', () => location.reload());
    document.getElementById('cinema-btn')?.addEventListener('click', () => {
      document.body.classList.add('cinema-mode');
      const exitBtn = document.getElementById('exit-cinema-btn');
      if (exitBtn) exitBtn.hidden = false;
    });
    document.getElementById('exit-cinema-btn')?.addEventListener('click', () => {
      document.body.classList.remove('cinema-mode');
      const exitBtn = document.getElementById('exit-cinema-btn');
      if (exitBtn) exitBtn.hidden = true;
    });

    const navModeBtn = document.getElementById('nav-mode-btn');
    navModeBtn?.addEventListener('click', () => {
      leftClickMode = leftClickMode === 'orbit' ? 'pan' : 'orbit';
      navModeBtn.classList.toggle('active', leftClickMode === 'pan');
    });

    document.getElementById('zoom-in-btn')?.addEventListener('click', () => {
      cancelFlyAnim(); noteUserInput();
      camState.goalDist = Math.max(70, camState.goalDist * 0.72);
    });
    document.getElementById('zoom-out-btn')?.addEventListener('click', () => {
      cancelFlyAnim(); noteUserInput();
      camState.goalDist = Math.min(58000, camState.goalDist * 1.38);
    });

    minimapFab?.addEventListener('click', () => {
      minimapCard?.classList.toggle('open');
      minimapFab.classList.toggle('active', minimapCard?.classList.contains('open'));
    });
    document.getElementById('minimap-close-btn')?.addEventListener('click', () => {
      minimapCard?.classList.remove('open');
      minimapFab?.classList.remove('active');
    });

    document.querySelectorAll('.tab-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
        document.querySelectorAll('.tab-pane').forEach(p => p.classList.remove('active'));
        btn.classList.add('active');
        document.getElementById(`pane-${btn.dataset.tab}`)?.classList.add('active');
      });
    });

    document.querySelectorAll('.dock-jump-btn').forEach(btn => {
      btn.addEventListener('click', () => flyToPreset(btn.dataset.preset));
    });

    const timeSlider = document.getElementById('time-slider');
    const timeValue = document.getElementById('time-value');
    const fogSlider = document.getElementById('fog-slider');
    const fogVal = document.getElementById('fog-val');
    const nightSlider = document.getElementById('night-slider');
    const nightVal = document.getElementById('night-val');

    function applyMood(mins, fog, night) {
      currentMinutes = mins;
      currentFogPct = fog;
      currentNightFactor = night / 100;
      if (timeSlider) timeSlider.value = mins;
      if (timeValue) timeValue.textContent = `${String(Math.floor(mins / 60)).padStart(2, '0')}:${String(mins % 60).padStart(2, '0')}`;
      if (fogSlider) fogSlider.value = fog;
      if (fogVal) fogVal.textContent = `${fog}%`;
      if (nightSlider) nightSlider.value = night;
      if (nightVal) nightVal.textContent = `${night}%`;
      updateAtmosphere();
    }

    document.querySelectorAll('.dock-mood-btn, .preset-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('.dock-mood-btn, .preset-btn').forEach(x => x.classList.remove('active'));
        btn.classList.add('active');
        applyMood(Number(btn.dataset.minutes), Number(btn.dataset.fog), Number(btn.dataset.night));
      });
    });

    timeSlider?.addEventListener('input', () => applyMood(Number(timeSlider.value), Number(fogSlider?.value || 12), Number(nightSlider?.value || 0)));
    fogSlider?.addEventListener('input', () => applyMood(Number(timeSlider?.value || 600), Number(fogSlider.value), Number(nightSlider?.value || 0)));
    nightSlider?.addEventListener('input', () => applyMood(Number(timeSlider?.value || 600), Number(fogSlider?.value || 12), Number(nightSlider.value)));

    document.querySelectorAll('input[data-layer]').forEach(cb => {
      cb.addEventListener('change', () => {
        const k = cb.dataset.layer;
        layerVisible[k] = cb.checked;
        if (groups[k]) groups[k].visible = cb.checked;
      });
    });

    const perfBtn = document.getElementById('perf-pill-btn');
    const perfPop = document.getElementById('quality-popover');
    perfBtn?.addEventListener('click', () => { if (perfPop) perfPop.hidden = !perfPop.hidden; });
    document.querySelectorAll('.q-opt').forEach(opt => {
      opt.addEventListener('click', () => {
        document.querySelectorAll('.q-opt').forEach(o => o.classList.remove('active'));
        opt.classList.add('active');
        qualityState.tier = opt.dataset.tier;
        if (qualityPillLabel) qualityPillLabel.textContent = opt.querySelector('strong')?.textContent || qualityState.tier;
        setRendererDprIfNeeded(getTargetBaseDpr(), true);
        if (perfPop) perfPop.hidden = true;
      });
    });

    document.getElementById('places-filter-input')?.addEventListener('input', e => buildPlacesLists(e.target.value));
    setupSearch();
  }

  let lastFrameAt = performance.now();
  let fpsCounter = 0;
  let fpsLastCheck = performance.now();
  let lastStreamCheck = 0;
  let lastCoordsText = '';

  function animate(now) {
    requestAnimationFrame(animate);
    const dt = Math.min(0.08, (now - lastFrameAt) / 1000);
    lastFrameAt = now;

    // Fly animation
    let isMoving = isPointerDragging;
    if (camState.flyAnim) {
      const a = camState.flyAnim;
      a.elapsed += dt;
      const u = Math.min(1, a.elapsed / a.duration);
      const ease = 1 - Math.pow(1 - u, 3);
      camState.target.lerpVectors(a.startTarget, a.endTarget, ease);
      camState.goalTarget.copy(camState.target);
      camState.dist = a.startDist + (a.endDist - a.startDist) * ease;
      camState.goalDist = camState.dist;
      camState.pitch = a.startPitch + (a.endPitch - a.startPitch) * ease;
      camState.goalPitch = camState.pitch;
      camState.yaw = a.startYaw + (a.endYaw - a.startYaw) * ease;
      camState.goalYaw = camState.yaw;
      isMoving = true;
      if (u >= 1) camState.flyAnim = null;
    } else {
      // WASD movement
      const speed = Math.max(20, camState.dist * 0.65) * dt;
      const fx = -Math.sin(camState.yaw);
      const fz = -Math.cos(camState.yaw);
      const rx = Math.cos(camState.yaw);
      const rz = -Math.sin(camState.yaw);
      if (pressedKeys.has('w') || pressedKeys.has('arrowup')) { camState.goalTarget.x += fx * speed; camState.goalTarget.z += fz * speed; noteUserInput(); }
      if (pressedKeys.has('s') || pressedKeys.has('arrowdown')) { camState.goalTarget.x -= fx * speed; camState.goalTarget.z -= fz * speed; noteUserInput(); }
      if (pressedKeys.has('a') || pressedKeys.has('arrowleft')) { camState.goalTarget.x -= rx * speed; camState.goalTarget.z -= rz * speed; noteUserInput(); }
      if (pressedKeys.has('d') || pressedKeys.has('arrowright')) { camState.goalTarget.x += rx * speed; camState.goalTarget.z += rz * speed; noteUserInput(); }
      clampTargetBounds(camState.goalTarget);

      const dF = 1 - Math.exp(-12 * dt);
      camState.target.lerp(camState.goalTarget, dF);
      camState.dist += (camState.goalDist - camState.dist) * dF;
      camState.yaw += (camState.goalYaw - camState.yaw) * dF;
      camState.pitch += (camState.goalPitch - camState.pitch) * dF;
      if (camState.target.distanceTo(camState.goalTarget) > 0.5 || Math.abs(camState.dist - camState.goalDist) > 0.5) {
        isMoving = true;
      }
    }

    const interactingNow = isPointerDragging || (now - lastInputAt < 220);
    const baseDpr = getTargetBaseDpr();
    setRendererDprIfNeeded(interactingNow ? getInteractiveDpr(baseDpr) : baseDpr, false);

    applyCameraTransform(isMoving);
    updateLandmarkLabels();
    renderer.render(scene, camera);

    if (now - lastStreamCheck > 420) {
      lastStreamCheck = now;
      scheduleTileStreaming();
      const ll = worldToLatLon(camState.target.x, camState.target.z);
      const kmStr = camState.dist >= 1000 ? `${(camState.dist / 1000).toFixed(1)} km` : `${Math.round(camState.dist)} m`;
      const txt = `${ll.lat.toFixed(3)}°N, ${ll.lon.toFixed(3)}°E · ${kmStr}`;
      if (txt !== lastCoordsText) {
        lastCoordsText = txt;
        const ce = document.getElementById('cursor-coords');
        if (ce) ce.textContent = txt;
      }
    }

    fpsCounter++;
    if (now - fpsLastCheck >= 600) {
      const fps = Math.round((fpsCounter * 1000) / (now - fpsLastCheck));
      if (fpsBadge) fpsBadge.textContent = `${fps} FPS`;
      if (perfDot) perfDot.className = `perf-dot ${fps >= 45 ? 'good' : fps >= 25 ? 'warn' : 'bad'}`;
      const elCalls = document.getElementById('stat-calls');
      if (elCalls) elCalls.textContent = String(renderer.info.render.calls);
      const elTris = document.getElementById('stat-tris');
      if (elTris) elTris.textContent = renderer.info.render.triangles.toLocaleString('vi-VN');
      fpsCounter = 0;
      fpsLastCheck = now;
    }
  }

  window.addEventListener('resize', () => {
    detectDeviceProfile();
    camera.aspect = window.innerWidth / window.innerHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(window.innerWidth, window.innerHeight);
    setRendererDprIfNeeded(getTargetBaseDpr(), true);
  });

  // Khởi chạy
  bindUI();
  updateAtmosphere();
  fetch('./api/world-index.json?v=' + Date.now())
    .then(r => r.json())
    .then(data => {
      worldData = data;
      buildActiveCutouts();
      buildMinimap();
      buildGridWireframes();
      buildLandmarkLabels();
      buildPlacesLists();
      loadSeaSurface();
      flyToPreset('overview');
      loadAvailableHeroAssets();
      scheduleTileStreaming();
      updateStatsUI();
      requestAnimationFrame(animate);
    })
    .catch(err => {
      if (subtitleEl) subtitleEl.textContent = 'Lỗi tải dữ liệu Đà Nẵng 3D: ' + err.message;
    });
})();
