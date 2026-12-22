import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";

const DEFAULT_BOARD_SIZE = 15;
const TEAM_COLORS = [0x34c759, 0xff9500];

const DEFAULT_STARTS_15 = [
  [
    [1, 4],
    [1, 10],
  ],
  [
    [13, 10],
    [13, 4],
  ],
];

const DEFAULT_STARTS_9 = [
  [
    [1, 2],
    [1, 6],
  ],
  [
    [7, 2],
    [7, 6],
  ],
];

// Clean 180-degree rotationally symmetric cover layout shown while waiting for a match
const STANDBY_WALLS_15 = [
  [3, 3],
  [3, 4],
  [4, 3],
  [11, 11],
  [11, 10],
  [10, 11],
  [6, 2],
  [7, 2],
  [8, 12],
  [7, 12],
  [5, 6],
  [5, 7],
  [9, 8],
  [9, 7],
  [3, 10],
  [4, 10],
  [11, 4],
  [10, 4],
  [7, 5],
  [7, 9],
  [6, 11],
  [8, 3],
];

const LEGACY_WALLS_9 = [
  [4, 1],
  [4, 2],
  [4, 6],
  [4, 7],
  [2, 4],
  [6, 4],
];

const CLASS_DEFAULTS = {
  assault: { tank_class: "assault", class_label: "重甲突击", short_label: "重甲", max_hp: 6, fire_range: 5, fire_cooldown: 2 },
  sniper: { tank_class: "sniper", class_label: "远程狙击", short_label: "狙击", max_hp: 3, fire_range: 9, fire_cooldown: 3 },
};

function snapToCardinalYaw(dx, dz, fallback = 0) {
  if (!dx && !dz) return fallback;
  if (Math.abs(dx) >= Math.abs(dz)) {
    return dx > 0 ? Math.PI / 2 : -Math.PI / 2;
  }
  return dz > 0 ? 0 : Math.PI;
}

function facingToCardinalYaw(facing, fallback) {
  switch (String(facing || "").toLowerCase()) {
    case "up":
      return Math.PI;
    case "down":
      return 0;
    case "left":
      return -Math.PI / 2;
    case "right":
      return Math.PI / 2;
    default:
      return fallback;
  }
}

function normalizeBrickWalls(bricksInput, boardSize) {
  const result = [];
  const seen = new Set();
  const pushEntry = (x, y, hp) => {
    if (!Number.isInteger(x) || !Number.isInteger(y)) return;
    if (x < 0 || x >= boardSize || y < 0 || y >= boardSize) return;
    const cleanHp = Math.max(1, Number(hp ?? 2));
    const key = `${x},${y}`;
    if (seen.has(key)) return;
    seen.add(key);
    result.push([x, y, cleanHp]);
  };
  if (Array.isArray(bricksInput)) {
    for (const item of bricksInput) {
      if (Array.isArray(item) && item.length >= 2) {
        pushEntry(Number(item[0]), Number(item[1]), item[2] ?? 2);
      } else if (item && typeof item === "object") {
        pushEntry(Number(item.x), Number(item.y), item.hp ?? 2);
      }
    }
  } else if (bricksInput && typeof bricksInput === "object") {
    for (const [key, hp] of Object.entries(bricksInput)) {
      if (!key.includes(",")) continue;
      const [xs, ys] = key.split(",");
      pushEntry(Number(xs), Number(ys), hp);
    }
  }
  result.sort((a, b) => (a[0] !== b[0] ? a[0] - b[0] : a[1] - b[1]));
  return result;
}

function normalizePickups(pickupsInput, boardSize) {
  if (!Array.isArray(pickupsInput)) return [];
  const list = [];
  for (const item of pickupsInput) {
    let x;
    let y;
    let type = "repair";
    let ttl = 15;
    if (Array.isArray(item) && item.length >= 2) {
      x = Number(item[0]);
      y = Number(item[1]);
    } else if (item && typeof item === "object") {
      x = Number(item.x);
      y = Number(item.y);
      type = String(item.type || "repair");
      ttl = Number(item.ttl ?? 15);
    } else {
      continue;
    }
    if (!Number.isInteger(x) || !Number.isInteger(y)) continue;
    if (x < 0 || x >= boardSize || y < 0 || y >= boardSize) continue;
    list.push({ x, y, type, ttl });
  }
  return list;
}

function smoothAngle(current, target, amount) {
  const difference = Math.atan2(Math.sin(target - current), Math.cos(target - current));
  return current + difference * amount;
}

function makeMaterial(color, options = {}) {
  return new THREE.MeshStandardMaterial({
    color,
    roughness: options.roughness ?? 0.72,
    metalness: options.metalness ?? 0.08,
    emissive: options.emissive ?? 0x000000,
    emissiveIntensity: options.emissiveIntensity ?? 0,
    transparent: options.transparent ?? false,
    opacity: options.opacity ?? 1,
  });
}

function createBox(parent, geometry, material, position, options = {}) {
  const mesh = new THREE.Mesh(geometry, material);
  mesh.position.set(position[0], position[1], position[2]);
  mesh.castShadow = options.castShadow ?? true;
  mesh.receiveShadow = options.receiveShadow ?? true;
  if (options.rotation) {
    mesh.rotation.set(options.rotation[0], options.rotation[1], options.rotation[2]);
  }
  parent.add(mesh);
  return mesh;
}

function disposeObject(root, { preserveShared = true } = {}) {
  root.traverse((object) => {
    if (preserveShared && object.userData?.shared) return;
    if (object.isInstancedMesh && typeof object.dispose === "function") {
      object.dispose();
    }
    if (object.geometry && !(preserveShared && object.geometry.userData?.shared)) {
      object.geometry.dispose();
    }
    const materials = Array.isArray(object.material) ? object.material : object.material ? [object.material] : [];
    for (const mat of materials) {
      if (preserveShared && mat.userData?.shared) continue;
      if (mat.map && !(preserveShared && mat.map.userData?.shared)) {
        mat.map.dispose();
      }
      mat.dispose();
    }
  });
}

function clearGroup(group, options) {
  while (group.children.length > 0) {
    const child = group.children[group.children.length - 1];
    group.remove(child);
    disposeObject(child, options);
  }
}

function makeLabel(text, color, background, { width = 256, height = 96, fontSize = 42, scaleX = 0.58, scaleY = 0.22 } = {}) {
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const context = canvas.getContext("2d");
  context.clearRect(0, 0, canvas.width, canvas.height);
  context.fillStyle = background;
  context.beginPath();
  context.roundRect(8, 8, width - 16, height - 16, 20);
  context.fill();
  context.strokeStyle = `${color}70`;
  context.lineWidth = 4;
  context.stroke();
  context.fillStyle = color;
  context.font = `700 ${fontSize}px -apple-system, BlinkMacSystemFont, "SF Pro Text", "PingFang SC", "Noto Sans CJK SC", "WenQuanYi Micro Hei", sans-serif`;
  context.textAlign = "center";
  context.textBaseline = "middle";
  context.fillText(text, width / 2, height / 2 + 1);
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  const material = new THREE.SpriteMaterial({ map: texture, transparent: true, depthWrite: false });
  const sprite = new THREE.Sprite(material);
  sprite.scale.set(scaleX, scaleY, 1);
  return sprite;
}

function normalizeWalls(wallsInput, boardSize) {
  if (!Array.isArray(wallsInput)) return [];
  const seen = new Set();
  const pairs = [];
  for (const item of wallsInput) {
    let x;
    let y;
    if (Array.isArray(item) && item.length >= 2) {
      x = Number(item[0]);
      y = Number(item[1]);
    } else if (typeof item === "string" && item.includes(",")) {
      const parts = item.split(",");
      x = Number(parts[0]);
      y = Number(parts[1]);
    } else if (item && typeof item === "object") {
      x = Number(item.x);
      y = Number(item.y);
    } else {
      continue;
    }
    if (!Number.isInteger(x) || !Number.isInteger(y)) continue;
    if (x < 0 || x >= boardSize || y < 0 || y >= boardSize) continue;
    const key = `${x},${y}`;
    if (seen.has(key)) continue;
    seen.add(key);
    pairs.push([x, y]);
  }
  pairs.sort((a, b) => (a[0] !== b[0] ? a[0] - b[0] : a[1] - b[1]));
  return pairs;
}

function getSpawnCoords(boardSize) {
  if (boardSize === 9) return DEFAULT_STARTS_9;
  if (boardSize === 15) return DEFAULT_STARTS_15;
  const x0 = 1;
  const x1 = Math.max(2, boardSize - 2);
  const y0 = Math.max(1, Math.floor(boardSize * 0.28));
  const y1 = Math.min(boardSize - 2, boardSize - 1 - y0);
  return [
    [
      [x0, y0],
      [x0, y1],
    ],
    [
      [x1, y1],
      [x1, y0],
    ],
  ];
}

function buildArenaBoard(boardGroup, boardSize) {
  clearGroup(boardGroup, { preserveShared: false });
  const half = (boardSize - 1) / 2;

  const floorSpan = Math.max(54, boardSize * 3.6);
  const floor = createBox(
    boardGroup,
    new THREE.BoxGeometry(floorSpan, 0.25, floorSpan),
    makeMaterial(0x11171d, { roughness: 0.94 }),
    [0, -0.49, 0],
    { castShadow: false },
  );
  floor.receiveShadow = true;

  const padSpan = boardSize + 0.92;
  const outerPad = createBox(
    boardGroup,
    new THREE.BoxGeometry(padSpan, 0.38, padSpan),
    makeMaterial(0x212b34, { metalness: 0.22 }),
    [0, -0.18, 0],
  );
  outerPad.receiveShadow = true;

  const rimSpan = boardSize + 1.02;
  const rim = new THREE.Mesh(
    new THREE.BoxGeometry(rimSpan, 0.05, rimSpan),
    makeMaterial(0x4f6274, { emissive: 0x1b2b3a, emissiveIntensity: 0.36 }),
  );
  rim.position.y = 0.015;
  boardGroup.add(rim);

  const gridSpan = Math.max(48, boardSize * 3.2);
  const gridDivisions = Math.max(48, boardSize * 4);
  const grid = new THREE.GridHelper(gridSpan, gridDivisions, 0x263544, 0x18212b);
  grid.position.y = -0.355;
  grid.material.transparent = true;
  grid.material.opacity = 0.42;
  boardGroup.add(grid);

  // Instanced checkerboard tiles for silky performance on 15x15 (225 tiles -> 2 draw calls)
  const tileGeo = new THREE.BoxGeometry(0.94, 0.16, 0.94);
  const tileMatEven = makeMaterial(0x283643, { roughness: 0.86 });
  const tileMatOdd = makeMaterial(0x222e39, { roughness: 0.86 });
  const totalCells = boardSize * boardSize;
  const evenCount = Math.ceil(totalCells / 2);
  const oddCount = Math.floor(totalCells / 2);
  const evenMesh = new THREE.InstancedMesh(tileGeo, tileMatEven, evenCount);
  const oddMesh = new THREE.InstancedMesh(tileGeo, tileMatOdd, oddCount);
  evenMesh.receiveShadow = true;
  evenMesh.castShadow = false;
  oddMesh.receiveShadow = true;
  oddMesh.castShadow = false;

  const dummy = new THREE.Object3D();
  let evenIndex = 0;
  let oddIndex = 0;
  for (let row = 0; row < boardSize; row += 1) {
    for (let column = 0; column < boardSize; column += 1) {
      dummy.position.set(column - half, 0.1, row - half);
      dummy.rotation.set(0, 0, 0);
      dummy.scale.set(1, 1, 1);
      dummy.updateMatrix();
      if ((row + column) % 2 === 0) {
        evenMesh.setMatrixAt(evenIndex, dummy.matrix);
        evenIndex += 1;
      } else {
        oddMesh.setMatrixAt(oddIndex, dummy.matrix);
        oddIndex += 1;
      }
    }
  }
  evenMesh.instanceMatrix.needsUpdate = true;
  oddMesh.instanceMatrix.needsUpdate = true;
  boardGroup.add(evenMesh);
  boardGroup.add(oddMesh);

  // Subtle center tactical line & symmetry point marker
  const centerLine = new THREE.Mesh(
    new THREE.BoxGeometry(0.04, 0.012, boardSize - 0.3),
    new THREE.MeshBasicMaterial({ color: 0x4b6278, transparent: true, opacity: 0.28 }),
  );
  centerLine.position.set(0, 0.186, 0);
  boardGroup.add(centerLine);

  const centerRing = new THREE.Mesh(
    new THREE.RingGeometry(0.32, 0.39, 32),
    new THREE.MeshBasicMaterial({ color: 0x62809b, transparent: true, opacity: 0.35, side: THREE.DoubleSide }),
  );
  centerRing.rotation.x = -Math.PI / 2;
  centerRing.position.set(0, 0.188, 0);
  boardGroup.add(centerRing);

  // Subtle spawn pad indicators for each team's Assault & Sniper start tiles
  const spawns = getSpawnCoords(boardSize);
  for (let side = 0; side < 2; side += 1) {
    const color = TEAM_COLORS[side];
    for (let slot = 0; slot < 2; slot += 1) {
      const [sx, sy] = spawns[side][slot];
      const padRing = new THREE.Mesh(
        new THREE.RingGeometry(0.34, 0.42, slot === 0 ? 4 : 24),
        new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.46, side: THREE.DoubleSide }),
      );
      padRing.rotation.x = -Math.PI / 2;
      if (slot === 0) padRing.rotation.z = Math.PI / 4;
      padRing.position.set(sx - half, 0.188, sy - half);
      boardGroup.add(padRing);
    }
  }

  // Coordinate axis labels (A..O and 01..15)
  const labelOffset = half + 1.06;
  const xLabelScale = boardSize >= 13 ? [0.56, 0.22] : [0.58, 0.22];
  const zLabelScale = boardSize >= 13 ? [0.46, 0.19] : [0.44, 0.18];
  for (let index = 0; index < boardSize; index += 1) {
    const colChar = String.fromCharCode(65 + (index % 26));
    const xLabel = makeLabel(colChar, "#c7d6e6", "#18212add", {
      width: 192,
      height: 84,
      fontSize: 40,
      scaleX: xLabelScale[0],
      scaleY: xLabelScale[1],
    });
    xLabel.position.set(index - half, 0.04, labelOffset);
    boardGroup.add(xLabel);

    const zLabel = makeLabel(String(index + 1).padStart(2, "0"), "#c7d6e6", "#18212add", {
      width: 192,
      height: 84,
      fontSize: 38,
      scaleX: zLabelScale[0],
      scaleY: zLabelScale[1],
    });
    zLabel.position.set(-labelOffset, 0.04, index - half);
    boardGroup.add(zLabel);
  }

  // Team HQ markers at (0, half) and (boardSize - 1, half)
  for (const side of [0, 1]) {
    const color = TEAM_COLORS[side];
    const hqX = side === 0 ? -half : half;
    const base = new THREE.Group();
    base.position.set(hqX, 0.185, 0);
    boardGroup.add(base);

    const padMat = makeMaterial(side === 0 ? 0x1e5334 : 0x6f4116, { metalness: 0.26, roughness: 0.6 });
    const accentMat = makeMaterial(color, { emissive: color, emissiveIntensity: 0.45, roughness: 0.35 });
    createBox(base, new THREE.BoxGeometry(0.84, 0.045, 0.84), padMat, [0, 0.022, 0], { castShadow: false });
    createBox(base, new THREE.BoxGeometry(0.68, 0.02, 0.68), accentMat, [0, 0.048, 0], { castShadow: false });

    // Low corner pylons so tanks passing over (0, 7) / (14, 7) never clip awkwardly
    for (const px of [-0.36, 0.36]) {
      for (const pz of [-0.36, 0.36]) {
        createBox(base, new THREE.BoxGeometry(0.08, 0.12, 0.08), accentMat, [px, 0.08, pz], { castShadow: false });
      }
    }

    const ring = new THREE.Mesh(
      new THREE.TorusGeometry(0.56, 0.032, 8, 36),
      new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.82 }),
    );
    ring.rotation.x = Math.PI / 2;
    ring.position.y = 0.04;
    base.add(ring);

    const hqLabel = makeLabel(
      side === 0 ? "GREEN HQ" : "ORANGE HQ",
      side === 0 ? "#72e891" : "#ffc371",
      "#121a22e2",
      { width: 320, height: 96, fontSize: 38, scaleX: 1.18, scaleY: 0.36 },
    );
    hqLabel.position.set(side === 0 ? -0.18 : 0.18, 0.72, 0);
    base.add(hqLabel);
  }

  // Four corner watchtowers scaled to board rim
  const corner = half + 1.38;
  const postPoints = [
    [-corner, -corner],
    [corner, -corner],
    [-corner, corner],
    [corner, corner],
  ];
  const postMaterial = makeMaterial(0x26323e, { metalness: 0.48 });
  const lightMaterial = makeMaterial(0x7cb8ff, { emissive: 0x0a84ff, emissiveIntensity: 0.72 });
  for (const [px, pz] of postPoints) {
    const post = new THREE.Group();
    post.position.set(px, 0, pz);
    boardGroup.add(post);
    createBox(post, new THREE.BoxGeometry(0.2, 0.86, 0.2), postMaterial, [0, 0.43, 0]);
    createBox(post, new THREE.BoxGeometry(0.36, 0.16, 0.36), postMaterial, [0, 0.9, 0]);
    createBox(post, new THREE.BoxGeometry(0.13, 0.09, 0.13), lightMaterial, [0, 1.02, 0]);
  }
}

function createWallAssetPool() {
  const markShared = (res) => {
    res.userData = { ...(res.userData || {}), shared: true };
    return res;
  };
  return {
    geoBody: markShared(new THREE.BoxGeometry(0.8, 0.56, 0.78)),
    geoCap: markShared(new THREE.BoxGeometry(0.9, 0.09, 0.86)),
    geoStripe: markShared(new THREE.BoxGeometry(0.12, 0.025, 0.52)),
    geoBumper: markShared(new THREE.BoxGeometry(0.08, 0.14, 0.66)),
    geoLinkX: markShared(new THREE.BoxGeometry(0.28, 0.38, 0.56)),
    geoLinkZ: markShared(new THREE.BoxGeometry(0.56, 0.38, 0.28)),
    matConcreteA: markShared(makeMaterial(0x708090, { roughness: 0.88 })),
    matConcreteB: markShared(makeMaterial(0x647382, { roughness: 0.9 })),
    matDark: markShared(makeMaterial(0x374351, { metalness: 0.22, roughness: 0.68 })),
    matHazard: markShared(makeMaterial(0x95a5b5, { roughness: 0.7 })),
    // Destructible brick wall assets
    geoBrickFull: markShared(new THREE.BoxGeometry(0.82, 0.5, 0.82)),
    geoBrickBand: markShared(new THREE.BoxGeometry(0.84, 0.055, 0.84)),
    geoBrickCap: markShared(new THREE.BoxGeometry(0.86, 0.07, 0.86)),
    geoBrickCrackedA: markShared(new THREE.BoxGeometry(0.36, 0.34, 0.76)),
    geoBrickCrackedB: markShared(new THREE.BoxGeometry(0.34, 0.24, 0.68)),
    geoBrickCrackGlow: markShared(new THREE.BoxGeometry(0.08, 0.28, 0.66)),
    matBrickIntact: markShared(makeMaterial(0xb95c39, { roughness: 0.85, metalness: 0.04 })),
    matBrickMortar: markShared(makeMaterial(0x5b3022, { roughness: 0.92 })),
    matBrickCracked: markShared(makeMaterial(0x9d4329, { roughness: 0.9, emissive: 0x3b1208, emissiveIntensity: 0.28 })),
    matBrickCrackEdge: markShared(makeMaterial(0xff7d45, { emissive: 0xff5a22, emissiveIntensity: 0.55, roughness: 0.5 })),
    // Water / half-cover trench assets
    geoWaterRim: markShared(new THREE.BoxGeometry(0.94, 0.08, 0.94)),
    geoWaterSurface: markShared(new THREE.BoxGeometry(0.82, 0.04, 0.82)),
    matWaterRim: markShared(makeMaterial(0x1b3344, { roughness: 0.78, metalness: 0.12 })),
    matWaterSurface: markShared(
      makeMaterial(0x28b8eb, {
        roughness: 0.16,
        metalness: 0.12,
        emissive: 0x0c5b80,
        emissiveIntensity: 0.42,
        transparent: true,
        opacity: 0.76,
      }),
    ),
  };
}

function populateBrickWalls(bricksGroup, brickEntries, boardSize, wallAssets) {
  clearGroup(bricksGroup, { preserveShared: true });
  const half = (boardSize - 1) / 2;

  for (const [x, row, hp] of brickEntries) {
    const root = new THREE.Group();
    root.position.set(x - half, 0.18, row - half);
    bricksGroup.add(root);

    if (hp <= 1) {
      // Visually cracked & chipped masonry block at HP = 1
      const leftHalf = createBox(root, wallAssets.geoBrickCrackedA, wallAssets.matBrickCracked, [-0.2, 0.17, -0.02]);
      leftHalf.rotation.z = 0.06;
      const rightHalf = createBox(root, wallAssets.geoBrickCrackedB, wallAssets.matBrickCracked, [0.22, 0.12, 0.05]);
      rightHalf.rotation.z = -0.11;
      rightHalf.rotation.y = 0.09;
      createBox(root, wallAssets.geoBrickCrackGlow, wallAssets.matBrickCrackEdge, [0.01, 0.14, 0], {
        castShadow: false,
      });
    } else {
      // Intact warm terracotta masonry block (HP = 2)
      createBox(root, wallAssets.geoBrickFull, wallAssets.matBrickIntact, [0, 0.25, 0]);
      createBox(root, wallAssets.geoBrickBand, wallAssets.matBrickMortar, [0, 0.16, 0], { castShadow: false });
      createBox(root, wallAssets.geoBrickBand, wallAssets.matBrickMortar, [0, 0.34, 0], { castShadow: false });
      createBox(root, wallAssets.geoBrickCap, wallAssets.matBrickMortar, [0, 0.52, 0]);
    }
  }
}

function populateWaterTiles(waterGroup, waterPairs, boardSize, wallAssets) {
  clearGroup(waterGroup, { preserveShared: true });
  const half = (boardSize - 1) / 2;

  for (const [x, row] of waterPairs) {
    const root = new THREE.Group();
    root.position.set(x - half, 0.165, row - half);
    waterGroup.add(root);

    createBox(root, wallAssets.geoWaterRim, wallAssets.matWaterRim, [0, 0, 0], { castShadow: false });
    createBox(root, wallAssets.geoWaterSurface, wallAssets.matWaterSurface, [0, 0.035, 0], {
      castShadow: false,
      receiveShadow: false,
    });
  }
}

function populatePickups(pickupsGroup, pickups, boardSize) {
  clearGroup(pickupsGroup, { preserveShared: false });
  const half = (boardSize - 1) / 2;
  const crateMat = makeMaterial(0x1fa855, { emissive: 0x16803d, emissiveIntensity: 0.45, roughness: 0.32, metalness: 0.2 });
  const crossMat = new THREE.MeshBasicMaterial({ color: 0xeafff2 });
  const ringMat = new THREE.MeshBasicMaterial({ color: 0x34c759, transparent: true, opacity: 0.72, side: THREE.DoubleSide });

  for (const item of pickups) {
    const holder = new THREE.Group();
    holder.position.set(item.x - half, 0.19, item.y - half);
    pickupsGroup.add(holder);

    const floorRing = new THREE.Mesh(new THREE.RingGeometry(0.32, 0.42, 24), ringMat.clone());
    floorRing.rotation.x = -Math.PI / 2;
    floorRing.position.y = 0.015;
    holder.add(floorRing);

    const spinner = new THREE.Group();
    spinner.position.y = 0.34;
    holder.add(spinner);

    createBox(spinner, new THREE.BoxGeometry(0.42, 0.36, 0.42), crateMat.clone(), [0, 0, 0]);
    // Glowing '+' cross on top and sides
    createBox(spinner, new THREE.BoxGeometry(0.28, 0.05, 0.085), crossMat.clone(), [0, 0.19, 0], { castShadow: false });
    createBox(spinner, new THREE.BoxGeometry(0.085, 0.05, 0.28), crossMat.clone(), [0, 0.19, 0], { castShadow: false });
    createBox(spinner, new THREE.BoxGeometry(0.26, 0.08, 0.44), crossMat.clone(), [0, 0, 0], { castShadow: false });
    createBox(spinner, new THREE.BoxGeometry(0.08, 0.24, 0.44), crossMat.clone(), [0, 0, 0], { castShadow: false });
    createBox(spinner, new THREE.BoxGeometry(0.44, 0.08, 0.26), crossMat.clone(), [0, 0, 0], { castShadow: false });
    createBox(spinner, new THREE.BoxGeometry(0.44, 0.24, 0.08), crossMat.clone(), [0, 0, 0], { castShadow: false });

    holder.userData.spinner = spinner;
    holder.userData.floorRing = floorRing;
  }
  crateMat.dispose();
  crossMat.dispose();
  ringMat.dispose();
}

function buildKothZone(kothGroup) {
  clearGroup(kothGroup, { preserveShared: false });
  const span = 3.0;
  const barThickness = 0.085;
  const frameMat = new THREE.MeshBasicMaterial({ color: 0x5ac8fa, transparent: true, opacity: 0.72 });
  const fillMat = new THREE.MeshBasicMaterial({ color: 0x5ac8fa, transparent: true, opacity: 0.12, side: THREE.DoubleSide });

  const fill = new THREE.Mesh(new THREE.PlaneGeometry(span - 0.08, span - 0.08), fillMat);
  fill.rotation.x = -Math.PI / 2;
  fill.position.y = 0.192;
  kothGroup.add(fill);

  const halfSpan = span / 2;
  const bars = [
    createBox(kothGroup, new THREE.BoxGeometry(span, 0.025, barThickness), frameMat, [0, 0.198, -halfSpan], { castShadow: false, receiveShadow: false }),
    createBox(kothGroup, new THREE.BoxGeometry(span, 0.025, barThickness), frameMat, [0, 0.198, halfSpan], { castShadow: false, receiveShadow: false }),
    createBox(kothGroup, new THREE.BoxGeometry(barThickness, 0.025, span), frameMat, [-halfSpan, 0.198, 0], { castShadow: false, receiveShadow: false }),
    createBox(kothGroup, new THREE.BoxGeometry(barThickness, 0.025, span), frameMat, [halfSpan, 0.198, 0], { castShadow: false, receiveShadow: false }),
  ];

  kothGroup.userData.frameMat = frameMat;
  kothGroup.userData.fillMat = fillMat;
  kothGroup.userData.bars = bars;
  kothGroup.visible = false;
}

function populateHazardZone(hazardGroup, hazardRing, boardSize) {
  clearGroup(hazardGroup, { preserveShared: false });
  if (!hazardRing || hazardRing <= 0) {
    hazardGroup.visible = false;
    return;
  }
  const half = (boardSize - 1) / 2;
  const safeMin = hazardRing;
  const safeMax = boardSize - 1 - hazardRing;
  const dangerCoords = [];
  for (let x = 0; x < boardSize; x += 1) {
    for (let y = 0; y < boardSize; y += 1) {
      if (x < safeMin || x > safeMax || y < safeMin || y > safeMax) {
        dangerCoords.push([x, y]);
      }
    }
  }
  if (!dangerCoords.length) {
    hazardGroup.visible = false;
    return;
  }

  const tileGeo = new THREE.BoxGeometry(0.92, 0.04, 0.92);
  const tileMat = new THREE.MeshBasicMaterial({ color: 0xff3b30, transparent: true, opacity: 0.32 });
  const instanced = new THREE.InstancedMesh(tileGeo, tileMat, dangerCoords.length);
  const dummy = new THREE.Object3D();
  dangerCoords.forEach(([x, y], idx) => {
    dummy.position.set(x - half, 0.2, y - half);
    dummy.updateMatrix();
    instanced.setMatrixAt(idx, dummy.matrix);
  });
  instanced.instanceMatrix.needsUpdate = true;
  hazardGroup.add(instanced);

  // Glowing perimeter boundary around safe zone
  const safeSpan = Math.max(1, safeMax - safeMin + 1);
  const borderMat = new THREE.MeshBasicMaterial({ color: 0xff5449, transparent: true, opacity: 0.85 });
  const bHalf = safeSpan / 2;
  const bThick = 0.09;
  createBox(hazardGroup, new THREE.BoxGeometry(safeSpan + bThick, 0.05, bThick), borderMat, [0, 0.22, -bHalf], { castShadow: false, receiveShadow: false });
  createBox(hazardGroup, new THREE.BoxGeometry(safeSpan + bThick, 0.05, bThick), borderMat, [0, 0.22, bHalf], { castShadow: false, receiveShadow: false });
  createBox(hazardGroup, new THREE.BoxGeometry(bThick, 0.05, safeSpan + bThick), borderMat, [-bHalf, 0.22, 0], { castShadow: false, receiveShadow: false });
  createBox(hazardGroup, new THREE.BoxGeometry(bThick, 0.05, safeSpan + bThick), borderMat, [bHalf, 0.22, 0], { castShadow: false, receiveShadow: false });

  hazardGroup.userData.tileMat = tileMat;
  hazardGroup.userData.borderMat = borderMat;
  hazardGroup.visible = true;
}

function createFloatingText(world, position, text, color, effects, { big = false, bg = "#111820dd" } = {}) {
  const sprite = makeLabel(text, color, bg, {
    width: big ? 360 : 280,
    height: big ? 104 : 88,
    fontSize: big ? 44 : 38,
    scaleX: big ? 1.38 : 1.02,
    scaleY: big ? 0.4 : 0.32,
  });
  sprite.position.copy(position);
  sprite.position.y += big ? 1.55 : 1.28;
  world.add(sprite);
  effects.push({
    type: "popup",
    sprite,
    startY: sprite.position.y,
    rise: big ? 0.95 : 0.72,
    elapsed: 0,
    duration: big ? 1.25 : 1.0,
  });
}

function populateWalls(wallsGroup, wallPairs, boardSize, wallAssets) {
  clearGroup(wallsGroup, { preserveShared: true });
  const half = (boardSize - 1) / 2;
  const wallSet = new Set(wallPairs.map(([x, y]) => `${x},${y}`));

  wallPairs.forEach(([x, row], index) => {
    const root = new THREE.Group();
    root.position.set(x - half, 0.18, row - half);
    wallsGroup.add(root);

    const concrete = (x + row + index) % 2 === 0 ? wallAssets.matConcreteA : wallAssets.matConcreteB;
    const rotated = (x + row) % 2 === 1;

    const core = new THREE.Group();
    core.rotation.y = rotated ? Math.PI / 2 : 0;
    root.add(core);

    createBox(core, wallAssets.geoBody, concrete, [0, 0.28, 0]);
    createBox(core, wallAssets.geoCap, wallAssets.matDark, [0, 0.59, 0]);
    createBox(core, wallAssets.geoStripe, wallAssets.matHazard, [-0.24, 0.645, 0]);
    createBox(core, wallAssets.geoStripe, wallAssets.matHazard, [0.24, 0.645, 0]);
    createBox(core, wallAssets.geoBumper, wallAssets.matDark, [-0.42, 0.18, 0]);
    createBox(core, wallAssets.geoBumper, wallAssets.matDark, [0.42, 0.18, 0]);

    // Connect adjacent cover blocks into cohesive fortified cover walls
    if (wallSet.has(`${x + 1},${row}`)) {
      createBox(root, wallAssets.geoLinkX, wallAssets.matDark, [0.5, 0.26, 0]);
    }
    if (wallSet.has(`${x},${row + 1}`)) {
      createBox(root, wallAssets.geoLinkZ, wallAssets.matDark, [0, 0.26, 0.5]);
    }
  });
}

function buildHealthRail(healthGroup, maxHp, highlightColor) {
  clearGroup(healthGroup, { preserveShared: false });
  const count = Math.max(1, Math.min(8, Number(maxHp || 3)));
  const railWidth = Math.max(0.56, count * 0.155 + 0.1);
  const rail = createBox(
    healthGroup,
    new THREE.BoxGeometry(railWidth, 0.048, 0.075),
    makeMaterial(0x141d25, { roughness: 0.7 }),
    [0, 0, 0],
    { castShadow: false, receiveShadow: false },
  );
  rail.castShadow = false;

  const segWidth = (railWidth - 0.08 - (count - 1) * 0.032) / count;
  const step = segWidth + 0.032;
  const startX = -((count - 1) * step) / 2;
  const segments = [];

  for (let index = 0; index < count; index += 1) {
    const mat = makeMaterial(highlightColor, { emissive: highlightColor, emissiveIntensity: 0.28, roughness: 0.4 });
    const segment = createBox(
      healthGroup,
      new THREE.BoxGeometry(segWidth, 0.06, 0.09),
      mat,
      [startX + index * step, 0.015, 0],
      { castShadow: false, receiveShadow: false },
    );
    segments.push(segment);
  }
  return segments;
}

function createTank(side, slot, tankClass, world) {
  const isSniper = tankClass === "sniper";
  const classInfo = isSniper ? CLASS_DEFAULTS.sniper : CLASS_DEFAULTS.assault;
  const teamColor = TEAM_COLORS[side];
  const hullColor = side === 0 ? (isSniper ? 0x267e47 : 0x2f8f4e) : isSniper ? 0xb85f19 : 0xc96d1e;
  const turretColor = side === 0 ? (isSniper ? 0x38b862 : 0x40cf6a) : isSniper ? 0xe68425 : 0xf4932f;
  const highlightColor = side === 0 ? 0x8ef0a7 : 0xffd085;
  const darkColor = side === 0 ? 0x1b5430 : 0x763b14;

  const trackMaterial = makeMaterial(0x161d24, { roughness: 0.92 });
  const wheelMaterial = makeMaterial(0x313d48, { metalness: 0.26 });
  const hullMaterial = makeMaterial(hullColor, { roughness: 0.54, metalness: 0.2 });
  const turretMaterial = makeMaterial(turretColor, { roughness: 0.48, metalness: 0.18 });
  const trimMaterial = makeMaterial(highlightColor, { roughness: 0.42, metalness: 0.28 });
  const darkMaterial = makeMaterial(darkColor, { metalness: 0.18, roughness: 0.62 });
  const armorPlateMaterial = makeMaterial(side === 0 ? 0x234c34 : 0x5c371a, { roughness: 0.6, metalness: 0.34 });
  const opticMaterial = makeMaterial(0x88ebff, { emissive: 0x35c9ff, emissiveIntensity: 0.85, roughness: 0.2, metalness: 0.3 });

  const root = new THREE.Group();
  root.visible = false;
  root.userData = {
    currentHp: classInfo.max_hp,
    driveDistance: 0,
    targetYaw: side === 0 ? Math.PI / 2 : -Math.PI / 2,
    hitFlash: 0,
    recoil: 0,
  };
  world.add(root);

  const wheels = [];
  const turret = new THREE.Group();
  const cannon = new THREE.Group();
  let cannonRestZ = 0.14;

  if (!isSniper) {
    // ==================== HEAVY ASSAULT (重甲突击) ====================
    // Broad tracks, side reactive armor skirts, boxy heavy turret, twin thick shorter barrels
    for (const sideOffset of [-1, 1]) {
      createBox(root, new THREE.BoxGeometry(0.3, 0.32, 1.02), trackMaterial, [sideOffset * 0.37, 0.18, 0]);
      // Side armored skirts
      createBox(root, new THREE.BoxGeometry(0.06, 0.2, 0.92), armorPlateMaterial, [sideOffset * 0.51, 0.27, 0]);
      createBox(root, new THREE.BoxGeometry(0.03, 0.05, 0.72), trimMaterial, [sideOffset * 0.545, 0.3, 0.02]);
      for (const zOff of [-0.34, -0.11, 0.11, 0.34]) {
        const wheel = new THREE.Mesh(new THREE.CylinderGeometry(0.115, 0.115, 0.09, 8), wheelMaterial);
        wheel.rotation.z = Math.PI / 2;
        wheel.position.set(sideOffset * 0.41, 0.17, zOff);
        wheel.castShadow = true;
        root.add(wheel);
        wheels.push(wheel);
      }
    }

    // Heavy broad armored chassis
    createBox(root, new THREE.BoxGeometry(0.7, 0.27, 0.9), hullMaterial, [0, 0.35, 0.0]);
    createBox(root, new THREE.BoxGeometry(0.62, 0.16, 0.62), darkMaterial, [0, 0.54, 0.05]);
    const frontGlacis = createBox(root, new THREE.BoxGeometry(0.62, 0.13, 0.14), trimMaterial, [0, 0.44, 0.44]);
    frontGlacis.rotation.x = -0.28;
    // Rear engine block
    createBox(root, new THREE.BoxGeometry(0.56, 0.11, 0.18), armorPlateMaterial, [0, 0.52, -0.34]);

    // Heavy wide turret
    turret.position.set(0, 0.66, 0.02);
    root.add(turret);

    const turretRing = new THREE.Mesh(new THREE.CylinderGeometry(0.3, 0.33, 0.11, 10), darkMaterial);
    turretRing.castShadow = true;
    turret.add(turretRing);

    const turretBody = createBox(turret, new THREE.BoxGeometry(0.54, 0.23, 0.48), turretMaterial, [0, 0.14, -0.02]);
    turretBody.castShadow = true;
    // Angled armored turret cheek plates
    for (const s of [-1, 1]) {
      const cheek = createBox(turret, new THREE.BoxGeometry(0.08, 0.19, 0.38), armorPlateMaterial, [s * 0.29, 0.14, -0.02]);
      cheek.rotation.z = -s * 0.16;
    }
    createBox(turret, new THREE.BoxGeometry(0.38, 0.055, 0.28), trimMaterial, [0, 0.275, -0.05]);
    const cupola = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.125, 0.07, 8), darkMaterial);
    cupola.position.set(-0.08, 0.3, -0.1);
    turret.add(cupola);

    // Twin thick shorter heavy assault cannon barrels
    cannonRestZ = 0.18;
    cannon.position.set(0, 0.14, cannonRestZ);
    turret.add(cannon);
    createBox(cannon, new THREE.BoxGeometry(0.36, 0.15, 0.16), darkMaterial, [0, 0, 0.05]);
    for (const bx of [-0.095, 0.095]) {
      const barrel = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.065, 0.44, 10), trimMaterial);
      barrel.rotation.x = Math.PI / 2;
      barrel.position.set(bx, 0, 0.31);
      barrel.castShadow = true;
      cannon.add(barrel);

      const muzzle = new THREE.Mesh(new THREE.CylinderGeometry(0.072, 0.055, 0.11, 10), darkMaterial);
      muzzle.rotation.x = Math.PI / 2;
      muzzle.position.set(bx, 0, 0.54);
      cannon.add(muzzle);
    }
  } else {
    // ==================== LONG-RANGE SNIPER (远程狙击) ====================
    // Sleek narrow chassis, compact angular turret, distinctly long slender barrel + range-finder optic & antenna
    for (const sideOffset of [-1, 1]) {
      createBox(root, new THREE.BoxGeometry(0.21, 0.25, 0.88), trackMaterial, [sideOffset * 0.3, 0.16, -0.02]);
      for (const zOff of [-0.3, -0.1, 0.1, 0.3]) {
        const wheel = new THREE.Mesh(new THREE.CylinderGeometry(0.092, 0.092, 0.075, 8), wheelMaterial);
        wheel.rotation.z = Math.PI / 2;
        wheel.position.set(sideOffset * 0.33, 0.15, zOff - 0.02);
        wheel.castShadow = true;
        root.add(wheel);
        wheels.push(wheel);
      }
    }

    // Streamlined lightweight hull
    createBox(root, new THREE.BoxGeometry(0.48, 0.2, 0.82), hullMaterial, [0, 0.29, -0.02]);
    const nose = createBox(root, new THREE.BoxGeometry(0.4, 0.09, 0.16), trimMaterial, [0, 0.33, 0.38]);
    nose.rotation.x = -0.32;
    createBox(root, new THREE.BoxGeometry(0.42, 0.11, 0.46), darkMaterial, [0, 0.44, -0.05]);
    // Rear stabilizer deck fins
    for (const s of [-1, 1]) {
      createBox(root, new THREE.BoxGeometry(0.05, 0.1, 0.2), trimMaterial, [s * 0.22, 0.43, -0.35]);
    }

    // Sleek compact rear-set sniper turret
    turret.position.set(0, 0.55, -0.04);
    root.add(turret);

    const turretRing = new THREE.Mesh(new THREE.CylinderGeometry(0.2, 0.23, 0.09, 10), darkMaterial);
    turretRing.castShadow = true;
    turret.add(turretRing);

    createBox(turret, new THREE.BoxGeometry(0.34, 0.18, 0.42), turretMaterial, [0, 0.12, -0.03]);
    createBox(turret, new THREE.BoxGeometry(0.24, 0.045, 0.26), trimMaterial, [0, 0.225, -0.06]);

    // Range-finder / laser optic pod on right side of turret
    createBox(turret, new THREE.BoxGeometry(0.11, 0.11, 0.24), darkMaterial, [0.22, 0.14, 0.04]);
    createBox(turret, new THREE.BoxGeometry(0.075, 0.075, 0.04), opticMaterial, [0.22, 0.14, 0.165], { castShadow: false });

    // Tall thin comms / range-telemetry whip antenna on rear-left
    const antenna = new THREE.Mesh(new THREE.CylinderGeometry(0.011, 0.016, 0.52, 6), trimMaterial);
    antenna.position.set(-0.15, 0.42, -0.18);
    turret.add(antenna);
    const antennaTip = new THREE.Mesh(new THREE.SphereGeometry(0.028, 6, 6), opticMaterial);
    antennaTip.position.set(-0.15, 0.69, -0.18);
    turret.add(antennaTip);

    // Distinctly long slender sniper cannon barrel with shroud & slotted brake
    cannonRestZ = 0.14;
    cannon.position.set(0, 0.13, cannonRestZ);
    turret.add(cannon);

    createBox(cannon, new THREE.BoxGeometry(0.12, 0.11, 0.28), darkMaterial, [0, 0, 0.12]);
    const barrel = new THREE.Mesh(new THREE.CylinderGeometry(0.026, 0.042, 0.94, 10), trimMaterial);
    barrel.rotation.x = Math.PI / 2;
    barrel.position.set(0, 0, 0.62);
    barrel.castShadow = true;
    cannon.add(barrel);

    // Mid-barrel thermal sleeve
    const sleeve = new THREE.Mesh(new THREE.CylinderGeometry(0.046, 0.048, 0.22, 8), darkMaterial);
    sleeve.rotation.x = Math.PI / 2;
    sleeve.position.set(0, 0, 0.34);
    cannon.add(sleeve);

    // Slotted sniper muzzle brake at the very tip
    const muzzle = new THREE.Mesh(new THREE.BoxGeometry(0.095, 0.068, 0.14), darkMaterial);
    muzzle.position.set(0, 0, 1.11);
    cannon.add(muzzle);
  }

  // Dynamic overhead HP rail + compact ammo ready pip
  const healthGroup = new THREE.Group();
  healthGroup.position.set(0, isSniper ? 1.05 : 1.16, 0);
  root.add(healthGroup);
  const healthSegments = buildHealthRail(healthGroup, classInfo.max_hp, highlightColor);

  const ammoPipMat = makeMaterial(0xffd60a, { emissive: 0xffd60a, emissiveIntensity: 0.8, roughness: 0.25 });
  const ammoPip = new THREE.Mesh(new THREE.OctahedronGeometry(0.085, 0), ammoPipMat);
  ammoPip.position.set(-0.56, isSniper ? 1.06 : 1.17, 0);
  root.add(ammoPip);

  // Guard Shield energy dome + floor halo (visible when tank.guarded === true)
  const shieldGroup = new THREE.Group();
  shieldGroup.visible = false;
  const shieldDomeMat = new THREE.MeshBasicMaterial({
    color: 0x4ac8ff,
    transparent: true,
    opacity: 0.26,
    side: THREE.DoubleSide,
    depthWrite: false,
  });
  const shieldDome = new THREE.Mesh(
    new THREE.SphereGeometry(isSniper ? 0.64 : 0.72, 16, 12, 0, Math.PI * 2, 0, Math.PI * 0.56),
    shieldDomeMat,
  );
  shieldDome.position.y = 0.16;
  shieldGroup.add(shieldDome);
  const shieldRingMat = new THREE.MeshBasicMaterial({
    color: 0x64d2ff,
    transparent: true,
    opacity: 0.82,
    side: THREE.DoubleSide,
    depthWrite: false,
  });
  const shieldRing = new THREE.Mesh(new THREE.TorusGeometry(isSniper ? 0.62 : 0.7, 0.034, 8, 32), shieldRingMat);
  shieldRing.rotation.x = Math.PI / 2;
  shieldRing.position.y = 0.2;
  shieldGroup.add(shieldRing);
  root.add(shieldGroup);

  // Class + slot label pill
  const tagText = `${slot === 0 ? "01" : "02"} ${classInfo.short_label}`;
  const tag = makeLabel(tagText, side === 0 ? "#8ef0a7" : "#ffd28a", "#121a22e4", {
    width: 288,
    height: 92,
    fontSize: 40,
    scaleX: 0.92,
    scaleY: 0.29,
  });
  tag.position.set(0, isSniper ? 1.35 : 1.46, 0);
  root.add(tag);

  return {
    root,
    turret,
    cannon,
    cannonRestZ,
    wheels,
    healthGroup,
    healthSegments,
    ammoPip,
    ammoPipMat,
    shieldGroup,
    shieldDomeMat,
    shieldRingMat,
    maxHp: classInfo.max_hp,
    highlightColor,
    flashMaterials: [hullMaterial, turretMaterial],
    side,
    slot,
    tankClass: classInfo.tank_class,
    teamColor,
    previous: null,
  };
}

function addWreck(world, x, z, side, tankClass) {
  const wreck = new THREE.Group();
  wreck.position.set(x, 0.13, z);
  wreck.rotation.y = ((x * 7 + z * 13) % 6) * 0.52;
  world.add(wreck);
  const scale = tankClass === "sniper" ? 0.86 : 1.06;
  const metal = makeMaterial(0x28313a, { roughness: 0.94, metalness: 0.16 });
  const ember = makeMaterial(side === 0 ? 0x3b6948 : 0x7a4e26, { emissive: 0x351910, emissiveIntensity: 0.28 });
  createBox(wreck, new THREE.BoxGeometry(0.66 * scale, 0.18, 0.72 * scale), metal, [0, 0.12, 0]);
  createBox(wreck, new THREE.BoxGeometry(0.33 * scale, 0.16, 0.38 * scale), ember, [0.06, 0.27, -0.02], {
    rotation: [0.2, 0, 0.3],
  });
  createBox(wreck, new THREE.BoxGeometry(0.07, 0.28, tankClass === "sniper" ? 0.68 : 0.44), metal, [-0.22, 0.16, 0.08], {
    rotation: [0.1, 0, -0.7],
  });
  return wreck;
}

function makeStandbyArena() {
  const tanks = [];
  for (let side = 0; side < 2; side += 1) {
    for (let slot = 0; slot < 2; slot += 1) {
      const [x, y] = DEFAULT_STARTS_15[side][slot];
      const cls = slot === 0 ? CLASS_DEFAULTS.assault : CLASS_DEFAULTS.sniper;
      tanks.push({
        id: `${side}-${slot}`,
        side,
        slot,
        tank_class: cls.tank_class,
        class_label: cls.class_label,
        x,
        y,
        hp: cls.max_hp,
        max_hp: cls.max_hp,
        cooldown: 0,
        ammo: 1,
        max_ammo: 1,
        ammo_ready: true,
        reload_max: Math.max(1, cls.fire_cooldown - 1),
        fire_cooldown: cls.fire_cooldown,
        fire_range: cls.fire_range,
        alive: true,
        team: side === 0 ? "绿方待命" : "橙方待命",
      });
    }
  }
  return {
    board_size: DEFAULT_BOARD_SIZE,
    max_ticks: 120,
    walls: STANDBY_WALLS_15,
    tanks,
    events: [],
    shots: [],
    tick: 0,
    seed: "STANDBY",
    score: [0, 0],
    home_side: 0,
  };
}

function createHitEffect(world, position, color, effects, { heavy = false } = {}) {
  const group = new THREE.Group();
  group.position.copy(position);
  world.add(group);
  const scale = heavy ? 1.3 : 1.0;
  const core = new THREE.Mesh(
    new THREE.IcosahedronGeometry(0.2 * scale, 1),
    new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.95 }),
  );
  core.position.y = 0.54;
  group.add(core);
  const ring = new THREE.Mesh(
    new THREE.TorusGeometry(0.28 * scale, 0.036, 6, 22),
    new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.82 }),
  );
  ring.rotation.x = Math.PI / 2;
  ring.position.y = 0.14;
  group.add(ring);

  const sparks = [];
  const sparkCount = heavy ? 10 : 7;
  for (let index = 0; index < sparkCount; index += 1) {
    const angle = (Math.PI * 2 * index) / sparkCount;
    const spark = new THREE.Mesh(
      new THREE.IcosahedronGeometry(0.058 * scale, 0),
      new THREE.MeshBasicMaterial({ color: index % 2 ? 0xffd57e : color, transparent: true }),
    );
    spark.position.set(0, 0.5, 0);
    group.add(spark);
    sparks.push({
      mesh: spark,
      velocity: new THREE.Vector3(Math.cos(angle), 0.85 + Math.random() * 0.65, Math.sin(angle)).multiplyScalar(1.5 * scale),
    });
  }
  effects.push({ type: "impact", group, core, ring, sparks, elapsed: 0, duration: heavy ? 0.85 : 0.72 });
}

function createShot(world, from, to, color, effects, { isSniper = false, isCrit = false, paused = false } = {}) {
  const start = from.clone();
  start.y += isSniper ? 0.72 : 0.82;
  const end = to.clone();
  end.y += 0.5;
  const distance = start.distanceTo(end);

  const positions = new Float32Array(6);
  positions[0] = start.x;
  positions[1] = start.y;
  positions[2] = start.z;
  positions[3] = paused ? end.x : start.x;
  positions[4] = paused ? end.y : start.y;
  positions[5] = paused ? end.z : start.z;
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.BufferAttribute(positions, 3));
  const lineColor = isCrit ? 0xff453a : isSniper ? 0xb4f3ff : color;
  const line = new THREE.Line(
    geometry,
    new THREE.LineBasicMaterial({
      color: lineColor,
      transparent: true,
      opacity: 0.95,
    }),
  );
  world.add(line);

  const shellGeo = isSniper
    ? new THREE.CylinderGeometry(isCrit ? 0.048 : 0.032, isCrit ? 0.048 : 0.032, isCrit ? 0.58 : 0.42, 6)
    : new THREE.SphereGeometry(0.09, 8, 6);
  const shell = new THREE.Mesh(
    shellGeo,
    new THREE.MeshBasicMaterial({ color: isCrit ? 0xffd60a : isSniper ? 0xe0fbff : 0xffe0a1 }),
  );
  if (isSniper) {
    const dir = end.clone().sub(start).normalize();
    shell.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir);
  }
  shell.position.copy(paused ? start.clone().lerp(end, 0.72) : start);
  world.add(shell);

  const duration = isSniper
    ? Math.min(0.4, 0.18 + distance * 0.022)
    : Math.min(0.36, 0.2 + distance * 0.024);

  effects.push({ type: "shot", line, geometry, shell, start, end, elapsed: paused ? duration * 0.5 : 0, duration });
}

function hasClearShotLine(fx, fy, tx, ty, fireRange, opaqueWallSet, blockTankSet = null) {
  if (fx !== tx && fy !== ty) return false;
  const dist = Math.abs(tx - fx) + Math.abs(ty - fy);
  if (dist <= 0 || dist > fireRange) return false;
  const stepX = Math.sign(tx - fx);
  const stepY = Math.sign(ty - fy);
  for (let cx = fx + stepX, cy = fy + stepY; cx !== tx || cy !== ty; cx += stepX, cy += stepY) {
    const key = `${cx},${cy}`;
    if (opaqueWallSet.has(key)) return false;
    if (blockTankSet && blockTankSet.has(key)) return false;
  }
  return true;
}

function buildTacticalOverlay(tacticalGroup, snapshots, boardSize, opaqueWallSet) {
  clearGroup(tacticalGroup, { preserveShared: false });
  const half = (boardSize - 1) / 2;
  const aliveTanks = snapshots.filter((t) => t.alive);
  const tankByCoord = new Map(aliveTanks.map((t) => [`${t.x},${t.y}`, t]));
  const threatenedCoords = new Set();

  const dirs = [
    [1, 0],
    [-1, 0],
    [0, 1],
    [0, -1],
  ];

  for (const tank of aliveTanks) {
    const isSniper = tank.tank_class === "sniper" || (tank.tank_class == null && tank.slot === 1);
    const fireRange = Number(tank.fire_range ?? (isSniper ? CLASS_DEFAULTS.sniper.fire_range : CLASS_DEFAULTS.assault.fire_range));
    const ammoReady = tank.ammo_ready !== undefined ? Boolean(tank.ammo_ready) : Number(tank.cooldown ?? 0) === 0;
    const baseColor = TEAM_COLORS[tank.side] ?? 0x34c759;

    for (const [dx, dy] of dirs) {
      let endX = tank.x;
      let endY = tank.y;
      let hitEnemy = null;

      for (let step = 1; step <= fireRange; step += 1) {
        const cx = tank.x + dx * step;
        const cy = tank.y + dy * step;
        if (cx < 0 || cx >= boardSize || cy < 0 || cy >= boardSize) break;
        const key = `${cx},${cy}`;
        if (opaqueWallSet.has(key)) break;
        endX = cx;
        endY = cy;
        const occupant = tankByCoord.get(key);
        if (occupant && occupant.side !== tank.side) {
          hitEnemy = occupant;
          break;
        }
      }

      if (endX === tank.x && endY === tank.y) continue;

      const isDangerRay = Boolean(hitEnemy && ammoReady);
      const len = Math.abs(endX - tank.x) + Math.abs(endY - tank.y);
      const midX = (tank.x + endX) / 2 - half;
      const midZ = (tank.y + endY) / 2 - half;
      const horizontal = dx !== 0;

      const rayWidth = isDangerRay ? 0.1 : ammoReady ? 0.055 : 0.036;
      const rayGeo = new THREE.BoxGeometry(horizontal ? len : rayWidth, 0.014, horizontal ? rayWidth : len);
      const rayMat = new THREE.MeshBasicMaterial({
        color: isDangerRay ? 0xff453a : baseColor,
        transparent: true,
        opacity: isDangerRay ? 0.85 : ammoReady ? 0.44 : 0.18,
      });
      createBox(tacticalGroup, rayGeo, rayMat, [midX, isDangerRay ? 0.24 : 0.215, midZ], {
        castShadow: false,
        receiveShadow: false,
      });

      if (isDangerRay && hitEnemy) {
        threatenedCoords.add(`${hitEnemy.x},${hitEnemy.y}`);
      }
    }
  }

  for (const key of threatenedCoords) {
    const [tx, ty] = key.split(",").map(Number);
    const ring = new THREE.Mesh(
      new THREE.RingGeometry(0.46, 0.58, 28),
      new THREE.MeshBasicMaterial({ color: 0xff453a, transparent: true, opacity: 0.86, side: THREE.DoubleSide }),
    );
    ring.rotation.x = -Math.PI / 2;
    ring.position.set(tx - half, 0.23, ty - half);
    tacticalGroup.add(ring);
  }
}

function extractShotEndpoints(shot) {
  if (
    shot.from_x !== undefined &&
    shot.from_y !== undefined &&
    shot.to_x !== undefined &&
    shot.to_y !== undefined
  ) {
    return {
      fx: Number(shot.from_x),
      fy: Number(shot.from_y),
      tx: Number(shot.to_x),
      ty: Number(shot.to_y),
    };
  }
  if (Array.isArray(shot.from) && Array.isArray(shot.to)) {
    return {
      fx: Number(shot.from[0]),
      fy: Number(shot.from[1]),
      tx: Number(shot.to[0]),
      ty: Number(shot.to[1]),
    };
  }
  return null;
}

export function createBattleScene(stage) {
  const canvas = stage.querySelector("#arena-canvas");
  const loading = stage.querySelector("#scene-loading");
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: false, powerPreference: "high-performance" });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.18;

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x11161c);
  scene.fog = new THREE.Fog(0x11161c, 32, 72);

  const camera = new THREE.OrthographicCamera(-12, 12, 12, -12, 0.1, 130);
  const initialTarget = new THREE.Vector3(0, 0, -0.95);
  const initialCameraPosition = new THREE.Vector3(0, 26, 13.8);
  camera.position.copy(initialCameraPosition);
  camera.lookAt(initialTarget);

  const controls = new OrbitControls(camera, canvas);
  controls.target.copy(initialTarget);
  controls.enableDamping = true;
  controls.dampingFactor = 0.075;
  controls.enablePan = false;
  controls.minPolarAngle = 0.42;
  controls.maxPolarAngle = 0.98;
  controls.minZoom = 0.72;
  controls.maxZoom = 2.4;
  controls.zoomSpeed = 0.75;
  controls.rotateSpeed = 0.55;
  controls.saveState();

  scene.add(new THREE.HemisphereLight(0xdce8f5, 0x1e2833, 2.05));
  const sun = new THREE.DirectionalLight(0xfff4e0, 3.25);
  sun.position.set(-11, 25, 14);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  sun.shadow.camera.left = -14;
  sun.shadow.camera.right = 14;
  sun.shadow.camera.top = 14;
  sun.shadow.camera.bottom = -14;
  sun.shadow.camera.near = 2;
  sun.shadow.camera.far = 70;
  sun.shadow.bias = -0.0003;
  scene.add(sun);

  const fill = new THREE.DirectionalLight(0x74a9d8, 0.9);
  fill.position.set(14, 11, -13);
  scene.add(fill);

  const boardGroup = new THREE.Group();
  const wallsGroup = new THREE.Group();
  const bricksGroup = new THREE.Group();
  const waterGroup = new THREE.Group();
  const kothGroup = new THREE.Group();
  const hazardGroup = new THREE.Group();
  const pickupsGroup = new THREE.Group();
  const tacticalGroup = new THREE.Group();
  scene.add(boardGroup);
  scene.add(wallsGroup);
  scene.add(bricksGroup);
  scene.add(waterGroup);
  scene.add(kothGroup);
  scene.add(hazardGroup);
  scene.add(pickupsGroup);
  scene.add(tacticalGroup);

  buildKothZone(kothGroup);

  const wallAssets = createWallAssetPool();
  let currentBoardSize = DEFAULT_BOARD_SIZE;
  let halfBoard = (DEFAULT_BOARD_SIZE - 1) / 2;
  let currentWallsKey = "";
  let currentBricksKey = "";
  let currentWaterKey = "";
  let currentPickupsKey = "";
  let currentHazardKey = "";
  let prevBricksMap = new Map();
  let prevKothTicks = [0, 0];
  let showTacticalOverlay = false;
  let lastTacticalOverlayKey = "";
  let isPaused = false;
  let renderingPausedByCaller = false;
  let renderingActive = false;
  let isDisposed = false;
  let lastArenaSnapshot = null;
  let lastOpaqueWallSet = new Set();

  const tanks = [];
  for (let side = 0; side < 2; side += 1) {
    for (let slot = 0; slot < 2; slot += 1) {
      const tankClass = slot === 0 ? "assault" : "sniper";
      tanks.push(createTank(side, slot, tankClass, scene));
    }
  }

  const effects = [];
  const wrecked = new Set();
  const wreckObjects = [];
  let activeMatchId = null;
  let lastTick = -1;
  let lastFrameTime = performance.now();

  function applyBoardMetrics(boardSize, resetView = false) {
    currentBoardSize = boardSize;
    halfBoard = (boardSize - 1) / 2;
    const ratio = boardSize / DEFAULT_BOARD_SIZE;

    initialTarget.set(0, 0, -0.95 * ratio);
    initialCameraPosition.set(0, 26 * ratio, 13.8 * ratio);

    const shadowBound = halfBoard + 6.5;
    sun.position.set(-11 * ratio, 25 * ratio, 14 * ratio);
    sun.shadow.camera.left = -shadowBound;
    sun.shadow.camera.right = shadowBound;
    sun.shadow.camera.top = shadowBound;
    sun.shadow.camera.bottom = -shadowBound;
    sun.shadow.camera.updateProjectionMatrix();

    scene.fog.near = Math.max(20, boardSize * 2.2);
    scene.fog.far = Math.max(46, boardSize * 4.8);

    buildArenaBoard(boardGroup, boardSize);
    if (resetView) {
      camera.position.copy(initialCameraPosition);
      controls.target.copy(initialTarget);
      camera.zoom = 1;
      controls.saveState();
      controls.update();
    }
    resize();
  }

  function syncWalls(wallsInput, boardSize) {
    const normalized = normalizeWalls(wallsInput, boardSize);
    const key = `${boardSize}|${normalized.map(([x, y]) => `${x},${y}`).join(";")}`;
    if (key === currentWallsKey) return;
    currentWallsKey = key;
    populateWalls(wallsGroup, normalized, boardSize, wallAssets);
  }

  function syncBricks(brickEntries, boardSize) {
    const key = `${boardSize}|${brickEntries.map(([x, y, hp]) => `${x},${y}:${hp}`).join(";")}`;
    if (key === currentBricksKey) return;
    currentBricksKey = key;
    populateBrickWalls(bricksGroup, brickEntries, boardSize, wallAssets);
  }

  function syncWater(waterPairs, boardSize) {
    const key = `${boardSize}|${waterPairs.map(([x, y]) => `${x},${y}`).join(";")}`;
    if (key === currentWaterKey) return;
    currentWaterKey = key;
    populateWaterTiles(waterGroup, waterPairs, boardSize, wallAssets);
  }

  function syncPickups(pickups, boardSize) {
    const key = `${boardSize}|${pickups.map((p) => `${p.x},${p.y}:${p.type}`).join(";")}`;
    if (key === currentPickupsKey) return;
    currentPickupsKey = key;
    populatePickups(pickupsGroup, pickups, boardSize);
  }

  function syncHazard(hazardRing, boardSize) {
    const key = `${boardSize}|${hazardRing}`;
    if (key === currentHazardKey) return;
    currentHazardKey = key;
    populateHazardZone(hazardGroup, hazardRing, boardSize);
  }

  function syncKoth(displayArena, snapshots) {
    const kothTicks = Array.isArray(displayArena.koth_ticks) ? displayArena.koth_ticks : null;
    if (!kothTicks && displayArena.koth_owner == null) {
      kothGroup.visible = false;
      prevKothTicks = [0, 0];
      return;
    }
    kothGroup.visible = true;
    let controller = null;
    if (displayArena.koth_owner === 0 || displayArena.koth_owner === 1) {
      controller = displayArena.koth_owner;
    } else if (displayArena.koth_controller === 0 || displayArena.koth_controller === 1) {
      controller = displayArena.koth_controller;
    } else if (kothTicks) {
      const gInc = Number(kothTicks[0] || 0) > prevKothTicks[0];
      const oInc = Number(kothTicks[1] || 0) > prevKothTicks[1];
      if (gInc && !oInc) controller = 0;
      else if (oInc && !gInc) controller = 1;
      else {
        const half = Math.floor(currentBoardSize / 2);
        const inZone = snapshots.filter(
          (t) => t.alive && Math.abs(t.x - half) <= 1 && Math.abs(t.y - half) <= 1,
        );
        const sides = new Set(inZone.map((t) => t.side));
        if (sides.size === 1) controller = [...sides][0];
      }
    }
    const color = controller === 0 ? TEAM_COLORS[0] : controller === 1 ? TEAM_COLORS[1] : 0x5ac8fa;
    kothGroup.userData.frameMat.color.setHex(color);
    kothGroup.userData.fillMat.color.setHex(color);
    kothGroup.userData.hasOwner = controller !== null;
    if (kothTicks) {
      prevKothTicks = [Number(kothTicks[0] || 0), Number(kothTicks[1] || 0)];
    }
  }

  function computeTacticalOverlayKey() {
    if (!showTacticalOverlay || !lastArenaSnapshot) return "off";
    const snaps = Array.isArray(lastArenaSnapshot.tanks) ? lastArenaSnapshot.tanks : [];
    const aliveParts = [];
    for (const tank of snaps) {
      if (!tank || !tank.alive) continue;
      aliveParts.push(
        `${tank.id ?? ""}:${tank.side ?? ""},${tank.slot ?? ""},${tank.x},${tank.y},${tank.cooldown ?? 0},${tank.fire_range ?? ""},${tank.tank_class ?? ""}`,
      );
    }
    return `on|${currentBoardSize}|${lastArenaSnapshot.tick ?? 0}|${lastOpaqueWallSet.size}|${currentBricksKey}|${aliveParts.join(";")}`;
  }

  function refreshTacticalOverlay() {
    const nextKey = computeTacticalOverlayKey();
    if (nextKey === lastTacticalOverlayKey) return;
    lastTacticalOverlayKey = nextKey;
    if (!showTacticalOverlay || !lastArenaSnapshot) {
      clearGroup(tacticalGroup, { preserveShared: false });
      return;
    }
    const snaps = Array.isArray(lastArenaSnapshot.tanks) ? lastArenaSnapshot.tanks : [];
    buildTacticalOverlay(tacticalGroup, snaps, currentBoardSize, lastOpaqueWallSet);
  }

  function setTacticalOverlay(enabled) {
    showTacticalOverlay = Boolean(enabled);
    refreshTacticalOverlay();
  }

  function setPaused(paused) {
    isPaused = Boolean(paused);
  }

  function resize() {
    const width = Math.max(1, stage.clientWidth);
    const height = Math.max(1, stage.clientHeight);
    const aspect = width / height;
    const ratio = currentBoardSize / DEFAULT_BOARD_SIZE;
    // Frame 15x15 battlefield + labels + watchtowers comfortably between top & bottom HUDs
    const baseVertical = (aspect < 1 ? 22.8 : aspect < 1.35 ? 21.8 : 21.2) * Math.max(0.62, ratio);
    const minHorizontalSpan = currentBoardSize + 4.4;
    const frustum = Math.max(baseVertical, minHorizontalSpan / Math.max(0.5, aspect));
    camera.left = (-frustum * aspect) / 2;
    camera.right = (frustum * aspect) / 2;
    camera.top = frustum / 2;
    camera.bottom = -frustum / 2;
    camera.updateProjectionMatrix();
    renderer.setSize(width, height, false);
  }

  applyBoardMetrics(DEFAULT_BOARD_SIZE, true);
  const resizeObserver = new ResizeObserver(resize);
  resizeObserver.observe(stage);

  function clearEffects() {
    for (const effect of effects) {
      if (effect.group) {
        scene.remove(effect.group);
        disposeObject(effect.group, { preserveShared: false });
      }
      if (effect.line) {
        scene.remove(effect.line);
        effect.line.material.dispose();
        effect.geometry.dispose();
      }
      if (effect.shell) {
        scene.remove(effect.shell);
        effect.shell.geometry.dispose();
        effect.shell.material.dispose();
      }
      if (effect.sprite) {
        scene.remove(effect.sprite);
        effect.sprite.material.map?.dispose();
        effect.sprite.material.dispose();
      }
    }
    effects.length = 0;
  }

  function resetMatchVisuals(matchId) {
    clearEffects();
    wrecked.clear();
    for (const wreck of wreckObjects) {
      scene.remove(wreck);
      disposeObject(wreck, { preserveShared: false });
    }
    wreckObjects.length = 0;
    prevBricksMap = new Map();
    prevKothTicks = [0, 0];
    for (const tank of tanks) {
      tank.root.visible = false;
      tank.shieldGroup.visible = false;
      tank.previous = null;
      tank.root.userData.currentHp = tank.maxHp;
      tank.root.userData.targetPosition = null;
      tank.root.userData.targetYaw = tank.side === 0 ? Math.PI / 2 : -Math.PI / 2;
      tank.turret.userData.targetYaw = 0;
      tank.root.userData.hitFlash = 0;
      tank.root.userData.recoil = 0;
      tank.cannon.position.z = tank.cannonRestZ;
      for (const mat of tank.flashMaterials) {
        mat.emissive.setHex(0x000000);
        mat.emissiveIntensity = 0;
      }
    }
    activeMatchId = matchId;
    lastTick = -1;
    lastTacticalOverlayKey = "";
  }

  function update(arena, matchId = "waiting", options = {}) {
    if (options && typeof options.paused === "boolean") {
      isPaused = options.paused;
    }
    const currentMatchId = arena ? matchId : "waiting";
    const incomingTick = arena ? Number(arena.tick ?? 0) : 0;
    const isRewind = currentMatchId === activeMatchId && incomingTick < lastTick;
    if (currentMatchId !== activeMatchId || isRewind) {
      resetMatchVisuals(currentMatchId);
    }

    const displayArena = arena || makeStandbyArena();
    const isLegacyReplay = Boolean(
      arena && arena.board_size == null && !Array.isArray(arena.walls) && Number(arena.max_ticks) === 80,
    );
    const boardSize = Math.max(5, Number(displayArena.board_size || (isLegacyReplay ? 9 : DEFAULT_BOARD_SIZE)));
    if (boardSize !== currentBoardSize) {
      applyBoardMetrics(boardSize, true);
    }

    // Separate V2.0 brick walls & water tiles cleanly from steel walls (100% backward compatible!)
    const brickEntries = normalizeBrickWalls(displayArena.brick_walls, boardSize);
    const brickKeySet = new Set(brickEntries.map(([bx, by]) => `${bx},${by}`));
    const waterPairs = normalizeWalls(displayArena.water_tiles, boardSize);
    const waterKeySet = new Set(waterPairs.map(([wx, wy]) => `${wx},${wy}`));

    const rawWalls = Array.isArray(displayArena.steel_walls)
      ? displayArena.steel_walls
      : Array.isArray(displayArena.walls)
        ? displayArena.walls
        : isLegacyReplay
          ? LEGACY_WALLS_9
          : [];
    const steelWalls = normalizeWalls(rawWalls, boardSize).filter(([wx, wy]) => {
      const k = `${wx},${wy}`;
      return !brickKeySet.has(k) && !waterKeySet.has(k);
    });

    const opaqueWallSet = new Set([
      ...steelWalls.map(([wx, wy]) => `${wx},${wy}`),
      ...brickEntries.map(([bx, by]) => `${bx},${by}`),
    ]);

    const tickAdvanced = incomingTick !== lastTick;

    // Emit brick breach effects when bricks lose HP or break
    if (tickAdvanced && !isRewind && prevBricksMap.size > 0) {
      const nextBricksMap = new Map(brickEntries.map(([bx, by, hp]) => [`${bx},${by}`, hp]));
      for (const [key, prevHp] of prevBricksMap.entries()) {
        const nextHp = nextBricksMap.get(key) ?? 0;
        if (nextHp < prevHp) {
          const [bx, by] = key.split(",").map(Number);
          const pos = new THREE.Vector3(bx - halfBoard, 0, by - halfBoard);
          createHitEffect(scene, pos, 0xd4764c, effects, { heavy: nextHp === 0 });
          createFloatingText(scene, pos, nextHp === 0 ? "破墙!" : "砖墙受损", "#ffbe98", effects);
        }
      }
      prevBricksMap = nextBricksMap;
    } else if (brickEntries.length > 0 || prevBricksMap.size === 0) {
      prevBricksMap = new Map(brickEntries.map(([bx, by, hp]) => [`${bx},${by}`, hp]));
    }

    syncWalls(steelWalls, boardSize);
    syncBricks(brickEntries, boardSize);
    syncWater(waterPairs, boardSize);
    syncPickups(normalizePickups(displayArena.pickups, boardSize), boardSize);
    syncHazard(Number(displayArena.hazard_ring || 0), boardSize);

    const snapshots = Array.isArray(displayArena.tanks) ? displayArena.tanks : [];
    syncKoth(displayArena, snapshots);

    lastArenaSnapshot = displayArena;
    lastOpaqueWallSet = opaqueWallSet;
    refreshTacticalOverlay();

    // When stepping onto a new tick while paused in replay, clear old frozen shot tracers first
    if (tickAdvanced && isPaused) {
      for (let idx = effects.length - 1; idx >= 0; idx -= 1) {
        if (effects[idx].type === "shot") {
          const ef = effects[idx];
          if (ef.line) {
            scene.remove(ef.line);
            ef.line.material.dispose();
            ef.geometry.dispose();
          }
          if (ef.shell) {
            scene.remove(ef.shell);
            ef.shell.geometry.dispose();
            ef.shell.material.dispose();
          }
          effects.splice(idx, 1);
        }
      }
    }

    const shotTargetsByShooterId = new Map();
    const shotFeedbackTargets = new Set();
    const isMissingShotsField = displayArena.shots === undefined;

    if (tickAdvanced && Array.isArray(displayArena.shots) && displayArena.shots.length > 0) {
      for (const shot of displayArena.shots) {
        if (!shot || shot.refunded) continue;
        const endpoints = extractShotEndpoints(shot);
        if (!endpoints) continue;
        const fromVec = new THREE.Vector3(endpoints.fx - halfBoard, 0, endpoints.fy - halfBoard);
        const toVec = new THREE.Vector3(endpoints.tx - halfBoard, 0, endpoints.ty - halfBoard);
        const shooterSnap =
          snapshots.find((t) => shot.shooter_id && t.id === shot.shooter_id) ||
          snapshots.find((t) => t.x === endpoints.fx && t.y === endpoints.fy);
        const shooterClass = shot.shooter_class || shooterSnap?.tank_class || (shooterSnap?.slot === 1 ? "sniper" : "assault");
        const side = shot.side ?? shooterSnap?.side ?? 0;
        const dmg = Number(shot.damage ?? 1);
        const isCrit = Boolean(shot.crit) || (shooterClass === "sniper" && dmg >= 2);
        const blockedByGuard = Boolean(shot.blocked_by_guard);

        createShot(scene, fromVec, toVec, TEAM_COLORS[side], effects, {
          isSniper: shooterClass === "sniper",
          isCrit,
          paused: isPaused,
        });

        if (shot.target_id) shotFeedbackTargets.add(shot.target_id);
        if (!isRewind) {
          if (blockedByGuard && dmg <= 0) {
            createFloatingText(scene, toVec, "护盾格挡!", "#74dcff", effects);
          } else if (blockedByGuard && dmg > 0) {
            createFloatingText(scene, toVec, `-${dmg} 护盾减伤`, "#74dcff", effects);
          } else if (isCrit) {
            createFloatingText(scene, toVec, `-${dmg} 暴击!`, "#ffdf5e", effects, { big: true, bg: "#3a1216e8" });
          } else if (dmg > 0) {
            createFloatingText(scene, toVec, `-${dmg}`, "#ff8a80", effects);
          }
        }

        if (shooterSnap) {
          shotTargetsByShooterId.set(shooterSnap.id, { tx: endpoints.tx, ty: endpoints.ty });
          const shooterTank = tanks.find((entry) => entry.side === shooterSnap.side && entry.slot === shooterSnap.slot);
          if (shooterTank) {
            shooterTank.root.userData.recoil = 1.0;
          }
        }
      }
    }

    const enemyCoordSetBySide = {
      0: new Set(snapshots.filter((t) => t.alive && t.side === 0).map((t) => `${t.x},${t.y}`)),
      1: new Set(snapshots.filter((t) => t.alive && t.side === 1).map((t) => `${t.x},${t.y}`)),
    };

    for (const snapshot of snapshots) {
      const tank = tanks.find((entry) => entry.side === snapshot.side && entry.slot === snapshot.slot);
      if (!tank) continue;

      const snapshotMaxHp = Math.max(
        1,
        Number(snapshot.max_hp || (snapshot.tank_class === "sniper" ? CLASS_DEFAULTS.sniper.max_hp : snapshot.tank_class === "assault" ? CLASS_DEFAULTS.assault.max_hp : tank.maxHp)),
      );
      if (snapshotMaxHp !== tank.maxHp) {
        tank.maxHp = snapshotMaxHp;
        tank.healthSegments = buildHealthRail(tank.healthGroup, snapshotMaxHp, tank.highlightColor);
        const railHalfW = Math.max(0.56, Math.min(8, snapshotMaxHp) * 0.155 + 0.1) / 2;
        tank.ammoPip.position.x = -(railHalfW + 0.14);
      }

      const x = snapshot.x - halfBoard;
      const z = snapshot.y - halfBoard;
      const previous = tank.previous;
      const deltaX = previous ? snapshot.x - previous.x : 0;
      const deltaZ = previous ? snapshot.y - previous.y : 0;
      const moved = deltaX !== 0 || deltaZ !== 0;

      if (tickAdvanced && !isRewind && previous && snapshot.alive) {
        if (snapshot.hp < previous.hp) {
          const loss = previous.hp - snapshot.hp;
          createHitEffect(scene, new THREE.Vector3(x, 0, z), TEAM_COLORS[snapshot.side], effects);
          tank.root.userData.hitFlash = 1.0;
          if (!shotFeedbackTargets.has(snapshot.id)) {
            const hazardRing = Number(displayArena.hazard_ring || 0);
            const inHazard =
              hazardRing > 0 &&
              (snapshot.x < hazardRing ||
                snapshot.x > boardSize - 1 - hazardRing ||
                snapshot.y < hazardRing ||
                snapshot.y > boardSize - 1 - hazardRing);
            createFloatingText(
              scene,
              new THREE.Vector3(x, 0, z),
              inHazard ? `-${loss} 毒圈` : `-${loss}`,
              inHazard ? "#ff6961" : "#ff8a80",
              effects,
            );
          }
        } else if (snapshot.hp > previous.hp) {
          const heal = snapshot.hp - previous.hp;
          createFloatingText(scene, new THREE.Vector3(x, 0, z), `+${heal} HP`, "#72f598", effects);
        }
      }

      // Fallback shot visual ONLY if a legacy replay completely lacks the shots[] field;
      // strictly require in-range & clear cardinal line of sight so out-of-range beams never appear.
      if (
        tickAdvanced &&
        isMissingShotsField &&
        snapshot.alive &&
        snapshot.cooldown > 0 &&
        (!previous || previous.cooldown === 0)
      ) {
        const fireRange = Number(
          snapshot.fire_range ??
            (tank.tankClass === "sniper" ? CLASS_DEFAULTS.sniper.fire_range : CLASS_DEFAULTS.assault.fire_range),
        );
        const validLegacyTarget = snapshots
          .filter(
            (enemy) =>
              enemy.alive &&
              enemy.side !== snapshot.side &&
              hasClearShotLine(snapshot.x, snapshot.y, enemy.x, enemy.y, fireRange, opaqueWallSet),
          )
          .sort(
            (a, b) =>
              Math.abs(a.x - snapshot.x) +
              Math.abs(a.y - snapshot.y) -
              (Math.abs(b.x - snapshot.x) + Math.abs(b.y - snapshot.y)),
          )[0];
        if (validLegacyTarget) {
          createShot(
            scene,
            new THREE.Vector3(x, 0, z),
            new THREE.Vector3(validLegacyTarget.x - halfBoard, 0, validLegacyTarget.y - halfBoard),
            TEAM_COLORS[snapshot.side],
            effects,
            { isSniper: tank.tankClass === "sniper", paused: isPaused },
          );
          tank.root.userData.recoil = 1.0;
        }
      }

      if (!snapshot.alive) {
        tank.root.visible = false;
        tank.shieldGroup.visible = false;
        if (!wrecked.has(snapshot.id)) {
          wreckObjects.push(addWreck(scene, x, z, snapshot.side, snapshot.tank_class || tank.tankClass));
          if (!isRewind && previous?.alive) {
            createHitEffect(scene, new THREE.Vector3(x, 0, z), 0xffc174, effects, { heavy: true });
          }
          wrecked.add(snapshot.id);
        }
        tank.previous = { x: snapshot.x, y: snapshot.y, hp: snapshot.hp, cooldown: snapshot.cooldown, alive: false };
        continue;
      }

      tank.root.visible = true;
      tank.root.userData.targetPosition = new THREE.Vector3(x, 0, z);
      if (!previous) {
        tank.root.position.set(x, 0, z);
        tank.root.userData.targetYaw = snapshot.side === 0 ? Math.PI / 2 : -Math.PI / 2;
        tank.root.rotation.y = tank.root.userData.targetYaw;
      }

      // Strictly lock hull & turret orientation to 4-way cardinal axes (0, π/2, π, -π/2) — ZERO diagonal aiming!
      if (moved) {
        tank.root.userData.targetYaw = snapToCardinalYaw(deltaX, deltaZ, tank.root.userData.targetYaw);
        tank.root.userData.driveDistance += Math.hypot(deltaX, deltaZ);
      } else if (shotTargetsByShooterId.has(snapshot.id)) {
        const target = shotTargetsByShooterId.get(snapshot.id);
        tank.root.userData.targetYaw = snapToCardinalYaw(
          target.tx - snapshot.x,
          target.ty - snapshot.y,
          tank.root.userData.targetYaw,
        );
      } else if (snapshot.facing) {
        tank.root.userData.targetYaw = facingToCardinalYaw(snapshot.facing, tank.root.userData.targetYaw);
      }

      const hullYaw = tank.root.userData.targetYaw;
      if (shotTargetsByShooterId.has(snapshot.id)) {
        const target = shotTargetsByShooterId.get(snapshot.id);
        const shotYaw = snapToCardinalYaw(target.tx - snapshot.x, target.ty - snapshot.y, hullYaw);
        tank.turret.userData.targetYaw = shotYaw - hullYaw;
      } else {
        const fireRange = Number(
          snapshot.fire_range ??
            (tank.tankClass === "sniper" ? CLASS_DEFAULTS.sniper.fire_range : CLASS_DEFAULTS.assault.fire_range),
        );
        const cardinalEnemy = snapshots
          .filter(
            (enemy) =>
              enemy.alive &&
              enemy.side !== snapshot.side &&
              (enemy.x === snapshot.x || enemy.y === snapshot.y) &&
              hasClearShotLine(
                snapshot.x,
                snapshot.y,
                enemy.x,
                enemy.y,
                fireRange,
                opaqueWallSet,
                enemyCoordSetBySide[1 - snapshot.side],
              ),
          )
          .sort(
            (a, b) =>
              Math.abs(a.x - snapshot.x) +
              Math.abs(a.y - snapshot.y) -
              (Math.abs(b.x - snapshot.x) + Math.abs(b.y - snapshot.y)),
          )[0];
        if (cardinalEnemy) {
          const aimYaw = snapToCardinalYaw(cardinalEnemy.x - snapshot.x, cardinalEnemy.y - snapshot.y, hullYaw);
          tank.turret.userData.targetYaw = aimYaw - hullYaw;
        } else {
          tank.turret.userData.targetYaw = 0;
        }
      }

      // Guard Shield energy dome
      tank.shieldGroup.visible = Boolean(snapshot.guarded);

      // Compact overhead ammo pip (gold/green ready vs muted orange cooling)
      const ammoReady = snapshot.ammo_ready !== undefined ? Boolean(snapshot.ammo_ready) : Number(snapshot.cooldown ?? 0) === 0;
      if (ammoReady) {
        tank.ammoPipMat.color.setHex(0xffd60a);
        tank.ammoPipMat.emissive.setHex(0xffc300);
        tank.ammoPipMat.emissiveIntensity = 0.85;
        tank.ammoPip.scale.setScalar(1.0);
      } else {
        tank.ammoPipMat.color.setHex(0x6b7785);
        tank.ammoPipMat.emissive.setHex(0x28323c);
        tank.ammoPipMat.emissiveIntensity = 0.15;
        tank.ammoPip.scale.setScalar(0.72);
      }

      const isCritical = snapshot.hp <= 1;
      const segColor = isCritical ? 0xff453a : tank.highlightColor;
      tank.healthSegments.forEach((segment, index) => {
        segment.visible = index < snapshot.hp;
        if (segment.visible) {
          segment.material.color.setHex(segColor);
          segment.material.emissive.setHex(segColor);
        }
      });

      if (moved) {
        const spin = Math.hypot(deltaX, deltaZ) * 4.8;
        for (const wheel of tank.wheels) {
          wheel.rotation.x += spin;
        }
      }

      tank.previous = { x: snapshot.x, y: snapshot.y, hp: snapshot.hp, cooldown: snapshot.cooldown, alive: true };
    }

    lastTick = incomingTick;
    if (loading) loading.hidden = true;
  }

  function resetCamera() {
    controls.reset();
    camera.position.copy(initialCameraPosition);
    camera.zoom = 1;
    camera.updateProjectionMatrix();
    controls.target.copy(initialTarget);
    controls.update();
  }

  function animate(now) {
    const delta = Math.min((now - lastFrameTime) / 1000, 0.05);
    const tSec = now * 0.001;
    lastFrameTime = now;
    controls.update();

    // Animate V2.0 arena elements (water shimmer, KOTH pulse, hazard border pulse, spinning supply crates)
    if (waterGroup.children.length > 0) {
      wallAssets.matWaterSurface.emissiveIntensity = 0.34 + 0.14 * Math.sin(tSec * 2.4);
    }
    if (kothGroup.visible) {
      const pulse = 0.5 + 0.5 * Math.sin(tSec * (kothGroup.userData.hasOwner ? 4.2 : 2.1));
      kothGroup.userData.frameMat.opacity = 0.52 + pulse * 0.38;
      kothGroup.userData.fillMat.opacity = (kothGroup.userData.hasOwner ? 0.14 : 0.07) + pulse * 0.08;
    }
    if (hazardGroup.visible && hazardGroup.userData.tileMat) {
      const hPulse = 0.5 + 0.5 * Math.sin(tSec * 3.2);
      hazardGroup.userData.tileMat.opacity = 0.24 + hPulse * 0.14;
      hazardGroup.userData.borderMat.opacity = 0.68 + hPulse * 0.28;
    }
    for (const holder of pickupsGroup.children) {
      const spinner = holder.userData.spinner;
      if (spinner) {
        spinner.rotation.y = tSec * 1.9;
        spinner.position.y = 0.35 + Math.sin(tSec * 3.4) * 0.06;
      }
      const floorRing = holder.userData.floorRing;
      if (floorRing) {
        const s = 0.92 + 0.12 * Math.sin(tSec * 3.4);
        floorRing.scale.set(s, s, 1);
      }
    }

    for (const tank of tanks) {
      if (!tank.root.visible) continue;
      const target = tank.root.userData.targetPosition;
      if (target) tank.root.position.lerp(target, 1 - Math.exp(-delta * 12));
      tank.root.rotation.y = smoothAngle(tank.root.rotation.y, tank.root.userData.targetYaw, 1 - Math.exp(-delta * 11));
      if (tank.turret.userData.targetYaw !== undefined) {
        tank.turret.rotation.y = smoothAngle(tank.turret.rotation.y, tank.turret.userData.targetYaw, 1 - Math.exp(-delta * 14));
      }

      // Spin ready ammo pip slightly & pulse Guard Shield dome
      tank.ammoPip.rotation.y = tSec * 2.5;
      if (tank.shieldGroup.visible) {
        const sp = 0.5 + 0.5 * Math.sin(tSec * 5.2);
        tank.shieldDomeMat.opacity = 0.2 + sp * 0.14;
        tank.shieldRingMat.opacity = 0.62 + sp * 0.32;
      }

      // Smooth cannon recoil recovery
      if (tank.root.userData.recoil > 0.001) {
        tank.root.userData.recoil = Math.max(0, tank.root.userData.recoil - delta * 5.2);
        const kick = tank.tankClass === "sniper" ? 0.14 : 0.1;
        tank.cannon.position.z = tank.cannonRestZ - tank.root.userData.recoil * kick;
      } else if (tank.cannon.position.z !== tank.cannonRestZ) {
        tank.cannon.position.z = tank.cannonRestZ;
      }

      // Smooth damage hit flash decay
      if (tank.root.userData.hitFlash > 0.001) {
        tank.root.userData.hitFlash = Math.max(0, tank.root.userData.hitFlash - delta * 3.8);
        const intensity = tank.root.userData.hitFlash * 0.9;
        for (const mat of tank.flashMaterials) {
          mat.emissive.setHex(0xff5a45);
          mat.emissiveIntensity = intensity;
        }
      } else if (tank.flashMaterials[0].emissiveIntensity > 0) {
        for (const mat of tank.flashMaterials) {
          mat.emissive.setHex(0x000000);
          mat.emissiveIntensity = 0;
        }
      }
    }

    for (let index = effects.length - 1; index >= 0; index -= 1) {
      const effect = effects[index];
      // Keep shot tracers frozen & clearly visible when paused on a shot tick!
      if (effect.type === "shot" && isPaused) {
        const position = effect.start.clone().lerp(effect.end, 0.72);
        effect.shell.position.copy(position);
        const positions = effect.geometry.attributes.position.array;
        positions[0] = effect.start.x;
        positions[1] = effect.start.y;
        positions[2] = effect.start.z;
        positions[3] = effect.end.x;
        positions[4] = effect.end.y;
        positions[5] = effect.end.z;
        effect.geometry.attributes.position.needsUpdate = true;
        effect.line.material.opacity = 0.92;
        continue;
      }

      effect.elapsed += delta;
      const progress = Math.min(effect.elapsed / effect.duration, 1);
      if (effect.type === "shot") {
        const position = effect.start.clone().lerp(effect.end, progress);
        effect.shell.position.copy(position);
        const positions = effect.geometry.attributes.position.array;
        positions[0] = effect.start.x;
        positions[1] = effect.start.y;
        positions[2] = effect.start.z;
        positions[3] = position.x;
        positions[4] = position.y;
        positions[5] = position.z;
        effect.geometry.attributes.position.needsUpdate = true;
        effect.line.material.opacity = 1 - progress;
      } else if (effect.type === "popup") {
        effect.sprite.position.y = effect.startY + effect.rise * (1 - Math.pow(1 - progress, 2));
        effect.sprite.material.opacity = progress < 0.7 ? 1 : Math.max(0, 1 - (progress - 0.7) / 0.3);
      } else {
        effect.core.scale.setScalar(0.8 + progress * 1.75);
        effect.core.material.opacity = 1 - progress;
        effect.ring.scale.setScalar(0.7 + progress * 3.1);
        effect.ring.material.opacity = 0.85 * (1 - progress);
        for (const spark of effect.sparks) {
          spark.mesh.position.addScaledVector(spark.velocity, delta);
          spark.velocity.y -= delta * 2.8;
          spark.mesh.material.opacity = 1 - progress;
        }
      }
      if (progress >= 1) {
        if (effect.group) {
          scene.remove(effect.group);
          disposeObject(effect.group, { preserveShared: false });
        }
        if (effect.line) {
          scene.remove(effect.line);
          effect.line.material.dispose();
          effect.geometry.dispose();
        }
        if (effect.shell) {
          scene.remove(effect.shell);
          effect.shell.geometry.dispose();
          effect.shell.material.dispose();
        }
        if (effect.sprite) {
          scene.remove(effect.sprite);
          effect.sprite.material.map?.dispose();
          effect.sprite.material.dispose();
        }
        effects.splice(index, 1);
      }
    }

    renderer.render(scene, camera);
  }

  function isStageVisible() {
    if (isDisposed || renderingPausedByCaller) return false;
    if (typeof document !== "undefined" && document.hidden) return false;
    if (stage && stage.offsetParent === null && typeof getComputedStyle === "function" && getComputedStyle(stage).position !== "fixed") {
      return false;
    }
    return true;
  }

  function syncRenderLoop() {
    const shouldRun = isStageVisible();
    if (shouldRun && !renderingActive) {
      renderingActive = true;
      lastFrameTime = performance.now();
      renderer.setAnimationLoop(animate);
    } else if (!shouldRun && renderingActive) {
      renderingActive = false;
      renderer.setAnimationLoop(null);
    }
  }

  function setPausedRendering(hidden) {
    renderingPausedByCaller = Boolean(hidden);
    if (!renderingPausedByCaller) {
      resize();
    }
    syncRenderLoop();
  }

  const handleVisibilityChange = () => {
    syncRenderLoop();
  };
  if (typeof document !== "undefined") {
    document.addEventListener("visibilitychange", handleVisibilityChange);
  }

  syncRenderLoop();
  update(null, "waiting");

  return {
    update,
    resetCamera,
    setTacticalOverlay,
    setPaused,
    setPausedRendering,
    dispose() {
      isDisposed = true;
      renderingActive = false;
      renderer.setAnimationLoop(null);
      if (typeof document !== "undefined") {
        document.removeEventListener("visibilitychange", handleVisibilityChange);
      }
      resizeObserver.disconnect();
      controls.dispose();
      clearEffects();
      for (const wreck of wreckObjects) {
        scene.remove(wreck);
        disposeObject(wreck, { preserveShared: false });
      }
      wreckObjects.length = 0;
      for (const tank of tanks) {
        scene.remove(tank.root);
        disposeObject(tank.root, { preserveShared: false });
      }
      tanks.length = 0;
      clearGroup(boardGroup, { preserveShared: false });
      clearGroup(wallsGroup, { preserveShared: true });
      clearGroup(bricksGroup, { preserveShared: true });
      clearGroup(waterGroup, { preserveShared: true });
      clearGroup(kothGroup, { preserveShared: false });
      clearGroup(hazardGroup, { preserveShared: false });
      clearGroup(pickupsGroup, { preserveShared: false });
      clearGroup(tacticalGroup, { preserveShared: false });
      for (const asset of Object.values(wallAssets)) {
        if (asset && typeof asset.dispose === "function") {
          asset.dispose();
        }
      }
      renderer.dispose();
    },
  };
}
