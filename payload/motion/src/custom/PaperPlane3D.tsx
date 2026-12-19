import {evolvePath, getLength, getPointAtLength, getTangentAtLength} from '@remotion/paths';
import {ThreeCanvas} from '@remotion/three';
import React, {useMemo} from 'react';
import {AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import * as THREE from 'three';
import {clampScale} from '../safe';
import {Base, exitOpacity} from '../style';

// Three.js example of a custom graphic: a folded paper plane flies a curved path,
// banking as it turns, over a dashed SVG trail. The camera is orthographic with one
// world unit per pixel, so the 3D plane and the 2D trail share the same coordinates.
export type PaperPlane3DProps = Base & {
  from?: {x: number; y: number};
  via?: {x: number; y: number};
  /** Second control point: with it the path is a cubic curve (from, via, via2, to). */
  via2?: {x: number; y: number};
  to?: {x: number; y: number};
  color?: string;
  accent?: string;
  scale?: number;
};

export const defaults = {};

const planeGeometry = (): THREE.BufferGeometry => {
  const nose = [80, 0, 0];
  const tail = [-64, 0, 0];
  const left = [-70, 58, 20];
  const right = [-70, -58, 20];
  const keel = [-60, 0, -34];
  const faces = [nose, tail, left, nose, right, tail, nose, keel, tail, nose, tail, keel];
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(faces.flat(), 3));
  geometry.computeVertexNormals();
  return geometry;
};

type Path = {from: {x: number; y: number}; via: {x: number; y: number}; via2?: {x: number; y: number}; to: {x: number; y: number}};
const PORTRAIT: Path = {from: {x: -0.12, y: 0.62}, via: {x: 0.42, y: 0.72}, to: {x: 0.66, y: -0.1}};
const LANDSCAPE: Path = {from: {x: -0.1, y: 0.72}, via: {x: -0.02, y: 0.1}, via2: {x: 0.3, y: 0.2}, to: {x: 1.08, y: 0.12}};

export const PaperPlane3D: React.FC<PaperPlane3DProps> = ({
  from: fromProp,
  via: viaProp,
  via2: via2Prop,
  to: toProp,
  color = '#FFFFFF',
  accent = '#FFD84D',
  scale,
}) => {
  const frame = useCurrentFrame();
  const {durationInFrames, width, height} = useVideoConfig();
  const k = clampScale(scale) * 1.5;
  const geometry = useMemo(planeGeometry, []);
  // Upright canvas (the default): up from the left edge and out through the top.
  // Landscape canvas: one pass from lower left to upper right that climbs at the left edge
  // and then runs along the top, clear of a title on the centre line.
  const path = width > height ? LANDSCAPE : PORTRAIT;
  const from = fromProp ?? path.from;
  const via = viaProp ?? path.via;
  const via2 = via2Prop ?? (fromProp || viaProp || toProp ? undefined : path.via2);
  const to = toProp ?? path.to;
  const p = (q: {x: number; y: number}) => `${q.x * width} ${q.y * height}`;
  const d = via2 ? `M ${p(from)} C ${p(via)} ${p(via2)} ${p(to)}` : `M ${p(from)} Q ${p(via)} ${p(to)}`;
  const length = getLength(d);
  const progress = interpolate(frame, [0, durationInFrames - 1], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
    easing: Easing.bezier(0.3, 0, 0.5, 1),
  });
  const at = getPointAtLength(d, length * progress) ?? {x: 0, y: 0};
  const tangent = getTangentAtLength(d, Math.min(length - 1, Math.max(1, length * progress))) ?? {x: 1, y: 0};
  // Screen y points down, world y points up.
  const heading = Math.atan2(-tangent.y, tangent.x);
  const roll = 0.55 + 0.5 * Math.sin(progress * Math.PI * 2.2);
  const reveal = evolvePath(progress, d);
  const fade = exitOpacity(frame, durationInFrames);

  return (
    <AbsoluteFill style={{opacity: fade}}>
      <svg width={width} height={height} style={{position: 'absolute', filter: 'drop-shadow(0 3px 8px rgba(0,0,0,0.45))'}}>
        <defs>
          <mask id="plane-trail" maskUnits="userSpaceOnUse" x={-200} y={-400} width={width + 400} height={height + 800}>
            <path d={d} fill="none" stroke="#fff" strokeWidth={24} strokeDasharray={reveal.strokeDasharray} strokeDashoffset={reveal.strokeDashoffset} />
          </mask>
        </defs>
        <path d={d} fill="none" stroke={accent} strokeWidth={7 * k} strokeLinecap="round" strokeDasharray={`${18 * k} ${20 * k}`} mask="url(#plane-trail)" opacity={0.95} />
      </svg>
      <AbsoluteFill style={{filter: 'drop-shadow(0 10px 16px rgba(0,0,0,0.5))'}}>
        <ThreeCanvas width={width} height={height} orthographic camera={{position: [0, 0, 1000], zoom: 1, near: 1, far: 4000}}>
          <ambientLight intensity={1.5} />
          <directionalLight position={[-300, 600, 900]} intensity={2.4} />
          <group position={[at.x - width / 2, height / 2 - at.y, 0]} rotation={[0, 0, heading]} scale={k}>
            <group rotation={[roll, 0, 0]}>
              <mesh geometry={geometry}>
                <meshStandardMaterial color={color} side={THREE.DoubleSide} flatShading roughness={0.9} />
              </mesh>
            </group>
          </group>
        </ThreeCanvas>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
