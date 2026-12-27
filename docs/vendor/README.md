## ECG renderer

The MIT license is embedded in `three.ecg.min.js`. The ECG lab only uses the
listed exports. The static site and Streamlit both use the same local bundle.

To reproduce, install `three@0.180.0` and `esbuild@0.25.12` in an empty build
directory. Save this source as `entry.mjs`.

```js
export {WebGLRenderer, Scene, OrthographicCamera, Group, DirectionalLight, HemisphereLight, Mesh, MeshStandardMaterial, DoubleSide, CatmullRomCurve3, Vector3, TubeGeometry, CurvePath, Vector2, CubicBezierCurve, BufferGeometry, Float32BufferAttribute} from 'three';
```

Run `npx esbuild entry.mjs --format=iife --global-name=THREE --bundle --minify --legal-comments=inline --outfile=three.js`.
Keep the full copyright and license header from `node_modules/three/LICENSE`
ahead of the built source.

Remove trailing whitespace from shader lines when committing the bundle.
