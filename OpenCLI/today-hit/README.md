# today-hit

面向“今日哈工大 / HIT 本科生院通知公告”四个列表栏目构建的本地 OpenCLI 插件：

- `opencli today-hit notices`
- `opencli today-hit news`
- `opencli today-hit innovation`
- `opencli today-hit digest`
- `opencli today-hit mail-preview`

当前实现优先走直接 HTTP 抓取，因为这四个列表页本身是公开页面，这条路径比浏览器驱动更快、更省资源。  
如果后续你需要复用 Chrome 登录态去抓取校内登录后页面，再把 OpenCLI Browser Bridge 扩展装好即可继续扩展到 `COOKIE/UI` 模式。

## 本地安装

```bash
cd /Users/g103562943gmail.com/Documents/今日哈工大内容抓取/OpenCLI
./dist/src/main.js plugin install file:///Users/g103562943gmail.com/Documents/今日哈工大内容抓取/OpenCLI/today-hit
```

## 唯一推荐入口

低配自动化只建议直接调用工作区根目录脚本：

```bash
./run_today_hit_mail_payload.sh
```

这条链路是当前的单一稳定入口。它固定输出一个 JSON 对象，且只包含邮件自动化真正需要的 `subject`、`body`、`count` 三个字段。正文只保留四个列表栏目当天条目的标题和链接；若链接相同则自动合并去重。

## 命令示例

```bash
cd /Users/g103562943gmail.com/Documents/今日哈工大内容抓取
./run_today_hit_mail_payload.sh

cd /Users/g103562943gmail.com/Documents/今日哈工大内容抓取/OpenCLI
./dist/src/main.js today-hit digest -f yaml
./dist/src/main.js today-hit notices --start "2026-06-22 15:00" --end "2026-06-23 15:00" -f table
./dist/src/main.js today-hit news -f json
./dist/src/main.js today-hit innovation -f yaml
./dist/src/main.js today-hit mail-preview -f yaml
```

## 默认时间窗口

未显式传 `--start/--end` 时，命令默认按北京时间“最近一个完整的 15:00 日切窗口”取数：

- 若当前北京时间已到 15:00，则抓取“昨天 15:00 到今天 15:00”
- 若当前北京时间未到 15:00，则抓取“前天 15:00 到昨天 15:00”

这样更适合你后续固定在北京时间下午 3 点执行。

## 抓取策略

自动化主链路固定只走根目录轻量入口，不需要再先调用插件命令做中间检查。  
这条命令会直接输出最终邮件所需的 `subject/body/count` JSON，减少自动化运行时的提示词、解析步骤和 token 使用量。

当前项目已经验证出的结论见 [AUTOMATION_NOTES.md](/Users/g103562943gmail.com/Documents/今日哈工大内容抓取/OpenCLI/today-hit/AUTOMATION_NOTES.md)。

简版规则如下：

- 抓 `公告公示 / 新闻快讯 / 创新创业 / HIT 本科生院通知公告` 四个列表页
- 只保留命中窗口的条目标题和链接
- 按窗口内发布时间从早到晚排序
- 若通知链接相同则自动合并
- 不再抓详情页，不再生成摘要，不再做分类
- 同一个 `start/end` 窗口会复用本地缓存，方便自动化重试

## 给低配模型的执行约束

- 只认 `./run_today_hit_mail_payload.sh`
- 不要改成先跑 `opencli today-hit ...` 再拼邮件
- 不要把输出当成多段文本解析，默认它是单个 JSON 对象
- 默认它只会返回 `subject/body/count` 三个键，不要依赖别的字段
- 若要调整抓取规则，优先看 `AUTOMATION_NOTES.md`，不要扩散到别的入口
