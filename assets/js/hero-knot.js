import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";

const canvas = document.getElementById("heroKnotCanvas");
const container = document.getElementById("cyberMap");

if (!(canvas instanceof HTMLCanvasElement) || !container) {
  throw new Error("The hero sculpture canvas or its container is missing.");
}

let renderer;
try {
  renderer = new THREE.WebGLRenderer({
    canvas,
    alpha: true,
    antialias: true,
    powerPreference: "low-power",
  });
} catch (error) {
  canvas.classList.add("hero-knot-fallback");
  console.error("Unable to initialize the hero WebGL sculpture.", error);
}

if (renderer) {
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.12;

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(36, 1, 0.1, 40);
  camera.position.set(0, 0, 6.8);

  const room = new RoomEnvironment();
  const pmremGenerator = new THREE.PMREMGenerator(renderer);
  const environmentTarget = pmremGenerator.fromScene(room, 0.04);
  scene.environment = environmentTarget.texture;
  pmremGenerator.dispose();
  room.traverse((object) => {
    if (object.geometry) object.geometry.dispose();
    if (object.material) {
      const materials = Array.isArray(object.material)
        ? object.material
        : [object.material];
      materials.forEach((material) => material.dispose());
    }
  });

  scene.add(new THREE.HemisphereLight(0xe9dcff, 0x170b2a, 1.15));

  const keyLight = new THREE.DirectionalLight(0xf1e4ff, 3.1);
  keyLight.position.set(-3.2, 4.1, 5);
  scene.add(keyLight);

  const lavenderRim = new THREE.PointLight(0xc59cff, 36, 11, 2);
  lavenderRim.position.set(3.1, 1.7, 2.4);
  scene.add(lavenderRim);

  const magentaRim = new THREE.PointLight(0xe576df, 20, 10, 2);
  magentaRim.position.set(-2.8, -2.1, -1.6);
  scene.add(magentaRim);

  const sculpture = new THREE.Group();
  sculpture.rotation.set(0.08, 0.08, -0.02);
  scene.add(sculpture);

  const motionPreference = window.matchMedia(
    "(prefers-reduced-motion: reduce)",
  );
  const loader = new GLTFLoader();
  let loadedModel = null;
  let mixer = null;
  let visible = false;
  let frameId = 0;
  let previousFrame = 0;
  let elapsed = 0;

  function makeGlassMaterial(color) {
    return new THREE.MeshPhysicalMaterial({
      color,
      metalness: 0.055,
      roughness: 0.13,
      transmission: 0.86,
      thickness: 0.82,
      ior: 1.47,
      clearcoat: 1,
      clearcoatRoughness: 0.07,
      attenuationColor: new THREE.Color(0x512078),
      attenuationDistance: 2.4,
      envMapIntensity: 1.45,
    });
  }

  function applyGlassMaterials(model) {
    const palette = [0x8e55bd, 0xa36acb, 0x71439e, 0xb47cda];
    let bandIndex = 0;

    model.traverse((object) => {
      if (!object.isMesh) return;

      object.castShadow = false;
      object.receiveShadow = false;
      const hasMaterialArray = Array.isArray(object.material);
      const oldMaterials = hasMaterialArray
        ? object.material
        : [object.material];
      const glassMaterials = oldMaterials.map((material) => {
        const glass = makeGlassMaterial(palette[bandIndex % palette.length]);
        bandIndex += 1;
        material.dispose();
        return glass;
      });
      object.material = hasMaterialArray ? glassMaterials : glassMaterials[0];
    });
  }

  function renderFrame(now) {
    frameId = 0;
    if (!visible || document.hidden) {
      previousFrame = 0;
      return;
    }

    if (motionPreference.matches) {
      sculpture.rotation.set(0.08, 0.08, -0.02);
      mixer?.setTime(0);
    } else {
      const delta = previousFrame
        ? Math.min((now - previousFrame) / 1000, 0.05)
        : 0;
      previousFrame = now;
      elapsed += delta;
      mixer?.update(delta);
      sculpture.rotation.y =
        0.08 + elapsed * 0.025 + Math.sin(elapsed * 0.1) * 0.045;
      sculpture.rotation.x = 0.08 + Math.sin(elapsed * 0.12) * 0.04;
      sculpture.rotation.z = -0.02 + Math.cos(elapsed * 0.085) * 0.03;
    }

    renderer.render(scene, camera);
    if (!motionPreference.matches) {
      frameId = requestAnimationFrame(renderFrame);
    }
  }

  function updatePlayback() {
    if (!visible || document.hidden) {
      if (frameId) cancelAnimationFrame(frameId);
      frameId = 0;
      previousFrame = 0;
      return;
    }

    if (frameId) cancelAnimationFrame(frameId);
    frameId = 0;
    previousFrame = 0;
    if (motionPreference.matches) {
      elapsed = 0;
      renderFrame(performance.now());
    } else {
      frameId = requestAnimationFrame(renderFrame);
    }
  }

  function resize() {
    const { width, height } = canvas.getBoundingClientRect();
    if (!width || !height) return;

    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
    renderer.render(scene, camera);
  }

  loader.load(
    new URL("../models/amethyst-flow.glb", import.meta.url).href,
    (gltf) => {
      loadedModel = gltf.scene;
      loadedModel.scale.setScalar(1.2);
      applyGlassMaterials(loadedModel);
      sculpture.add(loadedModel);

      if (gltf.animations.length) {
        mixer = new THREE.AnimationMixer(loadedModel);
        gltf.animations.forEach((clip) => {
          mixer.clipAction(clip).play();
        });
      }

      if (motionPreference.matches) mixer?.setTime(0);
      resize();
      updatePlayback();
    },
    undefined,
    (error) => {
      canvas.classList.add("hero-knot-fallback");
      console.error("Unable to load the animated hero sculpture.", error);
    },
  );

  const resizeObserver = new ResizeObserver(resize);
  resizeObserver.observe(canvas);

  const intersectionObserver = new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    updatePlayback();
  });
  intersectionObserver.observe(container);

  motionPreference.addEventListener("change", updatePlayback);
  document.addEventListener("visibilitychange", updatePlayback);

  window.addEventListener(
    "pagehide",
    () => {
      if (frameId) cancelAnimationFrame(frameId);
      intersectionObserver.disconnect();
      resizeObserver.disconnect();
      document.removeEventListener("visibilitychange", updatePlayback);
      motionPreference.removeEventListener("change", updatePlayback);
      mixer?.stopAllAction();
      if (loadedModel) {
        mixer?.uncacheRoot(loadedModel);
        loadedModel.traverse((object) => {
          if (object.geometry) object.geometry.dispose();
          if (object.material) {
            const materials = Array.isArray(object.material)
              ? object.material
              : [object.material];
            materials.forEach((material) => material.dispose());
          }
        });
      }
      environmentTarget.dispose();
      renderer.dispose();
    },
    { once: true },
  );
}
