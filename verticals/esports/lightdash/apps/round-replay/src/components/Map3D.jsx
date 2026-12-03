import { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { LineSegments2 } from 'three/examples/jsm/lines/LineSegments2.js';
import { LineSegmentsGeometry } from 'three/examples/jsm/lines/LineSegmentsGeometry.js';
import { LineMaterial } from 'three/examples/jsm/lines/LineMaterial.js';
import { loadMesh } from '@/lib/mesh';
import { FLOOR_GAP, isLower } from '@/lib/maps';
import { boneLinks, poseAt } from '@/lib/poses';
import { stateAt } from '@/lib/replay';

// Fixed colours: the 3D stage is dark in both light and dark mode, like the game's own map images.
const SIDE_HEX = { T: '#e0a030', CT: '#5b8fe0' };
const BOMB_HEX = '#e5484d';
const LOW = new THREE.Color('#2f5f8a');
const MID = new THREE.Color('#7d8a8f');
const HIGH = new THREE.Color('#e3b56b');
/** A round disc with a number on it, always facing the camera and drawn over walls. */
function marker(text, hex) {
    const canvas = document.createElement('canvas');
    canvas.width = 128;
    canvas.height = 128;
    const c = canvas.getContext('2d');
    c.fillStyle = hex;
    c.beginPath();
    c.arc(64, 64, 54, 0, Math.PI * 2);
    c.fill();
    c.lineWidth = 8;
    c.strokeStyle = '#ffffff';
    c.stroke();
    c.fillStyle = '#ffffff';
    c.font = '700 64px ui-monospace, monospace';
    c.textAlign = 'center';
    c.textBaseline = 'middle';
    c.fillText(text, 64, 68);
    const texture = new THREE.CanvasTexture(canvas);
    texture.colorSpace = THREE.SRGBColorSpace;
    // The same size on screen however far away, so labels stay readable and never swamp the view.
    const material = new THREE.SpriteMaterial({ map: texture, depthTest: false, transparent: true, sizeAttenuation: false });
    const sprite = new THREE.Sprite(material);
    sprite.scale.set(LABEL, LABEL, 1);
    // Hang the disc above the point it marks, so it floats over a player's head and never covers their body.
    sprite.center.set(0.5, -0.9);
    sprite.renderOrder = 10;
    return sprite;
}

const LABEL = 0.03; // label size, as a share of the view's height

// A player is about 72 game units tall and 32 wide.
const BODY = new THREE.CapsuleGeometry(15, 42, 4, 10).rotateX(Math.PI / 2).translate(0, 0, 36);
const AIM = new THREE.BoxGeometry(46, 5, 5).translate(30, 0, 50);

/**
 * A simple standing figure with a bar showing where it faces. It is drawn twice: solid where it can be seen, and as
 * a see-through shape of the same colour where a wall is in the way, so players show through walls like an X-ray.
 */
function figure(hex) {
    const group = new THREE.Group();
    const solid = new THREE.MeshLambertMaterial({ color: hex });
    const ghost = new THREE.MeshBasicMaterial({ color: hex, transparent: true, opacity: 0.35, depthTest: false, depthWrite: false });
    for (const geometry of [BODY, AIM]) {
        const through = new THREE.Mesh(geometry, ghost);
        through.renderOrder = 5;
        group.add(through, new THREE.Mesh(geometry, solid));
    }
    return group;
}

/**
 * A player's real skeleton from the dataset's body poses: thick lines between joints. Like the simple figure it is
 * drawn twice, so it shows through walls. `materials` collects the line materials, which need the view's size.
 */
function skeleton(hex, joints, materials) {
    const group = new THREE.Group();
    const links = boneLinks(joints);
    const geometry = new LineSegmentsGeometry();
    geometry.setPositions(new Float32Array(links.length * 3));
    for (const [opacity, depthTest, order] of [[0.35, false, 5], [1, true, 6]]) {
        const material = new LineMaterial({ color: hex, linewidth: 3.5, transparent: opacity < 1, opacity, depthTest, depthWrite: depthTest });
        materials.push(material);
        const lines = new LineSegments2(geometry, material);
        lines.renderOrder = order;
        lines.frustumCulled = false;
        group.add(lines);
    }
    group.userData = { links, segments: geometry.attributes.instanceStart.data, joints: new Float32Array(joints.length) };
    return group;
}

/** Move a skeleton's lines to a pose. */
function pose(bones, joints) {
    const { links, segments } = bones.userData;
    const out = segments.array;
    for (let i = 0; i < links.length; i += 1) {
        const j = links[i] * 3;
        out[i * 3] = joints[j];
        out[i * 3 + 1] = joints[j + 1];
        out[i * 3 + 2] = joints[j + 2];
    }
    segments.needsUpdate = true;
}

function buildMap(mesh, clip) {
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute('position', new THREE.BufferAttribute(mesh.positions, 3));
    geometry.setIndex(new THREE.BufferAttribute(mesh.indices, 1));
    // Colour every point by its height across the range players can stand in: low ground cool, high ground warm.
    const floor = mesh.play[0];
    const range = mesh.play[1] - mesh.play[0];
    const colors = new Float32Array(mesh.positions.length);
    const color = new THREE.Color();
    for (let i = 0; i < mesh.positions.length; i += 3) {
        const h = Math.min(1, Math.max(0, (mesh.positions[i + 2] - floor) / range));
        if (h < 0.5) color.copy(LOW).lerp(MID, h * 2); else color.copy(MID).lerp(HIGH, (h - 0.5) * 2);
        colors[i] = color.r;
        colors[i + 1] = color.g;
        colors[i + 2] = color.b;
    }
    geometry.setAttribute('color', new THREE.BufferAttribute(colors, 3));
    // The map files hold floors and walls only, so the map is open from above like a doll's house.
    const material = new THREE.MeshLambertMaterial({ vertexColors: true, flatShading: true, side: THREE.DoubleSide, clippingPlanes: clip ? [clip] : [] });
    return new THREE.Mesh(geometry, material);
}

/** The round in 3D: the map rebuilt in small blocks from the game's geometry, coloured by height, with players at their real height. */
export function Map3D({ mapKey, floors, tracks, kills, bomb, time, poses, follow }) {
    const [labels, setLabels] = useState(true);
    const holder = useRef(null);
    const stage = useRef(null);
    const [status, setStatus] = useState('Loading the 3D map…');

    // Set up the scene once per map.
    useEffect(() => {
        const el = holder.current;
        const renderer = new THREE.WebGLRenderer({ antialias: true });
        renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
        renderer.setClearColor('#14171f');
        renderer.localClippingEnabled = true;
        el.appendChild(renderer.domElement);
        const scene = new THREE.Scene();
        scene.add(new THREE.HemisphereLight('#ffffff', '#30364a', 1.6));
        const sun = new THREE.DirectionalLight('#ffffff', 1.4);
        sun.position.set(-0.5, -0.8, 1.2);
        scene.add(sun);
        const camera = new THREE.PerspectiveCamera(42, 1, 10, 30000);
        camera.up.set(0, 0, 1);
        const controls = new OrbitControls(camera, renderer.domElement);
        controls.maxPolarAngle = Math.PI * 0.49;
        const actors = new THREE.Group();
        scene.add(actors);
        const draw = () => renderer.render(scene, camera);
        const fit = () => {
            const w = el.clientWidth;
            const h = el.clientHeight;
            renderer.setSize(w, h);
            camera.aspect = w / h;
            camera.updateProjectionMatrix();
            for (const material of stage.current?.lineMaterials || []) material.resolution.set(w, h);
            draw();
        };
        controls.addEventListener('change', draw);
        const observer = new ResizeObserver(fit);
        observer.observe(el);
        stage.current = { actors, draw, camera, controls, followed: null, sprites: new Map(), figures: new Map(), skeletons: new Map(), lineMaterials: [], extras: new THREE.Group(), shift: 0 };
        actors.add(stage.current.extras);

        let cancelled = false;
        setStatus('Loading the 3D map…');
        loadMesh(mapKey).then((mesh) => {
            if (cancelled) return;
            let width = mesh.size[0];
            if (floors) {
                // Two floors, one over the other: draw the upper floor in place and the lower floor beside it.
                // The lower floor is smaller than the whole map, so in 3D it can sit closer than a full map's width.
                const shift = mesh.size[0] * FLOOR_GAP * 0.72;
                scene.add(buildMap(mesh, new THREE.Plane(new THREE.Vector3(0, 0, 1), -floors.split)));
                const lower = buildMap(mesh, new THREE.Plane(new THREE.Vector3(0, 0, -1), floors.split));
                lower.position.x = shift;
                scene.add(lower);
                if (stage.current) stage.current.shift = shift;
                width += shift;
            } else {
                scene.add(buildMap(mesh));
            }
            const centre = new THREE.Vector3(mesh.low[0] + width / 2, mesh.low[1] + mesh.size[1] / 2, (mesh.play[0] + mesh.play[1]) / 2);
            const reach = Math.max(width * 0.82, mesh.size[1]);
            controls.target.copy(centre);
            camera.position.set(centre.x, centre.y - reach * 0.8, centre.z + reach * 1.15);
            controls.update();
            setStatus('');
            fit();
        }).catch((error) => !cancelled && setStatus(error.message));

        return () => {
            cancelled = true;
            observer.disconnect();
            controls.dispose();
            scene.traverse((o) => {
                if (o.geometry !== BODY && o.geometry !== AIM) o.geometry?.dispose();
                o.material?.map?.dispose();
                o.material?.dispose();
            });
            renderer.dispose();
            el.removeChild(renderer.domElement);
            stage.current = null;
        };
    }, [mapKey, floors]);

    // Move the players, tracers and bomb to where they are at this moment.
    useEffect(() => {
        const s = stage.current;
        if (!s) return;
        const dead = new Set(kills.filter((k) => k.t <= time).map((k) => k.victim));
        const fx = (x, z) => x + (isLower(floors, z) ? s.shift : 0); // across to the lower floor's copy
        for (const [n, samples] of tracks) {
            const at = stateAt(samples, time);
            if (!at) continue;
            if (!s.sprites.has(n)) {
                const sprite = marker(String(n), SIDE_HEX[at.side] || '#888888');
                s.sprites.set(n, sprite);
                s.actors.add(sprite);
                const body = figure(SIDE_HEX[at.side] || '#888888');
                s.figures.set(n, body);
                s.actors.add(body);
            }
            const sprite = s.sprites.get(n);
            const out = dead.has(n) || !at.alive;
            const x = fx(at.x, at.z);
            const z = at.z ?? 0;
            const body = s.figures.get(n);
            // Where the match has body poses, draw the player's real skeleton in place of the simple figure.
            const frames = poses?.get(n);
            let bones = s.skeletons.get(n);
            if (frames && !bones) {
                bones = skeleton(SIDE_HEX[at.side] || '#888888', frames[0].joints, s.lineMaterials);
                for (const material of s.lineMaterials) material.resolution.set(holder.current.clientWidth, holder.current.clientHeight);
                s.skeletons.set(n, bones);
                s.actors.add(bones);
            }
            const posed = frames && !out && bones && poseAt(frames, time, bones.userData.joints);
            if (bones) {
                bones.visible = Boolean(posed);
                if (posed) {
                    pose(bones, posed);
                    bones.position.x = isLower(floors, z) ? s.shift : 0;
                }
            }
            body.visible = !out && !posed;
            body.position.set(x, at.y, z);
            body.rotation.z = ((at.yaw || 0) * Math.PI) / 180;
            sprite.position.set(x, at.y, z + (out ? 10 : 76));
            sprite.material.opacity = out ? 0.2 : 1;
            sprite.scale.setScalar(out ? LABEL * 0.6 : LABEL);
        }
        for (const [n, sprite] of s.sprites) {
            sprite.visible = tracks.has(n) && labels;
            if (!tracks.has(n)) {
                s.figures.get(n).visible = false;
                if (s.skeletons.has(n)) s.skeletons.get(n).visible = false;
            }
        }

        // Following a player: keep the camera on them, close enough to see how they stand and move.
        const target = follow && tracks.has(follow) ? stateAt(tracks.get(follow), time) : null;
        if (target) {
            const to = new THREE.Vector3(fx(target.x, target.z), target.y, (target.z ?? 0) + 40);
            if (s.followed !== follow) {
                const away = s.camera.position.clone().sub(s.controls.target).setLength(520);
                away.z = Math.max(away.z, 260);
                s.camera.position.copy(to).add(away);
            } else {
                s.camera.position.add(to.clone().sub(s.controls.target));
            }
            s.controls.target.copy(to);
            s.controls.update();
        }
        s.followed = target ? follow : null;

        s.extras.clear();
        for (const k of kills) {
            if (time < k.t || time - k.t >= 2) continue;
            const points = [new THREE.Vector3(fx(k.ax, k.az), k.ay, (k.az ?? 0) + 55), new THREE.Vector3(fx(k.vx, k.vz), k.vy, (k.vz ?? 0) + 40)];
            const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints(points),
                new THREE.LineBasicMaterial({ color: SIDE_HEX[k.attackerSide], transparent: true, opacity: 1 - (time - k.t) / 2, depthTest: false }));
            line.renderOrder = 9;
            s.extras.add(line);
        }
        if (bomb && time >= bomb.t && (bomb.until === null || time < bomb.until)) {
            const sprite = marker('!', BOMB_HEX);
            sprite.center.set(0.5, 0.5);
            sprite.position.set(fx(bomb.x, bomb.z), bomb.y, (bomb.z ?? 0) + 30);
            sprite.scale.setScalar(LABEL * (0.9 + 0.2 * Math.sin(time * 6)));
            s.extras.add(sprite);
        }
        s.draw();
    }, [tracks, kills, bomb, time, status, floors, poses, follow, labels]);

    return (
        <div className="relative w-full overflow-hidden rounded-lg border" style={{ aspectRatio: '1 / 1', maxHeight: '78vh', background: 'var(--map-bg)' }}>
            <div ref={holder} className="absolute inset-0" role="img" aria-label="The round in 3D" />
            {!status && (
                <button type="button" onClick={() => setLabels((v) => !v)} className="absolute right-2 top-2 rounded px-2 py-1 text-xs"
                    style={{ color: 'var(--dot-edge)', background: 'rgb(255 255 255 / 0.12)' }}>{labels ? 'Hide numbers' : 'Show numbers'}</button>
            )}
            {status && <p className="absolute inset-0 flex items-center justify-center text-sm" style={{ color: 'var(--dot-edge)' }}>{status}</p>}
            {!status && <p className="pointer-events-none absolute bottom-2 left-3 text-xs" style={{ color: 'var(--dot-edge)', opacity: 0.7 }}>Drag to turn, scroll to zoom, right-drag to move. Click a player in the list to follow them. Players show through walls{poses?.size ? ', drawn from their recorded body poses' : ''}. Colour shows height: blue is low, gold is high. Roofs and ceilings are left off.{floors ? ` Left: ${floors.upper}. Right: ${floors.lower}.` : ''}</p>}
        </div>
    );
}
