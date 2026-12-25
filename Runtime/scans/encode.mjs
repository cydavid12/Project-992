// node encode.mjs MODULE_DIR in.png out.ktx2 srgb|linear|normal : UASTC + zstd KTX2 with mipmaps (transcodes to ASTC or BC7 on Metal)
import { createRequire } from "module"; import { readFileSync, writeFileSync } from "fs"; import { pathToFileURL } from "url";
const [dir, ...jobs] = process.argv.slice(2), r = createRequire(dir + "/x.js");
const { encodeToKTX2 } = await import(pathToFileURL(dir + "/node_modules/ktx2-encoder/dist/node/index.js").href), sharp = r("sharp");
const imageDecoder = async b => { const { data, info } = await sharp(Buffer.from(b)).ensureAlpha().raw().toBuffer({ resolveWithObject: true }); return { data: new Uint8Array(data), width: info.width, height: info.height }; };
for (let i = 0; i < jobs.length; i += 3) {
  const [a, b, k] = jobs.slice(i, i + 3), s = k === "srgb";
  const o = await encodeToKTX2(new Uint8Array(readFileSync(a)), { isUASTC: true, generateMipmap: true, isPerceptual: s, isSetKTX2SRGBTransferFunc: false, isNormalMap: k === "normal", needSupercompression: true, uastcLDRQualityLevel: 1, enableRDO: false, imageDecoder });
  writeFileSync(b, o);
}
