# RWX-Bench 网站

无需前端依赖或构建工具。首页 [`index.html`](index.html) 介绍论文中的交互接口、任务与 CUA 数据集，[`results.html`](results.html) 播放完整对局和微操演示，[`optimization.html`](optimization.html) 介绍 Hard-up 的 CMA-ES 搜索及铁桶 2.5 录像。

- 公开网站 [kktqawa.github.io/RWX-Agent](https://kktqawa.github.io/RWX-Agent/)
- 汇总评测数据见 [`evaluate/report.md`](../evaluate/report.md)。评分产物和生成工具仍可在仓库内使用。

## 预览与验收

```powershell
python -B web/tools/check_site.py
node --check web/theme.js
node --check web/app.js
python -m http.server 4173 --bind 127.0.0.1 --directory web
```

打开 [本地预览](http://127.0.0.1:4173/)。如需预览实际发布内容，运行 `python -B web/tools/check_site.py --stage <新目录>`，再以新目录作为 HTTP 服务根目录。校验脚本检查本地链接、跨页锚点、录像覆盖、完整对局视频校验和与发布体积。GitHub Pages 用同一脚本收集页面实际引用的资源。

## 视频资源

- 四段完整对局及其海报由 [`tools/prepare_media.py`](tools/prepare_media.py) 生成，公开播放路径见 `resource/matches.json`。
- 四段微操演示使用 `resource/CASE*.mp4` 和 `resource/cases/` 内的海报。原录像路径同时保存在 `resource/micro-results.json`。
- 黑盒优化页使用 `resource/matches/iron-bucket-counterattack.mp4` 和同名海报。发布视频由铁桶 2.5 源片转成 720p H.264，保留 AAC 与完整时长。准备发布资源时，单文件应小于 GitHub 的 100 MiB 限制。
