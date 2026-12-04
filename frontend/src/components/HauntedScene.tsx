"use client";

import { useEffect, useRef } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import type { SceneConfig } from "@/lib/types";

interface Props {
  scene: SceneConfig;
  selectedId: string | null;
  onSelect: (id: string) => void;
  reducedMotion: boolean;
  onFail: () => void;
}

const COLORS: Record<string, number> = {
  sofa: 0x3a3358, chair: 0x3a3358, window: 0x24435a, door: 0x3b2d27, mirror: 0x4a6a73,
  lamp: 0x6b5a2e, painting: 0x4a2f3e, tv: 0x20242e, bed: 0x35314d, table: 0x3b2d27, bookshelf: 0x2d2a22,
};

export function HauntedScene({ scene, selectedId, onSelect, reducedMotion, onFail }: Props) {
  const mount = useRef<HTMLDivElement>(null);
  const selectedRef = useRef(selectedId);
  const selectFn = useRef(onSelect);
  const failFn = useRef(onFail);
  const api = useRef<{ zoom: (d: number) => void; rotate: (d: number) => void } | null>(null);

  useEffect(() => {
    selectedRef.current = selectedId;
    selectFn.current = onSelect;
    failFn.current = onFail;
  });

  useEffect(() => {
    const el = mount.current;
    if (!el) return;
    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true });
    } catch {
      failFn.current();
      return;
    }
    const [rw, rh, rd] = scene.room;
    const three = new THREE.Scene();
    three.background = new THREE.Color(0x0b0d14);
    three.fog = new THREE.FogExp2(0x0b0d14, scene.fog_density * 2.2);
    const width = el.clientWidth || 640;
    const height = el.clientHeight || 420;
    const camera = new THREE.PerspectiveCamera(60, width / height, 0.1, 50);
    camera.position.set(...scene.camera);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setSize(width, height);
    el.appendChild(renderer.domElement);

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.target.set(0, rh / 3, -rd / 4);
    controls.enableDamping = !reducedMotion;
    controls.minDistance = 2;
    controls.maxDistance = 9;
    controls.maxPolarAngle = Math.PI * 0.55;
    controls.update();
    api.current = {
      zoom: (d) => {
        camera.position.sub(controls.target).multiplyScalar(d).add(controls.target);
        controls.update();
      },
      rotate: (d) => {
        const off = camera.position.clone().sub(controls.target).applyAxisAngle(new THREE.Vector3(0, 1, 0), d);
        camera.position.copy(controls.target).add(off);
        controls.update();
      },
    };

    three.add(new THREE.AmbientLight(0x4a5a8a, 0.6));
    const room = new THREE.Mesh(
      new THREE.BoxGeometry(rw, rh, rd),
      new THREE.MeshStandardMaterial({ color: 0x1a1f33, side: THREE.BackSide }),
    );
    room.position.y = rh / 2;
    three.add(room);

    const lights: THREE.PointLight[] = scene.candles.map((c) => {
      const light = new THREE.PointLight(0xffb14a, 6, 7);
      light.position.set(...c);
      three.add(light);
      const flame = new THREE.Mesh(new THREE.SphereGeometry(0.06), new THREE.MeshBasicMaterial({ color: 0xffb14a }));
      flame.position.set(...c);
      three.add(flame);
      return light;
    });

    const pickable = new Map<THREE.Object3D, string>();
    const mats = new Map<string, THREE.MeshStandardMaterial>();
    for (const o of scene.objects) {
      const mat = new THREE.MeshStandardMaterial({ color: COLORS[o.label] ?? 0x333a55, emissive: 0x000000 });
      const mesh = new THREE.Mesh(new THREE.BoxGeometry(...o.size), mat);
      mesh.position.set(...o.position);
      three.add(mesh);
      pickable.set(mesh, o.id);
      mats.set(o.id, mat);
    }
    const ghosts: THREE.Mesh[] = [];
    for (const a of scene.assets) {
      const ghost = new THREE.Mesh(
        new THREE.ConeGeometry(0.25 * a.scale, 0.7 * a.scale, 16),
        new THREE.MeshStandardMaterial({ color: 0x7fe0d0, transparent: true, opacity: 0.45, emissive: 0x7fe0d0, emissiveIntensity: 0.4 }),
      );
      ghost.position.set(...a.position);
      ghost.userData.baseY = a.position[1];
      three.add(ghost);
      ghosts.push(ghost);
      pickable.set(ghost, a.object_id);
    }

    const ray = new THREE.Raycaster();
    const onClick = (e: MouseEvent) => {
      const rect = renderer.domElement.getBoundingClientRect();
      const ndc = new THREE.Vector2(((e.clientX - rect.left) / rect.width) * 2 - 1, -((e.clientY - rect.top) / rect.height) * 2 + 1);
      ray.setFromCamera(ndc, camera);
      const hit = ray.intersectObjects([...pickable.keys()], false)[0];
      const id = hit ? pickable.get(hit.object) : undefined;
      if (id) selectFn.current(id);
    };
    renderer.domElement.addEventListener("click", onClick);

    const onResize = () => {
      const w = el.clientWidth || width;
      const h = el.clientHeight || height;
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
    };
    window.addEventListener("resize", onResize);

    let raf = 0;
    const loop = (t: number) => {
      const s = t / 1000;
      lights.forEach((l, i) => {
        l.intensity = reducedMotion ? 6 : 5 + Math.sin(s * 9 + i * 2) * 0.8 + Math.sin(s * 23 + i) * 0.5;
      });
      ghosts.forEach((g, i) => {
        g.position.y = reducedMotion ? g.userData.baseY : g.userData.baseY + Math.sin(s * 1.2 + i) * 0.08;
      });
      for (const [id, m] of mats) m.emissive.setHex(id === selectedRef.current ? 0x2a6a60 : 0x000000);
      controls.update();
      renderer.render(three, camera);
      raf = requestAnimationFrame(loop);
    };
    raf = requestAnimationFrame(loop);

    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("resize", onResize);
      renderer.domElement.removeEventListener("click", onClick);
      controls.dispose();
      three.traverse((o) => {
        if (o instanceof THREE.Mesh) {
          o.geometry.dispose();
          (Array.isArray(o.material) ? o.material : [o.material]).forEach((m: THREE.Material) => m.dispose());
        }
      });
      renderer.dispose();
      renderer.domElement.remove();
      api.current = null;
    };
  }, [scene, reducedMotion]);

  function onKeyDown(e: React.KeyboardEvent) {
    const a = api.current;
    if (!a) return;
    const keys: Record<string, () => void> = {
      ArrowLeft: () => a.rotate(-0.15),
      ArrowRight: () => a.rotate(0.15),
      "+": () => a.zoom(0.9),
      "=": () => a.zoom(0.9),
      "-": () => a.zoom(1.1),
    };
    const fn = keys[e.key];
    if (fn) {
      e.preventDefault();
      fn();
    }
  }

  return (
    <section className="panel" aria-labelledby="scene-title">
      <h2 id="scene-title">Explore the haunted room</h2>
      <div
        ref={mount}
        className="scene"
        tabIndex={0}
        role="application"
        aria-label="3D haunted room. Drag or use left and right arrow keys to rotate. Scroll, pinch, or use plus and minus to zoom. Click an object, or use the object buttons below, to read its story."
        onKeyDown={onKeyDown}
      />
      <p className="muted">Keys: left and right arrows rotate, plus and minus zoom.</p>
    </section>
  );
}
