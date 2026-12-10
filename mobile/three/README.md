# three-holo.js

three.js r187 (MIT) bundled into one file for the Holo view (`jarvis/static/holo.html` and the phone's Holo tab (`mobile/holo3d.js`)), so holograms work
offline and need no CDN. It is `entry.js` built with esbuild:

```
npm i three@0.187.0 esbuild   # draco/ = node_modules/three/examples/jsm/libs/draco/gltf/draco_{decoder.wasm,wasm_wrapper.js}
npx esbuild entry.js --bundle --minify --format=esm --legal-comments=none --outfile=three-holo.js
```

Then put the license line from the current file back on top.
