# cniptvm3u-select

CN IPTV 播放列表查重优选：上游 [best-fan/iptv-sources](https://github.com/best-fan/iptv-sources) 的 `cn_all.m3u8` 有 400+ 条线路、只有 70 多个频道，本仓库每天自动拉取上游、逐条测速，每个频道只保留一条可用且最快的源，生成 `cn_dedup.m3u8`。

## 在 Jellyfin 里使用

把 Live TV 调谐器的 M3U 地址换成：

```
https://raw.githubusercontent.com/ReBiliBin/cniptvm3u-select/refs/heads/master/cn_dedup.m3u8
```

EPG 仍用原来的 `https://epg.zsdc.eu.org/t.xml.gz`（文件头已带 `x-tvg-url`）。

## 自动化

- `.github/workflows/update.yml`：每天 06:30（CST）在上游更新后运行，也可在 Actions 页手动触发。
- `scripts/select.py`：纯 Python 标准库实现，无第三方依赖。测速口径：能拉到播放列表且首个分片可下载，按分片实际下载速度排序取最快；某频道全部源都测不通时保留上游第一条（不误删）。
- 注意：测速是在 GitHub Actions 的海外节点上跑的，与国内本地网络的实际快慢可能有出入，选的是相对最快，仅供参考。

本地手动运行：`python3 scripts/select.py --output cn_dedup.m3u8`
