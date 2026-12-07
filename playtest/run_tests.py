"""一条命令跑完 Roblox Studio 里的自动测试：装代码 → 开 Play → 核对新代码 → 跑用例 → 停 Play → 出报告。

用法：
  python playtest/run_tests.py                 # 只开着一个 Studio 时直接跑
  python playtest/run_tests.py --studio <id>   # 开着多个 Studio 时指定一个（id 见输出里的列表）
  python playtest/run_tests.py --no-install    # 不重装代码，直接测场景里现有的
  python playtest/run_tests.py --keep-playing  # 测完不停 Play，留着看

安全：场景里已有别的脚本（不是空白场景）时默认不安装，避免和项目代码混在一起或误写进正式项目；确实要装加 --allow-nonblank。
退出码：全部通过 0，有失败 1，环境问题 2。报告写在 playtest/out/report.md。
"""
import argparse
import json
import base64
import os
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import studio_mcp  # noqa: E402

OUT = HERE / "out"
RESULT_RE = re.compile(r"@@RESULT@@(PASS|FAIL|ERROR)\|(.*?)@@END@@", re.S)


# ---------- 和 Studio 说话 ----------

class Studio:
    def __init__(self, studio_id=None):
        self.client = studio_mcp.Client()
        self.client.start()
        self.id = studio_id

    def call(self, name, args=None):
        args = dict(args or {})
        if self.id and name != "list_roblox_studios":
            args["studio_id"] = self.id
        return studio_mcp.call_tool(self.client.send, name, args)

    def text(self, name, args=None):
        reply = self.call(name, args)
        if "error" in reply:
            return "ERROR " + str(reply["error"])
        return studio_mcp._text(reply)

    def luau(self, code, datamodel="Edit"):
        return self.text("execute_luau", {"code": code, "datamodel_type": datamodel})

    def close(self):
        self.client.close()


def long_string(src):
    """把源码包进 Luau 长字符串 [==[ ... ]==]，等号数挑一个源码里没出现过的。"""
    n = 1
    while f"]{'=' * n}]" in src:
        n += 1
    eq = "=" * n
    return f"[{eq}[\n{src}]{eq}]"


def unescape(text):
    """execute_luau 有时把返回值当 JSON 字符串转义回来，这里统一还原。"""
    if "\\u" in text or '\\"' in text:
        try:
            return text.encode("latin-1", "backslashreplace").decode("unicode_escape")
        except UnicodeError:
            pass
    return text


# ---------- 各步骤 ----------

def pick_studio(st, wanted):
    listing = st.call("list_roblox_studios")
    try:
        studios = json.loads(studio_mcp._text(listing)).get("studios") or []
    except ValueError:
        studios = []
    if not studios:
        fail_env("没有连上的 Studio：打开 Roblox Studio 并开一个场景，确认 Assistant 设置里启用了 MCP。")
    if wanted:
        hit = [s for s in studios if s.get("id") == wanted]
        if not hit:
            fail_env(f"没找到 Studio {wanted}，现在连着的：" + ", ".join(str(s.get("id")) for s in studios))
        chosen = hit[0]
    else:
        opened = [s for s in studios if s.get("state") != "Place is not open"]
        if len(opened) > 1:
            lines = [f"  {s.get('id')}  {s.get('name') or ''}" for s in opened]
            fail_env("连着多个 Studio，用 --studio 指定一个：\n" + "\n".join(lines))
        chosen = opened[0] if opened else studios[0]
    if chosen.get("state") == "Place is not open":
        fail_env("Studio 停在起始页，还没打开场景：新建一个 Baseplate 空白场景再跑。")
    return chosen


FOREIGN_PROBE = """
local ours = { CoinDemo = true, CoinServer = true, CoinClient = true }
local found = {}
local roots = {
	game:GetService("ServerScriptService"),
	game:GetService("ReplicatedStorage"),
	game:GetService("StarterPlayer"):WaitForChild("StarterPlayerScripts"),
	game:GetService("StarterGui"),
}
for _, root in roots do
	for _, child in root:GetChildren() do
		if not ours[child.Name] then
			local isScript = child:IsA("LuaSourceContainer")
			for _, d in child:GetDescendants() do
				if d:IsA("LuaSourceContainer") then
					isScript = true
					break
				end
			end
			if isScript then
				table.insert(found, root.Name .. "." .. child.Name)
			end
		end
	end
end
return "@@PLACE@@" .. tostring(game.PlaceId) .. "|" .. table.concat(found, ",") .. "@@"
"""


def inspect_place(st):
    """返回 (placeId, 不属于本 Demo 的脚本列表)。新版 Studio 新建的场景也有 placeId，所以按「有没有别人的脚本」判断空白。"""
    out = st.luau(FOREIGN_PROBE)
    m = re.search(r"@@PLACE@@(\d+)\|(.*?)@@", out, re.S)
    if not m:
        fail_env("读不到场景信息：" + out[:200])
    return int(m.group(1)), [x for x in m.group(2).split(",") if x]


def install(st):
    src = ROOT / "src"
    config = (src / "Config.luau").read_text(encoding="utf-8")
    server = (src / "CoinServer.server.luau").read_text(encoding="utf-8")
    client = (src / "CoinClient.client.luau").read_text(encoding="utf-8")
    out = st.luau((src / "Map.luau").read_text(encoding="utf-8"))
    if "map ok" not in out:
        fail_env("搭地图失败：" + out)
    code = f"""
local RS = game:GetService("ReplicatedStorage")
local SSS = game:GetService("ServerScriptService")
local SPS = game:GetService("StarterPlayer"):WaitForChild("StarterPlayerScripts")
for _, old in {{RS:FindFirstChild("CoinDemo"), SSS:FindFirstChild("CoinServer"), SPS:FindFirstChild("CoinClient")}} do
	old:Destroy()
end
local demo = Instance.new("Folder"); demo.Name = "CoinDemo"
local config = Instance.new("ModuleScript"); config.Name = "Config"; config.Source = {long_string(config)}; config.Parent = demo
local remote = Instance.new("RemoteEvent"); remote.Name = "RequestCollect"; remote.Parent = demo
demo.Parent = RS
local server = Instance.new("Script"); server.Name = "CoinServer"; server.Source = {long_string(server)}; server.Parent = SSS
local client = Instance.new("LocalScript"); client.Name = "CoinClient"; client.Source = {long_string(client)}; client.Parent = SPS
return "install ok"
"""
    out = st.luau(code)
    if "install ok" not in out:
        fail_env("装代码失败：" + out)


def local_version():
    m = re.search(r'VERSION\s*=\s*"([^"]+)"', (ROOT / "src" / "Config.luau").read_text(encoding="utf-8"))
    return m.group(1) if m else "?"


def is_playing(st):
    state = st.text("get_studio_state")
    return "Server" in state or "Client" in state, state


def wait_play_ready(st, timeout=40):
    """等服务端脚本跑起来、玩家角色生成。返回服务端报的版本号。"""
    probe = """
local map = workspace:FindFirstChild("CoinDemo")
local p = game:GetService("Players"):GetPlayers()[1]
local ready = map and map:GetAttribute("ServerVersion") and p and p.Character
	and p.Character:FindFirstChild("HumanoidRootPart") and p:FindFirstChild("leaderstats")
return "@@READY@@" .. (ready and tostring(map:GetAttribute("ServerVersion")) or "no") .. "@@"
"""
    deadline = time.time() + timeout
    while time.time() < deadline:
        out = st.luau(probe, "Server")
        m = re.search(r"@@READY@@(.*?)@@", out)
        if m and m.group(1) != "no":
            return m.group(1)
        time.sleep(1)
    return None


def run_case(st, path, prelude):
    src = path.read_text(encoding="utf-8")
    m = re.search(r"--\s*@datamodel\s+(\w+)", src)
    datamodel = m.group(1) if m else "Server"
    steps = [ln.split("：", 1)[-1].strip() for ln in src.splitlines() if ln.startswith("-- 步骤")]
    expect = [ln.split("：", 1)[-1].strip() for ln in src.splitlines() if ln.startswith("-- 通过")]
    code = f"""
local __ok, __pass, __detail = pcall(function()
{prelude}
{src}
end)
local __tag = not __ok and "ERROR" or (__pass == true and "PASS" or "FAIL")
return "@@RESULT@@" .. __tag .. "|" .. tostring(__ok and __detail or __pass) .. "@@END@@"
"""
    t0 = time.time()
    out = unescape(st.luau(code, datamodel))
    cost = time.time() - t0
    m = RESULT_RE.search(out)
    if m:
        status, detail = m.group(1), m.group(2)
    else:
        status, detail = "ERROR", out.strip()[:300]
    return {"name": path.stem, "datamodel": datamodel, "step": "；".join(steps), "expect": "；".join(expect),
            "status": status, "detail": detail, "cost": cost}


OVERVIEW_CAMERA = """
-- 默认镜头脚本在角色瞬移后会把镜头抢回跟随模式，所以每帧在它之后重新锁一次
local RunService = game:GetService("RunService")
local view = CFrame.lookAt(Vector3.new(30, 23, -8), Vector3.new(30, 0, 27))
pcall(function() RunService:UnbindFromRenderStep("PlaytestOverview") end)
RunService:BindToRenderStep("PlaytestOverview", Enum.RenderPriority.Last.Value + 1, function()
	local camera = workspace.CurrentCamera
	camera.CameraType = Enum.CameraType.Scriptable
	camera.FieldOfView = 60
	camera.CFrame = view
end)
return "camera ok"
"""


def looks_blank(path):
    """画面几乎是纯色（Studio 窗口在后台时 3D 视口不渲染，只拍到白屏和顶栏）。"""
    try:
        from PIL import Image
    except ImportError:  # 没装 Pillow 就按文件大小粗判：1080p 级别的纯色 PNG 只有十几 KB
        return path.stat().st_size < 30_000
    with Image.open(path) as img:
        small = img.convert("L").resize((64, 36))
        lo, hi = small.getextrema()
        values = list(small.tobytes())
    mean = sum(values) / len(values)
    spread = sum(abs(v - mean) for v in values) / len(values)
    return hi - lo < 10 or spread < 4


def screenshot(st, name):
    """返回 (文件名, 是否有效)。拍不到返回 (None, False)。"""
    reply = st.call("screen_capture", {"capture_id": name})
    for c in (reply.get("result") or {}).get("content", []):
        if c.get("type") == "image":
            path = OUT / f"{name}.png"
            path.write_bytes(base64.b64decode(c["data"]))
            return path.name, not looks_blank(path)
    return None, False


def console_lines(st):
    text = unescape(st.text("get_console_output"))
    return [ln.strip() for ln in text.splitlines() if "[CoinDemo]" in ln][-30:]


# ---------- 报告 ----------

def write_report(results, meta, logs):
    passed = sum(r["status"] == "PASS" for r in results)
    lines = [
        "# 跑测报告",
        "",
        f"- 时间：{meta['time']}",
        f"- Studio：{meta['studio']}",
        f"- 代码版本：本地 `{meta['local_version']}`，Play 里服务端 `{meta['server_version']}`"
        + ("（一致，测的是新代码）" if meta["local_version"] == meta["server_version"] else "（**不一致**）"),
        f"- 结果：**{passed}/{len(results)} 通过**",
        "",
        "| 用例 | 数据模型 | 结果 | 实际 | 耗时 |",
        "|---|---|---|---|---:|",
    ]
    icon = {"PASS": "✅ 通过", "FAIL": "❌ 失败", "ERROR": "⚠️ 出错"}
    for r in results:
        lines.append(f"| {r['name']} | {r['datamodel']} | {icon[r['status']]} | {r['detail']} | {r['cost']:.1f}s |")
    lines += ["", "## 每条用例", ""]
    for r in results:
        lines += [f"### {r['name']} — {icon[r['status']]}", "", f"- 步骤：{r['step']}", f"- 期望：{r['expect']}",
                  f"- 实际：{r['detail']}"]
        if r.get("shot") and r.get("shot_ok"):
            lines.append(f"- 截图：![{r['name']}]({r['shot']})")
        elif r.get("shot"):
            lines.append("- 截图：**无效**（画面几乎是纯色，多半是 Studio 窗口在后台、3D 视口没渲染）。"
                         "本条以上面的状态和下面的日志为准，不以截图为证据。")
        lines.append("")
    if logs:
        lines += ["## 游戏日志（[CoinDemo]）", "", "```", *logs, "```", ""]
    OUT.mkdir(exist_ok=True)
    (OUT / "report.md").write_text("\n".join(lines), encoding="utf-8")
    return passed


def fail_env(msg):
    print("[环境问题] " + msg, file=sys.stderr)
    sys.exit(2)


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--studio")
    ap.add_argument("--no-install", action="store_true")
    ap.add_argument("--keep-playing", action="store_true")
    ap.add_argument("--allow-nonblank", action="store_true", help="场景里已有别的脚本也照样安装")
    ap.add_argument("--no-shots", action="store_true", help="不截图")
    ap.add_argument("--record", action="store_true",
                    help="录下整局（Studio 窗口要在前台），每条用例后停 1 秒方便观看；录像文件路径打印在最后")
    ap.add_argument("cases", nargs="*", help="只跑这些用例（文件名前缀，如 02 03）")
    args = ap.parse_args()

    OUT.mkdir(exist_ok=True)
    for old in OUT.glob("*.png"):
        old.unlink()
    st = Studio()
    started = False
    try:
        info = pick_studio(st, args.studio)
        st.id = info.get("id")
        playing, _ = is_playing(st)
        if playing:
            fail_env("Studio 正在 Play。可能是别人在测，先停掉再跑（本脚本不会停别人的 Play）。")
        pid, foreign = inspect_place(st)
        print(f"[1/5] Studio：{info.get('name') or ''} ({st.id}) placeId={pid}")

        if not args.no_install:
            if foreign and not args.allow_nonblank:
                fail_env("这个场景不是空白场景，里面已有别的脚本：" + "、".join(foreign[:8])
                         + "。默认不往里装代码，免得和项目代码混在一起或误写进正式项目。"
                         + "请新建 Baseplate 空白场景，确实要装加 --allow-nonblank。")
            install(st)
            print("[2/5] 代码和地图已装进 Edit")
        else:
            print("[2/5] 跳过安装")

        st.call("start_stop_play", {"is_start": True})
        started = True
        server_version = wait_play_ready(st)
        if not server_version:
            fail_env("40 秒内没等到服务端脚本和角色就绪，看 Studio 输出窗口有没有报错。")
        lv = local_version()
        print(f"[3/5] Play 已就绪，服务端版本 {server_version}，本地 {lv}")
        if server_version != lv:
            fail_env("Play 里跑的不是本地这份代码（版本号对不上），先重新安装。")

        prelude = (HERE / "prelude.luau").read_text(encoding="utf-8")
        files = sorted((HERE / "cases").glob("*.luau"))
        if args.cases:
            files = [f for f in files if any(f.name.startswith(p) for p in args.cases)]
        results = []
        blank_warned = False
        recording = None
        if args.record:
            # 录像用固定俯视镜头：一个画面里看到全部金币和门（跟随镜头会把它们挡在画面外）
            st.luau(OVERVIEW_CAMERA, "Client")
            print("  录像：" + st.text("video_capture", {"is_start": True, "datamodel_type": "Client"})[:120])
            time.sleep(1.5)
        for f in files:
            r = run_case(st, f, prelude)
            if args.record:
                time.sleep(1)
            if not args.no_shots:
                r["shot"], r["shot_ok"] = screenshot(st, f.stem)
                if r["shot"] and not r["shot_ok"] and not blank_warned:
                    print("  [提醒] 截图是纯色画面：Studio 窗口可能在后台。结果仍以状态判定，截图在报告里标为无效。")
                    blank_warned = True
            results.append(r)
            print(f"  {r['status']:5} {r['name']}  {r['detail']}")
        if args.record:
            recording = st.text("video_capture", {"is_start": False, "datamodel_type": "Client"})
        logs = console_lines(st)
        print("[4/5] 用例跑完")
        if recording:
            print("  录像结果：" + recording[:600])
    finally:
        if started and not args.keep_playing:
            st.call("start_stop_play", {"is_start": False})
        st.close()

    meta = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "studio": f"{info.get('name', '')} ({st.id})",
            "local_version": lv, "server_version": server_version}
    passed = write_report(results, meta, logs)
    print(f"[5/5] {passed}/{len(results)} 通过，报告：{OUT / 'report.md'}")
    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    main()
