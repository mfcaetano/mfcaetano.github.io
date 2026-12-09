import sharp from "sharp";
import { mkdir } from "node:fs/promises";

const source = process.argv[2] || "src/assets/caetano.jpg";
const outDir = "public/images";
await mkdir(outDir, { recursive: true });

const sizes = [
  { width: 400, suffix: "400" },
  { width: 800, suffix: "800" },
  { width: 1200, suffix: "1200" },
];

for (const { width, suffix } of sizes) {
  await sharp(source)
    .rotate()
    .resize(width, width, { fit: "cover", position: "attention" })
    .jpeg({ quality: 84, mozjpeg: true })
    .toFile(`${outDir}/caetano-${suffix}.jpg`);
  await sharp(source)
    .rotate()
    .resize(width, width, { fit: "cover", position: "attention" })
    .webp({ quality: 82 })
    .toFile(`${outDir}/caetano-${suffix}.webp`);
}

console.log(`prepared profile photos in ${outDir}`);
