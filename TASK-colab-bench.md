项目根目录：`tank-game`

# 任务：让 Colab T4 跑通训练并测出速度

## 已完成的前置（别重复做）
Colab CLI 已经在 **WSL Ubuntu-22.04** 里装好，OAuth 已授权，session 已建。

| 项 | 状态 |
|---|---|
| `google-colab-cli` 0.8.1（WSL 内） | ✅ 已装：`~/.local/bin/colab` |
| OAuth token | ✅ 已存 keyring（`keyrings.alt` 已装） |
| session | ✅ `tankgo`，GPU = Tesla T4 |
| `/content/train.zip` | ✅ 已上传并解压到 `/content/tg/train` |
| Python | 3.13.18 |
| torch | **2.14.1+cu130，cuda=True**（Colab 自带，不用装） |
| 依赖 | numpy / pyyaml / onnx / onnxruntime 已装 |
| 冒烟训练 | ✅ `ppo_smoke.yaml` 跑通（rc=0, 11.4s） |

**所有 colab 命令都在 WSL 里，且必须 `export PATH="$HOME/.local/bin:$PATH"`**

## 卡在哪
跑 20 updates 的测速配置时 `colab exec` 报：
```
TimeoutError: Timeout waiting for output: no message from the kernel for 30s.
Use --timeout to allow longer silences.
```
说明 `colab exec` 默认 30 秒没输出就超时。**需要加 `--timeout`。**

卡住时的那份脚本在 WSL 的 `/tmp/bench3.py`，配置在 `/content/bench_cfg.yaml`。

## 要做的

### 第 1 步：确认 session 还活着
```bash
wsl -d Ubuntu-22.04 -- bash -lc 'export PATH="$HOME/.local/bin:$PATH"; colab sessions'
```
如果 session 没了（Colab 会超时回收），重建：
```bash
wsl -d Ubuntu-22.04 -- bash -lc 'export PATH="$HOME/.local/bin:$PATH"; colab new --gpu T4 -s tankgo'
```
（**注意**：重建后 `/content` 是空的，要重新上传 train.zip 并解压——
   上传：`colab upload -s tankgo /mnt/d/fs/workspace/projects/ml_homework/tank-game/train.zip /content/train.zip`；
   解压脚本可以 `echo '!unzip -q /content/train.zip -d /content/tg' | colab exec -s tankgo`）

### 第 2 步：用 --timeout 跑测速
```
wsl -d Ubuntu-22.04 -- bash -lc 'export PATH="$HOME/.local/bin:$PATH"; colab exec --timeout 600 -s tankgo -f /tmp/bench3.py 2>&1 | tail -15'
```

如果 `/tmp/bench3.py` 不在（WSL 重启过），重写一份（**写进 WSL 里，不是 Windows**）：
```bash
wsl -d Ubuntu-22.04 -- bash -lc 'cat > /tmp/bench3.py << "EOF"
import sys, os, time, subprocess
os.chdir("/content/tg/train")
env = dict(os.environ, PYTHONPATH="src")
t0 = time.time()
r = subprocess.run([sys.executable,"-m","tankgo_rl.cli.train","--config","/content/bench_cfg.yaml"],
                   capture_output=True, text=True, env=env, timeout=900)
el = time.time()-t0
print("rc", r.returncode, "elapsed %.1fs  => %.2f s/update" % (el, el/20))
for line in r.stdout.strip().splitlines()[-3:]: print(line)
if r.returncode: print("ERR:", r.stderr[-400:])
EOF'
```

`/content/bench_cfg.yaml` 若不在，用这个（20 updates 测速）：
```bash
wsl -d Ubuntu-22.04 -- bash -lc 'cp /content/tg/train/configs/ppo_smoke.yaml /content/bench_cfg.yaml
python3 - << "EOF"
import re
p="/content/bench_cfg.yaml"
s=open(p).read()
s=s.replace("total_updates: 2","total_updates: 20")
s=s.replace("num_envs: 4","num_envs: 32")
open(p,"w").write(s)
EOF'
```
（⚠️ 上面的 sed 式替换只是示意——**先 `cat` 看一眼 ppo_smoke.yaml 的实际字段名和值再改**，
  数值对不上就手动改对。）

### 第 3 步：报数字

**只报这些**：
1. session 是否还活着（有没有重建）
2. **实测 s/update**（Colab T4 的速度）
3. rc 是否 0
4. 对比：本机 1.88 s/update（RTX 5060 Ti）、服务器 5.33 s/update（2080 Ti）

**不要贴长日志。不要贴代码。只给数字和事实。**

## 资源纪律
- 只在 Colab 上跑，**不要动本机 GPU**（本机可能正有训练卡在跑）
- 不要 `colab stop`（session 留着给后续任务用）
- 不要改项目里的任何代码文件
