

收件人配置（机器可读，后续若要加邮箱，只改这里）：

```json
{
  "to": [
    "357665916@qq.com"
  ]
}
```

在当前工作区运行 `./run_today_hit_mail_payload.sh`，读取返回的单个 JSON 对象，只使用其中的 `subject`、`body`、`count`。该脚本已经负责抓取当天命中的四个列表页条目：`http://today.hit.edu.cn/category/10`、`http://today.hit.edu.cn/category/11`、`http://today.hit.edu.cn/taxonomy/term/10/34333`、`https://hituc.hit.edu.cn/17860/list.htm`。`body` 中只保留标题和链接，并按当天时间从早到晚排序；若通知链接相同则自动合并去重。将 `subject` 和 `body` 直接通过 Gmail 发送到上面 JSON 的 `to` 列表中的所有邮箱。`body` 原样发送，不要改写；若 `count` 为 0，正文必须是 `无`。完成后只回复一行：`sent count=<count> id=<gmail_id>`。
