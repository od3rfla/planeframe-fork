// Gathers the art that already lives elsewhere in the repository. Runs before
// every deploy; nothing it writes is kept in Git.
import {cpSync, mkdirSync, readdirSync, rmSync} from "node:fs";
import {dirname, join} from "node:path";
import {fileURLToPath} from "node:url";

const here = dirname(fileURLToPath(import.meta.url)), up = join(here, "..");
const out = join(here, "public");
rmSync(join(out, "planes"), {recursive: true, force: true});
mkdirSync(join(out, "planes"), {recursive: true});
for (const name of readdirSync(join(up, "designs"))) {
  if (name.endsWith(".svg") && !name.startsWith("blank-")) {
    cpSync(join(up, "designs", name), join(out, "planes", name));
  }
}
mkdirSync(join(out, "fonts"), {recursive: true});
for (const name of readdirSync(join(up, "postcard", "fonts"))) {
  cpSync(join(up, "postcard", "fonts", name), join(out, "fonts", name));
}
cpSync(join(here, "src", "data.json"), join(out, "data.json"));
