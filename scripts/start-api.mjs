import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const root = new URL("../", import.meta.url);
const executable = process.platform === "win32" ? "Scripts/python.exe" : "bin/python";
const python = fileURLToPath(new URL(`.venv/${executable}`, root));
const result = spawnSync(
  python,
  ["-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", "8008", "--reload"],
  { cwd: root, stdio: "inherit" },
);

if (result.error) {
  console.error(result.error.code === "ENOENT"
    ? "Python 가상환경이 없습니다. README의 설치 절차를 먼저 실행하세요."
    : result.error.message);
}
process.exitCode = result.status ?? 1;
