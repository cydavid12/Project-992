// node leaf_pack.mjs MODULE_DIR in.glb out.glb copyright : textures to KTX2 (max 2048, coverage-safe alpha mask), leaves double sided
import { createRequire } from "module"; import { pathToFileURL } from "url";
const [dir, a, b, credit] = process.argv.slice(2), r = createRequire(dir + "/x.js"), im = n => import(pathToFileURL(r.resolve(n)).href);
const { NodeIO } = await im("@gltf-transform/core"), { ALL_EXTENSIONS, KHRTextureBasisu } = await im("@gltf-transform/extensions"), { prune, dedup } = await im("@gltf-transform/functions"), sharp = r("sharp");
const { encodeToKTX2 } = await import(pathToFileURL(dir + "/node_modules/ktx2-encoder/dist/node/index.js").href);
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS), d = await io.read(a); await d.transform(dedup(), prune()); d.createExtension(KHRTextureBasisu).setRequired(true); d.getRoot().getAsset().copyright = credit;
const kind = new Map(); for (const m of d.getRoot().listMaterials()) { const s = (t, k) => t && kind.set(t, k); s(m.getMetallicRoughnessTexture(), "linear"); s(m.getOcclusionTexture(), "linear"); s(m.getNormalTexture(), "normal"); s(m.getBaseColorTexture(), "srgb"); s(m.getEmissiveTexture(), "srgb"); if (m.getAlphaMode() !== "OPAQUE") m.setAlphaMode("MASK").setAlphaCutoff(0.4).setDoubleSided(true); }
const dec = async x => { const { data, info } = await sharp(Buffer.from(x)).ensureAlpha().raw().toBuffer({ resolveWithObject: true }); return { data: new Uint8Array(data), width: info.width, height: info.height }; };
for (const t of d.getRoot().listTextures()) { const k = kind.get(t) || "linear", m = await sharp(Buffer.from(t.getImage())).metadata(), p = v => Math.min(2 ** Math.round(Math.log2(v)), k === "linear" ? 1024 : 2048), q = await sharp(Buffer.from(t.getImage())).resize(p(m.width), p(m.height), { fit: "fill" }).png().toBuffer(), s = k === "srgb";
  t.setImage(await encodeToKTX2(new Uint8Array(q), { isUASTC: true, generateMipmap: true, isPerceptual: s, isSetKTX2SRGBTransferFunc: false, isNormalMap: k === "normal", needSupercompression: true, uastcLDRQualityLevel: 1, enableRDO: false, imageDecoder: dec })).setMimeType("image/ktx2").setURI(""); }
await io.write(b, d);
